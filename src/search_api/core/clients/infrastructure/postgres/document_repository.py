"""Postgres implementation of `DocumentRepository` backed by the `documents` table."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.exceptions.client_not_found_error import ClientNotFoundError
from search_api.core.clients.field_types import DocumentId
from search_api.core.clients.infrastructure.postgres.document_model import (
    DOCUMENT_CLIENT_FOREIGN_KEY,
    DocumentModel,
)
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.shared.infrastructure.postgres.integrity_errors import violated_constraint_name
from search_api.core.shared.infrastructure.postgres.transaction import postgres_session
from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class PostgresDocumentRepository(DocumentRepository):
    """Document repository on the Postgres `documents` table.

    Maps between `DocumentEntity` and `DocumentModel`, translating missing-client FK errors
    into `ClientNotFoundError`.

    Example:
        `add(document=utility_bill, transaction=tx)` -> inserts into `documents` and returns
        `utility_bill`, or raises `ClientNotFoundError` if `client_id` was deleted.
    """

    async def add(self, *, document: DocumentEntity, transaction: Transaction) -> DocumentEntity:
        """Store a new document and return it.

        Example:
            Existing `client_id` -> inserts row and returns `document`.
            Deleted/unknown `client_id` -> catches `fk_documents_client_id_clients` and raises
            `ClientNotFoundError`.

        Raises:
            ClientNotFoundError: If the document's client does not exist.

        """
        session = postgres_session(transaction=transaction)
        session.add(self._to_model(document=document))
        try:
            await session.flush()  # Flush here, so a missing client fails here, not at commit.
        except IntegrityError as error:
            if violated_constraint_name(error=error) == DOCUMENT_CLIENT_FOREIGN_KEY:
                raise ClientNotFoundError(client_id=document.client_id) from error
            raise
        return document

    async def get(
        self,
        *,
        document_id: DocumentId,
        transaction: Transaction,
    ) -> DocumentEntity | None:
        """Return the document with the given ID, or None.

        Example:
            `get(document_id=bill_id, transaction=tx)` ->
            `DocumentEntity(title="Utility bill", ...)` or `None`.
        """
        session = postgres_session(transaction=transaction)
        model = await session.get(DocumentModel, document_id)
        if model is None:
            return None
        return self._to_entity(model=model)

    async def get_many(
        self,
        *,
        document_ids: list[DocumentId],
        transaction: Transaction,
    ) -> list[DocumentEntity]:
        """Return the documents with the given IDs, in any order. Unknown IDs are skipped.

        Example:
            `get_many(document_ids=[], transaction=tx)` -> `[]` (no DB round-trip).
            `get_many(document_ids=[bill_id, missing_id], transaction=tx)` -> `[bill_entity]`.
        """
        if not document_ids:
            return []
        session = postgres_session(transaction=transaction)
        statement = select(DocumentModel).where(DocumentModel.id.in_(document_ids))
        models = await session.scalars(statement)
        return [self._to_entity(model=model) for model in models]

    def _to_model(self, *, document: DocumentEntity) -> DocumentModel:
        """Convert domain `DocumentEntity` to ORM `DocumentModel`."""
        return DocumentModel(
            id=document.id,
            client_id=document.client_id,
            title=document.title,
            content=document.content,
            summary=document.summary,
            created_at=document.created_at,
        )

    def _to_entity(self, *, model: DocumentModel) -> DocumentEntity:
        """Convert ORM `DocumentModel` to domain `DocumentEntity`."""
        return DocumentEntity(
            id=model.id,
            client_id=model.client_id,
            title=model.title,
            content=model.content,
            summary=model.summary,
            created_at=model.created_at,
        )
