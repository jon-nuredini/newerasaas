"""S03 authorization and entitlement checks against restricted PostgreSQL roles."""
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import make_url

from s02.database import create_application_engine
from s02_test_auth.app import create_test_app
from s02_test_auth.entitlements import EntitlementDecision, MockEntitlementEvaluator
from tests.conftest import ACTOR_A, ACTOR_B, ORG_A, ORG_B, RECORD_A, RECORD_B


ACTOR_DENIED = UUID(int=103)


def url(org, record=None):
    base = f"/v1/organizations/{org}/records"
    return base if record is None else f"{base}/{record}"


def auth(identity, actor=ACTOR_A):
    return {"Authorization": "Bearer " + identity.issue(actor)}


@pytest.fixture
def s03_app(database_factory, identity):
    with database_factory() as db:
        db.migrate()
        db.seed()
        with db.connect_admin() as admin:
            admin.execute("INSERT INTO s02.actors VALUES (%s,true)", (ACTOR_DENIED,))
            admin.execute("INSERT INTO s02.memberships VALUES (%s,%s,'denied',true)", (ORG_A, ACTOR_DENIED))
        engine = create_application_engine(db.application, pool_size=1, max_overflow=0)
        decisions = {(ORG_A, "synthetic_records"): EntitlementDecision.ALLOW,
                     (ORG_B, "synthetic_records"): EntitlementDecision.ALLOW}
        entitlements = MockEntitlementEvaluator(decisions)
        client = TestClient(create_test_app(engine, identity, entitlements))
        try:
            yield client, db, entitlements, engine
        finally:
            engine.dispose()


def test_s03_owner_and_employee_authorized_reads_and_create(s03_app, identity):
    client, db, _, _ = s03_app
    assert client.get(url(ORG_A), headers=auth(identity)).json() == {
        "records": [{"id": str(RECORD_A), "value": "A"}]
    }
    assert client.get(url(ORG_B, RECORD_B), headers=auth(identity, ACTOR_B)).json() == {
        "id": str(RECORD_B), "value": "B"
    }
    first = client.post(url(ORG_A), headers=auth(identity), json={"value": "created"})
    second = client.post(url(ORG_A), headers=auth(identity), json={"value": "created again"})
    assert first.status_code == second.status_code == 201
    first_id, second_id = UUID(first.json()["id"]), UUID(second.json()["id"])
    assert first_id != second_id
    assert {first_id, second_id}.isdisjoint({RECORD_A, RECORD_B})
    assert first.json() == {"id": str(first_id), "value": "created"}
    assert second.json() == {"id": str(second_id), "value": "created again"}
    with db.connect_admin() as admin:
        assert dict(admin.execute("SELECT id,value FROM s02.synthetic_records "
                                  "WHERE id IN (%s,%s)", (first_id, second_id)).fetchall()) == {
            first_id: "created", second_id: "created again"
        }
        assert admin.execute("SELECT count(*) FROM s02.synthetic_records "
                             "WHERE id IN (%s,%s) AND organization_id=%s",
                             (first_id, second_id, ORG_A)).fetchone()[0] == 2


def test_s03_role_permissions_and_unknown_permission_default_deny(s03_app, identity):
    client, db, _, _ = s03_app
    employee_create = client.post(url(ORG_B), headers=auth(identity, ACTOR_B),
                                  json={"value": "denied"})
    denied_read = client.get(url(ORG_A), headers=auth(identity, ACTOR_DENIED))
    assert employee_create.status_code == 403
    assert employee_create.json().keys() == {"error", "correlation_id"}
    assert denied_read.status_code == 403
    from s02.permissions import role_allows
    assert not role_allows("owner", "records.delete")
    assert not role_allows("unknown-role", "records.read")
    with db.connect_admin() as admin:
        assert admin.execute("SELECT count(*) FROM s02.synthetic_records").fetchone()[0] == 2


@pytest.mark.parametrize("decision", [EntitlementDecision.DENY, EntitlementDecision.UNKNOWN])
def test_s03_denied_or_unknown_entitlement_prevents_read_and_write(s03_app, identity, decision):
    client, db, entitlements, _ = s03_app
    entitlements.set_decision(ORG_A, "synthetic_records", decision)
    assert client.get(url(ORG_A), headers=auth(identity)).status_code == 403
    response = client.post(url(ORG_A), headers=auth(identity), json={"value": "denied"})
    assert response.status_code == 403
    with db.connect_admin() as admin:
        assert dict(admin.execute("SELECT id,value FROM s02.synthetic_records").fetchall()) == {
            RECORD_A: "A", RECORD_B: "B"
        }


def test_s03_foreign_ids_and_client_tenant_tampering_are_denied(s03_app, identity):
    client, db, _, _ = s03_app
    assert client.get(url(ORG_A, RECORD_B), headers=auth(identity)).status_code == 404
    assert client.get(url(ORG_B, RECORD_B), headers=auth(identity)).status_code == 404
    response = client.post(url(ORG_A), headers=auth(identity),
                           json={"organization_id": str(ORG_B), "value": "tampered"})
    assert response.status_code == 422
    assert "organization_id" not in response.text
    with db.connect_admin() as admin:
        assert admin.execute("SELECT count(*) FROM s02.synthetic_records").fetchone()[0] == 2


