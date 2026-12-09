from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError

from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.exceptions.client_not_found_error import ClientNotFoundError
from search_api.core.clients.infrastructure.postgres.document_model import (
    DOCUMENT_CLIENT_FOREIGN_KEY,
    DocumentModel,
)
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.shared.infrastructure.postgres.integrity_errors import violated_constraint
from search_api.core.shared.infrastructure.postgres.transaction import postgres_session
from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class PostgresDocumentRepository(DocumentRepository):
    """Document repository on the Postgres `documents` table."""

    async def add(self, *, document: DocumentEntity, transaction: Transaction) -> DocumentEntity:
        """Store a new document and return it.

        Raises:
            ClientNotFoundError: If the document's client does not exist.

        """
        session = postgres_session(transaction=transaction)
        session.add(self._to_model(document=document))
        try:
            await session.flush()  # Flush here, so a missing client fails here, not at commit.
        except IntegrityError as error:
            if violated_constraint(error=error) == DOCUMENT_CLIENT_FOREIGN_KEY:
                raise ClientNotFoundError(client_id=document.client_id) from error
            raise
        return document

    def _to_model(self, *, document: DocumentEntity) -> DocumentModel:
        return DocumentModel(
            id=document.id,
            client_id=document.client_id,
            title=document.title,
            content=document.content,
            summary=document.summary,
            created_at=document.created_at,
        )
