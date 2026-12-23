"""Deterministic HTTP transport tests for the OpenAI Responses adapter."""

import json
import asyncio
from functools import wraps
from uuid import uuid4
import pytest

import httpx

from s04.dev_cloud_security import MAX_REQUESTS, CloudRequestBudget
from intelligence.contracts import (
    Capability,
    ConversationMessage,
    DataRoutingPolicy,
    MessageRole,
    ModelRequest,
    ProviderMode,
    ToolDefinition,
)
from intelligence.openai_responses import API_URL, MAX_SSE_EVENT_BYTES, OpenAIResponsesAdapter
from intelligence.orchestrator import CancellationSignal


def _run_async(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        return asyncio.run(function(*args, **kwargs))

    return wrapper


def event(kind, **fields):
    return {"type": kind, **fields}


def response_stream(*events):
    return "".join("data: " + json.dumps(value) + "\n\n" for value in events)


def model_request(*, messages=None, tools=(), model_id="gpt-test"):
    return ModelRequest(
        run_id=uuid4(),
        correlation_id=uuid4(),
        model_id=model_id,
        mode=ProviderMode.CLOUD,
        routing_policy=DataRoutingPolicy.CLOUD_ALLOWED,
        messages=tuple(messages or [ConversationMessage(role=MessageRole.USER, content="Hello")]),
        required_capabilities=frozenset({Capability.STREAMING}),
        tools=tuple(tools),
        timeout_ms=1000,
    )


def tool_definition():
    return ToolDefinition(
        tool_id="rental.records.read",
        schema_version="3",
        description="Read authorized synthetic rental records.",
        operation="read",
        input_schema={
            "type": "object",
            "properties": {"limit": {"type": "integer"}},
            "required": ["limit"],
            "additionalProperties": False,
        },
    )


@_run_async
async def test_openai_adapter_streams_text_usage_and_uses_fixed_safe_request():
    captured = {}

    async def handler(request):
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["payload"] = json.loads(request.content)
        body = response_stream(
            event("response.output_text.delta", delta="Përshëndetje "),
            event("response.output_text.delta", delta="world."),
            event(
                "response.completed",
                response={"status": "completed", "usage": {"input_tokens": 12, "output_tokens": 7}},
            ),
        )
        return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(api_key="synthetic-api-key", model_id="gpt-test", client=client)
    request = model_request()
    events = [item async for item in adapter.stream(request, CancellationSignal())]

    assert captured["url"] == API_URL
    assert captured["headers"]["authorization"] == "Bearer synthetic-api-key"
    assert "synthetic-api-key" not in captured["payload"]
    assert captured["payload"]["store"] is False
    assert captured["payload"]["stream"] is True
    assert [getattr(item, "kind", None) for item in events] == [
        "run_started", "text_delta", "text_delta", "usage", "completed"
    ]
    assert "".join(item.text for item in events if hasattr(item, "text")) == "Përshëndetje world."
    await client.aclose()


@_run_async
async def test_openai_tool_proposal_is_mapped_to_server_tool_and_round_trips_call_reference():
    tool = tool_definition()
    captured_payloads = []

    async def handler(request):
        payload = json.loads(request.content)
        captured_payloads.append(payload)
        if len(captured_payloads) == 1:
            body = response_stream(
                event(
                    "response.output_item.done",
                    item={"id": "item_synthetic_1", "type": "function_call",
                          "call_id": "call_synthetic_123", "name": "tool_0",
                          "arguments": '{"limit":2}'},
                ),
                event("response.completed", response={"status": "completed", "usage": {}}),
            )
        else:
            body = response_stream(
                event("response.output_text.delta", delta="Two authorized records."),
                event("response.completed", response={"status": "completed", "usage": {}}),
            )
        return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(api_key="synthetic-api-key", model_id="gpt-test", client=client)
    first = model_request(tools=(tool,))
    first_events = [item async for item in adapter.stream(first, CancellationSignal())]
    proposal = next(item.proposal for item in first_events if item.kind == "tool_proposal")
    assert proposal.tool_id == tool.tool_id
    assert proposal.tool_schema_version == tool.schema_version
    assert proposal.call_reference == "call_synthetic_123"
    assert captured_payloads[0]["tools"][0]["name"] == "tool_0"
    assert captured_payloads[0]["parallel_tool_calls"] is False

    messages = [
        ConversationMessage(role=MessageRole.USER, content="Find two cars"),
        ConversationMessage(role=MessageRole.ASSISTANT, tool_name=tool.tool_id,
                            tool_call_id=proposal.call_reference, content='{"limit":2}'),
        ConversationMessage(role=MessageRole.TOOL, tool_name=tool.tool_id,
                            tool_call_id=proposal.call_reference, content='{"records":[]}'),
    ]
    second_events = [item async for item in adapter.stream(
        model_request(messages=messages, tools=(tool,)), CancellationSignal()
    )]
    assert second_events[-1].kind == "completed"
    assert captured_payloads[1]["input"][1] == {
        "type": "function_call", "call_id": "call_synthetic_123", "name": "tool_0",
        "arguments": '{"limit":2}',
    }
    assert captured_payloads[1]["input"][2] == {
        "type": "function_call_output", "call_id": "call_synthetic_123", "output": '{"records":[]}'
    }
    await client.aclose()


@_run_async
async def test_openai_adapter_rejects_malformed_and_unknown_tool_proposals():
    tool = tool_definition()

    async def handler(request):
        body = response_stream(
            event("response.output_item.done",
                  item={"id": "item_1", "type": "function_call", "call_id": "call_1", "name": "unregistered",
                        "arguments": '{"limit":1}'}),
            event("response.completed", response={"status": "completed", "usage": {}}),
        )
        return httpx.Response(200, text=body)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(api_key="synthetic-api-key", model_id="gpt-test", client=client)
    events = [item async for item in adapter.stream(
        model_request(tools=(tool,)), CancellationSignal()
    )]
    assert events[-1].kind == "failed"
    assert events[-1].error.code.value == "invalid_response"
    assert not any(item.kind == "tool_proposal" for item in events)
    await client.aclose()


@pytest.mark.parametrize(
    "final_item",
    [
        {"id": "item_1", "type": "function_call", "call_id": "call_other", "name": "tool_0",
         "arguments": '{"limit":2}'},
        {"id": "item_1", "type": "function_call", "call_id": "call_1", "name": "tool_1",
         "arguments": '{"limit":2}'},
        {"id": "item_1", "type": "function_call", "call_id": "call_1", "name": "tool_0",
         "arguments": '{"limit":3}'},
    ],
    ids=("conflicting-call-id", "conflicting-function-name", "conflicting-final-arguments"),
)
@_run_async
async def test_openai_conflicting_final_function_metadata_never_proposes_tool(final_item):
    tool = tool_definition()
    continuation_attempts = 0

    async def handler(_request):
        nonlocal continuation_attempts
        continuation_attempts += 1
        body = response_stream(
            event("response.output_item.added", item={
                "id": "item_1", "type": "function_call", "call_id": "call_1",
                "name": "tool_0", "arguments": "",
            }),
            event("response.function_call_arguments.delta", item_id="item_1", delta='{"limit":'),
            event("response.function_call_arguments.delta", item_id="item_1", delta="2}"),
            event("response.function_call_arguments.done", item_id="item_1", arguments='{"limit":2}'),
            event("response.output_item.done", item=final_item),
            event("response.completed", response={"status": "completed", "usage": {}}),
        )
        return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(api_key="synthetic-api-key", model_id="gpt-test", client=client)
    events = [item async for item in adapter.stream(model_request(tools=(tool,)), CancellationSignal())]
    assert events[-1].kind == "failed"
    assert not any(item.kind == "tool_proposal" for item in events)
    assert continuation_attempts == 1
    await client.aclose()


@_run_async
async def test_diagnostic_sink_failure_does_not_interrupt_budget_dispatch_or_completion(monkeypatch):
    from intelligence import observability

    calls = 0

    async def handler(_request):
        nonlocal calls
        calls += 1
        return httpx.Response(200, text=response_stream(
            event("response.output_text.delta", delta="synthetic completed response"),
            event("response.completed", response={
                "status": "completed", "usage": {"input_tokens": 11, "output_tokens": 4}
            }),
        ), headers={"content-type": "text/event-stream"})

    monkeypatch.setattr(
        observability._logger, "info",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("synthetic diagnostic sink failure")),
    )
    budget = CloudRequestBudget()
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(
        api_key="synthetic-api-key", model_id="gpt-test", client=client, budget=budget
    )
    events = [item async for item in adapter.stream(model_request(), CancellationSignal())]
    assert calls == 1
    assert events[-1].kind == "completed"
    assert "synthetic completed response" == "".join(
        item.text for item in events if item.kind == "text_delta"
    )
    assert budget.snapshot()["requests_reserved"] == 1
    assert budget.snapshot()["provider_input_tokens_reported"] == 11
    assert budget.snapshot()["provider_output_tokens_reported"] == 4
    await client.aclose()


