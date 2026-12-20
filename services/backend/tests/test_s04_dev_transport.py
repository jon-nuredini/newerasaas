"""Real PostgreSQL checks for the opt-in S04 desktop demonstration composition."""
from uuid import UUID

from fastapi.testclient import TestClient

from s04.demo_data import DEMO_ACTOR, ORGANIZATION_A, ORGANIZATION_B, RECORD_A, RECORD_B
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
            "INSERT INTO s02.organizations (id, active) VALUES (%s, true), (%s, true) "
            "ON CONFLICT (id) DO NOTHING", (ORGANIZATION_A, ORGANIZATION_B),
        )
        connection.execute(
            "INSERT INTO s02.memberships (organization_id, actor_id, role, active) "
            "VALUES (%s, %s, 'owner', true), (%s, %s, 'owner', true) "
            "ON CONFLICT (organization_id, actor_id) DO NOTHING",
            (ORGANIZATION_A, DEMO_ACTOR, ORGANIZATION_B, DEMO_ACTOR),
        )
        connection.execute(
            "INSERT INTO s02.synthetic_records (id, organization_id, value) "
            "VALUES (%s, %s, 'Planning notes for the synthetic workspace'), "
            "(%s, %s, 'Maintenance task for the synthetic workspace') "
            "ON CONFLICT (id) DO NOTHING",
            (RECORD_A, ORGANIZATION_A, RECORD_B, ORGANIZATION_B),
        )


def record_state(database):
    with database.connect_admin() as connection:
        return connection.execute(
            "SELECT id, organization_id, value FROM s02.synthetic_records ORDER BY id"
        ).fetchall()


def authorized_client(engine):
    app = create_s04_demo_app(engine, SIGNING_KEY, BOOTSTRAP_SECRET)
    client = TestClient(app)
    response = client.post(
        "/__development/session",
        json={},
        headers={"X-S04-Dev-Bootstrap": BOOTSTRAP_SECRET},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert len(token) < 4096
    return client, {"Authorization": f"Bearer {token}"}


def test_s04_native_session_bootstrap_is_fixed_and_credentials_are_not_logged(
    database, engine, caplog
):
    seed_demo_tenants(database)
    app = create_s04_demo_app(engine, SIGNING_KEY, BOOTSTRAP_SECRET)
    with TestClient(app) as client:
        missing = client.post("/__development/session", json={})
        wrong_secret = client.post(
            "/__development/session",
            json={},
            headers={"X-S04-Dev-Bootstrap": "wrong-synthetic-bootstrap-secret"},
        )
        forged_actor = client.post(
            "/__development/session",
            json={"actor_id": str(UUID(int=9999))},
            headers={"X-S04-Dev-Bootstrap": BOOTSTRAP_SECRET},
        )
        issued = client.post(
            "/__development/session", json={},
            headers={"X-S04-Dev-Bootstrap": BOOTSTRAP_SECRET},
        )
        assert missing.status_code == 401
        assert wrong_secret.status_code == 401
        assert wrong_secret.json()["error"] == "unauthenticated"
        assert forged_actor.status_code == 422
        assert issued.status_code == 200
        body = issued.json()
        assert body["expires_in"] == 600
        assert app.state.s04_demo_identity.verify(body["access_token"]) == DEMO_ACTOR
        assert BOOTSTRAP_SECRET not in caplog.text
        assert body["access_token"] not in caplog.text


def test_s04_native_workspace_reads_and_creates_with_real_tenant_state(database, engine):
    seed_demo_tenants(database)
    client, headers = authorized_client(engine)
    with client:
        context_a = client.get(f"/v1/organizations/{ORGANIZATION_A}/context", headers=headers)
        context_b = client.get(f"/v1/organizations/{ORGANIZATION_B}/context", headers=headers)
        records_a = client.get(f"/v1/organizations/{ORGANIZATION_A}/records", headers=headers)
        records_b = client.get(f"/v1/organizations/{ORGANIZATION_B}/records", headers=headers)
        before = record_state(database)

        assert context_a.status_code == context_b.status_code == 200
        assert context_a.json() == {
            "actor_id": str(DEMO_ACTOR), "organization_id": str(ORGANIZATION_A), "role": "owner"
        }
        assert context_b.json()["organization_id"] == str(ORGANIZATION_B)
        assert {row["id"] for row in records_a.json()["records"]} == {str(RECORD_A)}
        assert {row["id"] for row in records_b.json()["records"]} == {str(RECORD_B)}

        created = client.post(
            f"/v1/organizations/{ORGANIZATION_A}/records",
            json={"value": "A record created through the protected operation"},
            headers=headers,
        )
        assert created.status_code == 201
        created_id = UUID(created.json()["id"])
        assert created_id not in {RECORD_A, RECORD_B}
        after_create = record_state(database)
        persisted = [row for row in after_create if row[0] == created_id]
        assert persisted == [(
            created_id, ORGANIZATION_A, "A record created through the protected operation"
        )]
        assert len(after_create) == len(before) + 1

        created_b = client.post(
            f"/v1/organizations/{ORGANIZATION_B}/records",
            json={"value": "A record created in the second protected workspace"},
            headers=headers,
        )
        assert created_b.status_code == 201
        created_b_id = UUID(created_b.json()["id"])
        assert (created_b_id, ORGANIZATION_B,
                "A record created in the second protected workspace") in record_state(database)


def test_s04_foreign_record_and_separate_entitlement_denials_leave_state_unchanged(
    database, engine
):
    seed_demo_tenants(database)
    client, headers = authorized_client(engine)
    with client:
        before = record_state(database)
        foreign_record = client.get(
            f"/v1/organizations/{ORGANIZATION_A}/records/{RECORD_B}", headers=headers
        )
        entitlement = client.get(
            f"/v1/organizations/{ORGANIZATION_A}/development/entitlements/forecasting",
            headers=headers,
        )
        assert foreign_record.status_code == 404
        assert entitlement.status_code == 403
        assert UUID(entitlement.json()["correlation_id"])
        assert record_state(database) == before
