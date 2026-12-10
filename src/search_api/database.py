from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from diwire import Injected
from pgvector.sqlalchemy import VECTOR
from sqlalchemy import Computed, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import ARRAY, TSVECTOR
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from search_api.settings import Settings


class Row(DeclarativeBase):
    """Base class of the three tables. `migrations/` creates them."""


class ClientRow(Row):
    __tablename__ = "clients"
    # One client per email, compared without letter case.
    __table_args__ = (Index("uq_clients_email", text("lower(email)"), unique=True),)

    id: Mapped[UUID] = mapped_column(primary_key=True)
    first_name: Mapped[str]
    last_name: Mapped[str]
    email: Mapped[str]
    description: Mapped[str | None]
    social_links: Mapped[list[str]] = mapped_column(ARRAY(Text))


class DocumentRow(Row):
    __tablename__ = "documents"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    client_id: Mapped[UUID] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    title: Mapped[str]
    content: Mapped[str]
    summary: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    client: Mapped[ClientRow] = relationship()
    chunks: Mapped[list[ChunkRow]] = relationship(back_populates="document")


class ChunkRow(Row):
    """One part of a document's text. Search finds chunks, not whole documents."""

    __tablename__ = "chunks"
    __table_args__ = (
        Index("ix_chunks_content_tsv", "content_tsv", postgresql_using="gin"),
        Index(
            "ix_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    document_id: Mapped[UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    content: Mapped[str]
    # Postgres fills this column from `content`. Full-text search reads it.
    content_tsv: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('english', content)", persisted=True),
    )
    # The embedding of title + summary + content. 384 is the vector size of the embedding model.
    embedding: Mapped[list[float]] = mapped_column(VECTOR(384))

    document: Mapped[DocumentRow] = relationship(back_populates="chunks")


@dataclass(kw_only=True, slots=True)
class Database:
    """The Postgres connection pool."""

    _settings: Injected[Settings]
    _engine: AsyncEngine = field(init=False)

    def __post_init__(self) -> None:
        self._engine = create_async_engine(self._settings.database_url)  # Connects on first use.

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncSession]:
        """Open a session in a transaction. Commit on normal exit, roll back on an error."""
        async with AsyncSession(self._engine, expire_on_commit=False) as session, session.begin():
            yield session

    async def close(self) -> None:
        await self._engine.dispose()
