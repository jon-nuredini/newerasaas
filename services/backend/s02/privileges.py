"""Fail-closed checks for the dedicated S02 database and its effective ACLs."""
import re

TABLE_ACCESS = {
    "actors": {"SELECT"}, "organizations": {"SELECT"}, "memberships": {"SELECT"},
    "synthetic_records": {"SELECT", "INSERT", "UPDATE", "DELETE"},
    "synthetic_links": {"SELECT", "INSERT", "UPDATE", "DELETE"},
    "alembic_version": set(),
}


def require_dedicated_database(execute):
    name = execute("SELECT current_database()").fetchone()[0]
    if name != "s02_dev" and not re.fullmatch(r"s02_test_[0-9a-f]{32}", name):
        raise RuntimeError("S02 privilege checks require a dedicated database")


def verify_privileges(execute, *, complete=False):
    require_dedicated_database(execute)
    violations = []
    roles = execute(
        "SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls, "
        "rolinherit, rolcanlogin, EXISTS (SELECT 1 FROM pg_auth_members m WHERE m.member=r.oid) "
        "FROM pg_roles r WHERE rolname IN ('s02_app','s02_migrator')"
    ).fetchall()
    if len(roles) != 2 or any(row[1:] != (False, False, False, False, False, False, True, False) for row in roles):
        raise RuntimeError("S02 privilege invariant failed: role attributes or memberships")

    db = execute(
        "SELECT pg_get_userbyid(datdba), has_database_privilege('s02_app',oid,'CONNECT'), "
        "has_database_privilege('s02_app',oid,'CREATE, TEMPORARY, CONNECT WITH GRANT OPTION') "
        "FROM pg_database WHERE datname=current_database()"
    ).fetchone()
    if db[0] == "s02_app" or not db[1] or db[2]:
        violations.append("database privileges")
    parameter_privileges = execute(
        "SELECT count(*) FROM pg_parameter_acl "
        "WHERE has_parameter_privilege('s02_app',parname,'SET, ALTER SYSTEM')"
    ).fetchone()[0]
    if parameter_privileges:
        violations.append("application parameter privileges")
    for name, owner, create, grant, usage in execute(
        "SELECT nspname, pg_get_userbyid(nspowner), has_schema_privilege('s02_app',oid,'CREATE'), "
        "has_schema_privilege('s02_app',oid,'USAGE WITH GRANT OPTION'), "
        "has_schema_privilege('s02_app',oid,'USAGE') FROM pg_namespace "
        "WHERE nspname !~ '^pg_' AND nspname <> 'information_schema'"
    ).fetchall():
        if create or grant or owner == "s02_app" or (name == "s02" and (owner != "s02_migrator" or not usage)):
            violations.append("schema privileges: " + name)
    public_schema = execute(
        "SELECT count(*) FROM pg_namespace n CROSS JOIN LATERAL aclexplode(n.nspacl) a "
        "WHERE n.nspname='s02' AND a.grantee=0"
    ).fetchone()[0]
    if public_schema:
        violations.append("PUBLIC schema privilege")
    owned = execute(
        "SELECT count(*) FROM pg_shdepend WHERE dbid=(SELECT oid FROM pg_database WHERE datname=current_database()) "
        "AND refclassid='pg_authid'::regclass AND refobjid=(SELECT oid FROM pg_roles WHERE rolname='s02_app') "
        "AND deptype='o'"
    ).fetchone()[0]
    if owned:
        violations.append("application object ownership")

    relations = execute(
        "SELECT c.oid,c.relname,c.relkind,pg_get_userbyid(c.relowner),c.relrowsecurity,c.relforcerowsecurity FROM pg_class c "
        "JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='s02' "
        "AND c.relkind IN ('r','p','v','m','f','S')"
    ).fetchall()
    if complete and {r[1] for r in relations} != set(TABLE_ACCESS):
        violations.append("unexpected or missing relations")
    for oid, name, kind, owner, rls, force in relations:
        if owner != "s02_migrator":
            violations.append("relation ownership: " + name)
        if name in TABLE_ACCESS and kind != "r":
            violations.append("relation type: " + name)
        if name in TABLE_ACCESS and name != "alembic_version" and not (rls and force):
            violations.append("row security: " + name)
        public_acl = execute(
            "SELECT count(*) FROM pg_class c CROSS JOIN LATERAL aclexplode(c.relacl) a "
            "WHERE c.oid=%s AND a.grantee=0", (oid,)
        ).fetchone()[0]
        if public_acl:
            violations.append("PUBLIC relation privilege: " + name)
        if kind == "S":
            for privilege in ("USAGE", "SELECT", "UPDATE"):
                if execute("SELECT has_sequence_privilege('s02_app',%s,%s)", (oid, privilege)).fetchone()[0]:
                    violations.append("sequence privilege: " + name)
            continue
        allowed = TABLE_ACCESS.get(name, set()) if kind == "r" else set()
        for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER", "MAINTAIN"):
            effective, grant = execute(
                "SELECT has_table_privilege('s02_app',%s,%s), has_table_privilege('s02_app',%s,%s)",
                (oid, privilege, oid, privilege + " WITH GRANT OPTION"),
            ).fetchone()
            if grant or (effective and privilege not in allowed) or (complete and privilege in allowed and not effective):
                violations.append("table privilege: " + name + " " + privilege)
        for column, public_column in execute(
            "SELECT attnum, EXISTS (SELECT 1 FROM aclexplode(attacl) a WHERE a.grantee=0) "
            "FROM pg_attribute WHERE attrelid=%s AND attnum>0 AND NOT attisdropped", (oid,)
        ).fetchall():
            if public_column:
                violations.append("PUBLIC column privilege: " + name)
            for privilege in ("SELECT", "INSERT", "UPDATE", "REFERENCES"):
                effective, grant = execute(
                    "SELECT has_column_privilege('s02_app',%s,%s,%s), "
                    "has_column_privilege('s02_app',%s,%s,%s)",
                    (oid, column, privilege, oid, column, privilege + " WITH GRANT OPTION"),
                ).fetchone()
                if grant or (effective and privilege not in allowed):
                    violations.append("column privilege: " + name + " " + privilege)

    for name, owner, effective in execute(
        "SELECT p.proname,pg_get_userbyid(p.proowner),has_function_privilege('s02_app',p.oid,'EXECUTE') "
        "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='s02'"
    ).fetchall():
        if owner != "s02_migrator" or effective:
            violations.append("routine privilege: " + name)

    outside = execute(
        """SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname NOT IN ('s02','information_schema') AND n.nspname !~ '^pg_'
          AND CASE WHEN c.relkind='S' THEN has_sequence_privilege('s02_app',c.oid,'USAGE, SELECT, UPDATE')
                   WHEN c.relkind IN ('r','p','v','m','f') THEN
                     has_table_privilege('s02_app',c.oid,'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER, MAINTAIN')
                     OR has_any_column_privilege('s02_app',c.oid,'SELECT, INSERT, UPDATE, REFERENCES')
                   ELSE false END"""
    ).fetchone()[0]
    outside_routines = execute(
        "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
        "WHERE n.nspname NOT IN ('s02','information_schema') AND n.nspname !~ '^pg_' "
        "AND has_function_privilege('s02_app',p.oid,'EXECUTE')"
    ).fetchone()[0]
    if outside or outside_routines:
        violations.append("privileges outside S02 schema")

    # Global defaults replace the built-in defaults. Schema defaults add to them.
    defaults = execute(
        """WITH owner AS (SELECT oid FROM pg_roles WHERE rolname='s02_migrator'),
        kinds(kind, fallback) AS (VALUES ('r'::"char",'r'::"char"),('S','s'),('f','f'),('n','n')),
        global_acl AS (
          SELECT coalesce(d.defaclacl, acldefault(k.fallback, o.oid)) AS acl
          FROM owner o CROSS JOIN kinds k LEFT JOIN pg_default_acl d
            ON d.defaclrole=o.oid AND d.defaclnamespace=0 AND d.defaclobjtype=k.kind
        ), schema_acl AS (
          SELECT defaclacl AS acl FROM pg_default_acl
          WHERE defaclrole=(SELECT oid FROM owner)
            AND defaclnamespace=(SELECT oid FROM pg_namespace WHERE nspname='s02')
        )
        SELECT count(*) FROM (SELECT acl FROM global_acl UNION ALL SELECT acl FROM schema_acl) a
        CROSS JOIN LATERAL aclexplode(a.acl) x
        WHERE x.grantee=0 OR x.grantee=(SELECT oid FROM pg_roles WHERE rolname='s02_app')"""
    ).fetchone()[0]
    if defaults:
        violations.append("unsafe default privilege ACL")
    if violations:
        raise RuntimeError("S02 privilege invariant failed: " + "; ".join(sorted(set(violations))))
