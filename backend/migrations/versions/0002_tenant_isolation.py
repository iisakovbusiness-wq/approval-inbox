"""Keep tenants apart in the database itself.

FORCE applies the policies to the table owner as well, so the migration role sees no tenant data
either. The app role gets no more than it needs: the audit trail is insert and read only, and of a
request it may only change what a review changes, never what the sender wrote.

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TENANT_TABLES = ("requests", "audit_events")


def upgrade() -> None:
    # After a transaction the setting is an empty string, not NULL. Both must match no row.
    op.execute(
        """
        CREATE FUNCTION current_tenant_id() RETURNS uuid
        LANGUAGE sql STABLE
        RETURN NULLIF(current_setting('app.tenant_id', true), '')::uuid
        """
    )
    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ALTER COLUMN tenant_id SET DEFAULT current_tenant_id()")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation ON {table}
            USING (tenant_id = current_tenant_id())
            WITH CHECK (tenant_id = current_tenant_id())
            """
        )

    op.execute("GRANT SELECT ON tenants TO inbox_app")
    op.execute("GRANT SELECT, INSERT, UPDATE (status, version) ON requests TO inbox_app")
    op.execute("GRANT SELECT, INSERT ON audit_events TO inbox_app")


def downgrade() -> None:
    op.execute("REVOKE ALL ON tenants, requests, audit_events FROM inbox_app")
    for table in TENANT_TABLES:
        op.execute(f"DROP POLICY tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} ALTER COLUMN tenant_id DROP DEFAULT")
    op.execute("DROP FUNCTION current_tenant_id()")
