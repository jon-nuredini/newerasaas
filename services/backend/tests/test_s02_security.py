"""S02-01 through S02-05: real PostgreSQL authority and isolation assertions."""
import time
import secrets
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from s02.authorization import resolve_context
from s02.database import create_application_engine, request_transaction, set_context
from s02_test_auth.app import create_test_app
from s02_test_auth.identity import AUDIENCE, ISSUER
from tests.conftest import ACTOR_A, ACTOR_B, ORG_A, ORG_B, RECORD_A, RECORD_B


def route(org):
    return f"/v1/organizations/{org}/context"


def bearer(token):
    return {"Authorization": "Bearer " + token}


def test_s02_01_signed_identity_and_rejections(engine, identity, database):
    client = TestClient(create_test_app(engine, identity))
    valid = identity.issue(ACTOR_A)
    with database.connect_admin() as admin:
        role = admin.execute("SELECT role FROM s02.memberships WHERE actor_id=%s AND organization_id=%s",
                             (ACTOR_A, ORG_A)).fetchone()[0]
    response = client.get(route(ORG_A), headers=bearer(valid))
    assert response.status_code == 200
    assert response.json() == {"actor_id": str(ACTOR_A), "organization_id": str(ORG_A), "role": role}
    now = int(time.time())
    key = secrets.token_bytes(48)
    from s02_test_auth.identity import TestIdentity
    verifier = TestIdentity(key)
    claims = {"sub": str(ACTOR_A), "iss": ISSUER, "aud": AUDIENCE, "iat": now,
              "nbf": now, "exp": now + 600, "jti": str(uuid4())}
    client = TestClient(create_test_app(engine, verifier))
    assert client.get(route(ORG_A), headers=bearer(verifier.issue(ACTOR_A))).status_code == 200
    variants = [
        {"iss": "wrong"}, {"aud": "wrong"}, {"exp": now + 601},
        {"exp": now - 1, "iat": now - 10, "nbf": now - 10},
        {"nbf": now + 120}, {"iat": now + 120, "nbf": now + 120},
        {"iat": now - 5, "nbf": now - 6}, {"sub": "invalid"}, {"jti": "bad"},
        {"exp": str(now + 10)},
    ]
    tokens = [jwt.encode(claims | change, key, algorithm="HS256") for change in variants]
    for name in claims:
        tokens.append(jwt.encode({k: v for k, v in claims.items() if k != name}, key, algorithm="HS256"))
    tokens.extend(["malformed", "x" * 4097, jwt.encode(claims, secrets.token_bytes(32), algorithm="HS256"),
                   jwt.encode(claims, key, algorithm="HS384"), jwt.encode(claims, "", algorithm="none")])
    assert client.get(route(ORG_A)).status_code == 401
    for token in tokens:
        assert client.get(route(ORG_A), headers=bearer(token)).status_code == 401
    assert client.get(route(ORG_A), headers=bearer(verifier.issue(UUID(int=999)))).status_code == 404


def test_s02_02_membership_lifecycle(engine, identity, database):
    client = TestClient(create_test_app(engine, identity))
    token = identity.issue(ACTOR_A)
    assert client.get(route(ORG_A), headers=bearer(token)).status_code == 200
    assert client.get(route(ORG_B), headers=bearer(token) | {"X-Actor-ID": str(ACTOR_B)}).status_code == 404
    try:
        with database.connect_admin() as admin:
            admin.execute("UPDATE s02.memberships SET active=false WHERE actor_id=%s AND organization_id=%s",
                          (ACTOR_A, ORG_A))
        assert client.get(route(ORG_A), headers=bearer(token)).status_code == 404
        with database.connect_admin() as admin:
            admin.execute("UPDATE s02.memberships SET active=true WHERE actor_id=%s AND organization_id=%s",
                          (ACTOR_A, ORG_A))
            admin.execute("UPDATE s02.actors SET active=false WHERE id=%s", (ACTOR_A,))
        assert client.get(route(ORG_A), headers=bearer(token)).status_code == 404
        with database.connect_admin() as admin:
            admin.execute("UPDATE s02.actors SET active=true WHERE id=%s", (ACTOR_A,))
            admin.execute("UPDATE s02.organizations SET active=false WHERE id=%s", (ORG_A,))
        assert client.get(route(ORG_A), headers=bearer(token)).status_code == 404
    finally:
        with database.connect_admin() as admin:
            admin.execute("UPDATE s02.actors SET active=true WHERE id=%s", (ACTOR_A,))
            admin.execute("UPDATE s02.organizations SET active=true WHERE id=%s", (ORG_A,))
            admin.execute("UPDATE s02.memberships SET active=true WHERE actor_id=%s AND organization_id=%s",
                          (ACTOR_A, ORG_A))


