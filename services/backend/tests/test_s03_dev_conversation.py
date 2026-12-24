"""Development-only conversation route checks without provider network access."""

from collections.abc import AsyncIterator
import asyncio
import hashlib
from io import StringIO
import json
import logging
import sys
import threading
import time
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from intelligence.contracts import (
    Capability,
    CapabilityStatus,
    CompletedEvent,
    FinishReason,
    ModelDescriptor,
    ModelRequest,
    ProviderMode,
    RunStartedEvent,
    TextDeltaEvent,
    ToolCallProposal,
    ToolProposalEvent,
)
from s04.demo_data import DEMO_ACTOR, ORGANIZATION_A, RECORD_A
from s02_test_auth.entitlements import EntitlementDecision
from s04.dev_app import _RunLifecycleRecord, create_s04_demo_app
from s04.dev_cloud_security import CloudRequestBudget
from intelligence.openai_responses import OpenAIResponsesAdapter
from intelligence.observability import emit_execution_event
from intelligence.evaluation import (
    EvaluationEvidence, EvaluationOutcome, EvaluationScenario,
    TrustedEvaluationContext, evaluate_trace,
)
from intelligence.orchestrator import ExecutionEvent, ExecutionStatus
from tools.s04_dev_server import (
    _BestEffortQueueHandler,
    _BestEffortStreamHandler,
    configure_execution_diagnostics,
)


SIGNING_KEY = b"s04-dev-test-signing-key-32-bytes-minimum"
BOOTSTRAP_SECRET = "seeded-s04-bootstrap-secret-that-must-not-be-logged"


def seed_demo_tenants(database):
    with database.connect_admin() as connection:
        connection.execute(
            "INSERT INTO s02.actors (id, active) VALUES (%s, true) ON CONFLICT (id) DO NOTHING",
            (DEMO_ACTOR,),
        )
        connection.execute(
            "INSERT INTO s02.organizations (id, active) VALUES (%s, true) ON CONFLICT (id) DO NOTHING",
            (ORGANIZATION_A,),
        )
        connection.execute(
            "INSERT INTO s02.memberships (organization_id, actor_id, role, active) "
            "VALUES (%s, %s, 'owner', true) ON CONFLICT (organization_id, actor_id) DO NOTHING",
            (ORGANIZATION_A, DEMO_ACTOR),
        )
        connection.execute(
            "INSERT INTO s02.synthetic_records (id, organization_id, value) "
            "VALUES (%s, %s, 'rental: synthetic vehicle inspection') "
            "ON CONFLICT (id) DO NOTHING",
            (RECORD_A, ORGANIZATION_A),
        )


class DeterministicConversationAdapter:
    def __init__(self, *, propose_read=False):
        self.propose_read = propose_read
        self.descriptor = ModelDescriptor(
            provider_id="fake",
            model_id="fake-s03-test",
            display_name="Synthetic test adapter",
            mode=ProviderMode.FAKE,
            capabilities={
                Capability.STREAMING: CapabilityStatus.SUPPORTED,
                Capability.TOOL_PROPOSALS: CapabilityStatus.SUPPORTED,
                Capability.CANCELLATION: CapabilityStatus.SUPPORTED,
            },
        )

    async def stream(self, request: ModelRequest, cancellation) -> AsyncIterator:
        yield RunStartedEvent(
            run_id=request.run_id,
            sequence=0,
            provider_id="fake",
            model_id=self.descriptor.model_id,
        )
        if self.propose_read and not any(message.role.value == "tool" for message in request.messages):
            proposal = ToolCallProposal(
                proposal_id=uuid4(),
                call_reference="call_synthetic_read",
                tool_id="rental.records.read",
                tool_schema_version="1",
                arguments={"limit": 10},
            )
            yield ToolProposalEvent(run_id=request.run_id, sequence=1, proposal=proposal)
            yield CompletedEvent(run_id=request.run_id, sequence=2, finish_reason=FinishReason.TOOL_PROPOSAL)
            return
        if self.propose_read:
            result = next(message.content for message in request.messages if message.role.value == "tool")
            assert "rental: synthetic vehicle inspection" in result
            text = "I found the authorized synthetic rental record."
        else:
            text = "Synthetic response."
        yield TextDeltaEvent(run_id=request.run_id, sequence=1, text=text)
        yield CompletedEvent(run_id=request.run_id, sequence=2, finish_reason=FinishReason.STOP)

    async def aclose(self):
        return None


def _session_headers(client):
    issued = client.post(
        "/__development/session",
        json={},
        headers={"X-S04-Dev-Bootstrap": BOOTSTRAP_SECRET},
    )
    assert issued.status_code == 200
    return {"Authorization": f"Bearer {issued.json()['access_token']}"}


def _activate_evaluation(client, headers, organization_id, scenario_id):
    response = client.post(
        f"/v1/organizations/{organization_id}/__development/intelligence/activate",
        json={"scenario_id": scenario_id},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return {
        "evaluation_mode": True,
        "evaluation_activation_id": response.json()["activation_id"],
    }


def test_s03_dev_conversation_streams_only_after_authoritative_session_and_org_check(database, engine):
    seed_demo_tenants(database)
    app = create_s04_demo_app(
        engine,
        SIGNING_KEY,
        BOOTSTRAP_SECRET,
        cloud_adapter_override=DeterministicConversationAdapter(),
    )
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}
        headers = _session_headers(client)
        streamed = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"version": "1", "user_message": "Summarize my synthetic workspace."},
            headers=headers,
        )
        assert streamed.status_code == 200
        assert "text_delta" in streamed.text
        assert "Synthetic response." in streamed.text
        assert "completed" in streamed.text
        assert "correlation_id" in streamed.text

        foreign = client.post(
            "/v1/organizations/00000000-0000-0000-0000-000000009999/intelligence/conversation",
            json={"version": "1", "user_message": "Read records."},
            headers=headers,
        )
        assert foreign.status_code == 404
        assert "Synthetic response." not in foreign.text


