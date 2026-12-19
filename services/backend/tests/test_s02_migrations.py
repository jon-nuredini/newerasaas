"""S02-06: actual transactional DDL, locks and FORCE RLS backfill."""
import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import DBAPIError

from tests.conftest import RECORD_A


def backfill_helper():
    spec = importlib.util.spec_from_file_location("s02_backfill", Path("migrations/backfill.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.locked_backfill


def test_s02_06_migration_failure_lock_retry_and_backfill(database_factory):
    with database_factory() as db:
        def fail_policy(conn, cursor, statement, parameters, context, executemany):
            if statement.startswith("CREATE POLICY actor_self"):
                raise RuntimeError("injected migration failure")
        event.listen(Engine, "before_cursor_execute", fail_policy)
        try:
            with pytest.raises(RuntimeError, match="injected migration failure"):
                db.migrate()
        finally:
            event.remove(Engine, "before_cursor_execute", fail_policy)
        with db.connect_admin() as admin:
            assert admin.execute("SELECT count(*) FROM pg_tables WHERE schemaname='s02'").fetchone()[0] == 0
            assert admin.execute("SELECT count(*) FROM pg_policies WHERE schemaname='s02'").fetchone()[0] == 0
        original = db.migration
        try:
            db.migration = make_url(original).update_query_dict(
                {"options": "-c lock_timeout=100ms"}).render_as_string(hide_password=False)
            with db.connect_admin() as admin:
                admin.execute("SELECT pg_advisory_xact_lock(73105202)")
                with pytest.raises(DBAPIError):
                    db.migrate()
        finally:
            db.migration = original
        db.migrate()
        db.migrate()  # Already at head.
        db.seed()
        engine = create_engine(db.migration, hide_parameters=True)
        backfill = backfill_helper()
        try:
            with engine.begin() as connection:
                assert connection.execute(text("SELECT count(*) FROM s02.synthetic_records")).scalar_one() == 0
                def update(c):
                    # An outside session cannot use the temporary policy or read the locked table.
                    with db.connect_admin() as observer:
                        observer.execute("SET LOCAL lock_timeout='100ms'")
                        with pytest.raises(Exception) as failure:
                            observer.execute("SELECT * FROM s02.synthetic_records")
                        assert getattr(failure.value, "sqlstate", None) == "55P03"
                        observer.rollback()
                    return c.execute(text("UPDATE s02.synthetic_records SET value='backfilled' WHERE id=:id"),
                                     {"id": RECORD_A}).rowcount
                count = backfill(connection, "synthetic_records", update)
                assert count == 1
            with pytest.raises(RuntimeError, match="injected"):
                with engine.begin() as connection:
                    def fail(c):
                        c.execute(text("UPDATE s02.synthetic_records SET value='lost' WHERE id=:id"), {"id": RECORD_A})
                        raise RuntimeError("injected")
                    backfill(connection, "synthetic_records", fail)
            with db.connect_admin() as admin:
                assert admin.execute("SELECT value FROM s02.synthetic_records WHERE id=%s", (RECORD_A,)).fetchone()[0] == "backfilled"
                assert admin.execute("SELECT version_num FROM s02.alembic_version").fetchone()[0] == "0001_security"
                assert admin.execute("SELECT count(*) FROM pg_policies WHERE schemaname='s02' "
                                     "AND policyname='temporary_migration_owner'").fetchone()[0] == 0
                assert admin.execute("SELECT relforcerowsecurity FROM pg_class WHERE oid='s02.synthetic_records'::regclass").fetchone()[0]
        finally:
            engine.dispose()
