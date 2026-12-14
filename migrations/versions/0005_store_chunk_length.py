"""Store the BM25 length estimate on each chunk.

Revision ID: 0005
Revises: 0004
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Backfill existing chunks and keep lengths current on every write."""
    # A generated column cannot reference another generated column (content_tsv).
    op.execute("""
        ALTER TABLE document_chunks ADD COLUMN body_length integer
        GENERATED ALWAYS AS (length(advisor_terms(content))) STORED NOT NULL
    """)
    op.create_index("ix_document_chunks_body_length", "document_chunks", ["body_length"])


def downgrade() -> None:
    """Remove the length estimate and its index."""
    op.drop_column("document_chunks", "body_length")
