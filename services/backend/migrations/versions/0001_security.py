"""S02 identity, membership and synthetic tenant isolation."""
from alembic import op

revision = "0001_security"
down_revision = None
branch_labels = None
depends_on = None

ACTOR = "nullif(current_setting('app.actor_id', true), '')::uuid"
ORG = "nullif(current_setting('app.organization_id', true), '')::uuid"


def upgrade():
    statements = [
        "CREATE TABLE s02.actors (id uuid CONSTRAINT actors_pk PRIMARY KEY, active boolean NOT NULL)",
        "CREATE TABLE s02.organizations (id uuid CONSTRAINT organizations_pk PRIMARY KEY, active boolean NOT NULL)",
        """CREATE TABLE s02.memberships (
            organization_id uuid NOT NULL, actor_id uuid NOT NULL, role text NOT NULL,
            active boolean NOT NULL,
            CONSTRAINT memberships_pk PRIMARY KEY (organization_id, actor_id),
            CONSTRAINT memberships_org_fk FOREIGN KEY (organization_id) REFERENCES s02.organizations(id),
            CONSTRAINT memberships_actor_fk FOREIGN KEY (actor_id) REFERENCES s02.actors(id),
            CONSTRAINT memberships_role_ck CHECK (role IN ('owner','employee','denied')))""",
        """CREATE TABLE s02.synthetic_records (
            id uuid NOT NULL, organization_id uuid NOT NULL, value text NOT NULL,
            CONSTRAINT synthetic_records_pk PRIMARY KEY (id),
            CONSTRAINT synthetic_records_tenant_uq UNIQUE (organization_id, id),
            CONSTRAINT synthetic_records_org_fk FOREIGN KEY (organization_id) REFERENCES s02.organizations(id))""",
        """CREATE TABLE s02.synthetic_links (
            id uuid CONSTRAINT synthetic_links_pk PRIMARY KEY, organization_id uuid NOT NULL,
            record_id uuid NOT NULL,
            CONSTRAINT synthetic_links_record_fk FOREIGN KEY (organization_id, record_id)
            REFERENCES s02.synthetic_records(organization_id, id))""",
    ]
    for statement in statements:
        op.execute(statement)
    for table in ("actors", "organizations", "memberships", "synthetic_records", "synthetic_links"):
        op.execute(f"ALTER TABLE s02.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE s02.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON s02.{table} FROM PUBLIC")
        op.execute(f"GRANT SELECT ON s02.{table} TO s02_app")
    op.execute(f"CREATE POLICY actor_self ON s02.actors FOR SELECT USING (id = {ACTOR})")
    op.execute(f"CREATE POLICY membership_self ON s02.memberships FOR SELECT USING (actor_id = {ACTOR})")
    op.execute("""CREATE POLICY organization_member ON s02.organizations FOR SELECT USING (
        active AND EXISTS (SELECT 1 FROM s02.memberships m JOIN s02.actors a ON a.id = m.actor_id
          WHERE m.organization_id = organizations.id AND m.active AND a.active))""")
    predicate = f"""organization_id = {ORG} AND EXISTS (
        SELECT 1 FROM s02.memberships m
        JOIN s02.actors a ON a.id = m.actor_id
        JOIN s02.organizations o ON o.id = m.organization_id
        WHERE m.organization_id = {{table}}.organization_id AND m.actor_id = {ACTOR}
          AND m.active AND a.active AND o.active)"""
    for table in ("synthetic_records", "synthetic_links"):
        condition = predicate.format(table=table)
        op.execute(f"CREATE POLICY tenant_access ON s02.{table} FOR ALL "
                   f"USING ({condition}) WITH CHECK ({condition})")
        op.execute(f"GRANT INSERT, UPDATE, DELETE ON s02.{table} TO s02_app")


def downgrade():
    raise RuntimeError("Destructive downgrade requires a separately approved recovery plan")
