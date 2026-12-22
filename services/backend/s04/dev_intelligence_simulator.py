"""Deterministic development-only conversation adapter. No network or business access."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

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
                Capability.TOOL_PROPOSALS: CapabilityStatus.UNSUPPORTED,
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
        delay = 0.18 if "simulate delay" in message else 0.025
        for chunk in ("This is a deterministic ", "development simulation. ",
                      "No live AI provider was contacted."):
            if "simulate delay" in message:
                for _ in range(20):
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
