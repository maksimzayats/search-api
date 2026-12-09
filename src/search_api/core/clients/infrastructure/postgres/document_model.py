from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from search_api.core.shared.infrastructure.postgres.postgres_model import PostgresModel

# Foreign key from documents.client_id to clients.id.
# PostgresDocumentRepository turns a violation into ClientNotFoundError.
DOCUMENT_CLIENT_FOREIGN_KEY = "fk_documents_client_id_clients"


class DocumentModel(PostgresModel):
    """Row of the `documents` table. Maps to DocumentEntity in PostgresDocumentRepository."""

    __tablename__ = "documents"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE", name=DOCUMENT_CLIENT_FOREIGN_KEY),
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
