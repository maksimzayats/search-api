"""Storage port for reading and writing client document metadata and full text."""

from abc import abstractmethod

from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.field_types import DocumentId
from search_api.foundation.repository import Repository
from search_api.foundation.transaction import Transaction


class DocumentRepository(Repository):
    """Port for document storage. Every method runs inside the given transaction."""

    __slots__ = ()

    @abstractmethod
    async def add(self, *, document: DocumentEntity, transaction: Transaction) -> DocumentEntity:
        """Store a new document and return it."""

    @abstractmethod
    async def get(
        self,
        *,
        document_id: DocumentId,
        transaction: Transaction,
    ) -> DocumentEntity | None:
        """Return the document with the given ID, or None."""

    @abstractmethod
    async def get_many(
        self,
        *,
        document_ids: list[DocumentId],
        transaction: Transaction,
    ) -> list[DocumentEntity]:
        """Return the documents with the given IDs, in any order. Unknown IDs are skipped."""
