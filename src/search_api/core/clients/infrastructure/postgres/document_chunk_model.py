"""SQLAlchemy ORM model for the `document_chunks` table with GIN and pgvector HNSW indexes."""

from uuid import UUID

from pgvector.sqlalchemy import VECTOR
from sqlalchemy import Computed, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from search_api.core.shared.infrastructure.postgres.postgres_model import PostgresModel

# Length of the vectors of BAAI/bge-small-en-v1.5. Another model needs a migration.
EMBEDDING_DIMENSIONS = 384
# Full-text search configuration. The same value must be used in queries, so the GIN index
# on content_tsv matches.
TEXT_SEARCH_CONFIG = "english"


class DocumentChunkModel(PostgresModel):
    """Row of the `document_chunks` table. Maps to `DocumentChunkEntity`.

    Two indexes serve hybrid document retrieval:
    - GIN index on `content_tsv` (a persisted generated column computed from `content`)
      powers full-text search.
    - HNSW index (`vector_cosine_ops`) on `embedding` powers approximate nearest-neighbor
      vector search.

    Example:
        Inserting `content="Electricity bill for 12 Baker Street."` lets Postgres generate
        `content_tsv = '12':4 'baker':5 'bill':2 'electr':1 'street':6` automatically.
    """

    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index"),
        Index("ix_document_chunks_content_tsv", "content_tsv", postgresql_using="gin"),
        Index(
            "ix_document_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
    )
    # Copy of documents.client_id, so search finds the owner of a chunk without a join.
    client_id: Mapped[UUID] = mapped_column()
    chunk_index: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    content_tsv: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(f"to_tsvector('{TEXT_SEARCH_CONFIG}'::regconfig, content)", persisted=True),
    )
    embedding: Mapped[list[float]] = mapped_column(VECTOR(EMBEDDING_DIMENSIONS))
    embedding_model: Mapped[str] = mapped_column(String(200))
