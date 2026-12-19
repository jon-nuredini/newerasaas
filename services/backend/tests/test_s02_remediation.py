"""R01 and R02 regression tests using disposable PostgreSQL databases."""
import pytest
from psycopg import sql
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import DBAPIError

from s02.bootstrap import bootstrap
from s02.database import create_application_engine, request_transaction
from tests.conftest import ACTOR_A, ORG_A, RECORD_A, RECORD_B
from tests.test_s02_migrations import backfill_helper


def assert_seed_state(db):
    with db.connect_admin() as admin:
        assert dict(admin.execute("SELECT id,value FROM s02.synthetic_records").fetchall()) == {
            RECORD_A: "A", RECORD_B: "B"
        }


def test_r01_clean_and_repeated_provisioning(database_factory):
    with database_factory() as db:
        bootstrap(db.admin, make_url(db.migration).password, make_url(db.application).password)
        db.migrate()
        db.seed()
        bootstrap(db.admin, make_url(db.migration).password, make_url(db.application).password)
        db.migrate()
        engine = create_application_engine(db.application)
        try:
            from s02.authorization import resolve_context
            with request_transaction(engine) as connection:
                assert resolve_context(connection, ACTOR_A, ORG_A)
                assert connection.execute(text("SELECT value FROM s02.synthetic_records")).scalars().all() == ["A"]
                connection.execute(text("UPDATE s02.synthetic_records SET value='updated' WHERE id=:id"),
                                   {"id": RECORD_A})
            with db.connect_admin() as admin:
                assert dict(admin.execute("SELECT id,value FROM s02.synthetic_records").fetchall()) == {
                    RECORD_A: "updated", RECORD_B: "B"
                }
        finally:
            engine.dispose()


@pytest.mark.parametrize("grant,revoke", [
    ("GRANT CREATE ON SCHEMA s02 TO s02_app", "REVOKE CREATE ON SCHEMA s02 FROM s02_app"),
    ("GRANT CREATE ON SCHEMA public TO s02_app", "REVOKE CREATE ON SCHEMA public FROM s02_app"),
    ("GRANT TRUNCATE ON s02.synthetic_records, s02.synthetic_links TO s02_app",
     "REVOKE TRUNCATE ON s02.synthetic_records, s02.synthetic_links FROM s02_app"),
    ("GRANT UPDATE(active) ON s02.memberships TO s02_app", "REVOKE UPDATE(active) ON s02.memberships FROM s02_app"),
    ("GRANT SELECT ON s02.synthetic_records TO PUBLIC", "REVOKE SELECT ON s02.synthetic_records FROM PUBLIC"),
    ("GRANT UPDATE(active) ON s02.memberships TO PUBLIC", "REVOKE UPDATE(active) ON s02.memberships FROM PUBLIC"),
    ("GRANT SELECT ON s02.synthetic_records TO s02_app WITH GRANT OPTION",
     "REVOKE GRANT OPTION FOR SELECT ON s02.synthetic_records FROM s02_app"),
])
def test_r01_rejects_existing_privilege_drift(database_factory, grant, revoke):
    with database_factory() as db:
        db.migrate()
        db.seed()
        with db.connect_admin() as admin:
            admin.execute(grant)
        with pytest.raises(RuntimeError, match="privilege"):
            bootstrap(db.admin, make_url(db.migration).password, make_url(db.application).password)
        with pytest.raises(RuntimeError, match="privilege"):
            db.migrate()
        assert_seed_state(db)
        with db.connect_admin() as admin:
            admin.execute(revoke)
        bootstrap(db.admin, make_url(db.migration).password, make_url(db.application).password)
        engine = create_application_engine(db.application)
        try:
            with pytest.raises(DBAPIError):
                with request_transaction(engine) as connection:
                    connection.execute(text("TRUNCATE s02.synthetic_links, s02.synthetic_records"))
            with pytest.raises(DBAPIError):
                with request_transaction(engine) as connection:
                    connection.execute(text("CREATE TABLE s02.forbidden (id integer)"))
            with pytest.raises(DBAPIError):
                with request_transaction(engine) as connection:
                    connection.execute(text("UPDATE s02.memberships SET active=false"))
            assert_seed_state(db)
        finally:
            engine.dispose()


