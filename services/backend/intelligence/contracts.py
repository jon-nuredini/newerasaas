"""Versioned, validated contracts shared by intelligence provider adapters."""

from __future__ import annotations

import json
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator


CONTRACT_VERSION = "1"


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ProviderMode(StrEnum):
    CLOUD = "cloud"
    LOCAL = "local"
    FAKE = "fake"


class DataRoutingPolicy(StrEnum):
    CLOUD_ALLOWED = "cloud_allowed"
    LOCAL_ONLY = "local_only"


class Capability(StrEnum):
    STREAMING = "streaming"
    STRUCTURED_OUTPUT = "structured_output"
    TOOL_PROPOSALS = "tool_proposals"
    CANCELLATION = "cancellation"


class CapabilityStatus(StrEnum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    UNKNOWN = "unknown"


class ModelDescriptor(ContractModel):
    version: Literal["1"] = CONTRACT_VERSION
    provider_id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")
    model_id: str = Field(min_length=1, max_length=256)
    display_name: str = Field(min_length=1, max_length=256)
    mode: ProviderMode
    capabilities: dict[Capability, CapabilityStatus]
    context_window_tokens: int | None = Field(default=None, ge=1)
    maximum_output_tokens: int | None = Field(default=None, ge=1)

    def capability(self, capability: Capability) -> CapabilityStatus:
        """Missing declarations are unknown, never implicitly supported."""
        return self.capabilities.get(capability, CapabilityStatus.UNKNOWN)


class MessageRole(StrEnum):
    SYSTEM = "system"
    DEVELOPER = "developer"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class ConversationMessage(ContractModel):
    version: Literal["1"] = CONTRACT_VERSION
    role: MessageRole
    content: str = Field(max_length=12_000)
    tool_name: str | None = Field(default=None, max_length=128)
    tool_call_id: str | None = Field(default=None, min_length=1, max_length=256)


class ToolDefinition(ContractModel):
    """Server-owned model-facing description; it does not grant execution authority."""

    version: Literal["1"] = CONTRACT_VERSION
    tool_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]{0,127}$")
    schema_version: str = Field(min_length=1, max_length=32)
    description: str = Field(min_length=1, max_length=2048)
    operation: Literal["read"]
    input_schema: dict[str, JsonValue]


class ToolExecutionReceipt(ContractModel):
    """Bounded execution-boundary hashes used only by the isolated dev composition."""

    tool_id: str = Field(min_length=1, max_length=128)
    call_reference_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    proposed_arguments_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    proposed_arguments_bytes: int | None = Field(default=None, ge=0, le=8_192)
    validated_arguments_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    validated_arguments_bytes: int | None = Field(default=None, ge=0, le=8_192)
    dispatched_arguments_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    dispatched_arguments_bytes: int | None = Field(default=None, ge=0, le=8_192)
    role_authorization: Literal["allowed", "denied", "not_checked"] = "not_checked"
    entitlement: Literal["allowed", "denied", "not_checked"] = "not_checked"
    dispatch_state: Literal["not_started", "started", "completed", "failed", "cancelled_uncertain"] = "not_started"
    result_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    result_domain: Literal["rental", "agency"] | None = None
    result_record_count: int | None = Field(default=None, ge=0, le=50)
    continuation_iteration: int | None = Field(default=None, ge=1, le=4)
    continuation_run_id: UUID | None = None
    continuation_correlation_id: UUID | None = None
    continuation_completed: bool = False


class ExecutionReceipt(ContractModel):
    """Payload-free, run-scoped execution evidence for development evaluation."""

    version: Literal["1"] = "1"
    run_id: UUID
    correlation_id: UUID
    actor_id: UUID
    organization_id: UUID
    role: Literal["owner", "employee", "denied"]
    provider_id: str = Field(min_length=1, max_length=64)
    model_id: str = Field(min_length=1, max_length=256)
    provider_turns_started: int = Field(ge=0, le=4)
    provider_turns_completed: int = Field(ge=0, le=4)
    tool_calls: tuple[ToolExecutionReceipt, ...] = Field(max_length=3)
    terminal_status: Literal["completed", "failed", "denied", "cancelled", "timed_out"]
    terminal_error_code: str | None = Field(default=None, max_length=64)
    duration_ms: int = Field(ge=0)
    assistant_response_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class StructuredOutputSpec(ContractModel):
    version: Literal["1"] = CONTRACT_VERSION
    schema_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]{0,127}$")
    schema_version: str = Field(min_length=1, max_length=32)
    json_schema: dict[str, JsonValue]


