"""SQLAlchemy ORM model for the `document_chunks` table with GIN and pgvector HNSW indexes."""

from uuid import UUID

from pgvector.sqlalchemy import VECTOR
from sqlalchemy import Computed, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from search_api.core.shared.infrastructure.postgres.postgres_model import PostgresModel

# Length of the vectors of intfloat/multilingual-e5-small. Changing dimensions needs a migration.
EMBEDDING_DIMENSIONS = 384


class DocumentChunkModel(PostgresModel):
    """Row of the `document_chunks` table. Maps to `DocumentChunkEntity`.

    Three indexes serve hybrid document retrieval:
    - A B-tree on body_length supports index-only scans for corpus statistics.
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
        Computed("advisor_terms(content)", persisted=True),
    )
    body_length: Mapped[int] = mapped_column(
        Integer,
        Computed("length(advisor_terms(content))", persisted=True),
        index=True,
    )
    embedding: Mapped[list[float]] = mapped_column(VECTOR(EMBEDDING_DIMENSIONS))
    embedding_model: Mapped[str] = mapped_column(String(200))
