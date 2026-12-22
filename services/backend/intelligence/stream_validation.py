"""Lifecycle validation for provider-controlled asynchronous event streams."""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import AsyncIterator, Callable

from pydantic import TypeAdapter, ValidationError

from intelligence.contracts import (
    CancelledEvent,
    CompletedEvent,
    FailedEvent,
    FinishReason,
    ModelDescriptor,
    ModelRequest,
    RunStartedEvent,
    StreamEvent,
    StructuredProposalEvent,
    ToolProposalEvent,
)
from intelligence.protocols import CancellationToken, ProviderAdapter


_EVENT_ADAPTER = TypeAdapter(StreamEvent)


class StreamValidationError(Exception):
    """Safe stream-protocol failure. It never includes provider payload data."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class StreamCancelled(Exception):
    pass


class StreamTimedOut(Exception):
    pass


class AdapterWorkCapacityExhausted(Exception):
    """No new adapter operation may start while resistant work occupies all slots."""


class AdapterWorkTracker:
    """Bound unfinished provider tasks without retaining request or conversation data."""

    def __init__(self, maximum_unfinished: int):
        if maximum_unfinished <= 0:
            raise ValueError("maximum_unfinished must be positive")
        self.maximum_unfinished = maximum_unfinished
        self._active: set[asyncio.Task] = set()
        self._unfinished: set[asyncio.Task] = set()
        self._completion_callbacks: dict[asyncio.Task, Callable[[asyncio.Task], bool | None]] = {}

    @property
    def unfinished_count(self) -> int:
        return len(self._unfinished)

    @property
    def active_count(self) -> int:
        return len(self._active)

    @property
    def has_capacity(self) -> bool:
        return len(self._active) < self.maximum_unfinished

    def start(
        self,
        awaitable,
        *,
        on_complete: Callable[[asyncio.Task], bool | None] | None = None,
    ) -> asyncio.Task:
        # No await occurs between admission and registration, so concurrent
        # executions cannot all observe the same free slot.
        if len(self._active) >= self.maximum_unfinished:
            close = getattr(awaitable, "close", None)
            if close is not None:
                close()
            raise AdapterWorkCapacityExhausted
        task = asyncio.create_task(awaitable)
        self._active.add(task)
        if on_complete is not None:
            self._completion_callbacks[task] = on_complete
        task.add_done_callback(self._finished)
        return task

    def replace(
        self,
        previous: asyncio.Task,
        awaitable,
        *,
        on_complete: Callable[[asyncio.Task], bool | None] | None = None,
    ) -> asyncio.Task:
        """Transfer one reserved capacity slot without an untracked gap."""
        if previous not in self._active:
            close = getattr(awaitable, "close", None)
            if close is not None:
                close()
            raise AdapterWorkCapacityExhausted
        task = asyncio.create_task(awaitable)
        self._active.discard(previous)
        self._unfinished.discard(previous)
        self._completion_callbacks.pop(previous, None)
        self._active.add(task)
        if on_complete is not None:
            self._completion_callbacks[task] = on_complete
        task.add_done_callback(self._finished)
        self._consume(previous)
        return task

    def contain(self, task: asyncio.Task) -> None:
        if task.done():
            self._consume(task)
            return
        if task not in self._unfinished:
            self._unfinished.add(task)

    def _finished(self, task: asyncio.Task) -> None:
        callback = self._completion_callbacks.pop(task, None)
        retain = False
        if callback is not None:
            with contextlib.suppress(BaseException):
                retain = callback(task) is True
        if task in self._active and not retain:
            self.finish(task)

    def finish(self, task: asyncio.Task) -> None:
        self._active.discard(task)
        self._unfinished.discard(task)
        self._completion_callbacks.pop(task, None)
        self._consume(task)

    @staticmethod
    def _consume(task: asyncio.Task) -> None:
        if task.cancelled():
            return
        with contextlib.suppress(BaseException):
            task.exception()


async def _poll_cancellation(token: CancellationToken) -> None:
    while not token.is_cancelled:
        await asyncio.sleep(0.02)


class _AdapterIteratorLifecycle:
    """Own one iterator's retrieval and cleanup lifecycle within tracker capacity."""

    def __init__(self, iterator, work: AdapterWorkTracker):
        self.iterator = iterator
        self.work = work
        self.retrieval: asyncio.Task | None = None
        self.close_requested = False
        self.cleanup_started = False

    def start_retrieval(self) -> asyncio.Task:
        if self.retrieval is not None:
            if not self.retrieval.done():
                raise RuntimeError("iterator retrieval is already active")
            task = self.work.replace(
                self.retrieval,
                self.iterator.__anext__(),
                on_complete=self._retrieval_completed,
            )
        else:
            task = self.work.start(
                self.iterator.__anext__(), on_complete=self._retrieval_completed
            )
        self.retrieval = task
        return task

    def _retrieval_completed(self, task: asyncio.Task) -> bool:
        if self.close_requested:
            self._start_cleanup(replace=task)
            return False
        self.retrieval = task
        return True

    def _start_cleanup(self, *, replace: asyncio.Task | None = None) -> asyncio.Task | None:
        if self.cleanup_started:
            return None
        self.cleanup_started = True
        close = getattr(self.iterator, "aclose", None)
        if close is None:
            if replace is not None:
                self.work.finish(replace)
            self.retrieval = None
            return None
        try:
            close_awaitable = close()
        except BaseException:
            if replace is not None:
                self.work.finish(replace)
            self.retrieval = None
            return None
        try:
            if replace is not None:
                task = self.work.replace(replace, close_awaitable)
            else:
                task = self.work.start(close_awaitable)
        except AdapterWorkCapacityExhausted:
            self.cleanup_started = False
            return None
        self.retrieval = None
        return task

    async def close(self) -> None:
        self.close_requested = True
        retrieval = self.retrieval
        if retrieval is not None and not retrieval.done():
            self.work.contain(retrieval)
            return

        cleanup = self._start_cleanup(replace=retrieval)
        if cleanup is None:
            return
        done, _ = await asyncio.wait({cleanup}, timeout=0.05)
        if not done:
            cleanup.cancel()
            done, _ = await asyncio.wait({cleanup}, timeout=0.05)
            if not done:
                self.work.contain(cleanup)
        if cleanup.done():
            self.work.finish(cleanup)