def test_s02_03_tenant_reads_writes_and_state(engine, database):
    written = uuid4()
    with request_transaction(engine) as connection:
        assert resolve_context(connection, ACTOR_A, ORG_A).role == "owner"
        assert connection.execute(text("SELECT id FROM s02.synthetic_records")).scalars().all() == [RECORD_A]
        connection.execute(text("INSERT INTO s02.synthetic_records VALUES (:id,:org,'created')"),
                           {"id": written, "org": ORG_A})
    with request_transaction(engine) as connection:
        assert resolve_context(connection, ACTOR_B, ORG_B).role == "employee"
        assert connection.execute(text("SELECT id FROM s02.synthetic_records")).scalars().all() == [RECORD_B]
        assert connection.execute(text("UPDATE s02.synthetic_records SET value='bad' WHERE id=:id"),
                                  {"id": RECORD_A}).rowcount == 0
    with pytest.raises(DBAPIError):
        with request_transaction(engine) as connection:
            resolve_context(connection, ACTOR_A, ORG_A)
            connection.execute(text("INSERT INTO s02.synthetic_records VALUES (:id,:org,'bad')"),
                               {"id": uuid4(), "org": ORG_B})
    with pytest.raises(DBAPIError):
        with request_transaction(engine) as connection:
            resolve_context(connection, ACTOR_A, ORG_A)
            connection.execute(text("INSERT INTO s02.synthetic_links VALUES (:id,:org,:record)"),
                               {"id": uuid4(), "org": ORG_A, "record": RECORD_B})
    for actor, org in [(None, None), (ACTOR_A, ORG_B), (ACTOR_A, None), (None, ORG_A)]:
        with request_transaction(engine) as connection:
            set_context(connection, actor, org)
            assert connection.execute(text("SELECT id FROM s02.synthetic_records")).all() == []
    with pytest.raises(DBAPIError):
        with request_transaction(engine) as connection:
            connection.execute(text("SELECT set_config('app.actor_id','invalid',true)"))
            connection.execute(text("SELECT id FROM s02.synthetic_records")).all()
    with pytest.raises(DBAPIError):
        with request_transaction(engine) as connection:
            connection.execute(text("INSERT INTO s02.synthetic_records VALUES (:id,:org,'bad')"),
                               {"id": uuid4(), "org": ORG_A})
    with database.connect_admin() as admin:
        rows = dict(admin.execute("SELECT id,value FROM s02.synthetic_records").fetchall())
        assert rows == {RECORD_A: "A", RECORD_B: "B", written: "created"}


def test_s02_04_privileges_and_ownership(engine, database):
    with database.connect_admin() as admin:
        attrs = admin.execute("SELECT rolsuper,rolcreaterole,rolcreatedb,rolreplication,rolbypassrls,rolinherit "
                              "FROM pg_roles WHERE rolname='s02_app'").fetchone()
        assert attrs == (False,) * 6
        rows = admin.execute("SELECT c.relname,c.relrowsecurity,c.relforcerowsecurity,"
                             "pg_get_userbyid(c.relowner) FROM pg_class c JOIN pg_namespace n "
                             "ON n.oid=c.relnamespace WHERE n.nspname='s02' AND c.relkind='r' "
                             "AND c.relname <> 'alembic_version'").fetchall()
        assert len(rows) == 5 and all(row[1:] == (True, True, "s02_migrator") for row in rows)
        assert not admin.execute("SELECT pg_has_role('s02_app','s02_migrator','MEMBER')").fetchone()[0]
    for statement in ("CREATE TABLE s02.forbidden (id int)", "SET ROLE s02_migrator",
                      "ALTER TABLE s02.synthetic_records DISABLE ROW LEVEL SECURITY",
                      "TRUNCATE s02.synthetic_records", "UPDATE s02.memberships SET active=false"):
        with pytest.raises(DBAPIError):
            with request_transaction(engine) as connection:
                connection.execute(text(statement))