@pytest.mark.parametrize("scope", ["", "IN SCHEMA s02"])
def test_r01_migration_rejects_unsafe_default_acl(database_factory, scope):
    with database_factory() as db:
        migration = create_engine(db.migration, hide_parameters=True)
        try:
            with migration.begin() as connection:
                connection.execute(text(f"ALTER DEFAULT PRIVILEGES {scope} GRANT TRUNCATE ON TABLES TO s02_app"))
            with pytest.raises(RuntimeError, match="privilege"):
                db.migrate()
            with db.connect_admin() as admin:
                assert admin.execute("SELECT count(*) FROM pg_tables WHERE schemaname='s02'").fetchone()[0] == 0
            with migration.begin() as connection:
                connection.execute(text(f"ALTER DEFAULT PRIVILEGES {scope} REVOKE TRUNCATE ON TABLES FROM s02_app"))
            db.migrate()
            db.seed()
            app = create_application_engine(db.application)
            try:
                with pytest.raises(DBAPIError):
                    with request_transaction(app) as connection:
                        connection.execute(text("TRUNCATE s02.synthetic_links, s02.synthetic_records"))
                assert_seed_state(db)
            finally:
                app.dispose()
        finally:
            migration.dispose()


@pytest.mark.parametrize("kind", ["sequence", "routine"])
def test_r01_rejects_unexpected_sequence_and_routine_access(database_factory, kind):
    with database_factory() as db:
        db.migrate()
        db.seed()
        migration = create_engine(db.migration, hide_parameters=True)
        try:
            with migration.begin() as connection:
                if kind == "sequence":
                    connection.execute(text("CREATE SEQUENCE s02.probe_sequence"))
                    connection.execute(text("GRANT USAGE ON SEQUENCE s02.probe_sequence TO s02_app"))
                else:
                    connection.execute(text("CREATE FUNCTION s02.probe_function() RETURNS integer "
                                            "LANGUAGE sql AS 'SELECT 1'"))
                    connection.execute(text("GRANT EXECUTE ON FUNCTION s02.probe_function() TO s02_app"))
            with pytest.raises(RuntimeError, match="privilege"):
                bootstrap(db.admin, make_url(db.migration).password, make_url(db.application).password)
            with pytest.raises(RuntimeError, match="privilege"):
                db.migrate()
            assert_seed_state(db)
        finally:
            migration.dispose()


@pytest.mark.parametrize("privilege", ["CREATE", "TEMPORARY", "CONNECT WITH GRANT OPTION"])
def test_r01_rejects_database_privileges(database_factory, privilege):
    with database_factory() as db:
        db.migrate()
        db.seed()
        with db.connect_admin() as admin:
            name = admin.execute("SELECT current_database()").fetchone()[0]
            if privilege == "CONNECT WITH GRANT OPTION":
                statement = sql.SQL("GRANT CONNECT ON DATABASE {} TO s02_app WITH GRANT OPTION")
            else:
                statement = sql.SQL("GRANT " + privilege + " ON DATABASE {} TO s02_app")
            admin.execute(statement.format(sql.Identifier(name)))
        with pytest.raises(RuntimeError, match="privilege"):
            bootstrap(db.admin, make_url(db.migration).password, make_url(db.application).password)
        assert_seed_state(db)


def test_r01_rejects_application_object_ownership(database_factory):
    with database_factory() as db:
        db.migrate()
        db.seed()
        with db.connect_admin() as admin:
            admin.execute("GRANT CREATE ON SCHEMA s02 TO s02_app")
            admin.execute("ALTER TABLE s02.synthetic_links OWNER TO s02_app")
            admin.execute("REVOKE CREATE ON SCHEMA s02 FROM s02_app")
        with pytest.raises(RuntimeError, match="privilege"):
            bootstrap(db.admin, make_url(db.migration).password, make_url(db.application).password)
        assert_seed_state(db)


def test_r01_postmigration_privilege_failure_rolls_back(database_factory):
    with database_factory() as db:
        def introduce_drift(connection, cursor, statement, parameters, context, executemany):
            if statement.startswith("CREATE POLICY actor_self"):
                connection.exec_driver_sql("GRANT TRUNCATE ON s02.synthetic_records TO s02_app")
        event.listen(Engine, "after_cursor_execute", introduce_drift)
        try:
            with pytest.raises(RuntimeError, match="privilege"):
                db.migrate()
        finally:
            event.remove(Engine, "after_cursor_execute", introduce_drift)
        with db.connect_admin() as admin:
            assert admin.execute("SELECT count(*) FROM pg_tables WHERE schemaname='s02'").fetchone()[0] == 0
            assert admin.execute("SELECT count(*) FROM pg_policies WHERE schemaname='s02'").fetchone()[0] == 0
        db.migrate()
        db.seed()
        assert_seed_state(db)


