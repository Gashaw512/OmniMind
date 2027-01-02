"""Add organization-scoped external user identities and stable API-key lineage."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008_verified_user_identity"
down_revision = "0007_nullable_kb_workspace"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.add_column("api_keys", sa.Column("application_id", postgresql.UUID(as_uuid=True)))
    op.execute("UPDATE public.api_keys SET application_id = id WHERE application_id IS NULL")
    op.alter_column("api_keys", "application_id", nullable=False)
    op.create_index(
        "ix_api_keys_org_application_id", "api_keys", ["organization_id", "application_id"]
    )

    op.add_column("audit_events", sa.Column("actor_user_id", postgresql.UUID(as_uuid=True)))
    op.create_foreign_key(
        "fk_audit_events_actor_user",
        "audit_events",
        "users",
        ["organization_id", "actor_user_id"],
        ["organization_id", "id"],
    )

    op.create_table(
        "external_user_identities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("issuer", sa.String(500), nullable=False),
        sa.Column("subject", sa.String(500), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint(
            "organization_id", "issuer", "subject", name="uq_external_identity_org_issuer_subject"
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "user_id"],
            ["users.organization_id", "users.id"],
            ondelete="CASCADE",
            name="fk_external_identity_org_user",
        ),
    )
    op.create_index(
        "ix_external_identity_org_user", "external_user_identities", ["organization_id", "user_id"]
    )
    op.execute("ALTER TABLE external_user_identities ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE external_user_identities FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY migration_external_user_identities_access "
        "ON external_user_identities FOR ALL TO omnimind_migrator "
        "USING (true) WITH CHECK (true)"
    )
    op.execute(
        "CREATE POLICY tenant_external_user_identities_access "
        "ON external_user_identities FOR ALL TO omnimind_runtime, omnimind_test "
        "USING (organization_id = public.omnimind_current_tenant()) "
        "WITH CHECK (organization_id = public.omnimind_current_tenant())"
    )
    op.execute("GRANT SELECT ON external_user_identities TO omnimind_runtime")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON external_user_identities TO omnimind_test")

    # Runtime routes do not manage users or rebind credential lineage. The admin
    # command uses the separately held migration credential for those operations.
    op.execute("REVOKE UPDATE ON users FROM omnimind_runtime")
    op.execute("REVOKE UPDATE ON api_keys FROM omnimind_runtime")
    op.execute("GRANT UPDATE (revoked_at, updated_at) ON api_keys TO omnimind_runtime")

    op.execute("DROP FUNCTION public.omnimind_authenticate_api_key(uuid, text)")
    op.execute(
        "CREATE FUNCTION public.omnimind_authenticate_api_key(p_key_id uuid, p_digest text) "
        "RETURNS TABLE (organization_id uuid, api_key_id uuid, application_id uuid, "
        "workspace_id uuid, scopes jsonb) LANGUAGE sql SECURITY DEFINER "
        "SET search_path = pg_catalog, public AS $$ "
        "UPDATE public.api_keys AS k SET last_used_at = clock_timestamp() "
        "WHERE k.id = p_key_id AND k.key_digest = p_digest AND k.revoked_at IS NULL "
        "AND (k.expires_at IS NULL OR k.expires_at > clock_timestamp()) "
        "RETURNING k.organization_id, k.id, k.application_id, k.workspace_id, k.scopes $$"
    )
    op.execute(
        "ALTER FUNCTION public.omnimind_authenticate_api_key(uuid, text) OWNER TO omnimind_migrator"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.omnimind_authenticate_api_key(uuid, text) FROM PUBLIC"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.omnimind_authenticate_api_key(uuid, text) "
        "TO omnimind_runtime, omnimind_test"
    )

    op.execute(
        "CREATE OR REPLACE FUNCTION public.omnimind_bootstrap_organization("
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
        "INSERT INTO public.api_keys(id, application_id, organization_id, name, key_prefix, "
        "key_digest, scopes, expires_at) "
        "VALUES (p_key_id, p_key_id, p_org_id, 'Initial owner key', p_key_prefix, "
        "p_key_digest, p_scopes, p_expires_at); "
        "INSERT INTO public.audit_events("
        "id, organization_id, action, resource_type, resource_id, details) "
        "VALUES (gen_random_uuid(), p_org_id, 'organization.created', 'organization', p_org_id, "
        "jsonb_build_object('owner_user_id', p_user_id, 'initial_api_key_id', p_key_id)); "
        "RETURN QUERY SELECT o.id, o.name, o.slug, o.created_at "
        "FROM public.organizations o WHERE o.id = p_org_id; "
        "END $$"
    )
    op.execute(
        "ALTER FUNCTION public.omnimind_bootstrap_organization(uuid, text, text, uuid, text, "
        "text, uuid, text, text, jsonb, timestamptz) OWNER TO omnimind_migrator"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.omnimind_bootstrap_organization(uuid, text, text, uuid, "
        "text, text, uuid, text, text, jsonb, timestamptz) FROM PUBLIC"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.omnimind_bootstrap_organization(uuid, text, text, "
        "uuid, text, text, uuid, text, text, jsonb, timestamptz) TO omnimind_bootstrap"
    )


def downgrade() -> None:
    raise RuntimeError(
        "0008 is intentionally irreversible: application-key lineage and external identity links "
        "must not be discarded implicitly"
    )
