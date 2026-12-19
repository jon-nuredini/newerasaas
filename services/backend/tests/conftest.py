"""Real PostgreSQL fixtures. Only an explicitly designated S02 cluster is permitted."""
import os
import secrets
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import UUID, uuid4

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from sqlalchemy import URL

from s02.bootstrap import bootstrap
from s02.database import create_application_engine
from s02_test_auth.identity import TestIdentity

ACTOR_A, ACTOR_B = UUID(int=101), UUID(int=102)
ORG_A, ORG_B = UUID(int=201), UUID(int=202)
RECORD_A, RECORD_B = UUID(int=301), UUID(int=302)


@dataclass(repr=False)
class Database:
    admin: str
    migration: str
    application: str

    def connect_admin(self):
        return psycopg.connect(self.admin)

    def migrate(self, revision="head"):
        previous = os.environ.get("S02_MIGRATION_DSN")
        os.environ["S02_MIGRATION_DSN"] = self.migration
        try:
            command.upgrade(Config("alembic.ini"), revision)
        finally:
            if previous is None:
                os.environ.pop("S02_MIGRATION_DSN", None)
            else:
                os.environ["S02_MIGRATION_DSN"] = previous

    def seed(self):
        with self.connect_admin() as connection:
            connection.execute("INSERT INTO s02.actors VALUES (%s,true),(%s,true)", (ACTOR_A, ACTOR_B))
            connection.execute("INSERT INTO s02.organizations VALUES (%s,true),(%s,true)", (ORG_A, ORG_B))
            connection.execute("INSERT INTO s02.memberships VALUES (%s,%s,'owner',true),(%s,%s,'employee',true)",
                               (ORG_A, ACTOR_A, ORG_B, ACTOR_B))
            connection.execute("INSERT INTO s02.synthetic_records VALUES (%s,%s,'A'),(%s,%s,'B')",
                               (RECORD_A, ORG_A, RECORD_B, ORG_B))


@pytest.fixture(scope="session")
def database_factory():
    dsn = os.environ.get("S02_TEST_ADMIN_DSN")
    if not dsn:
        if os.environ.get("S02_REQUIRE_POSTGRES") == "1":
            pytest.fail("S02_TEST_ADMIN_DSN must identify the isolated S02 PostgreSQL cluster")
        pytest.skip("PostgreSQL integration requires the isolated S02 test cluster")
    settings = conninfo_to_dict(dsn)
    if (settings.get("host") not in ("127.0.0.1", "localhost")
            or settings.get("port") != "5433" or settings.get("dbname") != "s02_dev"):
        pytest.fail("S02 validation requires loopback:5433/s02_dev")
    migration_password, app_password = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    with psycopg.connect(dsn, autocommit=True) as admin:
        version = int(admin.execute("SHOW server_version_num").fetchone()[0])
        if version != 170012:
            pytest.fail("S02 validation requires PostgreSQL 17.12")
        existing = admin.execute("SELECT rolname FROM pg_roles WHERE rolname IN ('s02_app','s02_migrator')").fetchall()
        if existing:
            pytest.fail("S02 validation roles already exist; investigate before provisioning")
        created_roles = False

        @contextmanager
        def create():
            nonlocal created_roles
            name = "s02_test_" + uuid4().hex
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
            try:
                db_admin = make_conninfo(dsn, dbname=name)
                bootstrap(db_admin, migration_password, app_password)
                created_roles = True
                def role_url(role, password):
                    return URL.create("postgresql+psycopg", username=role, password=password,
                                      host=settings["host"], port=5433, database=name).render_as_string(hide_password=False)
                yield Database(db_admin, role_url("s02_migrator", migration_password),
                               role_url("s02_app", app_password))
            finally:
                admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))

        try:
            yield create
        finally:
            if created_roles:
                admin.execute("DROP ROLE s02_app")
                admin.execute("DROP ROLE s02_migrator")


@pytest.fixture(scope="session")
def database(database_factory):
    with database_factory() as db:
        db.migrate()
        db.seed()
        yield db


@pytest.fixture
def engine(database):
    engine = create_application_engine(database.application, pool_size=1, max_overflow=0)
    yield engine
    engine.dispose()


@pytest.fixture
def identity():
    return TestIdentity(secrets.token_bytes(32))
