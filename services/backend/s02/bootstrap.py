"""Privileged, explicit S02 role setup. Run separately from application startup."""
import os

import psycopg
from psycopg import sql

from .privileges import require_dedicated_database, verify_privileges
from .policy_integrity import verify_policy_integrity


def bootstrap(admin_dsn, migration_password, application_password):
    if not migration_password or not application_password:
        raise ValueError("Separate role passwords are required")
    if migration_password == application_password:
        raise ValueError("Role passwords must differ")
    with psycopg.connect(admin_dsn) as connection:
        require_dedicated_database(connection.execute)
        schema_exists = connection.execute(
            "SELECT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname='s02')"
        ).fetchone()[0]
        for role, password in (("s02_migrator", migration_password), ("s02_app", application_password)):
            existing = connection.execute(
                "SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls, rolinherit, rolcanlogin "
                "FROM pg_roles WHERE rolname = %s", (role,),
            ).fetchone()
            if existing is None:
                encrypted = connection.pgconn.encrypt_password(
                    password.encode(), role.encode(), b"scram-sha-256"
                ).decode("ascii")
                connection.execute(sql.SQL(
                    "CREATE ROLE {} LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOREPLICATION NOBYPASSRLS PASSWORD {}"
                ).format(sql.Identifier(role), sql.Literal(encrypted)))
            elif existing != (False, False, False, False, False, False, True):
                raise RuntimeError("Existing role attributes require investigation")
            elif connection.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_auth_members WHERE member = "
                "(SELECT oid FROM pg_roles WHERE rolname = %s))", (role,),
            ).fetchone()[0]:
                raise RuntimeError("Existing role memberships require investigation")
        connection.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        if not schema_exists:
            owned = connection.execute(
                "SELECT count(*) FROM pg_shdepend WHERE "
                "dbid=(SELECT oid FROM pg_database WHERE datname=current_database()) "
                "AND refclassid='pg_authid'::regclass "
                "AND refobjid=(SELECT oid FROM pg_roles WHERE rolname='s02_migrator') AND deptype='o'"
            ).fetchone()[0]
            if owned:
                raise RuntimeError("S02 privilege initialization found existing migration-owned objects")
            connection.execute("ALTER DEFAULT PRIVILEGES FOR ROLE s02_migrator "
                               "REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC")
        connection.execute("CREATE SCHEMA IF NOT EXISTS s02 AUTHORIZATION s02_migrator")
        owner = connection.execute(
            "SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = 's02'"
        ).fetchone()[0]
        if owner != "s02_migrator":
            raise RuntimeError("Unexpected schema owner")
        connection.execute("REVOKE ALL ON SCHEMA s02 FROM PUBLIC")
        connection.execute("GRANT USAGE ON SCHEMA s02 TO s02_app")
        database = sql.Identifier(connection.info.dbname)
        connection.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(database))
        connection.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO s02_migrator, s02_app").format(database))
        verify_privileges(connection.execute)
        verify_policy_integrity(connection.execute)


if __name__ == "__main__":
    bootstrap(os.environ["S02_BOOTSTRAP_DSN"], os.environ["S02_MIGRATION_PASSWORD"],
              os.environ["S02_APPLICATION_PASSWORD"])