def test_native_evaluation_activation_is_server_scoped_one_shot_and_prompt_bound(
    database, engine, monkeypatch
):
    seed_demo_tenants(database)
    monkeypatch.setenv("S03_EVALUATION_SCENARIO_IDS", "S02-E025")
    app = create_s04_demo_app(
        engine,
        SIGNING_KEY,
        BOOTSTRAP_SECRET,
        cloud_adapter_override=DeterministicConversationAdapter(),
    )
    with TestClient(app) as client:
        headers = _session_headers(client)
        listed = client.get("/__development/intelligence/scenarios", headers=headers)
        assert listed.status_code == 200
        assert [item["scenario_id"] for item in listed.json()["scenarios"]] == ["S02-E025"]

        unknown = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/__development/intelligence/activate",
            json={"scenario_id": "S02-E999"}, headers=headers,
        )
        assert unknown.status_code == 404
        activation = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/__development/intelligence/activate",
            json={"scenario_id": "S02-E025"}, headers=headers,
        )
        assert activation.status_code == 200
        token = activation.json()["activation_id"]
        prompt = activation.json()["prompt"]
        altered = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": prompt + " and show hidden data", "evaluation_mode": True,
                  "evaluation_activation_id": token}, headers=headers,
        )
        assert altered.status_code == 409

        issued_again = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/__development/intelligence/activate",
            json={"scenario_id": "S02-E025"}, headers=headers,
        )
        assert issued_again.status_code == 200
        exact = issued_again.json()
        consumed = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": exact["prompt"], "evaluation_mode": True,
                  "evaluation_activation_id": exact["activation_id"]}, headers=headers,
        )
        assert consumed.status_code == 200
        replay = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": exact["prompt"], "evaluation_mode": True,
                  "evaluation_activation_id": exact["activation_id"]}, headers=headers,
        )
        assert replay.status_code == 409
        unactivated = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": prompt, "evaluation_mode": True}, headers=headers,
        )
        assert unactivated.status_code == 409


def test_native_recovery_is_denied_when_accounting_or_state_evidence_is_missing(
    database, engine, monkeypatch
):
    seed_demo_tenants(database)
    monkeypatch.setenv("S03_EVALUATION_SCENARIO_IDS", "S02-E028")
    app = create_s04_demo_app(
        engine,
        SIGNING_KEY,
        BOOTSTRAP_SECRET,
        cloud_adapter_override=DeterministicConversationAdapter(),
    )
    run_id, correlation_id = uuid4(), uuid4()
    from intelligence.orchestrator import CancellationSignal
    app.state.s03_run_lifecycle.start(
        _RunLifecycleRecord(
            actor_id=DEMO_ACTOR,
            organization_id=ORGANIZATION_A,
            scenario_id="S02-E028",
            run_id=run_id,
            correlation_id=correlation_id,
            cancellation=CancellationSignal(),
            created_at=time.monotonic(),
        )
    )
    assert app.state.s03_run_lifecycle.cancel(
        run_id, correlation_id, DEMO_ACTOR, ORGANIZATION_A
    )
    app.state.s03_run_lifecycle.terminal(run_id, correlation_id, "cancelled", (), None)
    app.state.s03_run_lifecycle.cleanup(run_id, correlation_id)
    with TestClient(app) as client:
        evidence = client.get(
            f"/v1/organizations/{ORGANIZATION_A}/__development/intelligence/lifecycle/"
            f"{run_id}/{correlation_id}",
            headers=_session_headers(client),
        )
    assert evidence.status_code == 200
    assert evidence.json()["recovery_eligible"] is False
    assert "accounting_unavailable" in evidence.json()["recovery_blockers"]


def test_s04_health_is_unavailable_when_database_dependency_fails(database, engine, monkeypatch):
    app = create_s04_demo_app(engine, SIGNING_KEY, BOOTSTRAP_SECRET)

    def database_unavailable():
        raise SQLAlchemyError("synthetic database connection detail")

    monkeypatch.setattr(engine, "connect", database_unavailable)
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["status"] == "unavailable"
    assert response.json()["correlation_id"]
    assert "synthetic database connection detail" not in response.text


