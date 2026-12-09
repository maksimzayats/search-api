from abc import abstractmethod

from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.foundation.repository import Repository
from search_api.foundation.transaction import Transaction


class DocumentRepository(Repository):
    """Port for document storage. Every method runs inside the given transaction."""

    __slots__ = ()

    @abstractmethod
    async def add(self, *, document: DocumentEntity, transaction: Transaction) -> DocumentEntity:
        """Store a new document and return it."""
