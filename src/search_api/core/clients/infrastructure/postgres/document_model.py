"""SQLAlchemy ORM model for the `documents` table."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import Computed, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from search_api.core.shared.infrastructure.postgres.postgres_model import PostgresModel

# Foreign key from documents.client_id to clients.id.
# PostgresDocumentRepository turns a violation into ClientNotFoundError.
DOCUMENT_CLIENT_FOREIGN_KEY = "fk_documents_client_id_clients"


class DocumentModel(PostgresModel):
    """Row of the `documents` table. Maps to `DocumentEntity` in `PostgresDocumentRepository`.

    Deleting a client cascades to all of its documents (`ondelete="CASCADE"`).

    Example:
        Row `(id=5b7e9c1d-..., client_id=8d0c1a52-..., title="Utility bill, March 2026",
        content="Electricity bill...", summary="Usable as proof of address.",
        created_at=2026-03-14T09:30:00+00:00)`.
    """

    __tablename__ = "documents"
    __table_args__ = (Index("ix_documents_header_tsv", "header_tsv", postgresql_using="gin"),)

    id: Mapped[UUID] = mapped_column(primary_key=True)
    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE", name=DOCUMENT_CLIENT_FOREIGN_KEY),
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    header_tsv: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(advisor_terms(title), 'A') || advisor_terms(coalesce(summary, ''))",
            persisted=True,
        ),
        deferred=True,
    )
