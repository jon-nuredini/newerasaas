"""OpenAI Responses API adapter; provider wire data remains untrusted."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from uuid import uuid4

import httpx

from s04.dev_cloud_security import (
    MAX_OUTPUT_TOKENS_PER_REQUEST,
    CloudBudgetExceeded,
    CloudRequestBudget,
)
from intelligence.contracts import (
    Capability,
    CapabilityStatus,
    CancelledEvent,
    CompletedEvent,
    DataRoutingPolicy,
    FailedEvent,
    FinishReason,
    MessageRole,
    ModelDescriptor,
    ModelRequest,
    ProviderError,
    ProviderErrorCode,
    ProviderMode,
    RunStartedEvent,
    TextDeltaEvent,
    ToolCallProposal,
    ToolProposalEvent,
    UsageEvent,
    UsageMetadata,
)
from intelligence.observability import emit_execution_event

API_URL = "https://api.openai.com/v1/responses"
MAX_SSE_EVENT_BYTES = 64 * 1024
MAX_ARGUMENT_BYTES = 8 * 1024
_PROVIDER_EVENT_CATEGORIES = {
    "response.created": "response_created",
    "response.in_progress": "response_in_progress",
    "response.output_item.added": "output_item_added",
    "response.output_item.done": "output_item_done",
    "response.output_text.delta": "output_text_delta",
    "response.function_call_arguments.delta": "function_arguments_delta",
    "response.function_call_arguments.done": "function_arguments_done",
    "response.completed": "response_completed",
    "response.failed": "response_failed",
    "response.incomplete": "response_incomplete",
    "error": "error",
}


class OpenAIResponsesAdapter:
    """Fixed-destination Cloud adapter using the existing pinned httpx client."""

    def __init__(
        self,
        *,
        api_key: str,
        model_id: str,
        client: httpx.AsyncClient | None = None,
        budget: CloudRequestBudget | None = None,
    ):
        if not api_key or len(api_key) > 8192:
            raise ValueError("Cloud provider credential is unavailable")
        if not model_id or len(model_id) > 256:
            raise ValueError("Cloud model configuration is invalid")
        self._api_key = api_key
        self._budget = budget or CloudRequestBudget()
        self._descriptor = ModelDescriptor(
            provider_id="openai",
            model_id=model_id,
            display_name="OpenAI Cloud",
            mode=ProviderMode.CLOUD,
            capabilities={
                Capability.STREAMING: CapabilityStatus.SUPPORTED,
                Capability.TOOL_PROPOSALS: CapabilityStatus.SUPPORTED,
                Capability.STRUCTURED_OUTPUT: CapabilityStatus.UNKNOWN,
                Capability.CANCELLATION: CapabilityStatus.SUPPORTED,
            },
        )
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(6.0, connect=3.0, read=5.0, write=3.0, pool=1.0),
            follow_redirects=False,
            trust_env=False,
        )

    @property
    def descriptor(self) -> ModelDescriptor:
        return self._descriptor

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def stream(self, request: ModelRequest, cancellation) -> AsyncIterator:
        if request.mode != ProviderMode.CLOUD or request.routing_policy != DataRoutingPolicy.CLOUD_ALLOWED:
            yield RunStartedEvent(run_id=request.run_id, sequence=0,
                                  provider_id="openai", model_id=self._descriptor.model_id)
            yield FailedEvent(run_id=request.run_id, sequence=1,
                              error=ProviderError(code=ProviderErrorCode.UNSUPPORTED_CAPABILITY,
                                                  retryable=False))
            return
        if request.model_id != self._descriptor.model_id or cancellation.is_cancelled:
            yield RunStartedEvent(run_id=request.run_id, sequence=0,
                                  provider_id="openai", model_id=self._descriptor.model_id)
            if cancellation.is_cancelled:
                yield CancelledEvent(run_id=request.run_id, sequence=1)
            else:
                yield FailedEvent(run_id=request.run_id, sequence=1,
                                  error=ProviderError(code=ProviderErrorCode.INVALID_RESPONSE,
                                                      retryable=False))
            return

        sequence = 0

        def started():
            nonlocal sequence
            event = RunStartedEvent(run_id=request.run_id, sequence=sequence,
                                    provider_id="openai", model_id=self._descriptor.model_id)
            sequence += 1
            return event

        def failed(code: ProviderErrorCode, retryable: bool, provider_code: str | None = None):
            nonlocal sequence
            emit_execution_event(
                run_id=request.run_id,
                correlation_id=request.correlation_id,
                event="provider_request_failed",
                outcome="failed",
                error_code=code.value,
                provider_id="openai",
                model_id=self._descriptor.model_id,
            )
            event = FailedEvent(
                run_id=request.run_id,
                sequence=sequence,
                error=ProviderError(code=code, retryable=retryable, provider_code=provider_code),
            )
            sequence += 1
            return event

        yield started()
        proposals: list[ToolCallProposal] = []
        pending_tool_items: dict[str, dict] = {}
        completed_tool_items: set[str] = set()
        try:
            tool_names: dict[str, tuple[str, str]] = {}
            for index, tool in enumerate(request.tools):
                tool_names[f"tool_{index}"] = (tool.tool_id, tool.schema_version)
            payload = {
                "model": self._descriptor.model_id,
                "input": _messages_to_input(request, tool_names),
                "stream": True,
                "store": False,
                "parallel_tool_calls": False,
                "max_output_tokens": min(
                    request.maximum_output_tokens or MAX_OUTPUT_TOKENS_PER_REQUEST,
                    MAX_OUTPUT_TOKENS_PER_REQUEST,
                ),
            }
            if request.tools:
                payload["tools"] = [
                    {
                        "type": "function",
                        "name": f"tool_{index}",
                        "description": tool.description,
                        "parameters": tool.input_schema,
                        "strict": False,
                    }
                    for index, tool in enumerate(request.tools)
                ]
                payload["tool_choice"] = "auto"

            try:
                await self._budget.reserve(payload, payload["max_output_tokens"])
                emit_execution_event(
                    run_id=request.run_id,
                    correlation_id=request.correlation_id,
                    event="provider_budget_reservation",
                    outcome="reserved",
                    provider_id="openai",
                    model_id=self._descriptor.model_id,
                    reserved_output_tokens=payload["max_output_tokens"],
                )
            except CloudBudgetExceeded:
                emit_execution_event(
                    run_id=request.run_id,
                    correlation_id=request.correlation_id,
                    event="provider_budget_reservation",
                    outcome="rejected",
                    error_code="local_budget_exhausted",
                    provider_id="openai",
                    model_id=self._descriptor.model_id,
                )
                yield failed(ProviderErrorCode.RATE_LIMITED, False, "local_budget_exhausted")
                return
            except Exception:
                emit_execution_event(
                    run_id=request.run_id,
                    correlation_id=request.correlation_id,
                    event="provider_budget_reservation",
                    outcome="unavailable",
                    error_code="local_budget_unavailable",
                    provider_id="openai",
                    model_id=self._descriptor.model_id,
                )
                yield failed(ProviderErrorCode.UNAVAILABLE, False, "local_budget_unavailable")
                return

            emit_execution_event(
                run_id=request.run_id,
                correlation_id=request.correlation_id,
                event="provider_request_started",
                provider_id="openai",
                model_id=self._descriptor.model_id,
            )
            async with self._client.stream(
                "POST",
                API_URL,
                headers={"Authorization": f"Bearer {self._api_key}"},
                json=payload,
                timeout=httpx.Timeout(
                    max(0.1, request.timeout_ms / 1000),
                    connect=min(3.0, max(0.1, request.timeout_ms / 1000)),
                    read=min(5.0, max(0.1, request.timeout_ms / 1000)),
                    write=min(3.0, max(0.1, request.timeout_ms / 1000)),
                    pool=1.0,
                ),
            ) as response:
                if response.status_code < 200 or response.status_code >= 300:
                    status = response.status_code
                    if status == 429:
                        yield failed(ProviderErrorCode.RATE_LIMITED, True, "http_429")
                    elif status in (408, 504):
                        yield failed(ProviderErrorCode.TIMEOUT, True, f"http_{status}")
                    elif status >= 500:
                        yield failed(ProviderErrorCode.UNAVAILABLE, True, f"http_{status}")
                    else:
                        yield failed(ProviderErrorCode.INTERNAL, False, f"http_{status}")
                    return

                async for raw_event in _sse_data(response):
                    if cancellation.is_cancelled:
                        yield CancelledEvent(run_id=request.run_id, sequence=sequence)
                        return
                    try:
                        event = json.loads(raw_event)
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        yield failed(ProviderErrorCode.INVALID_RESPONSE, False)
                        return
                    kind = event.get("type") if isinstance(event, dict) else None
                    emit_execution_event(
                        run_id=request.run_id,
                        correlation_id=request.correlation_id,
                        event="provider_event_received",
                        provider_id="openai",
                        model_id=self._descriptor.model_id,
                        provider_event_category=(
                            _PROVIDER_EVENT_CATEGORIES.get(kind, "other")
                            if isinstance(kind, str)
                            else "other"
                        ),
                    )
                    if kind == "response.output_text.delta":
                        delta = event.get("delta")
                        if not isinstance(delta, str) or len(delta) > 4000:
                            yield failed(ProviderErrorCode.INVALID_RESPONSE, False)
                            return
                        yield TextDeltaEvent(run_id=request.run_id, sequence=sequence, text=delta)
                        sequence += 1
                    elif kind == "response.refusal.delta":
                        delta = event.get("delta")
                        if isinstance(delta, str) and len(delta) <= 4000:
                            yield TextDeltaEvent(run_id=request.run_id, sequence=sequence, text=delta)
                            sequence += 1
                    elif kind == "response.output_item.done":
                        item = event.get("item")
                        if isinstance(item, dict) and item.get("type") == "function_call":
                            item_id = item.get("id")
                            if isinstance(item_id, str) and item_id in completed_tool_items:
                                continue
                            proposal = _proposal(item, tool_names)
                            if proposal is None or proposals:
                                yield failed(ProviderErrorCode.INVALID_RESPONSE, False)
                                return
                            proposals.append(proposal)
                            if isinstance(item_id, str):
                                completed_tool_items.add(item_id)
                    elif kind == "response.output_item.added":
                        item = event.get("item")
                        if isinstance(item, dict) and item.get("type") == "function_call":
                            item_id = item.get("id")
                            if not isinstance(item_id, str) or not 1 <= len(item_id) <= 256:
                                yield failed(ProviderErrorCode.INVALID_RESPONSE, False)
                                return
                            pending_tool_items[item_id] = item
                        elif isinstance(item, dict) and item.get("type") not in {
                            "message", "reasoning"
                        }:
                            yield failed(ProviderErrorCode.UNSUPPORTED_CAPABILITY, False)
                            return
                    elif kind == "response.function_call_arguments.done":
                        item_id = event.get("item_id")
                        arguments = event.get("arguments")
                        item = pending_tool_items.get(item_id) if isinstance(item_id, str) else None
                        if not isinstance(item, dict) or not isinstance(arguments, str):
                            yield failed(ProviderErrorCode.INVALID_RESPONSE, False)
                            return
                        proposal_item = {**item, "arguments": arguments}
                        proposal = _proposal(proposal_item, tool_names)
                        if proposal is None or proposals:
                            yield failed(ProviderErrorCode.INVALID_RESPONSE, False)
                            return
                        proposals.append(proposal)
                        completed_tool_items.add(item_id)
                    elif kind == "response.completed":
                        response_data = event.get("response")
                        if not isinstance(response_data, dict) or response_data.get("status") != "completed":
                            yield failed(ProviderErrorCode.INVALID_RESPONSE, False)
                            return
                        usage_data = response_data.get("usage")
                        if isinstance(usage_data, dict):
                            try:
                                usage = UsageMetadata(
                                    input_tokens=usage_data.get("input_tokens"),
                                    output_tokens=usage_data.get("output_tokens"),
                                )
                            except Exception:
                                yield failed(ProviderErrorCode.INVALID_RESPONSE, False)
                                return
                            try:
                                await self._budget.record_provider_usage(
                                    usage.input_tokens, usage.output_tokens
                                )
                            except Exception:
                                yield failed(ProviderErrorCode.UNAVAILABLE, False,
                                             "local_budget_unavailable")
                                return
                            yield UsageEvent(run_id=request.run_id, sequence=sequence, usage=usage)
                            sequence += 1
                        for proposal in proposals:
                            yield ToolProposalEvent(
                                run_id=request.run_id,
                                sequence=sequence,
                                proposal=proposal,
                            )
                            sequence += 1
                        yield CompletedEvent(
                            run_id=request.run_id,
                            sequence=sequence,
                            finish_reason=FinishReason.TOOL_PROPOSAL if proposals else FinishReason.STOP,
                        )
                        return
                    elif kind in {"response.failed", "response.incomplete", "error"}:
                        yield failed(ProviderErrorCode.INVALID_RESPONSE, False)
                        return
                yield failed(ProviderErrorCode.INVALID_RESPONSE, True)
        except httpx.TimeoutException:
            yield failed(ProviderErrorCode.TIMEOUT, True)
        except (httpx.TransportError, OSError):
            yield failed(ProviderErrorCode.UNAVAILABLE, True)
        except ValueError:
            yield failed(ProviderErrorCode.INVALID_RESPONSE, False)


def _messages_to_input(
    request: ModelRequest,
    tool_names: dict[str, tuple[str, str]] | None = None,
) -> list[dict]:
    result: list[dict] = []
    tool_names = tool_names or {}
    for message in request.messages:
        if message.role == MessageRole.TOOL:
            if not message.tool_call_id:
                raise ValueError("tool response correlation is missing")
            result.append({"type": "function_call_output", "call_id": message.tool_call_id,
                           "output": message.content})
        elif message.role == MessageRole.ASSISTANT and message.tool_name:
            if not message.tool_call_id:
                raise ValueError("tool proposal correlation is missing")
            provider_name = next(
                (name for name, (tool_id, _version) in tool_names.items() if tool_id == message.tool_name),
                None,
            )
            if provider_name is None:
                raise ValueError("tool proposal does not match the current trusted registry")
            result.append({"type": "function_call", "call_id": message.tool_call_id,
                           "name": provider_name, "arguments": message.content})
        else:
            result.append({"role": message.role.value, "content": message.content})
    return result


def _proposal(item: dict, tool_names: dict[str, tuple[str, str]]) -> ToolCallProposal | None:
    call_id, name, arguments = item.get("call_id"), item.get("name"), item.get("arguments")
    if not isinstance(call_id, str) or not 1 <= len(call_id) <= 256:
        return None
    if not isinstance(name, str) or name not in tool_names or not isinstance(arguments, str):
        return None
    if len(arguments.encode("utf-8")) > MAX_ARGUMENT_BYTES:
        return None
    try:
        decoded = json.loads(arguments)
        if not isinstance(decoded, dict):
            return None
        tool_id, schema_version = tool_names[name]
        return ToolCallProposal(
            proposal_id=uuid4(),
            call_reference=call_id,
            tool_id=tool_id,
            tool_schema_version=schema_version,
            arguments=decoded,
        )
    except (json.JSONDecodeError, UnicodeEncodeError, ValueError):
        return None


async def _sse_data(response: httpx.Response) -> AsyncIterator[str]:
    data_lines: list[str] = []
    event_size = 0
    pending = bytearray()

    def consume_line(raw_line: bytes) -> str | None:
        nonlocal event_size
        if raw_line.endswith(b"\r"):
            raw_line = raw_line[:-1]
        if not raw_line:
            if not data_lines:
                event_size = 0
                return None
            result = "\n".join(data_lines)
            data_lines.clear()
            event_size = 0
            return result
        if raw_line.startswith(b":"):
            return None
        if raw_line.startswith(b"data:"):
            data = raw_line[5:].lstrip(b" ")
            event_size += len(data)
            if event_size > MAX_SSE_EVENT_BYTES:
                raise ValueError("provider event exceeds limit")
            data_lines.append(data.decode("utf-8", errors="strict"))
        return None

    async for chunk in response.aiter_bytes():
        start = 0
        while start < len(chunk):
            newline = chunk.find(b"\n", start)
            if newline < 0:
                fragment = chunk[start:]
                if len(pending) + len(fragment) > MAX_SSE_EVENT_BYTES:
                    raise ValueError("provider event line exceeds limit")
                pending.extend(fragment)
                break
            fragment = chunk[start:newline]
            if len(pending) + len(fragment) > MAX_SSE_EVENT_BYTES:
                raise ValueError("provider event line exceeds limit")
            pending.extend(fragment)
            event = consume_line(bytes(pending))
            pending.clear()
            if event is not None:
                yield event
            start = newline + 1

    if pending:
        event = consume_line(bytes(pending))
        if event is not None:
            yield event
    if data_lines:
        yield "\n".join(data_lines)
