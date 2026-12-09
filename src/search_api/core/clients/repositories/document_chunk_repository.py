from abc import abstractmethod

from search_api.core.clients.dtos.document_chunk_match_dto import DocumentChunkMatchDTO
from search_api.core.clients.entities.document_chunk_entity import DocumentChunkEntity
from search_api.core.search.field_types import SearchText
from search_api.core.shared.field_types import Embedding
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

    @abstractmethod
    async def search_by_keywords(
        self,
        *,
        text: SearchText,
        limit: int,
        transaction: Transaction,
    ) -> list[DocumentChunkMatchDTO]:
        """Return chunks that contain any word of the text (full-text search), best first.

        The query words are OR-ed: "address proof" finds chunks with "address" or "proof".
        """

    @abstractmethod
    async def search_by_embedding(
        self,
        *,
        embedding: Embedding,
        limit: int,
        transaction: Transaction,
    ) -> list[DocumentChunkMatchDTO]:
        """Return the chunks whose embeddings are closest to the given one (cosine), best first.

        The score is the cosine similarity. The list is never empty while chunks exist.
        """