@_run_async
async def test_openai_duplicate_function_item_addition_is_rejected():
    async def handler(_request):
        item = {"id": "item_1", "type": "function_call", "call_id": "call_1",
                "name": "tool_0", "arguments": ""}
        return httpx.Response(200, text=response_stream(
            event("response.output_item.added", item=item),
            event("response.output_item.added", item=item),
            event("response.function_call_arguments.done", item_id="item_1", arguments='{"limit":2}'),
            event("response.output_item.done", item={**item, "arguments": '{"limit":2}'}),
            event("response.completed", response={"status": "completed", "usage": {}}),
        ))

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(api_key="synthetic-api-key", model_id="gpt-test", client=client)
    events = [item async for item in adapter.stream(
        model_request(tools=(tool_definition(),)), CancellationSignal()
    )]
    assert events[-1].kind == "failed"
    assert not any(item.kind == "tool_proposal" for item in events)
    await client.aclose()


@pytest.mark.parametrize("terminal_type", ["response.failed", "response.incomplete", "error"])
@_run_async
async def test_openai_failed_or_incomplete_turn_never_releases_buffered_tool_proposal(terminal_type):
    async def handler(_request):
        return httpx.Response(200, text=response_stream(
            event("response.output_item.done", item={
                "id": "item_1", "type": "function_call", "call_id": "call_1",
                "name": "tool_0", "arguments": '{"limit":2}', "status": "completed",
            }),
            event(terminal_type, response={"status": terminal_type.removeprefix("response.")}),
        ), headers={"content-type": "text/event-stream"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(api_key="synthetic-api-key", model_id="gpt-test", client=client)
    events = [item async for item in adapter.stream(
        model_request(tools=(tool_definition(),)), CancellationSignal()
    )]
    assert events[-1].kind == "failed"
    assert not any(item.kind == "tool_proposal" for item in events)
    await client.aclose()


@_run_async
async def test_fragmented_tool_arguments_are_not_proposed_until_provider_marks_them_complete():
    tool = tool_definition()

    async def handler(_request):
        body = response_stream(
            event("response.output_item.added", item={
                "id": "item_1", "type": "function_call", "call_id": "call_1",
                "name": "tool_0", "arguments": "",
            }),
            event("response.function_call_arguments.delta", item_id="item_1", delta='{"li'),
            event("response.function_call_arguments.delta", item_id="item_1", delta='mit":2}'),
            event("response.function_call_arguments.done", item_id="item_1", arguments='{"limit":2}'),
            event("response.output_item.done", item={
                "id": "item_1", "type": "function_call", "call_id": "call_1",
                "name": "tool_0", "arguments": '{"limit":2}',
            }),
            event("response.completed", response={"status": "completed", "usage": {}}),
        )
        return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(api_key="synthetic-api-key", model_id="gpt-test", client=client)
    events = [item async for item in adapter.stream(
        model_request(tools=(tool,)), CancellationSignal()
    )]
    proposals = [item.proposal for item in events if item.kind == "tool_proposal"]
    assert len(proposals) == 1
    assert proposals[0].arguments == {"limit": 2}
    assert events[-1].kind == "completed"
    await client.aclose()


@_run_async
async def test_local_only_request_is_refused_without_network_transmission():
    called = False

    async def handler(_request):
        nonlocal called
        called = True
        return httpx.Response(200, text="")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(api_key="synthetic-api-key", model_id="gpt-test", client=client)
    request = model_request()
    request = request.model_copy(update={"routing_policy": DataRoutingPolicy.LOCAL_ONLY})
    events = [item async for item in adapter.stream(request, CancellationSignal())]
    assert not called
    assert events[-1].kind == "failed"
    assert events[-1].error.code.value == "unsupported_capability"
    await client.aclose()


@_run_async
async def test_provider_error_exposes_only_safe_status_code():
    async def handler(_request):
        return httpx.Response(401, text="sensitive provider body must not be returned")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(api_key="synthetic-api-key", model_id="gpt-test", client=client)
    events = [item async for item in adapter.stream(model_request(), CancellationSignal())]
    assert events[-1].kind == "failed"
    assert events[-1].error.provider_code == "http_401"
    assert "sensitive" not in str(events[-1].model_dump())
    await client.aclose()


@_run_async
async def test_provider_timeout_is_normalized_without_exception_details():
    calls = 0

    async def handler(request):
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("synthetic timeout detail must not escape", request=request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    budget = CloudRequestBudget()
    adapter = OpenAIResponsesAdapter(
        api_key="synthetic-api-key", model_id="gpt-test", client=client, budget=budget
    )
    events = [item async for item in adapter.stream(model_request(), CancellationSignal())]
    assert events[-1].kind == "failed"
    assert events[-1].error.code.value == "timeout"
    assert "synthetic timeout detail" not in str(events[-1].model_dump())
    assert calls == 1
    assert budget._memory["reservations"][0]["terminal_outcome"] == "uncertain"
    await client.aclose()


@_run_async
async def test_oversized_single_sse_line_is_rejected_while_bytes_arrive():
    async def handler(_request):
        return httpx.Response(200, content=b"data:" + b"x" * (MAX_SSE_EVENT_BYTES + 1024))

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(api_key="synthetic-api-key", model_id="gpt-test", client=client)
    events = [item async for item in adapter.stream(model_request(), CancellationSignal())]
    assert events[-1].kind == "failed"
    assert events[-1].error.code.value == "invalid_response"
    assert not any(item.kind == "tool_proposal" for item in events)
    await client.aclose()


@_run_async
async def test_cancelled_run_is_rejected_before_provider_transmission():
    called = False

    async def handler(_request):
        nonlocal called
        called = True
        return httpx.Response(200, text="")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(api_key="synthetic-api-key", model_id="gpt-test", client=client)
    cancellation = CancellationSignal()
    cancellation.cancel()
    events = [item async for item in adapter.stream(model_request(), cancellation)]
    assert not called
    assert events[-1].kind == "cancelled"
    await client.aclose()


@_run_async
async def test_cancellation_after_dispatch_is_accounted_as_uncertain_without_retry():
    cancellation = CancellationSignal()
    calls = 0

    async def handler(_request):
        nonlocal calls
        calls += 1
        cancellation.cancel()
        return httpx.Response(200, text=response_stream(
            event("response.output_text.delta", delta="late response")
        ), headers={"content-type": "text/event-stream"})

    budget = CloudRequestBudget()
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(
        api_key="synthetic-api-key", model_id="gpt-test", client=client, budget=budget
    )
    events = [item async for item in adapter.stream(model_request(), cancellation)]
    assert calls == 1
    assert events[-1].kind == "cancelled"
    assert budget._memory["reservations"][0]["dispatch_initiated_at"] is not None
    assert budget._memory["reservations"][0]["terminal_outcome"] == "cancelled_uncertain"
    await client.aclose()


@_run_async
async def test_cancellation_after_reservation_but_before_dispatch_is_not_sent(monkeypatch):
    from intelligence import observability

    cancellation = CancellationSignal()
    called = False

    async def handler(_request):
        nonlocal called
        called = True
        return httpx.Response(200, text="")

    original_info = observability._logger.info

    def cancel_after_reservation(message, *args, **kwargs):
        if '"provider_budget_reservation"' in str(message):
            cancellation.cancel()
        return original_info(message, *args, **kwargs)

    monkeypatch.setattr(observability._logger, "info", cancel_after_reservation)
    budget = CloudRequestBudget()
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(
        api_key="synthetic-api-key", model_id="gpt-test", client=client, budget=budget
    )
    events = [item async for item in adapter.stream(model_request(), cancellation)]
    assert not called
    assert events[-1].kind == "cancelled"
    assert budget._memory["reservations"][0]["dispatch_initiated_at"] is None
    assert budget._memory["reservations"][0]["terminal_outcome"] == "not_dispatched"
    await client.aclose()


@_run_async
async def test_budget_exhaustion_prevents_provider_dispatch_and_output_is_capped():
    called = False

    async def handler(request):
        nonlocal called
        called = True
        assert json.loads(request.content)["max_output_tokens"] == 1200
        return httpx.Response(
            200,
            text=response_stream(
                event("response.completed", response={"status": "completed", "usage": {}})
            ),
            headers={"content-type": "text/event-stream"},
        )

    request = model_request().model_copy(update={"maximum_output_tokens": 10_000})
    budget = CloudRequestBudget()
    for _ in range(MAX_REQUESTS):
        await budget.reserve({"synthetic": "prior request"}, 1200)
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = OpenAIResponsesAdapter(
        api_key="synthetic-api-key", model_id="gpt-test", client=client, budget=budget
    )
    rejected = [item async for item in adapter.stream(request, CancellationSignal())]
    assert not called
    assert rejected[-1].kind == "failed"
    assert rejected[-1].error.provider_code == "local_budget_exhausted"

    capped_budget = CloudRequestBudget()
    capped = OpenAIResponsesAdapter(
        api_key="synthetic-api-key", model_id="gpt-test", client=client, budget=capped_budget
    )
    accepted = [item async for item in capped.stream(request, CancellationSignal())]
    assert called
    assert accepted[-1].kind == "completed"
    await client.aclose()
