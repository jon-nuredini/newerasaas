"""Server-owned, typed read-only tool registry and execution boundary."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Callable, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import text

from s02.api import authorize_execution
from s02.authorization import AuthorizationContext, resolve_context
from s02.database import request_transaction
from intelligence.contracts import ToolDefinition
from intelligence.contracts import DataRoutingPolicy
from intelligence.observability import emit_execution_event


ArgumentsT = TypeVar("ArgumentsT", bound=BaseModel)
ResultT = TypeVar("ResultT", bound=BaseModel)


class ToolArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ToolResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    schema_version: str = "1"


class ToolAccessError(Exception):
    """Safe internal denial that never carries tenant or record lookup details."""


class ToolInputError(Exception):
    """A tool proposal failed its registered argument contract."""


class ToolExecutionError(Exception):
    """A handler failed without exposing its exception details to a model."""


@dataclass(frozen=True, slots=True)
class TrustedExecutionContext:
    """Backend-created identity and dependencies for a single authorized workspace.

    `verified_actor_id` must come from the existing server-side identity verifier.
    Organization selection is a requested scope and is resolved against PostgreSQL
    before a context is returned. No frontend-provided role or entitlement is used.
    """

    actor_id: UUID
    organization_id: UUID
    role: str
    correlation_id: UUID
    engine: object
    entitlements: object
    routing_policy: DataRoutingPolicy = DataRoutingPolicy.CLOUD_ALLOWED

    @classmethod
    def resolve(
        cls,
        *,
        engine,
        entitlements,
        verified_actor_id: UUID,
        requested_organization_id: UUID,
        correlation_id: UUID,
        routing_policy: DataRoutingPolicy = DataRoutingPolicy.CLOUD_ALLOWED,
    ) -> "TrustedExecutionContext":
        with request_transaction(engine) as connection:
            authority = resolve_context(connection, verified_actor_id, requested_organization_id)
        if authority is None:
            raise ToolAccessError("workspace_not_available")
        return cls(
            actor_id=authority.actor_id,
            organization_id=authority.organization_id,
            role=authority.role,
            correlation_id=correlation_id,
            engine=engine,
            entitlements=entitlements,
            routing_policy=routing_policy,
        )


@dataclass(frozen=True, slots=True)
class ToolAuthorization:
    permission: str
    entitlement: str


@dataclass(frozen=True, slots=True)
class ToolLimits:
    timeout_ms: int = 2_000
    maximum_result_bytes: int = 12_000

    def __post_init__(self) -> None:
        if self.timeout_ms <= 0 or self.maximum_result_bytes <= 0:
            raise ValueError("tool limits must be positive")


ToolHandler = Callable[[object, AuthorizationContext, ArgumentsT], ResultT]


@dataclass(frozen=True, slots=True)
class ToolSpec:
    definition: ToolDefinition
    argument_model: type[ToolArguments]
    result_model: type[ToolResult]
    authorization: ToolAuthorization
    handler: ToolHandler
    result_schema_version: str = "1"
    limits: ToolLimits = ToolLimits()

    def __post_init__(self) -> None:
        if self.definition.schema_version == "":
            raise ValueError("argument schema version is required")
        if self.result_schema_version == "":
            raise ValueError("result schema version is required")
        schema = self.argument_model.model_json_schema()
        if schema != self.definition.input_schema:
            raise ValueError("tool input schema must match its validated argument model")

    @property
    def result_schema(self) -> dict:
        return self.result_model.model_json_schema()

    def validate_arguments(self, value: object) -> ToolArguments:
        try:
            return self.argument_model.model_validate(value)
        except ValidationError as error:
            raise ToolInputError("invalid_arguments") from error

    def validate_result(self, value: object) -> ToolResult:
        try:
            if isinstance(value, self.result_model):
                result = value
            else:
                if isinstance(value, BaseModel):
                    value = value.model_dump(mode="python")
                result = self.result_model.model_validate(value)
        except ValidationError as error:
            raise ToolExecutionError("invalid_result") from error
        if result.schema_version != self.result_schema_version:
            raise ToolExecutionError("invalid_result_version")
        encoded = json.dumps(result.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        if len(encoded.encode("utf-8")) > self.limits.maximum_result_bytes:
            raise ToolExecutionError("result_too_large")
        return result


class ToolRegistry:
    """Immutable allowlist supplied by trusted application composition code."""

    def __init__(self, tools: tuple[ToolSpec, ...]):
        by_id: dict[str, ToolSpec] = {}
        for tool in tools:
            if tool.definition.tool_id in by_id:
                raise ValueError("duplicate tool identifier")
            if tool.definition.operation != "read":
                raise ValueError("only read-only tools may be registered")
            by_id[tool.definition.tool_id] = tool
        self._tools = by_id

    def get(self, tool_id: str) -> ToolSpec | None:
        return self._tools.get(tool_id)

    def definitions(self) -> tuple[ToolDefinition, ...]:
        return tuple(self._tools[key].definition for key in sorted(self._tools))

    def ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._tools))


def authorize_and_run_tool(
    context: TrustedExecutionContext,
    tool: ToolSpec,
    arguments: ToolArguments,
    *,
    run_id: UUID,
    decision_observer=None,
) -> ToolResult:
    """Recheck current P01 authorization in the same transaction as the read."""
    started_at = time.monotonic()
    stage = "authorization"
    try:
        with request_transaction(context.engine, read_only=True) as connection:
            # Bound authorization reads as well as the tool handler itself.
            connection.execute(
                text("SELECT set_config('statement_timeout', :timeout, true)"),
                {"timeout": f"{tool.limits.timeout_ms}ms"},
            )
            authority = authorize_execution(
                connection,
                context.actor_id,
                context.organization_id,
                tool.authorization.permission,
                context.entitlements,
                entitlement=tool.authorization.entitlement,
                decision_observer=decision_observer,
            )
            if not isinstance(authority, AuthorizationContext):
                raise ToolAccessError("operation_not_available")
            emit_execution_event(
                run_id=run_id,
                correlation_id=context.correlation_id,
                event="tool_authorization",
                tool_id=tool.definition.tool_id,
                outcome="allowed",
            )
            stage = "tool_execution"
            if decision_observer is not None:
                decision_observer("dispatch", "started")
            emit_execution_event(
                run_id=run_id,
                correlation_id=context.correlation_id,
                event="tool_execution_started",
                tool_id=tool.definition.tool_id,
            )
            result = tool.handler(connection, authority, arguments)
            validated = tool.validate_result(result)
            if decision_observer is not None:
                decision_observer("dispatch", "completed")
            emit_execution_event(
                run_id=run_id,
                correlation_id=context.correlation_id,
                event="tool_execution_completed",
                tool_id=tool.definition.tool_id,
                outcome="completed",
                duration_ms=max(0, int((time.monotonic() - started_at) * 1000)),
            )
            return validated
    except ToolAccessError:
        emit_execution_event(
            run_id=run_id,
            correlation_id=context.correlation_id,
            event="tool_authorization",
            tool_id=tool.definition.tool_id,
            outcome="denied",
            duration_ms=max(0, int((time.monotonic() - started_at) * 1000)),
        )
        raise
    except Exception as error:
        # Exception type is safe, bounded diagnostic metadata; exception text is
        # intentionally retained only as a private Python cause, never emitted.
        emit_execution_event(
            run_id=run_id,
            correlation_id=context.correlation_id,
            event=("tool_execution_failed" if stage == "tool_execution" else "tool_authorization_failed"),
            tool_id=tool.definition.tool_id,
            outcome="failed",
            error_code=type(error).__name__,
            duration_ms=max(0, int((time.monotonic() - started_at) * 1000)),
        )
        if decision_observer is not None and stage == "tool_execution":
            decision_observer("dispatch", "failed")
        raise ToolExecutionError(type(error).__name__) from error
