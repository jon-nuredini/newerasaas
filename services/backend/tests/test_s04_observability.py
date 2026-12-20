"""S04 correlation, structured audit, redaction, and safe error behavior."""

import json
import logging
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from s02.database import create_application_engine
from s02_test_auth.app import create_test_app
from s02_test_auth.entitlements import EntitlementDecision, MockEntitlementEvaluator
from tests.conftest import ACTOR_A, ACTOR_B, ORG_A, ORG_B, RECORD_A, RECORD_B


AUDIT_LOGGER = "foundation.security.audit"
DIAGNOSTIC_LOGGER = "foundation.diagnostic"


def auth(identity, actor=ACTOR_A):
    return {"Authorization": "Bearer " + identity.issue(actor)}


def url(organization_id, record_id=None):
    base = f"/v1/organizations/{organization_id}/records"
    return base if record_id is None else f"{base}/{record_id}"


@pytest.fixture
def s04_app(database_factory, identity):
    with database_factory() as db:
        db.migrate()
        db.seed()
        engine = create_application_engine(db.application, pool_size=1, max_overflow=0)
        entitlements = MockEntitlementEvaluator(
            {
                (ORG_A, "synthetic_records"): EntitlementDecision.ALLOW,
                (ORG_B, "synthetic_records"): EntitlementDecision.ALLOW,
            }
        )
        client = TestClient(create_test_app(engine, identity, entitlements))
        try:
            yield client, db, entitlements, engine
        finally:
            engine.dispose()


def parsed_events(caplog, logger_name):
    events = []
    for line in caplog.text.splitlines():
        if logger_name not in line:
            continue
        payload_start = line.find("{")
        if payload_start < 0:
            continue
        try:
            events.append(json.loads(line[payload_start:]))
        except json.JSONDecodeError:
            continue
    return events


def response_correlation(response):
    value = response.headers["x-request-id"]
    assert UUID(value)
    if "correlation_id" in response.json():
        assert response.json()["correlation_id"] == value
    return value


def test_s04_authorized_tenant_reads_and_create_share_server_correlation_and_audit(
    s04_app, identity, caplog
):
    client, db, _, _ = s04_app
    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)

    context_a = client.get(f"/v1/organizations/{ORG_A}/context", headers=auth(identity, ACTOR_A))
    records_a = client.get(url(ORG_A), headers=auth(identity, ACTOR_A))
    records_b = client.get(url(ORG_B), headers=auth(identity, ACTOR_B))
    created = client.post(url(ORG_A), headers=auth(identity, ACTOR_A), json={"value": "s04-created"})

    assert [response.status_code for response in (context_a, records_a, records_b, created)] == [200, 200, 200, 201]
    assert context_a.json() == {"actor_id": str(ACTOR_A), "organization_id": str(ORG_A), "role": "owner"}
    assert [row["value"] for row in records_a.json()["records"]] == ["A"]
    assert [row["value"] for row in records_b.json()["records"]] == ["B"]
    created_id = UUID(created.json()["id"])
    assert created.json()["value"] == "s04-created"

    correlations = {
        response_correlation(response)
        for response in (context_a, records_a, records_b, created)
    }
    assert len(correlations) == 4
    events = [event for event in parsed_events(caplog, AUDIT_LOGGER) if event["correlation_id"] in correlations]
    assert {(event["action"], event["outcome"]) for event in events} == {
        ("organization.context", "allowed"),
        ("records.list", "allowed"),
        ("records.create", "allowed"),
    }
    assert all(event["schema_version"] == 1 and UUID(event["event_id"]) for event in events)
    assert all(event["occurred_at"].endswith("+00:00") for event in events)
    assert any(event["actor_id"] == str(ACTOR_A) and event["organization_id"] == str(ORG_A)
               and event["action"] == "records.create" for event in events)
    assert any(event["actor_id"] == str(ACTOR_B) and event["organization_id"] == str(ORG_B)
               and event["action"] == "records.list" for event in events)
    with db.connect_admin() as admin:
        assert admin.execute(
            "SELECT organization_id,value FROM s02.synthetic_records WHERE id=%s", (created_id,)
        ).fetchone() == (ORG_A, "s04-created")
        assert admin.execute("SELECT count(*) FROM s02.synthetic_records").fetchone()[0] == 3


