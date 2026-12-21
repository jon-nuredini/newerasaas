"""Deterministic provider adapter for P02 contract tests. Never calls a model."""

from __future__ import annotations

from collections.abc import AsyncIterator
from enum import StrEnum
from uuid import UUID

from pydantic import ValidationError

from intelligence.contracts import (
    Capability,
    CapabilityStatus,
    CancelledEvent,
    CompletedEvent,
    FailedEvent,
    FinishReason,
    ModelDescriptor,
    ModelRequest,
    ProviderError,
    ProviderErrorCode,
    ProviderMode,
    RunStartedEvent,
    StreamEvent,
    StructuredProposalEvent,
    StructuredResponseProposal,
    TextDeltaEvent,
    ToolCallProposal,
    ToolProposalEvent,
)
from intelligence.protocols import CancellationToken


class FakeScenario(StrEnum):
    SUCCESS = "success"
    STRUCTURED = "structured"
    TOOL_PROPOSAL = "tool_proposal"
    MALFORMED = "malformed"
    UNSUPPORTED = "unsupported"
    FAILURE = "failure"
    TIMEOUT = "timeout"


class FakeCancellation:
    def __init__(self, cancelled: bool = False):
        self._cancelled = cancelled

    @property
    def is_cancelled(self) -> bool:
        return self._cancelled

    def cancel(self) -> None:
        self._cancelled = True


class DeterministicFakeProvider:
    """Scripted events for tests; it performs no external I/O or tool execution."""

    def __init__(self, scenario: FakeScenario = FakeScenario.SUCCESS):
        self.scenario = scenario
        self._descriptor = ModelDescriptor(
            provider_id="test_fake",
            model_id="deterministic-v1",
            display_name="Deterministic test adapter",
            mode=ProviderMode.FAKE,
            capabilities={
                Capability.STREAMING: CapabilityStatus.SUPPORTED,
                Capability.STRUCTURED_OUTPUT: CapabilityStatus.SUPPORTED,
                Capability.TOOL_PROPOSALS: CapabilityStatus.SUPPORTED,
                Capability.CANCELLATION: CapabilityStatus.SUPPORTED,
            },
        )
        if scenario == FakeScenario.UNSUPPORTED:
            self._descriptor = self._descriptor.model_copy(
                update={
                    "capabilities": {
                        **self._descriptor.capabilities,
                        Capability.TOOL_PROPOSALS: CapabilityStatus.UNSUPPORTED,
                    }
                }
            )

    @property
    def descriptor(self) -> ModelDescriptor:
        return self._descriptor

    async def stream(
        self,
        request: ModelRequest,
        cancellation: CancellationToken,
    ) -> AsyncIterator[StreamEvent]:
        sequence = 0

        def started() -> RunStartedEvent:
            return RunStartedEvent(
                run_id=request.run_id,
                sequence=0,
                provider_id=self.descriptor.provider_id,
                model_id=self.descriptor.model_id,
            )

        yield started()
        sequence += 1

        if cancellation.is_cancelled:
            yield CancelledEvent(run_id=request.run_id, sequence=sequence)
            return

        if any(
            self.descriptor.capability(capability) != CapabilityStatus.SUPPORTED
            for capability in request.required_capabilities
        ):
            yield FailedEvent(
                run_id=request.run_id,
                sequence=sequence,
                error=ProviderError(
                    code=ProviderErrorCode.UNSUPPORTED_CAPABILITY,
                    retryable=False,
                    provider_code="capability_not_supported",
                ),
            )
            return

        # A bounded orchestrator returns verified tool output as a tool message.
        # The fake then completes without inventing another tool proposal.
        if any(message.role.value == "tool" for message in request.messages):
            yield TextDeltaEvent(
                run_id=request.run_id,
                sequence=sequence,
                text="The verified synthetic records are ready.",
            )
            yield CompletedEvent(
                run_id=request.run_id,
                sequence=sequence + 1,
                finish_reason=FinishReason.STOP,
            )
            return

        if self.scenario == FakeScenario.SUCCESS:
            yield TextDeltaEvent(run_id=request.run_id, sequence=sequence, text="Authorized result")
            sequence += 1
            if cancellation.is_cancelled:
                yield CancelledEvent(run_id=request.run_id, sequence=sequence)
                return
            yield CompletedEvent(
                run_id=request.run_id,
                sequence=sequence,
                finish_reason=FinishReason.STOP,
            )
        elif self.scenario == FakeScenario.STRUCTURED:
            proposal = StructuredResponseProposal(
                schema_id="test.summary",
                schema_version="1",
                payload={"summary": "Deterministic result"},
            )
            yield StructuredProposalEvent(
                run_id=request.run_id, sequence=sequence, proposal=proposal
            )
            yield CompletedEvent(
                run_id=request.run_id,
                sequence=sequence + 1,
                finish_reason=FinishReason.STRUCTURED_RESPONSE,
            )
        elif self.scenario == FakeScenario.TOOL_PROPOSAL:
            proposal = ToolCallProposal(
                proposal_id=UUID("00000000-0000-4000-8000-000000000001"),
                tool_id="rental.assets.find_available",
                tool_schema_version="1",
                arguments={"start_date": "2030-12-27", "end_date": "2030-12-31"},
            )
            yield ToolProposalEvent(run_id=request.run_id, sequence=sequence, proposal=proposal)
            yield CompletedEvent(
                run_id=request.run_id,
                sequence=sequence + 1,
                finish_reason=FinishReason.TOOL_PROPOSAL,
            )
        elif self.scenario == FakeScenario.MALFORMED:
            try:
                # Exercise provider-output validation at the adapter boundary.
                ToolCallProposal.model_validate(
                    {"proposal_id": "not-a-uuid", "tool_id": "../records", "arguments": []}
                )
            except ValidationError:
                yield FailedEvent(
                    run_id=request.run_id,
                    sequence=sequence,
                    error=ProviderError(code=ProviderErrorCode.INVALID_RESPONSE, retryable=False),
                )
            else:  # pragma: no cover - the invalid fixture must remain invalid
                raise AssertionError("malformed fake fixture unexpectedly validated")
        elif self.scenario == FakeScenario.UNSUPPORTED:
            yield FailedEvent(
                run_id=request.run_id,
                sequence=sequence,
                error=ProviderError(
                    code=ProviderErrorCode.UNSUPPORTED_CAPABILITY,
                    retryable=False,
                    provider_code="capability_not_supported",
                ),
            )
        elif self.scenario == FakeScenario.FAILURE:
            yield FailedEvent(
                run_id=request.run_id,
                sequence=sequence,
                error=ProviderError(code=ProviderErrorCode.UNAVAILABLE, retryable=True),
            )
        elif self.scenario == FakeScenario.TIMEOUT:
            yield FailedEvent(
                run_id=request.run_id,
                sequence=sequence,
                error=ProviderError(code=ProviderErrorCode.TIMEOUT, retryable=True),
            )
        else:  # pragma: no cover - enum exhaustiveness guard
            raise AssertionError(f"unsupported deterministic scenario: {self.scenario}")
