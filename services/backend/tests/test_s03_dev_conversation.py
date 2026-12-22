"""Development-only conversation route checks without provider network access."""

from collections.abc import AsyncIterator
from uuid import uuid4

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
from s04.dev_app import create_s04_demo_app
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
    with database.connect_admin() as connection:
        after = connection.execute(
            "SELECT id, organization_id, value FROM s02.synthetic_records ORDER BY id"
        ).fetchall()
    assert after == before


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