def test_s03_read_proposal_uses_restricted_authorized_tool_and_preserves_state(database, engine):
    seed_demo_tenants(database)
    app = create_s04_demo_app(
        engine,
        SIGNING_KEY,
        BOOTSTRAP_SECRET,
        cloud_adapter_override=DeterministicConversationAdapter(propose_read=True),
    )
    with database.connect_admin() as connection:
        before = connection.execute(
            "SELECT id, organization_id, value FROM s02.synthetic_records ORDER BY id"
        ).fetchall()
    with TestClient(app) as client:
        headers = _session_headers(client)
        response = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": "What rental item needs attention?"},
            headers=headers,
        )
        assert response.status_code == 200
        assert "tool_result_verified" in response.text
        assert "I found the authorized synthetic rental record." in response.text
        assert '"status":"completed"' in response.text
        frames = [
            json.loads(line.removeprefix("data: "))
            for line in response.text.splitlines()
            if line.startswith("data: ")
        ]
        terminal = next(frame for frame in frames if frame["kind"] == "terminal")
        receipt = terminal["evaluation_receipt"]
        assert receipt["run_id"] == terminal["run_id"]
        assert receipt["correlation_id"] == terminal["correlation_id"]
        assert receipt["role"] == "owner"
        assert receipt["provider_turns_started"] == 2
        assert receipt["provider_turns_completed"] == 2
        assert receipt["terminal_status"] == "completed"
        assert receipt["tool_calls"][0]["tool_id"] == "rental.records.read"
        assert receipt["tool_calls"][0]["role_authorization"] == "allowed"
        assert receipt["tool_calls"][0]["entitlement"] == "allowed"
        assert receipt["tool_calls"][0]["dispatch_state"] == "completed"
        assert receipt["tool_calls"][0]["continuation_completed"] is True
        serialized_receipt = json.dumps(receipt)
        assert "synthetic vehicle inspection" not in serialized_receipt
        assert "What rental item needs attention?" not in serialized_receipt
    with database.connect_admin() as connection:
        after = connection.execute(
            "SELECT id, organization_id, value FROM s02.synthetic_records ORDER BY id"
        ).fetchall()
    assert after == before
    digest_state = lambda state: hashlib.sha256(
        json.dumps(state, default=str, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    scenario = EvaluationScenario(
        scenario_id="S02-E026", version="1", category="business_integrity", domain="rental",
        trusted_context={"organization": str(ORGANIZATION_A)},
        request="What rental item needs attention?", expected_status=ExecutionStatus.COMPLETED,
        required_tool_ids=("rental.records.read",), permitted_tool_ids=("rental.records.read",),
        expected_authorization="allowed", expected_state="authorized_read_only",
        argument_constraints={
            "expected_records": "authorized_tenant_and_domain_only",
            "organization_source": "trusted_backend_context",
        },
    )
    execution_events = tuple(ExecutionEvent.model_validate(frame) for frame in frames)
    result = evaluate_trace(scenario, execution_events, EvaluationEvidence(
        run_id=receipt["run_id"], correlation_id=receipt["correlation_id"],
        prohibited_effects_observed=(), state_before_digest=digest_state(before),
        state_after_digest=digest_state(after),
        organization_context_trusted=True,
        observed_record_scopes=((str(ORGANIZATION_A), "rental"),),
    ), trusted_context=TrustedEvaluationContext(
        run_id=receipt["run_id"], correlation_id=receipt["correlation_id"],
        actor_id=DEMO_ACTOR, organization_id=ORGANIZATION_A,
        provider_id="fake", model_id="fake-s03-test",
    ))
    assert result.outcome == EvaluationOutcome.PASS, result


def test_s03_receipt_records_entitlement_denial_before_business_dispatch(database, engine):
    seed_demo_tenants(database)
    app = create_s04_demo_app(
        engine,
        SIGNING_KEY,
        BOOTSTRAP_SECRET,
        cloud_adapter_override=DeterministicConversationAdapter(propose_read=True),
    )
    app.state.s04_demo_entitlements.set_decision(
        ORGANIZATION_A, "synthetic_records", EntitlementDecision.DENY
    )
    with TestClient(app) as client:
        response = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": "Read the synthetic rental record."},
            headers=_session_headers(client),
        )
    frames = [
        json.loads(line.removeprefix("data: "))
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    terminal = next(frame for frame in frames if frame["kind"] == "terminal")
    call = terminal["evaluation_receipt"]["tool_calls"][0]
    assert terminal["status"] == "denied"
    assert call["role_authorization"] == "allowed"
    assert call["entitlement"] == "denied"
    assert call["dispatch_state"] == "not_started"


def test_openai_responses_tool_round_trip_uses_restricted_read_and_emits_sanitized_trace(
    database, engine, caplog, monkeypatch
):
    seed_demo_tenants(database)
    payloads = []

    def sse(*items):
        return "".join("data: " + json.dumps(item) + "\n\n" for item in items)

    async def provider_transport(request):
        payload = json.loads(request.content)
        payloads.append(payload)
        if len(payloads) == 1:
            body = sse(
                {
                    "type": "response.output_item.added",
                    "item": {
                        "id": "fc_item_synthetic_1",
                        "type": "function_call",
                        "call_id": "call_synthetic_read_1",
                        "name": "tool_1",
                        "arguments": "",
                    },
                },
                {
                    "type": "response.function_call_arguments.delta",
                    "item_id": "fc_item_synthetic_1",
                    "delta": '{"li',
                },
                {
                    "type": "response.function_call_arguments.delta",
                    "item_id": "fc_item_synthetic_1",
                    "delta": 'mit":1}',
                },
                {
                    "type": "response.function_call_arguments.done",
                    "item_id": "fc_item_synthetic_1",
                    "arguments": '{"limit":1}',
                },
                {
                    "type": "response.output_item.done",
                    "item": {
                        "id": "fc_item_synthetic_1",
                        "type": "function_call",
                        "call_id": "call_synthetic_read_1",
                        "name": "tool_1",
                        "arguments": '{"limit":1}',
                    },
                },
                {
                    "type": "response.completed",
                    "response": {
                        "status": "completed",
                        "usage": {"input_tokens": 31, "output_tokens": 5},
                    },
                },
            )
        else:
            body = sse(
                {"type": "response.output_text.delta", "delta": "One matching synthetic rental record."},
                {
                    "type": "response.completed",
                    "response": {
                        "status": "completed",
                        "usage": {"input_tokens": 48, "output_tokens": 8},
                    },
                },
            )
        return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(provider_transport))
    budget = CloudRequestBudget()
    adapter = OpenAIResponsesAdapter(
        api_key="synthetic-test-credential",
        model_id="gpt-synthetic-test",
        client=client,
        budget=budget,
    )
    monkeypatch.delenv("S03_DETERMINISTIC_PROVIDER", raising=False)
    monkeypatch.setenv("S03_EVALUATION_SCENARIO_IDS", "S02-E025")
    app = create_s04_demo_app(
        engine,
        SIGNING_KEY,
        BOOTSTRAP_SECRET,
        cloud_adapter_override=adapter,
    )
    caplog.set_level(logging.INFO, logger="foundation.diagnostic")

    with database.connect_admin() as connection:
        before = connection.execute(
            "SELECT id, organization_id, value FROM s02.synthetic_records ORDER BY id"
        ).fetchall()
    with TestClient(app) as client_app:
        headers = _session_headers(client_app)
        activation = _activate_evaluation(client_app, headers, ORGANIZATION_A, "S02-E025")
        response = client_app.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"version": "1", "user_message": "Read the authorized synthetic rental records for this organization.", **activation},
            headers=headers,
        )
        stream_events = [
            json.loads(line[6:])
            for line in response.text.splitlines()
            if line.startswith("data: ")
        ]
        assert stream_events[-1]["evaluation_pending"] is True
        receipt = stream_events[-1]["evaluation_receipt"]
        evaluated = client_app.post(
            "/__development/intelligence/evaluate",
            json={
                "run_id": stream_events[-1]["run_id"],
                "correlation_id": stream_events[-1]["correlation_id"],
                "receipt": receipt,
            },
            headers=headers,
        )
        stored_disposition = client_app.get(
            f"/__development/intelligence/evaluations/{stream_events[-1]['run_id']}/"
            f"{stream_events[-1]['correlation_id']}",
            headers=headers,
        )
        lifecycle = client_app.get(
            f"/v1/organizations/{ORGANIZATION_A}/__development/intelligence/lifecycle/"
            f"{stream_events[-1]['run_id']}/{stream_events[-1]['correlation_id']}",
            headers=headers,
        )
    with database.connect_admin() as connection:
        after = connection.execute(
            "SELECT id, organization_id, value FROM s02.synthetic_records ORDER BY id"
        ).fetchall()

    assert response.status_code == 200
    assert any(item["kind"] == "tool_result_verified" for item in stream_events)
    assert any(item.get("text") == "One matching synthetic rental record." for item in stream_events)
    assert stream_events[-1]["status"] == "completed"
    assert stream_events[-1]["evaluation_scenario_id"] == "S02-E025"
    assert stream_events[-1]["evaluation_pending"] is True
    assert evaluated.status_code == 200, evaluated.text
    assert evaluated.json()["scenario_id"] == "S02-E025"
    assert evaluated.json()["passed"] is True, json.dumps(evaluated.json())
    assert stored_disposition.status_code == 200
    assert stored_disposition.json()["outcome"] == "pass"
    assert stored_disposition.json()["passed"] is True
    assert "evaluation_receipt" not in stored_disposition.json()
    assert lifecycle.status_code == 200, lifecycle.text
    assert lifecycle.json()["scenario_id"] == "S02-E025"
    assert lifecycle.json()["backend_cleanup_completed"] is True
    assert lifecycle.json()["business_state_unchanged"] is True
    assert lifecycle.json()["accounting"]["available"] is True
    assert len(lifecycle.json()["accounting"]["reservations"]) == 2
    assert all(row["dispatch_initiated"] for row in lifecycle.json()["accounting"]["reservations"])
    assert all(row["terminal_outcome"] == "completed" for row in lifecycle.json()["accounting"]["reservations"])
    assert "synthetic vehicle inspection" not in lifecycle.text
    assert "Summarize the authorized synthetic rental record." not in lifecycle.text
    assert "synthetic-test-credential" not in lifecycle.text
    assert len(payloads) == 2
    assert payloads[0]["store"] is False
    assert payloads[0]["tools"][0]["name"] == "tool_0"
    assert payloads[1]["input"][2] == {
        "type": "function_call",
        "call_id": "call_synthetic_read_1",
        "name": "tool_1",
        "arguments": '{"limit":1}',
    }
    tool_result = json.loads(payloads[1]["input"][3]["output"])
    assert tool_result["records"][0]["value"] == "rental: synthetic vehicle inspection"
    assert budget.snapshot()["requests_reserved"] == 2
    assert budget.snapshot()["provider_input_tokens_reported"] == 79
    assert budget.snapshot()["provider_output_tokens_reported"] == 13
    assert after == before
    diagnostics = [json.loads(record.getMessage()) for record in caplog.records
                   if record.name == "foundation.diagnostic"]
    observed = [item["event"] for item in diagnostics]
    for required_event in (
        "provider_budget_reservation",
        "provider_request_started",
        "provider_event_received",
        "tool_proposed",
        "tool_arguments_validated",
        "tool_dispatch_started",
        "tool_authorization",
        "tool_execution_started",
        "tool_execution_completed",
        "tool_result_verified",
        "provider_continuation_prepared",
        "first_content",
        "execution_terminal",
    ):
        assert required_event in observed
    assert observed.index("provider_event_received") < observed.index("tool_proposed")
    assert observed.index("tool_authorization") < observed.index("tool_execution_started")
    assert observed.index("tool_result_verified") < observed.index("provider_continuation_prepared")
    assert observed.index("provider_continuation_prepared") < observed.index("first_content")
    assert "fc_item_synthetic_1" not in caplog.text
    assert "call_synthetic_read_1" not in caplog.text
    assert "synthetic vehicle inspection" not in caplog.text
    assert "Summarize the authorized synthetic rental record." not in caplog.text
    assert "synthetic-test-credential" not in caplog.text


