from abc import abstractmethod

from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.foundation.repository import Repository


class DocumentRepository(Repository):
    """Port for document storage.

    Example:
        await repository.add(document=document_entity)
    """

    __slots__ = ()

    @abstractmethod
    async def add(self, *, document: DocumentEntity) -> None:
        """Store a new document."""
