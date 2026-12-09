from dataclasses import dataclass, field

from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.repositories.document_repository import DocumentRepository


@dataclass(kw_only=True, slots=True)
class InMemoryDocumentRepository(DocumentRepository):
    """Document repository that keeps documents in process memory.

    Example:
        repository = InMemoryDocumentRepository()
    """

    _documents: dict[str, DocumentEntity] = field(default_factory=dict[str, DocumentEntity])

    async def add(self, *, document: DocumentEntity) -> None:
        """Store a new document."""
        self._documents[document.id] = document
