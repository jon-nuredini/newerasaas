"""Provision the isolated S04 synthetic database using the existing S02 contracts."""
import os
from pathlib import Path
import sys

import psycopg
from alembic import command
from alembic.config import Config
from psycopg.conninfo import make_conninfo
from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from s02.bootstrap import bootstrap
from s04.demo_data import DEMO_ACTOR, ORGANIZATION_A, ORGANIZATION_B, RECORD_A, RECORD_B

SECRET_DIRECTORY = Path(os.environ["LOCALAPPDATA"]) / "NewEraSaaS" / "S04"


def secret(name):
    value = (SECRET_DIRECTORY / name).read_text(encoding="utf-8").strip()
    if len(value) < 32:
        raise RuntimeError(f"S04 secret file is invalid: {name}")
    return value


def provision():
    admin_dsn = make_conninfo(
        host="127.0.0.1", port=5434, dbname="s02_dev", user="s04_admin",
        password=secret("postgres-password.txt"),
    )
    migration_password = secret("migration-password.txt")
    application_password = secret("application-password.txt")
    with psycopg.connect(admin_dsn) as connection:
        version = int(connection.execute("SHOW server_version_num").fetchone()[0])
        role = connection.execute(
            "SELECT current_user, rolsuper FROM pg_roles WHERE rolname = current_user"
        ).fetchone()
        if version != 170012 or role != ("s04_admin", True):
            raise RuntimeError("S04 provisioning requires the isolated PostgreSQL 17.12 bootstrap administrator")
    bootstrap(admin_dsn, migration_password, application_password)

    migration_dsn = URL.create(
        "postgresql+psycopg", username="s02_migrator", password=migration_password,
        host="127.0.0.1", port=5434, database="s02_dev",
    ).render_as_string(hide_password=False)
    previous = os.environ.get("S02_MIGRATION_DSN")
    os.environ["S02_MIGRATION_DSN"] = migration_dsn
    try:
        command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
    finally:
        if previous is None:
            os.environ.pop("S02_MIGRATION_DSN", None)
        else:
            os.environ["S02_MIGRATION_DSN"] = previous

    with psycopg.connect(admin_dsn) as connection:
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

        expected_memberships = connection.execute(
            "SELECT organization_id, actor_id, role, active FROM s02.memberships "
            "WHERE actor_id = %s AND organization_id IN (%s, %s) ORDER BY organization_id",
            (DEMO_ACTOR, ORGANIZATION_A, ORGANIZATION_B),
        ).fetchall()
        if expected_memberships != [
            (ORGANIZATION_A, DEMO_ACTOR, "owner", True),
            (ORGANIZATION_B, DEMO_ACTOR, "owner", True),
        ]:
            raise RuntimeError("S04 synthetic membership state differs from the approved fixture")

        expected_records = connection.execute(
            "SELECT id, organization_id, value FROM s02.synthetic_records "
            "WHERE id IN (%s, %s) ORDER BY id", (RECORD_A, RECORD_B),
        ).fetchall()
        if expected_records != [
            (RECORD_A, ORGANIZATION_A, "Planning notes for the synthetic workspace"),
            (RECORD_B, ORGANIZATION_B, "Maintenance task for the synthetic workspace"),
        ]:
            raise RuntimeError("S04 synthetic record state differs from the approved fixture")

    app_dsn = make_conninfo(
        host="127.0.0.1", port=5434, dbname="s02_dev", user="s02_app",
        password=application_password,
    )
    with psycopg.connect(app_dsn) as connection:
        if connection.execute("SELECT current_user").fetchone()[0] != "s02_app":
            raise RuntimeError("S04 validation did not connect with the restricted application role")
        if connection.execute("SELECT id FROM s02.synthetic_records").fetchall():
            raise RuntimeError("S04 application role saw records without transaction context")
    print("S04 synthetic database provisioned with restricted credentials and verified tenant context.")


if __name__ == "__main__":
    provision()
