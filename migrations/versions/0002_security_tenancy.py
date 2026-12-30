"""Enforce tenant ownership and provision least-privilege database access."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002_security_tenancy"
down_revision = "0001_identity_tenancy"
branch_labels = None
depends_on = None

TENANT_FUNCTION = "public.omnimind_current_tenant()"
WORKSPACE_FUNCTION = "public.omnimind_current_workspace()"


def upgrade() -> None:
    op.execute(
        "DO $$ BEGIN "
        "IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'omnimind_runtime') "
        "OR NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'omnimind_bootstrap') "
        "OR NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'omnimind_test') "
        "THEN RAISE EXCEPTION 'required OmniMind database roles are missing'; END IF; END $$"
    )

    # 0001 was created before runtime roles existed. Its forced policies would hide
    # membership rows from this data migration, so the schema owner temporarily disables
    # RLS inside this transactional migration and reinstates FORCE policies below.
    for table in ("organizations", "memberships", "workspaces"):
        op.execute(sa.text(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY"))

    # A pre-existing user can have memberships in multiple organizations. Split those
    # identities before adding organization ownership, preserving each membership.
    op.execute("ALTER TABLE users DROP CONSTRAINT uq_users_email")
    op.add_column("users", sa.Column("organization_id", postgresql.UUID(as_uuid=True)))
    op.execute(
        "DO $$ DECLARE u RECORD; membership_row RECORD; home_org uuid; copy_id uuid; BEGIN "
        "IF EXISTS (SELECT 1 FROM users AS orphan_user WHERE NOT EXISTS "
        "(SELECT 1 FROM memberships AS old_membership WHERE old_membership.user_id = orphan_user.id)) THEN "
        "RAISE EXCEPTION 'orphan users must be reconciled before tenant migration'; END IF; "
        "FOR u IN SELECT id, email, display_name FROM users LOOP "
        "SELECT organization_id INTO home_org FROM memberships WHERE user_id = u.id "
        "ORDER BY organization_id LIMIT 1; "
        "UPDATE users SET organization_id = home_org WHERE id = u.id; "
        "FOR membership_row IN SELECT id, organization_id FROM memberships WHERE user_id = u.id "
        "AND organization_id <> home_org LOOP "
        "copy_id := gen_random_uuid(); "
        "INSERT INTO users (id, organization_id, email, display_name, created_at, updated_at) "
        "SELECT copy_id, membership_row.organization_id, u.email, u.display_name, now(), now(); "
        "UPDATE memberships SET user_id = copy_id WHERE id = membership_row.id; "
        "END LOOP; END LOOP; END $$"
    )
    op.alter_column("users", "organization_id", nullable=False)
    op.create_unique_constraint("uq_users_org_email", "users", ["organization_id", "email"])
    op.create_unique_constraint("uq_users_org_id", "users", ["organization_id", "id"])
    op.create_foreign_key(
        "fk_users_org", "users", "organizations", ["organization_id"], ["id"], ondelete="CASCADE"
    )
    op.create_index("ix_users_organization_id", "users", ["organization_id"])

    op.drop_constraint("memberships_user_id_fkey", "memberships", type_="foreignkey")
    op.create_foreign_key(
        "fk_memberships_org_user",
        "memberships",
        "users",
        ["organization_id", "user_id"],
        ["organization_id", "id"],
        ondelete="CASCADE",
    )

    op.add_column("api_keys", sa.Column("workspace_id", postgresql.UUID(as_uuid=True)))
    op.add_column("api_keys", sa.Column("key_prefix", sa.String(32)))
    op.add_column(
        "api_keys",
        sa.Column(
            "scopes", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False
        ),
    )
    op.add_column("api_keys", sa.Column("expires_at", sa.DateTime(timezone=True)))
    op.add_column("api_keys", sa.Column("last_used_at", sa.DateTime(timezone=True)))
    op.alter_column("api_keys", "key_hash", new_column_name="key_digest")
    op.execute(
        "UPDATE api_keys SET revoked_at = COALESCE(revoked_at, now()), "
        "key_prefix = 'omni_legacy_' || left(replace(id::text, '-', ''), 12), scopes = '[]'::jsonb"
    )
    op.alter_column("api_keys", "key_prefix", nullable=False)
    op.drop_constraint("uq_api_keys_key_hash", "api_keys", type_="unique")
    op.create_unique_constraint("uq_api_keys_prefix", "api_keys", ["key_prefix"])
    op.create_foreign_key(
        "fk_api_keys_org_workspace",
        "api_keys",
        "workspaces",
        ["organization_id", "workspace_id"],
        ["organization_id", "id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_api_keys_org_active", "api_keys", ["organization_id", "revoked_at", "expires_at"]
    )
    op.create_unique_constraint("uq_api_keys_org_id", "api_keys", ["organization_id", "id"])

    op.create_table(
        "audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True)),
        sa.Column("actor_api_key_id", postgresql.UUID(as_uuid=True)),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("resource_type", sa.String(80), nullable=False),
        sa.Column("resource_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "details", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["organization_id", "workspace_id"],
            ["workspaces.organization_id", "workspaces.id"],
            name="fk_audit_events_org_workspace",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "actor_api_key_id"],
            ["api_keys.organization_id", "api_keys.id"],
            name="fk_audit_events_actor_key",
        ),
    )
    op.create_index(
        "ix_audit_events_org_created", "audit_events", ["organization_id", "created_at"]
    )

    for table in (
        "organizations",
        "users",
        "memberships",
        "workspaces",
        "api_keys",
        "audit_events",
    ):
        op.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
        op.execute(sa.text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
    for table, policy in (
        ("organizations", "tenant_organization_select"),
        ("organizations", "tenant_organization_insert"),
        ("memberships", "tenant_membership_access"),
        ("workspaces", "tenant_workspace_access"),
    ):
        op.execute(sa.text(f"DROP POLICY IF EXISTS {policy} ON {table}"))
    # The migration principal is the SECURITY DEFINER owner. Its explicit policies
    # permit only the audited database functions below to perform privileged work.
    for table in (
        "organizations",
        "users",
        "memberships",
        "workspaces",
        "api_keys",
        "audit_events",
    ):
        op.execute(
            f"CREATE POLICY migration_{table}_access ON {table} FOR ALL TO omnimind_migrator "
            "USING (true) WITH CHECK (true)"
        )
    op.execute(
        "CREATE FUNCTION public.omnimind_current_tenant() RETURNS uuid LANGUAGE sql STABLE "
        "SECURITY DEFINER SET search_path = pg_catalog, public AS $$ "
        "SELECT k.organization_id FROM public.api_keys AS k "
        "WHERE k.id = NULLIF(current_setting('omnimind.api_key_id', true), '')::uuid "
        "AND k.key_digest = NULLIF(current_setting('omnimind.api_key_digest', true), '') "
        "AND k.revoked_at IS NULL AND (k.expires_at IS NULL OR k.expires_at > statement_timestamp()) "
        "LIMIT 1 $$"
    )
    op.execute("ALTER FUNCTION public.omnimind_current_tenant() OWNER TO omnimind_migrator")
    op.execute(
        "CREATE FUNCTION public.omnimind_current_workspace() RETURNS uuid LANGUAGE sql STABLE "
        "SECURITY DEFINER SET search_path = pg_catalog, public AS $$ "
        "SELECT k.workspace_id FROM public.api_keys AS k "
        "WHERE k.id = NULLIF(current_setting('omnimind.api_key_id', true), '')::uuid "
        "AND k.key_digest = NULLIF(current_setting('omnimind.api_key_digest', true), '') "
        "AND k.revoked_at IS NULL AND (k.expires_at IS NULL OR k.expires_at > statement_timestamp()) "
        "LIMIT 1 $$"
    )
    op.execute("ALTER FUNCTION public.omnimind_current_workspace() OWNER TO omnimind_migrator")
    op.execute(
        "CREATE POLICY tenant_organization_access ON organizations FOR ALL TO omnimind_runtime, omnimind_test "
        f"USING (id = {TENANT_FUNCTION}) WITH CHECK (id = {TENANT_FUNCTION})"
    )
    for table in ("users", "memberships"):
        op.execute(
            f"CREATE POLICY tenant_{table}_access ON {table} FOR ALL "
            "TO omnimind_runtime, omnimind_test "
            f"USING (organization_id = {TENANT_FUNCTION}) "
            f"WITH CHECK (organization_id = {TENANT_FUNCTION})"
        )
    op.execute(
        "CREATE POLICY tenant_workspaces_access ON workspaces FOR ALL TO omnimind_runtime, omnimind_test "
        f"USING (organization_id = {TENANT_FUNCTION} AND "
        f"({WORKSPACE_FUNCTION} IS NULL OR id = {WORKSPACE_FUNCTION})) "
        f"WITH CHECK (organization_id = {TENANT_FUNCTION} AND "
        f"({WORKSPACE_FUNCTION} IS NULL OR id = {WORKSPACE_FUNCTION}))"
    )
    op.execute(
        "CREATE POLICY tenant_api_keys_access ON api_keys FOR ALL TO omnimind_runtime, omnimind_test "
        f"USING (organization_id = {TENANT_FUNCTION} AND "
        f"({WORKSPACE_FUNCTION} IS NULL OR workspace_id = {WORKSPACE_FUNCTION})) "
        f"WITH CHECK (organization_id = {TENANT_FUNCTION} AND "
        f"({WORKSPACE_FUNCTION} IS NULL OR workspace_id = {WORKSPACE_FUNCTION}))"
    )
    op.execute(
        "CREATE POLICY tenant_audit_events_access ON audit_events FOR ALL TO omnimind_runtime, omnimind_test "
        f"USING (organization_id = {TENANT_FUNCTION} AND "
        f"({WORKSPACE_FUNCTION} IS NULL OR workspace_id = {WORKSPACE_FUNCTION})) "
        f"WITH CHECK (organization_id = {TENANT_FUNCTION} AND "
        f"({WORKSPACE_FUNCTION} IS NULL OR workspace_id = {WORKSPACE_FUNCTION}))"
    )
    op.execute(
        "CREATE FUNCTION public.omnimind_authenticate_api_key(p_key_id uuid, p_digest text) "
        "RETURNS TABLE (organization_id uuid, api_key_id uuid, workspace_id uuid, scopes jsonb) "
        "LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public AS $$ "
        "UPDATE public.api_keys AS k SET last_used_at = clock_timestamp() "
        "WHERE k.id = p_key_id AND k.key_digest = p_digest AND k.revoked_at IS NULL "
        "AND (k.expires_at IS NULL OR k.expires_at > clock_timestamp()) "
        "RETURNING k.organization_id, k.id, k.workspace_id, k.scopes $$"
    )
    op.execute(
        "ALTER FUNCTION public.omnimind_authenticate_api_key(uuid, text) OWNER TO omnimind_migrator"
    )
    op.execute(
        "CREATE FUNCTION public.omnimind_bootstrap_organization("
        "p_org_id uuid, p_org_name text, p_slug text, p_user_id uuid, p_email text, "
        "p_display_name text, p_key_id uuid, p_key_prefix text, p_key_digest text, "
        "p_scopes jsonb, p_expires_at timestamptz) "
        "RETURNS TABLE (id uuid, name varchar(200), slug varchar(80), created_at timestamptz) "
        "LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$ "
        "BEGIN "
        "INSERT INTO public.organizations(id, name, slug) VALUES (p_org_id, p_org_name, p_slug); "
        "INSERT INTO public.users(id, organization_id, email, display_name) "
        "VALUES (p_user_id, p_org_id, lower(p_email), p_display_name); "
        "INSERT INTO public.memberships(id, organization_id, user_id, role) "
        "VALUES (gen_random_uuid(), p_org_id, p_user_id, 'owner'); "
        "INSERT INTO public.api_keys(id, organization_id, name, key_prefix, key_digest, scopes, expires_at) "
        "VALUES (p_key_id, p_org_id, 'Initial owner key', p_key_prefix, p_key_digest, p_scopes, p_expires_at); "
        "INSERT INTO public.audit_events(id, organization_id, action, resource_type, resource_id, details) "
        "VALUES (gen_random_uuid(), p_org_id, 'organization.created', 'organization', p_org_id, "
        "jsonb_build_object('owner_user_id', p_user_id, 'initial_api_key_id', p_key_id)); "
        "RETURN QUERY SELECT o.id, o.name, o.slug, o.created_at FROM public.organizations o WHERE o.id = p_org_id; "
        "END $$"
    )
    op.execute(
        "ALTER FUNCTION public.omnimind_bootstrap_organization(uuid, text, text, uuid, text, text, uuid, text, text, jsonb, timestamptz) "
        "OWNER TO omnimind_migrator"
    )
    op.execute("REVOKE ALL ON FUNCTION public.omnimind_current_tenant() FROM PUBLIC")
    op.execute("REVOKE ALL ON FUNCTION public.omnimind_current_workspace() FROM PUBLIC")
    op.execute(
        "REVOKE ALL ON FUNCTION public.omnimind_authenticate_api_key(uuid, text) FROM PUBLIC"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.omnimind_bootstrap_organization(uuid, text, text, uuid, text, text, uuid, text, text, jsonb, timestamptz) FROM PUBLIC"
    )

    op.execute(
        "GRANT USAGE ON SCHEMA public TO omnimind_runtime, omnimind_bootstrap, omnimind_test"
    )
    op.execute("GRANT SELECT, UPDATE ON organizations TO omnimind_runtime, omnimind_test")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON users, memberships, workspaces, api_keys "
        "TO omnimind_runtime, omnimind_test"
    )
    op.execute("GRANT SELECT, INSERT ON audit_events TO omnimind_runtime, omnimind_test")
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.omnimind_current_tenant() TO omnimind_runtime, omnimind_test"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.omnimind_current_workspace() TO omnimind_runtime, omnimind_test"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.omnimind_authenticate_api_key(uuid, text) "
        "TO omnimind_runtime, omnimind_test"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.omnimind_bootstrap_organization(uuid, text, text, uuid, text, text, uuid, text, text, jsonb, timestamptz) "
        "TO omnimind_bootstrap"
    )


def downgrade() -> None:
    raise RuntimeError(
        "0002 is intentionally irreversible: it tenant-splits user identities and revokes legacy keys"
    )