def test_s02_05_pool_reset_and_cancellation(engine, database):
    with engine.connect() as connection:
        pid = connection.execute(text("SELECT pg_backend_pid()")).scalar_one()
        connection.execute(text("SELECT set_config('app.actor_id',:a,false), "
                                "set_config('app.organization_id',:o,false)"),
                           {"a": str(ACTOR_A), "o": str(ORG_A)})
        connection.commit()
    with engine.connect() as connection:
        assert connection.execute(text("SELECT pg_backend_pid()")).scalar_one() == pid
        assert connection.execute(text("SELECT nullif(current_setting('app.actor_id',true),''), "
                                       "nullif(current_setting('app.organization_id',true),'')")).one() == (None, None)
        assert connection.execute(text("SELECT id FROM s02.synthetic_records")).all() == []
    with pytest.raises(ValueError):
        with request_transaction(engine) as connection:
            resolve_context(connection, ACTOR_A, ORG_A)
            raise ValueError("rollback")
    with pytest.raises(DBAPIError):
        with request_transaction(engine) as connection:
            connection.execute(text("SET LOCAL statement_timeout = '30ms'"))
            connection.execute(text("SELECT pg_sleep(1)"))
    with engine.connect() as connection:
        assert connection.execute(text("SELECT pg_backend_pid()")).scalar_one() != pid
        assert connection.execute(text("SELECT id FROM s02.synthetic_records")).all() == []
    # Cancel an actual in-flight query and ensure its physical connection is discarded.
    started = __import__("threading").Event()
    state = {}
    def query():
        try:
            with request_transaction(engine) as connection:
                state["driver"] = connection.connection.driver_connection
                state["pid"] = connection.execute(text("SELECT pg_backend_pid()")).scalar_one()
                started.set()
                connection.execute(text("SELECT pg_sleep(10)"))
        except DBAPIError:
            return "cancelled"
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(query)
        assert started.wait(5)
        with database.connect_admin() as admin:
            for _ in range(100):
                row = admin.execute("SELECT wait_event FROM pg_stat_activity WHERE pid=%s", (state["pid"],)).fetchone()
                if row and row[0] == "PgSleep":
                    break
                time.sleep(.02)
            else:
                pytest.fail("Sleep query did not start")
        state["driver"].cancel()
        assert future.result(timeout=5) == "cancelled"
    with engine.connect() as connection:
        assert connection.execute(text("SELECT pg_backend_pid()")).scalar_one() != state["pid"]
        assert connection.execute(text("SELECT id FROM s02.synthetic_records")).all() == []


def test_s02_05_broken_connection_is_not_reused(engine, database):
    with pytest.raises(DBAPIError):
        with request_transaction(engine) as connection:
            resolve_context(connection, ACTOR_A, ORG_A)
            pid = connection.execute(text("SELECT pg_backend_pid()")).scalar_one()
            with database.connect_admin() as admin:
                assert admin.execute("SELECT pg_terminate_backend(%s)", (pid,)).fetchone()[0]
            connection.execute(text("SELECT 1"))
    with request_transaction(engine) as connection:
        assert connection.execute(text("SELECT pg_backend_pid()")).scalar_one() != pid
        assert connection.execute(text("SELECT id FROM s02.synthetic_records")).all() == []


def test_s02_04_incorrect_password_and_safe_error(database, identity):
    wrong_password = secrets.token_urlsafe(32)
    dsn = make_url(database.application).set(password=wrong_password)
    unavailable = create_application_engine(dsn)
    try:
        client = TestClient(create_test_app(unavailable, identity))
        response = client.get(route(ORG_A), headers=bearer(identity.issue(ACTOR_A)))
        assert response.status_code == 503
        assert response.json()["error"] == "service_unavailable"
        assert wrong_password not in response.text
        assert "postgresql" not in response.text
    finally:
        unavailable.dispose()


def test_s02_05_reset_failure_discards_connection(engine, monkeypatch):
    import s02.database as database_module
    connection = engine.connect()
    pid = connection.execute(text("SELECT pg_backend_pid()")).scalar_one()
    def failed_reset(driver):
        raise RuntimeError("injected reset failure")
    with monkeypatch.context() as patch:
        patch.setattr(database_module, "clean_connection", failed_reset)
        connection.close()
    with engine.connect() as replacement:
        assert replacement.execute(text("SELECT pg_backend_pid()")).scalar_one() != pid
        assert replacement.execute(text("SELECT id FROM s02.synthetic_records")).all() == []
