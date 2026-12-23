"""Structured execution diagnostics that deliberately omit prompts and payloads."""

from __future__ import annotations

import json
import logging
from uuid import UUID

from s04.observability import RedactingFilter


_logger = logging.getLogger("foundation.diagnostic")
if not any(isinstance(item, RedactingFilter) for item in _logger.filters):
    _logger.addFilter(RedactingFilter())


def emit_execution_event(
    *,
    run_id: UUID,
    correlation_id: UUID,
    event: str,
    status: str | None = None,
    outcome: str | None = None,
    error_code: str | None = None,
    tool_id: str | None = None,
    provider_id: str | None = None,
    model_id: str | None = None,
    iteration: int | None = None,
    duration_ms: int | None = None,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    reserved_output_tokens: int | None = None,
    provider_event_category: str | None = None,
) -> None:
    """Emit bounded metadata only; never accepts prompt, arguments or tool results."""

    payload = {
        "schema_version": 1,
        "component": "intelligence",
        "event": event,
        "run_id": str(run_id),
        "correlation_id": str(correlation_id),
        "status": status,
        "outcome": outcome,
        "error_code": error_code,
        "tool_id": tool_id,
        "provider_id": provider_id,
        "model_id": model_id,
        "iteration": iteration,
        "duration_ms": duration_ms,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "reserved_output_tokens": reserved_output_tokens,
        "provider_event_category": provider_event_category,
    }
    try:
        _logger.info(json.dumps(payload, sort_keys=True, separators=(",", ":")))
    except Exception:
        # Diagnostics are optional. Never recurse through a failing sink, and do
        # not catch BaseException so cancellation and process-control signals pass.
        return