def test_s03_authentication_and_validation_errors_are_safe(s03_app, identity):
    client, _, _, _ = s03_app
    unauthenticated = client.get(url(ORG_A))
    invalid = client.post(url(ORG_A), headers=auth(identity), json={"value": ""})
    assert unauthenticated.status_code == 401
    assert unauthenticated.json().keys() == {"error", "correlation_id"}
    assert invalid.status_code == 422
    assert invalid.json().keys() == {"error", "correlation_id"}
    assert "private" not in invalid.text


def test_s03_missing_entitlement_provider_defaults_to_unknown_and_denies(s03_app, identity):
    _, _, _, engine = s03_app
    client = TestClient(create_test_app(engine, identity))
    response = client.get(url(ORG_A), headers=auth(identity))
    assert response.status_code == 403
    assert response.json()["error"] == "forbidden"


def test_s03_entitlement_provider_failure_denies_without_leaking_details(s03_app, identity):
    client, db, entitlements, _ = s03_app

    def fail(organization_id, capability):
        raise RuntimeError("sensitive entitlement backend detail")

    entitlements.on_evaluate = fail
    response = client.post(url(ORG_A), headers=auth(identity), json={"value": "denied"})
    assert response.status_code == 403
    assert "sensitive entitlement backend detail" not in response.text
    with db.connect_admin() as admin:
        assert admin.execute("SELECT count(*) FROM s02.synthetic_records").fetchone()[0] == 2


def test_s03_database_failure_returns_safe_creation_error(s03_app, identity):
    _, db, entitlements, _ = s03_app
    invalid_dsn = make_url(db.application).set(password=uuid4().hex)
    unavailable_engine = create_application_engine(invalid_dsn)
    try:
        client = TestClient(create_test_app(unavailable_engine, identity, entitlements))
        response = client.post(url(ORG_A), headers=auth(identity), json={"value": "not persisted"})
        assert response.status_code == 503
        assert response.json()["error"] == "service_unavailable"
        assert response.json().keys() == {"error", "correlation_id"}
        assert "postgresql" not in response.text
        assert "not persisted" not in response.text
    finally:
        unavailable_engine.dispose()
    with db.connect_admin() as admin:
        assert admin.execute("SELECT count(*) FROM s02.synthetic_records").fetchone()[0] == 2


def test_s03_revocation_committed_during_request_is_rechecked_at_execution(s03_app, identity):
    client, db, entitlements, _ = s03_app
    changed = False

    def revoke_during_initial_check(organization_id, capability):
        nonlocal changed
        if not changed:
            changed = True
            with db.connect_admin() as admin:
                admin.execute("UPDATE s02.memberships SET active=false WHERE organization_id=%s AND actor_id=%s",
                              (ORG_A, ACTOR_A))
        return EntitlementDecision.ALLOW

    entitlements.on_evaluate = revoke_during_initial_check
    response = client.post(url(ORG_A), headers=auth(identity), json={"value": "revoked"})
    assert response.status_code == 404
    with db.connect_admin() as admin:
        assert admin.execute("SELECT count(*) FROM s02.synthetic_records").fetchone()[0] == 2


def test_s03_revoked_membership_denies_subsequent_request(s03_app, identity):
    client, db, _, _ = s03_app
    assert client.get(url(ORG_A), headers=auth(identity)).status_code == 200
    with db.connect_admin() as admin:
        admin.execute("UPDATE s02.memberships SET active=false WHERE organization_id=%s AND actor_id=%s",
                      (ORG_A, ACTOR_A))
    assert client.get(url(ORG_A), headers=auth(identity)).status_code == 404


def test_s03_01_client_supplied_ids_reject_uniformly_without_database_effects(s03_app, identity):
    client, db, _, engine = s03_app
    fresh_id = uuid4()
    supplied_identifier_fields = [
        {"id": str(RECORD_B)},
        {"id": str(RECORD_A)},
        {"id": str(fresh_id)},
        {"id": "malformed"},
        {"record_id": str(uuid4())},
        {"resource_id": str(uuid4())},
    ]
    statements = []

    def capture_statement(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", capture_statement)
    try:
        responses = [client.post(url(ORG_A), headers=auth(identity),
                                 json=fields | {"value": "must not be created"})
                     for fields in supplied_identifier_fields]
    finally:
        event.remove(engine, "before_cursor_execute", capture_statement)

    assert [response.status_code for response in responses] == [422] * len(supplied_identifier_fields)
    assert [response.json()["error"] for response in responses] == [
        "invalid_request"
    ] * len(supplied_identifier_fields)
    assert all(response.json().keys() == {"error", "correlation_id"} for response in responses)
    assert statements == []
    with db.connect_admin() as admin:
        assert dict(admin.execute("SELECT id,value FROM s02.synthetic_records").fetchall()) == {
            RECORD_A: "A", RECORD_B: "B"
        }
