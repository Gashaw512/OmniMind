"""Add tenant-owned knowledge bases and searchable uploaded documents."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003_knowledge_documents"
down_revision = "0002_security_tenancy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "knowledge_bases",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True)),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.String(2000)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("organization_id", "id", name="uq_knowledge_bases_org_id"),
        sa.UniqueConstraint(
            "organization_id", "workspace_id", "id", name="uq_knowledge_bases_scope_id"
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "workspace_id"],
            ["workspaces.organization_id", "workspaces.id"],
            match="FULL",
            ondelete="CASCADE",
            name="fk_knowledge_bases_org_workspace",
        ),
    )
    op.create_index(
        "ix_knowledge_bases_org_created", "knowledge_bases", ["organization_id", "created_at"]
    )

    op.create_table(
        "documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("knowledge_base_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(120), nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("object_key", sa.String(600), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("error_message", sa.String(1000)),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("organization_id", "id", name="uq_documents_org_id"),
        sa.UniqueConstraint("knowledge_base_id", "checksum", name="uq_documents_kb_checksum"),
        sa.ForeignKeyConstraint(
            ["organization_id", "knowledge_base_id"],
            ["knowledge_bases.organization_id", "knowledge_bases.id"],
            ondelete="CASCADE",
            name="fk_documents_org_knowledge_base",
        ),
    )
    op.create_index("ix_documents_org_status", "documents", ["organization_id", "status"])

    op.create_table(
        "document_chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_document_chunks_order"),
        sa.ForeignKeyConstraint(
            ["organization_id", "document_id"],
            ["documents.organization_id", "documents.id"],
            ondelete="CASCADE",
            name="fk_document_chunks_org_document",
        ),
    )
    op.create_index(
        "ix_document_chunks_org_document", "document_chunks", ["organization_id", "document_id"]
    )

    for table in ("knowledge_bases", "documents", "document_chunks"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY migration_{table}_access ON {table} FOR ALL TO omnimind_migrator USING (true) WITH CHECK (true)"
        )
    tenant = "public.omnimind_current_tenant()"
    workspace = "public.omnimind_current_workspace()"
    op.execute(
        "CREATE POLICY tenant_knowledge_bases_access ON knowledge_bases FOR ALL TO omnimind_runtime, omnimind_test "
        f"USING (organization_id = {tenant} AND ({workspace} IS NULL OR workspace_id = {workspace})) "
        f"WITH CHECK (organization_id = {tenant} AND ({workspace} IS NULL OR workspace_id = {workspace}))"
    )
    op.execute(
        "CREATE POLICY tenant_documents_access ON documents FOR ALL TO omnimind_runtime, omnimind_test "
        f"USING (organization_id = {tenant} AND EXISTS (SELECT 1 FROM knowledge_bases kb "
        f"WHERE kb.organization_id = documents.organization_id AND kb.id = documents.knowledge_base_id "
        f"AND ({workspace} IS NULL OR kb.workspace_id = {workspace}))) "
        f"WITH CHECK (organization_id = {tenant} AND EXISTS (SELECT 1 FROM knowledge_bases kb "
        f"WHERE kb.organization_id = documents.organization_id AND kb.id = documents.knowledge_base_id "
        f"AND ({workspace} IS NULL OR kb.workspace_id = {workspace})))"
    )
    op.execute(
        "CREATE POLICY tenant_document_chunks_access ON document_chunks FOR ALL TO omnimind_runtime, omnimind_test "
        f"USING (organization_id = {tenant} AND EXISTS (SELECT 1 FROM documents d "
        f"WHERE d.organization_id = document_chunks.organization_id AND d.id = document_chunks.document_id)) "
        f"WITH CHECK (organization_id = {tenant} AND EXISTS (SELECT 1 FROM documents d "
        f"WHERE d.organization_id = document_chunks.organization_id AND d.id = document_chunks.document_id))"
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON knowledge_bases, documents, document_chunks TO omnimind_runtime, omnimind_test"
    )


def downgrade() -> None:
    for table in ("document_chunks", "documents", "knowledge_bases"):
        op.drop_table(table)
