"""Add an inverted index for PostgreSQL keyword retrieval."""

from alembic import op

revision = "0004_document_search_index"
down_revision = "0003_knowledge_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX ix_document_chunks_fts ON document_chunks "
        "USING gin (to_tsvector('simple', content))"
    )


def downgrade() -> None:
    op.drop_index("ix_document_chunks_fts", table_name="document_chunks")