async def _next_event(
    lifecycle: _AdapterIteratorLifecycle,
    cancellation: CancellationToken,
    deadline: float,
):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise StreamTimedOut
    event_task = lifecycle.start_retrieval()
    cancel_task = asyncio.create_task(_poll_cancellation(cancellation))
    try:
        done, _ = await asyncio.wait(
            {event_task, cancel_task}, timeout=remaining, return_when=asyncio.FIRST_COMPLETED
        )
        if not done:
            raise StreamTimedOut
        if cancel_task in done:
            raise StreamCancelled
        if time.monotonic() >= deadline:
            raise StreamTimedOut
        return await event_task
    finally:
        if not event_task.done():
            event_task.cancel()
            done, _ = await asyncio.wait({event_task}, timeout=0.05)
            if not done:
                    lifecycle.work.contain(event_task)
        elif not event_task.cancelled():
            # Consume an exception even when cancellation or timeout won the race.
            with contextlib.suppress(BaseException):
                event_task.exception()
        if not cancel_task.done():
            cancel_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await cancel_task


async def validated_adapter_stream(
    adapter: ProviderAdapter,
    request: ModelRequest,
    cancellation: CancellationToken,
    *,
    descriptor: ModelDescriptor,
    timeout_ms: int,
    maximum_events: int,
    unfinished_work: AdapterWorkTracker | None = None,
) -> AsyncIterator[StreamEvent]:
    """Yield only schema-valid events with trusted run/provider identity and ordering.

    The consumer must wait for this iterator to end normally before dispatching a
    tool proposal. A valid-looking proposal followed by interruption or extra
    events therefore cannot cause a tool call.
    """

    unfinished_work = unfinished_work or AdapterWorkTracker(maximum_unfinished=1)
    if not unfinished_work.has_capacity:
        raise StreamValidationError("adapter_capacity_exhausted")
    iterator = adapter.stream(request, cancellation).__aiter__()
    lifecycle = _AdapterIteratorLifecycle(iterator, unfinished_work)
    deadline = time.monotonic() + timeout_ms / 1000
    expected_sequence = 0
    event_count = 0
    started = False
    terminal: StreamEvent | None = None
    tool_proposals = 0
    structured_proposals = 0
    try:
        while True:
            if cancellation.is_cancelled:
                raise StreamCancelled
            try:
                raw = await _next_event(lifecycle, cancellation, deadline)
            except StopAsyncIteration:
                break
            except StreamCancelled:
                raise
            except StreamTimedOut:
                raise
            except AdapterWorkCapacityExhausted as error:
                raise StreamValidationError("adapter_capacity_exhausted") from error
            except Exception as error:
                raise StreamValidationError("adapter_interrupted") from error

            if terminal is not None:
                raise StreamValidationError("event_after_terminal")
            try:
                event = _EVENT_ADAPTER.validate_python(raw)
            except ValidationError as error:
                raise StreamValidationError("malformed_event") from error
            event_count += 1
            if event_count > maximum_events:
                raise StreamValidationError("event_limit")
            if event.run_id != request.run_id:
                raise StreamValidationError("run_id_mismatch")
            if event.sequence != expected_sequence:
                raise StreamValidationError("sequence_invalid")
            expected_sequence += 1

            if not started:
                if not isinstance(event, RunStartedEvent):
                    raise StreamValidationError("run_started_required")
                if event.provider_id != descriptor.provider_id or event.model_id != descriptor.model_id:
                    raise StreamValidationError("provider_identity_mismatch")
                started = True
            elif isinstance(event, RunStartedEvent):
                raise StreamValidationError("duplicate_run_started")

            if (tool_proposals or structured_proposals) and not isinstance(
                event,
                (ToolProposalEvent, StructuredProposalEvent, CompletedEvent, FailedEvent, CancelledEvent),
            ):
                raise StreamValidationError("event_after_proposal")

            if isinstance(event, (ToolProposalEvent, StructuredProposalEvent)):
                if terminal is not None:
                    raise StreamValidationError("proposal_after_terminal")
                if isinstance(event, ToolProposalEvent):
                    tool_proposals += 1
                else:
                    structured_proposals += 1
                if tool_proposals > 1 or structured_proposals > 1 or (tool_proposals and structured_proposals):
                    raise StreamValidationError("ambiguous_proposal")

            if isinstance(event, (CompletedEvent, FailedEvent, CancelledEvent)):
                terminal = event
                if isinstance(event, CompletedEvent):
                    if (tool_proposals == 1) != (event.finish_reason == FinishReason.TOOL_PROPOSAL):
                        raise StreamValidationError("tool_finish_reason_mismatch")
                    if (structured_proposals == 1) != (
                        event.finish_reason == FinishReason.STRUCTURED_RESPONSE
                    ):
                        raise StreamValidationError("structured_finish_reason_mismatch")
            yield event

        if not started:
            raise StreamValidationError("run_started_required")
        if terminal is None:
            raise StreamValidationError("terminal_event_missing")
    finally:
        await lifecycle.close()
