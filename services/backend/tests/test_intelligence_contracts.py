"""P02-S01 contract and deterministic provider adapter checks."""

import asyncio
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from intelligence.contracts import (
    CONTRACT_VERSION,
    Capability,
    CapabilityStatus,
    CompletedEvent,
    ConversationMessage,
    DataRoutingPolicy,
    FailedEvent,
    MessageRole,
    ModelDescriptor,
    ModelResponse,
    ModelRequest,
    ProviderErrorCode,
    ProviderMode,
    ResourceMetadata,
    StructuredProposalEvent,
    StructuredOutputSpec,
    TextDeltaEvent,
    ToolProposalEvent,
)
from tests.fakes.intelligence_provider import (
    DeterministicFakeProvider,
    FakeCancellation,
    FakeScenario,
)


def make_request(**changes):
    values = {
        "run_id": UUID("00000000-0000-4000-8000-000000000010"),
        "correlation_id": UUID("00000000-0000-4000-8000-000000000011"),
        "model_id": "deterministic-v1",
        "mode": ProviderMode.FAKE,
        "routing_policy": DataRoutingPolicy.CLOUD_ALLOWED,
        "messages": (ConversationMessage(role=MessageRole.USER, content="Find available assets"),),
        "timeout_ms": 1_000,
    }
    values.update(changes)
    return ModelRequest(**values)


def run_stream(provider, request=None, cancellation=None):
    async def collect():
        return [event async for event in provider.stream(
            request or make_request(), cancellation or FakeCancellation()
        )]

    return asyncio.run(collect())


def test_contracts_are_versioned_and_reject_unknown_authority_fields():
    request = make_request()

    assert request.version == CONTRACT_VERSION
    assert request.routing_policy == DataRoutingPolicy.CLOUD_ALLOWED
    with pytest.raises(ValidationError):
        make_request(actor_id=uuid4())
    with pytest.raises(ValidationError):
        ModelRequest.model_validate({**request.model_dump(), "version": "2"})
    with pytest.raises(ValidationError):
        ConversationMessage(role=MessageRole.USER, content="hello", unexpected="field")
    with pytest.raises(ValidationError):
        request.version = "2"


def test_model_capabilities_do_not_assume_support_when_not_declared():
    descriptor = ModelDescriptor(
        provider_id="example",
        model_id="model-1",
        display_name="Example",
        mode=ProviderMode.CLOUD,
        capabilities={Capability.STREAMING: CapabilityStatus.SUPPORTED},
    )

    assert descriptor.capability(Capability.STREAMING) == CapabilityStatus.SUPPORTED
    assert descriptor.capability(Capability.STRUCTURED_OUTPUT) == CapabilityStatus.UNKNOWN


def test_fake_adapter_emits_deterministic_incremental_response_and_completion():
    provider = DeterministicFakeProvider(FakeScenario.SUCCESS)
    events = run_stream(provider)

    assert [event.kind for event in events] == ["run_started", "text_delta", "completed"]
    assert isinstance(events[1], TextDeltaEvent)
    assert events[1].text == "Authorized result"
    assert isinstance(events[-1], CompletedEvent)
    assert [event.sequence for event in events] == [0, 1, 2]
    assert all(event.run_id == make_request().run_id for event in events)


def test_fake_adapter_emits_validated_structured_and_tool_proposals_without_execution():
    structured = run_stream(DeterministicFakeProvider(FakeScenario.STRUCTURED))
    tool = run_stream(DeterministicFakeProvider(FakeScenario.TOOL_PROPOSAL))

    assert isinstance(structured[1], StructuredProposalEvent)
    assert structured[1].proposal.payload == {"summary": "Deterministic result"}
    assert isinstance(tool[1], ToolProposalEvent)
    assert tool[1].proposal.tool_id == "rental.assets.find_available"
    assert not any(event.kind.startswith("tool_executed") for event in tool)


def test_structured_response_request_and_usage_resource_metadata_validate():
    request = make_request(
        structured_output=StructuredOutputSpec(
            schema_id="test.summary",
            schema_version="1",
            json_schema={"type": "object", "properties": {"summary": {"type": "string"}}},
        )
    )
    response = ModelResponse.model_validate(
        {
            "parts": [{"kind": "text", "text": "Summary ready"}],
            "finish_reason": "stop",
            "usage": {"input_tokens": 4, "output_tokens": 2, "reported_cost": 0.001},
            "resources": {"cpu_time_ms": 12, "peak_system_memory_bytes": 4096},
        }
    )

    assert request.structured_output.json_schema["type"] == "object"
    assert response.usage.input_tokens == 4
    assert response.resources == ResourceMetadata(cpu_time_ms=12, peak_system_memory_bytes=4096)


@pytest.mark.parametrize(
    ("scenario", "required_capabilities", "error_code"),
    [
        (FakeScenario.MALFORMED, frozenset(), ProviderErrorCode.INVALID_RESPONSE),
        (FakeScenario.UNSUPPORTED, frozenset({Capability.TOOL_PROPOSALS}),
         ProviderErrorCode.UNSUPPORTED_CAPABILITY),
        (FakeScenario.FAILURE, frozenset(), ProviderErrorCode.UNAVAILABLE),
        (FakeScenario.TIMEOUT, frozenset(), ProviderErrorCode.TIMEOUT),
    ],
)
def test_fake_adapter_represents_malformed_unsupported_failure_and_timeout(
    scenario, required_capabilities, error_code
):
    events = run_stream(
        DeterministicFakeProvider(scenario),
        make_request(required_capabilities=required_capabilities),
    )

    assert isinstance(events[-1], FailedEvent)
    assert events[-1].error.code == error_code
    assert "provider_message" not in events[-1].error.model_dump()
    assert "exception_text" not in events[-1].error.model_dump()


def test_fake_adapter_observes_cancellation_between_events():
    async def collect_until_delta():
        provider = DeterministicFakeProvider(FakeScenario.SUCCESS)
        cancellation = FakeCancellation()
        output = []
        async for event in provider.stream(make_request(), cancellation):
            output.append(event)
            if isinstance(event, TextDeltaEvent):
                cancellation.cancel()
        return output

    events = asyncio.run(collect_until_delta())
    assert [event.kind for event in events] == ["run_started", "text_delta", "cancelled"]
    assert events[-1].run_id == events[0].run_id


def test_local_only_routing_policy_is_explicit_in_the_request_contract():
    request = make_request(routing_policy=DataRoutingPolicy.LOCAL_ONLY)

    assert request.routing_policy == DataRoutingPolicy.LOCAL_ONLY
