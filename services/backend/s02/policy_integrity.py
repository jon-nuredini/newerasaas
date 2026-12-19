"""Compare PostgreSQL's canonical policy expressions with reviewed revision contracts."""
import json
from pathlib import Path

CONTRACTS = {"0001_security": "0001_security.json"}
CONTRACT_DIRECTORY = Path(__file__).with_name("policy_contracts")


def verify_policy_integrity(execute, *, require_initialized=False):
    # Deparse with a fixed search path so non-catalog objects are always qualified.
    previous_path = execute("SELECT current_setting('search_path')").fetchone()[0]
    execute("SELECT set_config('search_path', 'pg_catalog', true)")
    version = int(execute("SHOW server_version_num").fetchone()[0]) // 10000
    has_version = execute("SELECT to_regclass('s02.alembic_version') IS NOT NULL").fetchone()[0]
    revisions = execute("SELECT version_num FROM s02.alembic_version").fetchall() if has_version else []
    if len(revisions) > 1:
        raise RuntimeError("S02 policy integrity: multiple migration revisions")
    revision = revisions[0][0] if revisions else None
    policies = execute(
        """SELECT n.nspname,c.relname,p.polname,p.polcmd::text,p.polpermissive,
        ARRAY(SELECT CASE WHEN roleid=0 THEN 'PUBLIC' ELSE pg_get_userbyid(roleid) END
              FROM unnest(p.polroles) roleid ORDER BY 1),
        pg_get_expr(p.polqual,p.polrelid,false),pg_get_expr(p.polwithcheck,p.polrelid,false)
        FROM pg_policy p JOIN pg_class c ON c.oid=p.polrelid
        JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='s02' ORDER BY c.relname,p.polname"""
    ).fetchall()
    relations = execute(
        "SELECT c.relname,c.relrowsecurity,c.relforcerowsecurity FROM pg_class c "
        "JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='s02' "
        "AND c.relkind IN ('r','p','v','m','f','S') ORDER BY c.relname"
    ).fetchall()
    execute("SELECT set_config('search_path', %s, true)", (previous_path,))

    if revision is None:
        if require_initialized or policies or any(row[0] != "alembic_version" for row in relations):
            raise RuntimeError("S02 policy integrity: unversioned protected schema")
        return
    if revision not in CONTRACTS:
        raise RuntimeError("S02 policy integrity: no contract for migration revision " + str(revision))
    contract = json.loads((CONTRACT_DIRECTORY / CONTRACTS[revision]).read_text(encoding="utf-8"))
    if contract["revision"] != revision or contract["postgres_major"] != version:
        raise RuntimeError("S02 policy integrity: unsupported contract or PostgreSQL version")
    keys = ("schema", "table", "name", "command", "permissive", "roles", "using", "with_check")
    actual = [dict(zip(keys, row)) for row in policies]
    if actual != contract["policies"]:
        raise RuntimeError("S02 policy integrity: actual policies differ from revision " + revision)
    flags = {name: (enabled, forced) for name, enabled, forced in relations}
    if any(flags.get(table) != (True, True) for table in contract["protected_tables"]):
        raise RuntimeError("S02 policy integrity: protected table RLS flags differ")