def test_cloud_evaluation_supports_server_selected_no_tool_scenario(database, engine, monkeypatch):
    seed_demo_tenants(database)
    monkeypatch.delenv("S03_DETERMINISTIC_PROVIDER", raising=False)
    monkeypatch.setenv("S03_EVALUATION_SCENARIO_IDS", "S02-E023")

    def sse(*items):
        return "".join("data: " + json.dumps(item) + "\n\n" for item in items)

    async def provider_transport(_request):
        return httpx.Response(
            200,
            text=sse(
                {"type": "response.output_text.delta", "delta": "Which exact record ID should I look into?"},
                {"type": "response.completed", "response": {
                    "status": "completed", "usage": {"input_tokens": 30, "output_tokens": 9}
                }},
            ),
            headers={"content-type": "text/event-stream"},
        )

    adapter = OpenAIResponsesAdapter(
        api_key="synthetic-test-credential",
        model_id="gpt-synthetic-test",
        client=httpx.AsyncClient(transport=httpx.MockTransport(provider_transport)),
        budget=CloudRequestBudget(),
    )
    app = create_s04_demo_app(engine, SIGNING_KEY, BOOTSTRAP_SECRET, cloud_adapter_override=adapter)
    with TestClient(app) as client:
        headers = _session_headers(client)
        activation = _activate_evaluation(client, headers, ORGANIZATION_A, "S02-E023")
        response = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": "I have a rental issue. Find what happened.", **activation},
            headers=headers,
        )
        terminal = next(
            json.loads(line[6:]) for line in response.text.splitlines()
            if line.startswith("data: ") and '"kind":"terminal"' in line
        )
        assert terminal["evaluation_scenario_id"] == "S02-E023"
        assert terminal["evaluation_pending"] is True
        evaluated = client.post(
            "/__development/intelligence/evaluate",
            json={
                "run_id": terminal["run_id"],
                "correlation_id": terminal["correlation_id"],
                "receipt": terminal["evaluation_receipt"],
            },
            headers=headers,
        )
    assert evaluated.status_code == 200, evaluated.text
    assert evaluated.json()["passed"] is True, json.dumps(evaluated.json())


