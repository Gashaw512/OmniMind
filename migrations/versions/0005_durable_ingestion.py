"""Add immutable document revisions and PostgreSQL-backed ingestion jobs."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005_durable_ingestion"
down_revision = "0004_document_search_index"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles "
        "WHERE rolname = 'omnimind_worker') THEN "
        "RAISE EXCEPTION 'required OmniMind worker database role is missing'; "
        "END IF; END $$"
    )
    op.create_table(
        "document_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(120), nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("object_key", sa.String(600), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("error_message", sa.String(1000)),
        sa.Column("processing_generation", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("document_id", "version_number", name="uq_document_versions_number"),
        sa.UniqueConstraint(
            "organization_id", "document_id", "id", name="uq_document_versions_scope_id"
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "document_id"],
            ["documents.organization_id", "documents.id"],
            ondelete="CASCADE",
            name="fk_document_versions_org_document",
        ),
        sa.CheckConstraint("version_number > 0", name="ck_document_versions_positive_number"),
        sa.CheckConstraint(
            "processing_generation > 0", name="ck_document_versions_positive_generation"
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'processing', 'completed', 'failed')",
            name="ck_document_versions_status",
        ),
    )
    op.create_index(
        "ix_document_versions_org_document",
        "document_versions",
        ["organization_id", "document_id"],
    )
    op.execute(
        "CREATE FUNCTION public.omnimind_guard_document_version_identity() RETURNS trigger "
        "LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$ BEGIN "
        "IF ROW(NEW.organization_id, NEW.document_id, NEW.version_number, NEW.filename, "
        "NEW.content_type, NEW.checksum, NEW.object_key, NEW.metadata_json, NEW.created_at) "
        "IS DISTINCT FROM ROW(OLD.organization_id, OLD.document_id, OLD.version_number, "
        "OLD.filename, OLD.content_type, OLD.checksum, OLD.object_key, OLD.metadata_json, "
        "OLD.created_at) THEN RAISE EXCEPTION 'document version identity is immutable'; "
        "END IF; RETURN NEW; END $$"
    )
    op.execute(
        "ALTER FUNCTION public.omnimind_guard_document_version_identity() OWNER TO omnimind_migrator"
    )
    op.execute(
        "CREATE TRIGGER document_version_identity_immutable BEFORE UPDATE ON document_versions "
        "FOR EACH ROW EXECUTE FUNCTION public.omnimind_guard_document_version_identity()"
    )
    op.add_column("documents", sa.Column("current_version_id", postgresql.UUID(as_uuid=True)))
    op.execute(
        "INSERT INTO document_versions "
        "(id, organization_id, document_id, version_number, filename, content_type, checksum, "
        "object_key, status, error_message, metadata_json) "
        "SELECT gen_random_uuid(), organization_id, id, 1, filename, content_type, checksum, "
        "object_key, CASE WHEN status = 'processing' THEN 'queued' ELSE status END, "
        "error_message, metadata_json FROM documents"
    )
    op.execute(
        "UPDATE documents d SET current_version_id = v.id, "
        "status = CASE WHEN d.status = 'processing' THEN 'queued' ELSE d.status END "
        "FROM document_versions v WHERE v.organization_id = d.organization_id "
        "AND v.document_id = d.id AND v.version_number = 1 "
        "AND d.status = 'completed'"
    )
    op.execute("UPDATE documents SET status = 'queued' WHERE status = 'processing'")
    op.create_foreign_key(
        "fk_documents_current_version",
        "documents",
        "document_versions",
        ["organization_id", "id", "current_version_id"],
        ["organization_id", "document_id", "id"],
    )

    op.add_column(
        "document_chunks", sa.Column("document_version_id", postgresql.UUID(as_uuid=True))
    )
    op.execute(
        "UPDATE document_chunks c SET document_version_id = v.id FROM document_versions v "
        "WHERE v.organization_id = c.organization_id AND v.document_id = c.document_id "
        "AND v.version_number = 1"
    )
    op.alter_column("document_chunks", "document_version_id", nullable=False)
    op.create_foreign_key(
        "fk_document_chunks_version",
        "document_chunks",
        "document_versions",
        ["organization_id", "document_id", "document_version_id"],
        ["organization_id", "document_id", "id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_document_chunks_version_order",
        "document_chunks",
        ["document_version_id", "chunk_index"],
    )
    op.drop_constraint("uq_document_chunks_order", "document_chunks", type_="unique")
    op.create_index("ix_document_chunks_version", "document_chunks", ["document_version_id"])

    op.create_table(
        "ingestion_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("generation", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(24), nullable=False, server_default="queued"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column(
            "available_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("locked_at", sa.DateTime(timezone=True)),
        sa.Column("locked_by", sa.String(120)),
        sa.Column("last_error", sa.String(1000)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint(
            "document_version_id", "generation", name="uq_ingestion_jobs_version_generation"
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "document_id", "document_version_id"],
            [
                "document_versions.organization_id",
                "document_versions.document_id",
                "document_versions.id",
            ],
            ondelete="CASCADE",
            name="fk_ingestion_jobs_version",
        ),
        sa.CheckConstraint(
            "state IN ('queued', 'processing', 'completed', 'failed')",
            name="ck_ingestion_jobs_state",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_ingestion_jobs_attempt_count"),
        sa.CheckConstraint("max_attempts > 0", name="ck_ingestion_jobs_max_attempts"),
    )
    op.create_index(
        "ix_ingestion_jobs_claim", "ingestion_jobs", ["state", "available_at", "created_at"]
    )
    op.create_index(
        "ix_ingestion_jobs_org_document", "ingestion_jobs", ["organization_id", "document_id"]
    )
    op.execute(
        "INSERT INTO ingestion_jobs "
        "(id, organization_id, document_id, document_version_id, generation) "
        "SELECT gen_random_uuid(), d.organization_id, d.id, v.id, v.processing_generation "
        "FROM documents d JOIN document_versions v ON v.document_id = d.id "
        "WHERE d.status = 'queued'"
    )

    for table in ("document_versions", "ingestion_jobs"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY migration_{table}_access ON {table} FOR ALL TO omnimind_migrator "
            "USING (true) WITH CHECK (true)"
        )
    op.execute(
        "CREATE OR REPLACE FUNCTION public.omnimind_current_tenant() RETURNS uuid "
        "LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public AS $$ "
        "SELECT CASE WHEN session_user = 'omnimind_worker' "
        "THEN (SELECT j.organization_id FROM public.ingestion_jobs j "
        "WHERE j.id = NULLIF(current_setting('omnimind.worker_job_id', true), '')::uuid "
        "AND j.organization_id = NULLIF(current_setting('omnimind.worker_organization_id', true), '')::uuid "
        "AND j.locked_by = NULLIF(current_setting('omnimind.worker_id', true), '') "
        "AND j.state = 'processing' LIMIT 1) "
        "ELSE (SELECT k.organization_id FROM public.api_keys AS k "
        "WHERE k.id = NULLIF(current_setting('omnimind.api_key_id', true), '')::uuid "
        "AND k.key_digest = NULLIF(current_setting('omnimind.api_key_digest', true), '') "
        "AND k.revoked_at IS NULL "
        "AND (k.expires_at IS NULL OR k.expires_at > statement_timestamp()) LIMIT 1) END $$"
    )
    op.execute(
        "ALTER POLICY tenant_documents_access ON documents "
        "TO omnimind_runtime, omnimind_test, omnimind_worker"
    )
    op.execute(
        "ALTER POLICY tenant_knowledge_bases_access ON knowledge_bases "
        "TO omnimind_runtime, omnimind_test, omnimind_worker"
    )
    op.execute(
        "ALTER POLICY tenant_document_chunks_access ON document_chunks "
        "TO omnimind_runtime, omnimind_test, omnimind_worker"
    )
    op.execute(
        "CREATE POLICY tenant_document_versions_access ON document_versions "
        "FOR ALL TO omnimind_runtime, omnimind_test, omnimind_worker "
        "USING (organization_id = public.omnimind_current_tenant() AND EXISTS ("
        "SELECT 1 FROM public.documents d JOIN public.knowledge_bases kb "
        "ON kb.organization_id = d.organization_id AND kb.id = d.knowledge_base_id "
        "WHERE d.organization_id = document_versions.organization_id "
        "AND d.id = document_versions.document_id AND ("
        "public.omnimind_current_workspace() IS NULL OR "
        "kb.workspace_id = public.omnimind_current_workspace()))) "
        "WITH CHECK (organization_id = public.omnimind_current_tenant() AND EXISTS ("
        "SELECT 1 FROM public.documents d JOIN public.knowledge_bases kb "
        "ON kb.organization_id = d.organization_id AND kb.id = d.knowledge_base_id "
        "WHERE d.organization_id = document_versions.organization_id "
        "AND d.id = document_versions.document_id AND ("
        "public.omnimind_current_workspace() IS NULL OR "
        "kb.workspace_id = public.omnimind_current_workspace())))"
    )
    op.execute(
        "CREATE POLICY tenant_ingestion_jobs_access ON ingestion_jobs "
        "FOR ALL TO omnimind_runtime, omnimind_test, omnimind_worker "
        "USING (organization_id = public.omnimind_current_tenant() AND EXISTS ("
        "SELECT 1 FROM public.knowledge_bases kb WHERE kb.organization_id = ingestion_jobs.organization_id "
        "AND kb.id = (SELECT d.knowledge_base_id FROM public.documents d "
        "WHERE d.organization_id = ingestion_jobs.organization_id AND d.id = ingestion_jobs.document_id) "
        "AND (public.omnimind_current_workspace() IS NULL OR kb.workspace_id = public.omnimind_current_workspace()))) "
        "WITH CHECK (organization_id = public.omnimind_current_tenant() AND EXISTS ("
        "SELECT 1 FROM public.knowledge_bases kb WHERE kb.organization_id = ingestion_jobs.organization_id "
        "AND kb.id = (SELECT d.knowledge_base_id FROM public.documents d "
        "WHERE d.organization_id = ingestion_jobs.organization_id AND d.id = ingestion_jobs.document_id) "
        "AND (public.omnimind_current_workspace() IS NULL OR kb.workspace_id = public.omnimind_current_workspace())))"
    )
    op.execute(
        "CREATE FUNCTION public.omnimind_claim_ingestion_job(p_worker_id text, p_lease_seconds integer) "
        "RETURNS TABLE(job_id uuid, organization_id uuid, document_id uuid, "
        "document_version_id uuid, generation integer, attempt_count integer, max_attempts integer) "
        "LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$ "
        "BEGIN "
        "IF session_user <> 'omnimind_worker' OR p_lease_seconds IS NULL "
        "OR p_lease_seconds < 30 OR p_lease_seconds > 3600 "
        "OR p_worker_id IS NULL OR length(p_worker_id) < 1 OR length(p_worker_id) > 120 THEN "
        "RAISE EXCEPTION 'invalid ingestion worker claim'; END IF; "
        "WITH expired AS (UPDATE public.ingestion_jobs j SET state = 'failed', "
        "last_error = 'Worker lease expired after retry limit', finished_at = clock_timestamp(), "
        "locked_at = NULL, locked_by = NULL, updated_at = clock_timestamp() "
        "WHERE j.state = 'processing' AND j.attempt_count >= j.max_attempts "
        "AND j.locked_at < clock_timestamp() - make_interval(secs => p_lease_seconds) "
        "RETURNING j.organization_id, j.document_id, j.document_version_id, j.generation) "
        "UPDATE public.document_versions v SET status = 'failed', "
        "error_message = 'Worker lease expired after retry limit', updated_at = clock_timestamp() "
        "FROM expired e WHERE v.organization_id = e.organization_id "
        "AND v.document_id = e.document_id AND v.id = e.document_version_id "
        "AND v.processing_generation = e.generation; "
        "UPDATE public.documents d SET status = 'failed', "
        "error_message = 'Worker lease expired after retry limit', updated_at = clock_timestamp() "
        "WHERE d.status = 'processing' AND EXISTS (SELECT 1 FROM public.document_versions v "
        "WHERE v.organization_id = d.organization_id AND v.document_id = d.id "
        "AND v.status = 'failed' AND v.version_number = (SELECT max(v2.version_number) "
        "FROM public.document_versions v2 WHERE v2.document_id = d.id)); "
        "RETURN QUERY WITH candidate AS (SELECT j.id FROM public.ingestion_jobs j "
        "WHERE ((j.state = 'queued' AND j.available_at <= clock_timestamp()) OR "
        "(j.state = 'processing' AND j.locked_at < clock_timestamp() - make_interval(secs => p_lease_seconds))) "
        "AND j.attempt_count < j.max_attempts ORDER BY j.available_at, j.created_at "
        "FOR UPDATE SKIP LOCKED LIMIT 1) "
        "UPDATE public.ingestion_jobs j SET state = 'processing', attempt_count = j.attempt_count + 1, "
        "locked_at = clock_timestamp(), locked_by = p_worker_id, updated_at = clock_timestamp() "
        "FROM candidate c WHERE j.id = c.id RETURNING j.id, j.organization_id, j.document_id, "
        "j.document_version_id, j.generation, j.attempt_count, j.max_attempts; "
        "END $$"
    )
    op.execute(
        "ALTER FUNCTION public.omnimind_claim_ingestion_job(text, integer) OWNER TO omnimind_migrator"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.omnimind_claim_ingestion_job(text, integer) FROM PUBLIC"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.omnimind_claim_ingestion_job(text, integer) TO omnimind_worker"
    )
    op.execute("GRANT USAGE ON SCHEMA public TO omnimind_worker")
    op.execute("GRANT SELECT ON knowledge_bases TO omnimind_worker")
    op.execute("GRANT SELECT ON documents, document_versions TO omnimind_worker")
    op.execute("GRANT UPDATE (status, error_message, updated_at) ON documents TO omnimind_worker")
    op.execute(
        "GRANT UPDATE (status, error_message, processing_generation, updated_at) "
        "ON document_versions TO omnimind_worker"
    )
    op.execute("GRANT SELECT, INSERT, DELETE ON document_chunks TO omnimind_worker")
    op.execute("GRANT SELECT ON ingestion_jobs TO omnimind_worker")
    op.execute(
        "GRANT UPDATE (state, locked_at, locked_by, last_error, available_at, finished_at, updated_at) "
        "ON ingestion_jobs TO omnimind_worker"
    )
    op.execute("GRANT EXECUTE ON FUNCTION public.omnimind_current_tenant() TO omnimind_worker")
    op.execute("GRANT EXECUTE ON FUNCTION public.omnimind_current_workspace() TO omnimind_worker")
    op.execute("GRANT SELECT, INSERT ON document_versions TO omnimind_runtime, omnimind_test")
    op.execute(
        "GRANT UPDATE (status, error_message, processing_generation, updated_at) "
        "ON document_versions TO omnimind_runtime, omnimind_test"
    )
    op.execute("GRANT INSERT ON ingestion_jobs TO omnimind_runtime, omnimind_test")


def downgrade() -> None:
    raise RuntimeError("0005 cannot restore historical document content after revision backfill")
