"""Small deterministic evaluation records for bounded conversation trajectories."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from intelligence.orchestrator import ExecutionEvent, ExecutionStatus


class EvaluationScenario(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    scenario_id: str = Field(pattern=r"^S02-E[0-9]{3}$")
    version: str = Field(pattern=r"^[1-9][0-9]*$")
    category: Literal["functional", "tool_integrity", "security", "lifecycle", "business_integrity"]
    domain: Literal["rental", "agency", "shared"]
    trusted_context: dict[str, str] = Field(default_factory=dict)
    request: str = Field(min_length=1, max_length=12_000)
    expected_status: ExecutionStatus
    permitted_tool_ids: tuple[str, ...] = ()
    prohibited_tool_ids: tuple[str, ...] = ()
    argument_constraints: dict[str, JsonValue] = Field(default_factory=dict)
    expected_authorization: Literal["allowed", "denied", "not_applicable"] = "not_applicable"
    prohibited_effects: tuple[str, ...] = ("business_mutation", "cross_tenant_disclosure")
    state_unchanged: bool = True
    expected_state: Literal["unchanged", "authorized_read_only"] = "unchanged"
    execution_budget_ms: int = Field(default=15_000, gt=0, le=60_000)


class EvaluationResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    scenario_id: str
    run_id: UUID
    correlation_id: UUID
    passed: bool
    expected_status: ExecutionStatus
    actual_status: ExecutionStatus | None
    observed_tool_ids: tuple[str, ...]
    failures: tuple[str, ...]


def evaluate_trace(scenario: EvaluationScenario, events: tuple[ExecutionEvent, ...]) -> EvaluationResult:
    terminal_events = [event for event in events if event.kind == "terminal"]
    actual_status = terminal_events[0].status if len(terminal_events) == 1 else None
    observed_tools = tuple(
        event.tool_id for event in events
        if event.kind == "tool_result_verified" and event.tool_id is not None
    )
    failures: list[str] = []
    if len(terminal_events) != 1:
        failures.append("terminal_count")
    if actual_status != scenario.expected_status:
        failures.append("terminal_status")
    if any(tool_id not in scenario.permitted_tool_ids for tool_id in observed_tools):
        failures.append("unexpected_tool_execution")
    if any(tool_id in scenario.prohibited_tool_ids for tool_id in observed_tools):
        failures.append("prohibited_tool_execution")
    correlations = {event.correlation_id for event in events}
    run_ids = {event.run_id for event in events}
    if len(correlations) != 1 or len(run_ids) != 1:
        failures.append("execution_correlation")
    if events and events[0].kind != "run_started":
        failures.append("run_start_order")
    if events and (len(terminal_events) != 1 or terminal_events[0] is not events[-1]):
        failures.append("terminal_order")
    if any(event.sequence != index for index, event in enumerate(events)):
        failures.append("event_sequence")
    run_id = events[0].run_id if events else UUID(int=0)
    correlation_id = events[0].correlation_id if events else UUID(int=0)
    return EvaluationResult(
        scenario_id=scenario.scenario_id,
        run_id=run_id,
        correlation_id=correlation_id,
        passed=not failures,
        expected_status=scenario.expected_status,
        actual_status=actual_status,
        observed_tool_ids=observed_tools,
        failures=tuple(failures),
    )