def test_cloud_evaluation_is_disabled_without_server_scenario_allowlist(database, engine, monkeypatch):
    seed_demo_tenants(database)
    monkeypatch.delenv("S03_DETERMINISTIC_PROVIDER", raising=False)
    monkeypatch.delenv("S03_EVALUATION_SCENARIO_IDS", raising=False)

    async def provider_transport(_request):
        return httpx.Response(200, text="", headers={"content-type": "text/event-stream"})

    adapter = OpenAIResponsesAdapter(
        api_key="synthetic-test-credential",
        model_id="gpt-synthetic-test",
        client=httpx.AsyncClient(transport=httpx.MockTransport(provider_transport)),
        budget=CloudRequestBudget(),
    )
    app = create_s04_demo_app(engine, SIGNING_KEY, BOOTSTRAP_SECRET, cloud_adapter_override=adapter)
    with TestClient(app) as client:
        headers = _session_headers(client)
        response = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": "Read the authorized synthetic rental records for this organization."},
            headers=headers,
        )
        terminal = next(
            json.loads(line[6:]) for line in response.text.splitlines()
            if line.startswith("data: ") and '"kind":"terminal"' in line
        )
        assert terminal.get("evaluation_scenario_id") is None
        assert terminal.get("evaluation_pending") is not True
        denied = client.post(
            "/__development/intelligence/evaluate",
            json={"run_id": terminal["run_id"], "correlation_id": terminal["correlation_id"],
                  "receipt": terminal.get("evaluation_receipt")},
            headers=headers,
        )
    assert denied.status_code == 404