class ModelRequest(ContractModel):
    """Backend-created request. Identity and credentials are intentionally absent."""

    version: Literal["1"] = CONTRACT_VERSION
    run_id: UUID
    correlation_id: UUID
    model_id: str = Field(min_length=1, max_length=256)
    mode: ProviderMode
    routing_policy: DataRoutingPolicy
    messages: tuple[ConversationMessage, ...] = Field(min_length=1)
    required_capabilities: frozenset[Capability] = frozenset()
    tools: tuple[ToolDefinition, ...] = ()
    structured_output: StructuredOutputSpec | None = None
    timeout_ms: int = Field(gt=0)
    maximum_output_tokens: int | None = Field(default=None, ge=1)


class FinishReason(StrEnum):
    STOP = "stop"
    TOOL_PROPOSAL = "tool_proposal"
    STRUCTURED_RESPONSE = "structured_response"
    LENGTH = "length"


class UsageMetadata(ContractModel):
    input_tokens: int | None = Field(default=None, ge=0, le=100_000_000)
    output_tokens: int | None = Field(default=None, ge=0, le=100_000_000)
    reported_cost: float | None = Field(default=None, ge=0)


class ResourceMetadata(ContractModel):
    cpu_time_ms: int | None = Field(default=None, ge=0)
    peak_system_memory_bytes: int | None = Field(default=None, ge=0)
    peak_gpu_memory_bytes: int | None = Field(default=None, ge=0)


class TextPart(ContractModel):
    kind: Literal["text"] = "text"
    text: str


class ToolCallProposal(ContractModel):
    kind: Literal["tool_call"] = "tool_call"
    proposal_id: UUID
    tool_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]{0,127}$")
    tool_schema_version: str = Field(min_length=1, max_length=32)
    call_reference: str | None = Field(default=None, min_length=1, max_length=256)
    arguments: dict[str, JsonValue]

    @field_validator("arguments")
    @classmethod
    def bounded_arguments(cls, value: dict[str, JsonValue]) -> dict[str, JsonValue]:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"))
        if len(encoded.encode("utf-8")) > 8_192:
            raise ValueError("tool arguments exceed contract limit")
        return value


class StructuredResponseProposal(ContractModel):
    kind: Literal["structured"] = "structured"
    schema_id: str = Field(pattern=r"^[a-z][a-z0-9_.-]{0,127}$")
    schema_version: str = Field(min_length=1, max_length=32)
    payload: JsonValue


ResponsePart = Annotated[
    TextPart | ToolCallProposal | StructuredResponseProposal,
    Field(discriminator="kind"),
]


class ModelResponse(ContractModel):
    version: Literal["1"] = CONTRACT_VERSION
    parts: tuple[ResponsePart, ...]
    finish_reason: FinishReason
    usage: UsageMetadata | None = None
    resources: ResourceMetadata | None = None


class ProviderErrorCode(StrEnum):
    UNAVAILABLE = "unavailable"
    TIMEOUT = "timeout"
    INVALID_RESPONSE = "invalid_response"
    UNSUPPORTED_CAPABILITY = "unsupported_capability"
    RATE_LIMITED = "rate_limited"
    INTERNAL = "internal"


class ProviderError(ContractModel):
    """Safe error data. Raw provider messages and exception text are excluded."""

    code: ProviderErrorCode
    retryable: bool
    provider_code: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_.-]{1,64}$")


class EventBase(ContractModel):
    version: Literal["1"] = CONTRACT_VERSION
    run_id: UUID
    sequence: int = Field(ge=0)


class RunStartedEvent(EventBase):
    kind: Literal["run_started"] = "run_started"
    provider_id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")
    model_id: str = Field(min_length=1, max_length=256)


class TextDeltaEvent(EventBase):
    kind: Literal["text_delta"] = "text_delta"
    text: str = Field(max_length=4_000)


class ToolProposalEvent(EventBase):
    kind: Literal["tool_proposal"] = "tool_proposal"
    proposal: ToolCallProposal


class StructuredProposalEvent(EventBase):
    kind: Literal["structured_proposal"] = "structured_proposal"
    proposal: StructuredResponseProposal


class UsageEvent(EventBase):
    kind: Literal["usage"] = "usage"
    usage: UsageMetadata
    resources: ResourceMetadata | None = None


class CompletedEvent(EventBase):
    kind: Literal["completed"] = "completed"
    finish_reason: FinishReason


class FailedEvent(EventBase):
    kind: Literal["failed"] = "failed"
    error: ProviderError


class CancelledEvent(EventBase):
    kind: Literal["cancelled"] = "cancelled"


StreamEvent = Annotated[
    RunStartedEvent
    | TextDeltaEvent
    | ToolProposalEvent
    | StructuredProposalEvent
    | UsageEvent
    | CompletedEvent
    | FailedEvent
    | CancelledEvent,
    Field(discriminator="kind"),
]
