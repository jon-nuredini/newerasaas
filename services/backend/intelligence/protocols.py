"""Adapter protocols for the provider-neutral intelligence boundary."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol

from intelligence.contracts import ModelDescriptor, ModelRequest, StreamEvent


class CancellationToken(Protocol):
    """Read-only cancellation signal supplied by trusted execution code."""

    @property
    def is_cancelled(self) -> bool: ...


class ProviderAdapter(Protocol):
    """A provider emits untrusted typed events and never executes business tools."""

    @property
    def descriptor(self) -> ModelDescriptor: ...

    def stream(
        self,
        request: ModelRequest,
        cancellation: CancellationToken,
    ) -> AsyncIterator[StreamEvent]: ...