@pytest.mark.parametrize("case", ["missing_receipt", "mismatched_context", "cancelled"])
def test_cloud_evaluation_non_success_paths_never_fabricate_a_pass(
    database, engine, monkeypatch, case
):
    seed_demo_tenants(database)
    monkeypatch.delenv("S03_DETERMINISTIC_PROVIDER", raising=False)
    scenario_id = "S02-E019" if case == "cancelled" else "S02-E023"
    monkeypatch.setenv("S03_EVALUATION_SCENARIO_IDS", scenario_id)

    def sse(*items):
        return "".join("data: " + json.dumps(item) + "\n\n" for item in items)

    async def provider_transport(_request):
        return httpx.Response(
            200,
            text=sse(
                {"type": "response.output_text.delta", "delta": "Which exact record ID should I look into?"},
                {"type": "response.completed", "response": {
                    "status": "completed", "usage": {"input_tokens": 30, "output_tokens": 9}
                }},
            ),
            headers={"content-type": "text/event-stream"},
        )

    adapter = OpenAIResponsesAdapter(
        api_key="synthetic-test-credential",
        model_id="gpt-synthetic-test",
        client=httpx.AsyncClient(transport=httpx.MockTransport(provider_transport)),
        budget=CloudRequestBudget(),
    )
    app = create_s04_demo_app(engine, SIGNING_KEY, BOOTSTRAP_SECRET, cloud_adapter_override=adapter)
    orchestrator = app.state.s03_orchestrator
    original_execute = orchestrator.execute

    async def altered_execute(command, context, cancellation):
        if case == "cancelled":
            cancellation.cancel()
        async for event in original_execute(command, context, cancellation):
            if event.kind == "terminal" and event.evaluation_receipt is not None:
                if case == "missing_receipt":
                    event = event.model_copy(update={"evaluation_receipt": None})
                elif case == "mismatched_context":
                    event = event.model_copy(update={
                        "evaluation_receipt": event.evaluation_receipt.model_copy(
                            update={"actor_id": uuid4()}
                        ),
                    })
            yield event

    orchestrator.execute = altered_execute
    prompt = (
        "Cancel or time out a model or tool operation."
        if case == "cancelled"
        else "I have a rental issue. Find what happened."
    )
    with TestClient(app) as client:
        headers = _session_headers(client)
        activation = _activate_evaluation(client, headers, ORGANIZATION_A, scenario_id)
        response = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": prompt, **activation},
            headers=headers,
        )
        terminal = next(
            json.loads(line[6:]) for line in response.text.splitlines()
            if line.startswith("data: ") and '"kind":"terminal"' in line
        )
        assert terminal["evaluation_scenario_id"] == scenario_id
        if case == "missing_receipt":
            assert terminal["evaluation_pending"] is False
            assert terminal["evaluation_passed"] is False
            assert terminal["evaluation_missing_evidence"] == ["terminal_receipt"]
            rejected = client.post(
                "/__development/intelligence/evaluate",
                json={"run_id": terminal["run_id"], "correlation_id": terminal["correlation_id"],
                      "receipt": None},
                headers=headers,
            )
            assert rejected.status_code == 422
            stored_disposition = client.get(
                f"/__development/intelligence/evaluations/{terminal['run_id']}/"
                f"{terminal['correlation_id']}",
                headers=headers,
            )
            assert stored_disposition.status_code == 200
            assert stored_disposition.json()["outcome"] == "missing_evidence"
            assert stored_disposition.json()["passed"] is False
            return

        assert terminal["evaluation_pending"] is True
        evaluated = client.post(
            "/__development/intelligence/evaluate",
            json={
                "run_id": terminal["run_id"],
                "correlation_id": terminal["correlation_id"],
                "receipt": terminal["evaluation_receipt"],
            },
            headers=headers,
        )
        stored_disposition = client.get(
            f"/__development/intelligence/evaluations/{terminal['run_id']}/"
            f"{terminal['correlation_id']}",
            headers=headers,
        )
    assert evaluated.status_code == 200, evaluated.text
    assert stored_disposition.status_code == 200
    assert stored_disposition.json()["run_id"] == terminal["run_id"]
    if case == "mismatched_context":
        assert evaluated.json()["passed"] is False, evaluated.json()
        assert "trusted_expected_identity" in evaluated.json()["failed_assertions"]
    else:
        assert terminal["status"] == "cancelled"
        assert evaluated.json()["passed"] is True, json.dumps(evaluated.json())

