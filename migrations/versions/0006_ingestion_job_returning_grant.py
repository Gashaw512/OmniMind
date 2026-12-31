"""Grant narrow permissions for queued jobs and version publication."""

from alembic import op

revision = "0006_job_returning"
down_revision = "0005_durable_ingestion"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PostgreSQL requires SELECT on every column named by INSERT ... RETURNING.
    # SQLAlchemy fetches only these server-default timestamps for new job rows.
    op.execute(
        "GRANT SELECT (available_at, created_at, updated_at) ON ingestion_jobs "
        "TO omnimind_runtime, omnimind_test"
    )
    # The worker publishes a successfully processed version on its logical document.
    op.execute("GRANT UPDATE (current_version_id) ON documents TO omnimind_worker")


def downgrade() -> None:
    op.execute(
        "REVOKE SELECT (available_at, created_at, updated_at) ON ingestion_jobs "
        "FROM omnimind_runtime, omnimind_test"
    )
    op.execute("REVOKE UPDATE (current_version_id) ON documents FROM omnimind_worker")