def test_r01_rejects_public_routine_default(database_factory):
    with database_factory() as db:
        migration = create_engine(db.migration, hide_parameters=True)
        try:
            with migration.begin() as connection:
                connection.execute(text("ALTER DEFAULT PRIVILEGES IN SCHEMA s02 "
                                        "GRANT EXECUTE ON FUNCTIONS TO PUBLIC"))
            with pytest.raises(RuntimeError, match="privilege"):
                db.migrate()
            with migration.begin() as connection:
                connection.execute(text("ALTER DEFAULT PRIVILEGES IN SCHEMA s02 "
                                        "REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC"))
            db.migrate()
            db.seed()
            assert_seed_state(db)
        finally:
            migration.dispose()


def test_r01_rejects_disabled_force_rls(database_factory):
    with database_factory() as db:
        db.migrate()
        db.seed()
        with db.connect_admin() as admin:
            admin.execute("ALTER TABLE s02.synthetic_records NO FORCE ROW LEVEL SECURITY")
        with pytest.raises(RuntimeError, match="privilege"):
            db.migrate()
        with db.connect_admin() as admin:
            admin.execute("ALTER TABLE s02.synthetic_records FORCE ROW LEVEL SECURITY")
        db.migrate()
        assert_seed_state(db)


def test_r01_rejects_parameter_privilege_that_disables_constraints(database_factory):
    with database_factory() as db:
        db.migrate()
        db.seed()
        with db.connect_admin() as admin:
            admin.execute("GRANT SET ON PARAMETER session_replication_role TO s02_app")
        try:
            with pytest.raises(RuntimeError, match="privilege"):
                bootstrap(db.admin, make_url(db.migration).password, make_url(db.application).password)
            with pytest.raises(RuntimeError, match="privilege"):
                db.migrate()
        finally:
            # This grant is cluster-wide and belongs only to the test-created role.
            with db.connect_admin() as admin:
                admin.execute("REVOKE SET ON PARAMETER session_replication_role FROM s02_app")
        db.migrate()
        engine = create_application_engine(db.application)
        try:
            with pytest.raises(DBAPIError):
                with request_transaction(engine) as connection:
                    connection.execute(text("SET LOCAL session_replication_role = replica"))
            assert_seed_state(db)
        finally:
            engine.dispose()


@pytest.mark.parametrize("failure", ["python", "database"])
def test_r02_caught_callback_failure_restores_policy_and_data(database_factory, failure):
    with database_factory() as db:
        db.migrate()
        db.seed()
        migration = create_engine(db.migration, hide_parameters=True)
        backfill = backfill_helper()
        try:
            with migration.begin() as connection:
                def fail(c):
                    c.execute(text("UPDATE s02.synthetic_records SET value='partial' WHERE id=:id"),
                              {"id": RECORD_A})
                    if failure == "database":
                        c.execute(text("SELECT 1 / 0"))
                    raise ValueError("injected callback failure")
                with pytest.raises((ValueError, DBAPIError)):
                    backfill(connection, "synthetic_records", fail)
                assert connection.execute(text("SELECT count(*) FROM pg_policies WHERE schemaname='s02' "
                                               "AND policyname='temporary_migration_owner'")).scalar_one() == 0
                assert connection.execute(text("SELECT count(*) FROM s02.synthetic_records")).scalar_one() == 0
            assert_seed_state(db)
        finally:
            migration.dispose()


def test_r02_outer_rollback_undoes_successful_backfill(database_factory):
    with database_factory() as db:
        db.migrate()
        db.seed()
        migration = create_engine(db.migration, hide_parameters=True)
        try:
            with pytest.raises(ValueError):
                with migration.begin() as connection:
                    def update(c):
                        return c.execute(text("UPDATE s02.synthetic_records SET value='partial' WHERE id=:id"),
                                         {"id": RECORD_A}).rowcount
                    assert backfill_helper()(connection, "synthetic_records", update) == 1
                    raise ValueError("outer rollback")
            assert_seed_state(db)
            with migration.connect() as connection:
                assert connection.execute(text("SELECT count(*) FROM s02.synthetic_records")).scalar_one() == 0
        finally:
            migration.dispose()