def test_s04_foreign_and_entitlement_denials_are_correlated_and_leave_state_unchanged(
    s04_app, identity, caplog
):
    client, db, entitlements, _ = s04_app
    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    entitlements.set_decision(ORG_A, "synthetic_records", EntitlementDecision.DENY)
    entitlement_denial = client.post(
        url(ORG_A), headers=auth(identity, ACTOR_A), json={"value": "must-not-persist"}
    )
    entitlements.set_decision(ORG_A, "synthetic_records", EntitlementDecision.ALLOW)
    foreign_read = client.get(url(ORG_A, RECORD_B), headers=auth(identity, ACTOR_A))

    assert entitlement_denial.status_code == 403
    assert foreign_read.status_code == 404
    entitlement_id = response_correlation(entitlement_denial)
    foreign_id = response_correlation(foreign_read)
    events = parsed_events(caplog, AUDIT_LOGGER)
    denied = [event for event in events if event["correlation_id"] in {entitlement_id, foreign_id}]
    assert {(event["correlation_id"], event["outcome"], event["reason"]) for event in denied} == {
        (entitlement_id, "denied", "forbidden"),
        (foreign_id, "denied", "not_found"),
    }
    by_correlation = {event["correlation_id"]: event for event in denied}
    assert by_correlation[entitlement_id]["organization_id"] is None
    assert by_correlation[foreign_id]["organization_id"] == str(ORG_A)
    assert by_correlation[foreign_id]["organization_id"] != str(ORG_B)
    with db.connect_admin() as admin:
        assert dict(admin.execute("SELECT id,value FROM s02.synthetic_records").fetchall()) == {
            RECORD_A: "A",
            RECORD_B: "B",
        }


def test_s04_untrusted_request_id_is_replaced_and_seeded_secret_is_not_emitted(s04_app):
    client, _, _, _ = s04_app
    audit_logger = logging.getLogger(AUDIT_LOGGER)
    prior_level = audit_logger.level
    records = []

    class Capture(logging.Handler):
        def emit(self, record):
            records.append(record.getMessage())

    capture = Capture()
    audit_logger.setLevel(logging.INFO)
    audit_logger.addHandler(capture)
    seeded_secret = "S04-SEEDED-SECRET-7f81ca7c"
    try:
        response = client.get(
            url(ORG_A),
            headers={
                "Authorization": f"Bearer {seeded_secret}",
                "X-Request-ID": seeded_secret,
            },
        )
    finally:
        audit_logger.removeHandler(capture)
        audit_logger.setLevel(prior_level)

    correlation = response_correlation(response)
    assert correlation != seeded_secret
    assert response.status_code == 401
    assert seeded_secret not in response.text
    assert response.json()["error"] == "unauthenticated"
    assert seeded_secret not in "\n".join(records)
    events = [json.loads(record) for record in records]
    assert any(
        event["correlation_id"] == correlation
        and event["action"] == "records.list"
        and event["reason"] == "unauthenticated"
        for event in events
    ), f"response correlation {correlation}; audit events {events}"


def test_s04_database_diagnostics_keep_safe_context_without_connection_secret(
    s04_app, identity, caplog
):
    _, db, entitlements, _ = s04_app
    secret = "S04-SEEDED-SECRET-3ce4a9d1"
    invalid_dsn = make_url(db.application).set(password=secret)
    unavailable_engine = create_application_engine(invalid_dsn)
    caplog.set_level(logging.INFO, logger=AUDIT_LOGGER)
    caplog.set_level(logging.ERROR, logger=DIAGNOSTIC_LOGGER)
    try:
        client = TestClient(create_test_app(unavailable_engine, identity, entitlements))
        response = client.post(url(ORG_A), headers=auth(identity), json={"value": "not-persisted"})
    finally:
        unavailable_engine.dispose()

    correlation = response_correlation(response)
    assert response.status_code == 503
    assert response.json()["error"] == "service_unavailable"
    assert secret not in response.text
    assert secret not in caplog.text
    diagnostics = parsed_events(caplog, DIAGNOSTIC_LOGGER)
    assert any(
        event["correlation_id"] == correlation
        and event["component"] == "s02.records"
        and event["error_code"] == "database_failure"
        and event["exception_type"]
        for event in diagnostics
    )
    assert any("s02.records" in record.getMessage() and "database_failure" in record.getMessage()
               for record in caplog.records if record.name == DIAGNOSTIC_LOGGER)


def test_s04_unexpected_framework_error_is_safe_and_correlated(s04_app, identity, caplog):
    _, _, _, engine = s04_app
    seeded_secret = "S04-SEEDED-SECRET-e422c3af"
    app = create_test_app(engine, identity)

    @app.get("/__test/unexpected")
    def fail_with_sensitive_detail():
        raise RuntimeError(f"password={seeded_secret}")

    caplog.set_level(logging.ERROR, logger=DIAGNOSTIC_LOGGER)
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/__test/unexpected", headers={"X-Request-ID": seeded_secret})

    correlation = response_correlation(response)
    assert response.status_code == 500
    assert response.json() == {"error": "internal_error", "correlation_id": correlation}
    assert seeded_secret not in response.text
    assert seeded_secret not in caplog.text
    assert any(
        event["correlation_id"] == correlation
        and event["error_code"] == "unexpected_failure"
        and event["exception_type"] == "RuntimeError"
        for event in parsed_events(caplog, DIAGNOSTIC_LOGGER)
    )
