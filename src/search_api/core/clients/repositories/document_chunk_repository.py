from abc import abstractmethod

from search_api.core.clients.entities.document_chunk_entity import DocumentChunkEntity
from search_api.foundation.repository import Repository
from search_api.foundation.transaction import Transaction


class DocumentChunkRepository(Repository):
    """Port for document chunk storage. Every method runs inside the given transaction."""

    __slots__ = ()

    @abstractmethod
    async def add_many(
        self,
        *,
        chunks: list[DocumentChunkEntity],
        transaction: Transaction,
    ) -> None:
        """Store new chunks. Their document must exist, or be added in the same transaction."""