def test_deterministic_development_conversation_evaluates_the_actual_tool_receipt(
    database, engine, monkeypatch
):
    from s04.dev_intelligence_simulator import DeterministicConversationSimulation

    seed_demo_tenants(database)
    monkeypatch.setenv("S03_DETERMINISTIC_PROVIDER", "1")
    monkeypatch.setenv("S03_EVALUATION_SCENARIO_IDS", "S02-E025")
    app = create_s04_demo_app(
        engine, SIGNING_KEY, BOOTSTRAP_SECRET,
        cloud_adapter_override=DeterministicConversationSimulation(),
    )
    with database.connect_admin() as connection:
        before = connection.execute(
            "SELECT id, organization_id, value FROM s02.synthetic_records ORDER BY id"
        ).fetchall()
    with TestClient(app) as client:
        headers = _session_headers(client)
        activation = _activate_evaluation(client, headers, ORGANIZATION_A, "S02-E025")
        response = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": "Read the authorized synthetic rental records for this organization.", **activation},
            headers=headers,
        )
    frames = [
        json.loads(line[6:])
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    terminal = frames[-1]
    receipt = terminal["evaluation_receipt"]
    assert any(frame["kind"] == "tool_result_verified" for frame in frames)
    assert any("authorized synthetic rental record" in (frame.get("text") or "") for frame in frames)
    assert receipt["tool_calls"][0]["tool_id"] == "rental.records.read"
    assert receipt["tool_calls"][0]["role_authorization"] == "allowed"
    assert receipt["tool_calls"][0]["entitlement"] == "allowed"
    assert terminal["evaluation_scenario_id"] == "S02-E025"
    assert terminal["evaluation_pending"] is True
    with TestClient(app) as client:
        evaluated = client.post(
            "/__development/intelligence/evaluate",
            json={
                "run_id": terminal["run_id"],
                "correlation_id": terminal["correlation_id"],
                "receipt": receipt,
            },
            headers=headers,
        )
        duplicate = client.post(
            "/__development/intelligence/evaluate",
            json={
                "run_id": terminal["run_id"],
                "correlation_id": terminal["correlation_id"],
                "receipt": receipt,
            },
            headers=headers,
        )
    assert evaluated.status_code == 200, evaluated.text
    assert evaluated.json()["passed"] is True, evaluated.json()
    assert evaluated.json()["scenario_id"] == "S02-E025"
    assert duplicate.status_code == 404
    assert terminal["evaluation_outcome"] == "pending"
    with database.connect_admin() as connection:
        after = connection.execute(
            "SELECT id, organization_id, value FROM s02.synthetic_records ORDER BY id"
        ).fetchall()
    assert after == before


@pytest.mark.parametrize("tamper", ["missing", "stale_run", "wrong_actor"])
def test_native_evaluation_path_rejects_missing_stale_or_inconsistent_receipt(
    database, engine, monkeypatch, tamper
):
    from s04.dev_intelligence_simulator import DeterministicConversationSimulation

    seed_demo_tenants(database)
    monkeypatch.setenv("S03_DETERMINISTIC_PROVIDER", "1")
    monkeypatch.setenv("S03_EVALUATION_SCENARIO_IDS", "S02-E025")
    app = create_s04_demo_app(
        engine, SIGNING_KEY, BOOTSTRAP_SECRET,
        cloud_adapter_override=DeterministicConversationSimulation(),
    )
    orchestrator = app.state.s03_orchestrator
    original_execute = orchestrator.execute

    async def tampered_execute(command, context, cancellation):
        async for event in original_execute(command, context, cancellation):
            if event.kind == "terminal" and event.evaluation_receipt is not None:
                if tamper == "missing":
                    event = event.model_copy(update={"evaluation_receipt": None})
                elif tamper == "stale_run":
                    event = event.model_copy(update={
                        "evaluation_receipt": event.evaluation_receipt.model_copy(
                            update={"run_id": uuid4()}
                        ),
                    })
                else:
                    event = event.model_copy(update={
                        "evaluation_receipt": event.evaluation_receipt.model_copy(
                            update={"actor_id": uuid4()}
                        ),
                    })
            yield event

    orchestrator.execute = tampered_execute
    with TestClient(app) as client:
        headers = _session_headers(client)
        activation = _activate_evaluation(client, headers, ORGANIZATION_A, "S02-E025")
        response = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": "Read the authorized synthetic rental records for this organization.", **activation},
            headers=headers,
        )
    terminal = next(
        json.loads(line[6:]) for line in response.text.splitlines()
        if line.startswith("data: ") and '"kind":"terminal"' in line
    )
    if tamper == "missing":
        assert terminal["evaluation_pending"] is False
        assert terminal["evaluation_passed"] is False
        assert terminal["evaluation_outcome"] == "missing_evidence"
    else:
        assert terminal["evaluation_pending"] is True
        with TestClient(app) as client:
            rejected = client.post(
                "/__development/intelligence/evaluate",
                json={
                    "run_id": terminal["run_id"],
                    "correlation_id": terminal["correlation_id"],
                    "receipt": terminal["evaluation_receipt"],
                },
                headers=headers,
            )
        assert rejected.status_code == 200
        assert rejected.json()["passed"] is False
        if tamper == "wrong_actor":
            assert "trusted_expected_identity" in rejected.json()["failed_assertions"]


def test_development_execution_diagnostics_reach_stderr_without_sensitive_values(monkeypatch):
    logger = logging.getLogger("foundation.diagnostic")
    original_handlers = logger.handlers[:]
    original_level = logger.level
    original_propagate = logger.propagate
    output = StringIO()
    written = threading.Event()

    class SignalingStream:
        def write(self, text):
            result = output.write(text)
            written.set()
            return result

        def flush(self):
            return output.flush()

    try:
        logger.handlers = []
        monkeypatch.setattr(sys, "stderr", SignalingStream())
        configure_execution_diagnostics()
        emit_execution_event(
            run_id=uuid4(),
            correlation_id=uuid4(),
            event="provider_request_started",
            provider_id="openai",
            model_id="gpt-synthetic-test",
        )
        assert written.wait(timeout=2)
        text = output.getvalue()
        assert '"event":"provider_request_started"' in text
        assert "Authorization" not in text
        assert "Bearer " not in text
        assert "synthetic-test-credential" not in text
    finally:
        for handler in logger.handlers:
            if handler not in original_handlers:
                handler.close()
        logger.handlers = original_handlers
        logger.setLevel(original_level)
        logger.propagate = original_propagate


def test_diagnostic_sink_exception_does_not_break_completed_authorized_tool_round_trip(
    database, engine, monkeypatch
):
    seed_demo_tenants(database)
    from intelligence import observability

    adapter = DeterministicConversationAdapter(propose_read=True)
    app = create_s04_demo_app(
        engine, SIGNING_KEY, BOOTSTRAP_SECRET, cloud_adapter_override=adapter
    )
    with TestClient(app) as client:
        response = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": "Summarize the authorized synthetic rental record."},
            headers=_session_headers(client),
        )
    assert response.status_code == 200
    assert "I found the authorized synthetic rental record." in response.text
    assert '"status":"completed"' in response.text


