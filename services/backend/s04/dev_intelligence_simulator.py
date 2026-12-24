"""Deterministic development-only conversation adapter. No network or business access."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from uuid import uuid4

from intelligence.contracts import (
    Capability,
    CapabilityStatus,
    CancelledEvent,
    CompletedEvent,
    FinishReason,
    FailedEvent,
    ModelDescriptor,
    ModelRequest,
    ProviderError,
    ProviderErrorCode,
    ProviderMode,
    RunStartedEvent,
    ToolCallProposal,
    ToolProposalEvent,
    TextDeltaEvent,
)

MODEL_ID = "s03-deterministic-simulation-v1"
SIMULATION_RESPONSE = (
    "This is a deterministic development simulation. No live AI provider was contacted."
)


class DeterministicConversationSimulation:
    def __init__(self):
        self.descriptor = ModelDescriptor(
            provider_id="deterministic",
            model_id=MODEL_ID,
            display_name="Development simulation",
            mode=ProviderMode.FAKE,
            capabilities={
                Capability.STREAMING: CapabilityStatus.SUPPORTED,
                Capability.TOOL_PROPOSALS: CapabilityStatus.SUPPORTED,
                Capability.CANCELLATION: CapabilityStatus.SUPPORTED,
            },
        )

    async def aclose(self) -> None:
        return None

    async def stream(self, request: ModelRequest, cancellation) -> AsyncIterator:
        sequence = 0
        yield RunStartedEvent(
            run_id=request.run_id,
            sequence=sequence,
            provider_id=self.descriptor.provider_id,
            model_id=self.descriptor.model_id,
        )
        sequence += 1
        message = request.messages[-1].content.casefold() if request.messages else ""
        if "simulate failure" in message:
            yield FailedEvent(
                run_id=request.run_id,
                sequence=sequence,
                error=ProviderError(code=ProviderErrorCode.UNAVAILABLE, retryable=False),
            )
            return
        tool_result = next(
            (item.content for item in reversed(request.messages) if item.role.value == "tool"),
            None,
        )
        if tool_result is not None:
            try:
                result = json.loads(tool_result)
                count = len(result["records"])
                domain = result["domain"]
                response = f"I found {count} authorized synthetic {domain} record(s)."
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                response = "I could not verify the requested synthetic business records."
            yield TextDeltaEvent(run_id=request.run_id, sequence=sequence, text=response)
            yield CompletedEvent(
                run_id=request.run_id,
                sequence=sequence + 1,
                finish_reason=FinishReason.STOP,
            )
            return
        selected = next(
            (
                tool for tool in request.tools
                if tool.tool_id in {"rental.records.read", "agency.records.read"}
                and tool.tool_id.split(".", 1)[0] in message
            ),
            None,
        )
        if selected is not None:
            yield ToolProposalEvent(
                run_id=request.run_id,
                sequence=sequence,
                proposal=ToolCallProposal(
                    proposal_id=uuid4(),
                    call_reference="deterministic-evaluation-call",
                    tool_id=selected.tool_id,
                    tool_schema_version=selected.schema_version,
                    arguments={"limit": 20},
                ),
            )
            yield CompletedEvent(
                run_id=request.run_id,
                sequence=sequence + 1,
                finish_reason=FinishReason.TOOL_PROPOSAL,
            )
            return
        delay = 0.18 if "simulate delay" in message else 0.025
        for chunk in ("This is a deterministic ", "development simulation. ",
                      "No live AI provider was contacted."):
            if "simulate delay" in message:
                for _ in range(4):
                    if cancellation.is_cancelled:
                        yield CancelledEvent(run_id=request.run_id, sequence=sequence)
                        return
                    await asyncio.sleep(delay)
            elif cancellation.is_cancelled:
                yield CancelledEvent(run_id=request.run_id, sequence=sequence)
                return
            yield TextDeltaEvent(run_id=request.run_id, sequence=sequence, text=chunk)
            sequence += 1
        yield CompletedEvent(
            run_id=request.run_id,
            sequence=sequence,
            finish_reason=FinishReason.STOP,
        )
