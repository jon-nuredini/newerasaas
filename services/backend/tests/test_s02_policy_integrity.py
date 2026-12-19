"""Policy drift must fail provisioning and migration on the actual PostgreSQL catalog."""
import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine, make_url

from s02.bootstrap import bootstrap
from s02.database import create_application_engine, request_transaction
from s02.authorization import resolve_context
from sqlalchemy import text
from tests.conftest import ACTOR_A, ORG_A, RECORD_A, RECORD_B


DRIFT = [
    ["CREATE POLICY rogue_read ON s02.synthetic_records FOR SELECT USING (true)"],
    ["CREATE POLICY rogue_write ON s02.synthetic_links FOR INSERT WITH CHECK (true)"],
    ["ALTER POLICY tenant_access ON s02.synthetic_records USING (true)"],
    ["ALTER POLICY tenant_access ON s02.synthetic_records WITH CHECK (true)"],
    ["ALTER POLICY tenant_access ON s02.synthetic_records TO s02_app"],
    ["DROP POLICY tenant_access ON s02.synthetic_records",
     "CREATE POLICY tenant_access ON s02.synthetic_records FOR SELECT USING (true)"],
    ["DROP POLICY tenant_access ON s02.synthetic_records",
     "CREATE POLICY tenant_access ON s02.synthetic_records AS RESTRICTIVE FOR ALL USING (true) WITH CHECK (true)"],
    ["DROP POLICY actor_self ON s02.actors"],
    ["CREATE POLICY rogue_org ON s02.organizations FOR SELECT USING (true)"],
    ["CREATE POLICY rogue_member ON s02.memberships FOR UPDATE USING (true) WITH CHECK (true)"],
    ["CREATE POLICY temporary_migration_owner ON s02.synthetic_links FOR ALL TO s02_migrator "
     "USING (true) WITH CHECK (true)"],
]


@pytest.mark.parametrize("statements", DRIFT)
def test_policy_drift_rejected(database_factory, statements):
    with database_factory() as db:
        db.migrate()
        db.seed()
        with db.connect_admin() as admin:
            for statement in statements:
                admin.execute(statement)
        with pytest.raises(RuntimeError, match="policy"):
            db.migrate()
        with pytest.raises(RuntimeError, match="policy"):
            bootstrap(db.admin, make_url(db.migration).password, make_url(db.application).password)
        with db.connect_admin() as admin:
            assert dict(admin.execute("SELECT id,value FROM s02.synthetic_records").fetchall()) == {
                RECORD_A: "A", RECORD_B: "B"
            }
            assert admin.execute("SELECT version_num FROM s02.alembic_version").fetchone()[0] == "0001_security"


def test_policy_drift_exposes_rows_before_migration_rejects(database_factory):
    with database_factory() as db:
        db.migrate()
        db.seed()
        with db.connect_admin() as admin:
            admin.execute("CREATE POLICY rogue_read ON s02.synthetic_records FOR SELECT USING (true)")
        app = create_application_engine(db.application)
        try:
            with request_transaction(app) as connection:
                assert resolve_context(connection, ACTOR_A, ORG_A)
                assert set(connection.execute(text("SELECT id FROM s02.synthetic_records")).scalars()) == {
                    RECORD_A, RECORD_B
                }
            with pytest.raises(RuntimeError, match="policy"):
                db.migrate()
        finally:
            app.dispose()


def test_postmigration_policy_drift_rolls_back(database_factory):
    with database_factory() as db:
        def inject(connection, cursor, statement, parameters, context, executemany):
            if statement.startswith("CREATE POLICY actor_self"):
                connection.exec_driver_sql("CREATE POLICY rogue_read ON s02.synthetic_records FOR SELECT USING (true)")
        event.listen(Engine, "after_cursor_execute", inject)
        try:
            with pytest.raises(RuntimeError, match="policy"):
                db.migrate()
        finally:
            event.remove(Engine, "after_cursor_execute", inject)
        with db.connect_admin() as admin:
            assert admin.execute("SELECT count(*) FROM pg_policies WHERE schemaname='s02'").fetchone()[0] == 0
            assert admin.execute("SELECT count(*) FROM pg_tables WHERE schemaname='s02'").fetchone()[0] == 0
        db.migrate()
        db.migrate()
        db.seed()
