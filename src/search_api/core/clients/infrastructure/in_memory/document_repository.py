from dataclasses import dataclass, field

from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.field_types import DocumentId
from search_api.core.clients.repositories.document_repository import DocumentRepository


@dataclass(kw_only=True, slots=True)
class InMemoryDocumentRepository(DocumentRepository):
    """Document repository that keeps documents in process memory.

    Example:
        repository = InMemoryDocumentRepository()
    """

    _documents: dict[DocumentId, DocumentEntity] = field(
        default_factory=dict[DocumentId, DocumentEntity],
    )

    async def add(self, *, document: DocumentEntity) -> None:
        """Store a new document."""
        self._documents[document.id] = document
