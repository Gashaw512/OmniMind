"""Allow knowledge bases to be organization-scoped without a workspace."""

from alembic import op

revision = "0007_nullable_kb_workspace"
down_revision = "0006_job_returning"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("fk_knowledge_bases_org_workspace", "knowledge_bases", type_="foreignkey")
    op.create_foreign_key(
        "fk_knowledge_bases_org_workspace",
        "knowledge_bases",
        "workspaces",
        ["organization_id", "workspace_id"],
        ["organization_id", "id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.execute(
        "DO $$ BEGIN IF EXISTS (SELECT 1 FROM public.knowledge_bases "
        "WHERE workspace_id IS NULL) THEN RAISE EXCEPTION "
        "'cannot restore MATCH FULL while organization-scoped knowledge bases exist'; "
        "END IF; END $$"
    )
    op.drop_constraint("fk_knowledge_bases_org_workspace", "knowledge_bases", type_="foreignkey")
    op.create_foreign_key(
        "fk_knowledge_bases_org_workspace",
        "knowledge_bases",
        "workspaces",
        ["organization_id", "workspace_id"],
        ["organization_id", "id"],
        match="FULL",
        ondelete="CASCADE",
    )
