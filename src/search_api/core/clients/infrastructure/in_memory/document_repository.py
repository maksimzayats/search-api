from dataclasses import dataclass, field

from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.field_types import DocumentId
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class InMemoryDocumentRepository(DocumentRepository):
    """Document repository that keeps documents in process memory."""

    _documents: dict[DocumentId, DocumentEntity] = field(
        default_factory=dict[DocumentId, DocumentEntity],
    )

    async def add(self, document: DocumentEntity, *, transaction: Transaction) -> DocumentEntity:
        """Store a new document and return it."""
        del transaction  # In-memory writes do not need the transaction.
        self._documents[document.id] = document
        return document