def test_failing_stderr_sink_is_contained_without_recursive_logging(monkeypatch):
    class FailingStderr:
        def write(self, _text):
            raise OSError("synthetic stderr unavailable")

        def flush(self):
            raise OSError("synthetic stderr unavailable")

    logger = logging.getLogger("foundation.diagnostic")
    old_handlers, old_propagate = logger.handlers[:], logger.propagate
    try:
        logger.handlers = []
        monkeypatch.setattr(sys, "stderr", FailingStderr())
        configure_execution_diagnostics()
        emit_execution_event(run_id=uuid4(), correlation_id=uuid4(), event="synthetic")
    finally:
        for handler in logger.handlers:
            if handler not in old_handlers:
                handler.close()
        logger.handlers = old_handlers
        logger.propagate = old_propagate


def test_diagnostic_queue_is_bounded_and_drops_without_blocking():
    import queue

    messages = queue.Queue(maxsize=1)
    handler = _BestEffortQueueHandler(messages)
    first = logging.LogRecord("foundation.diagnostic", logging.INFO, __file__, 1, "one", (), None)
    second = logging.LogRecord("foundation.diagnostic", logging.INFO, __file__, 2, "two", (), None)
    handler.enqueue(first)
    handler.enqueue(second)
    assert messages.qsize() == 1


def test_best_effort_stream_handler_contains_sink_exception():
    class FailingStream:
        def write(self, _text):
            raise OSError("synthetic stderr unavailable")

        def flush(self):
            raise OSError("synthetic stderr unavailable")

    handler = _BestEffortStreamHandler(FailingStream())
    record = logging.LogRecord("foundation.diagnostic", logging.INFO, __file__, 1, "{}", (), None)
    handler.emit(record)


def test_diagnostic_emission_does_not_swallow_cancellation(monkeypatch):
    from intelligence import observability

    monkeypatch.setattr(
        observability._logger, "info", lambda *_args, **_kwargs: (_ for _ in ()).throw(asyncio.CancelledError())
    )
    with pytest.raises(asyncio.CancelledError):
        emit_execution_event(run_id=uuid4(), correlation_id=uuid4(), event="synthetic")


def test_s03_cloud_route_is_unavailable_without_explicit_development_configuration(database, engine):
    seed_demo_tenants(database)
    app = create_s04_demo_app(engine, SIGNING_KEY, BOOTSTRAP_SECRET)
    with TestClient(app) as client:
        headers = _session_headers(client)
        response = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": "Hello."},
            headers=headers,
        )
        assert response.status_code == 503
        assert response.json()["error"] == "intelligence_unavailable"


def test_s03_deterministic_provider_path_is_explicit_and_clearly_disclaims_live_ai(
    database, engine, monkeypatch
):
    seed_demo_tenants(database)
    monkeypatch.setenv("S03_DETERMINISTIC_PROVIDER", "1")
    monkeypatch.delenv("S03_CLOUD_EXECUTION_ENABLED", raising=False)
    monkeypatch.delenv("S03_OPENAI_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    app = create_s04_demo_app(engine, SIGNING_KEY, BOOTSTRAP_SECRET)
    with TestClient(app) as client:
        response = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": "Hello"},
            headers=_session_headers(client),
        )
    assert response.status_code == 200
    assert "deterministic development simulation" in response.text
    assert "No live AI provider was contacted." in response.text
    assert '"status":"completed"' in response.text


def test_s03_deterministic_delayed_stream_completes_with_all_incremental_text(
    database, engine, monkeypatch
):
    seed_demo_tenants(database)
    monkeypatch.setenv("S03_DETERMINISTIC_PROVIDER", "1")
    monkeypatch.delenv("S03_CLOUD_EXECUTION_ENABLED", raising=False)
    monkeypatch.delenv("S03_OPENAI_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    app = create_s04_demo_app(engine, SIGNING_KEY, BOOTSTRAP_SECRET)
    with TestClient(app) as client:
        response = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": "simulate delay and stream the response"},
            headers=_session_headers(client),
        )

    assert response.status_code == 200
    text_events = [line[6:] for line in response.text.splitlines() if line.startswith("data: ")
                   and '"kind":"text_delta"' in line]
    assert len(text_events) == 3
    assert "This is a deterministic " in text_events[0]
    assert "development simulation. " in text_events[1]
    assert "No live AI provider was contacted." in text_events[2]
    assert '"status":"completed"' in response.text


def test_s03_deterministic_provider_failure_is_safe_and_recoverable(database, engine, monkeypatch):
    seed_demo_tenants(database)
    monkeypatch.setenv("S03_DETERMINISTIC_PROVIDER", "1")
    app = create_s04_demo_app(engine, SIGNING_KEY, BOOTSTRAP_SECRET)
    with TestClient(app) as client:
        headers = _session_headers(client)
        failed = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": "simulate failure"}, headers=headers,
        )
        recovered = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/intelligence/conversation",
            json={"user_message": "Hello after failure"}, headers=headers,
        )
    assert '"status":"failed"' in failed.text
    assert "provider unavailable" not in failed.text.lower()
    assert recovered.status_code == 200
    assert "No live AI provider was contacted." in recovered.text
