"""Helpers for reviewed, transactional owner-only data migrations."""
from sqlalchemy import text

TENANT_TABLES = {"synthetic_records", "synthetic_links"}


def locked_backfill(connection, table, operation):
    if table not in TENANT_TABLES or not connection.in_transaction():
        raise ValueError("A supported table and active migration transaction are required")
    if connection.execute(text("SELECT current_user")).scalar_one() != "s02_migrator":
        raise RuntimeError("Migration owner required")
    # The savepoint includes the policy and all callback effects. A caller may
    # catch an exception and commit the outer migration without retaining either.
    with connection.begin_nested():
        return _locked_backfill(connection, table, operation)


def _locked_backfill(connection, table, operation):
    connection.execute(text(f"LOCK TABLE s02.{table} IN ACCESS EXCLUSIVE MODE"))
    def policies():
        return connection.execute(text(
            "SELECT policyname, permissive, roles, cmd, qual, with_check FROM pg_policies "
            "WHERE schemaname='s02' AND tablename=:table ORDER BY policyname"
        ), {"table": table}).all()
    before = policies()
    forced = connection.execute(text(
        "SELECT relrowsecurity AND relforcerowsecurity FROM pg_class "
        "WHERE oid=to_regclass(:table)"
    ), {"table": "s02." + table}).scalar_one()
    if not forced or any(row[0] == "temporary_migration_owner" for row in before):
        raise RuntimeError("Unexpected security policy state")
    connection.execute(text(f"CREATE POLICY temporary_migration_owner ON s02.{table} "
                            "FOR ALL TO s02_migrator USING (true) WITH CHECK (true)"))
    count = operation(connection)
    connection.execute(text(f"DROP POLICY temporary_migration_owner ON s02.{table}"))
    if policies() != before:
        raise RuntimeError("Policy restoration failed")
    return count
