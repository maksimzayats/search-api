"""Storage port for writing document chunks and running full-text and vector retrieval."""

from abc import abstractmethod

from search_api.core.clients.dtos.document_chunk_match_dto import DocumentChunkMatchDTO
from search_api.core.clients.entities.document_chunk_entity import DocumentChunkEntity
from search_api.core.shared.field_types import Embedding, EmbeddingModelName, SearchText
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
    async def search_by_full_text(
        self,
        *,
        text: SearchText,
        limit: int,
        transaction: Transaction,
    ) -> list[DocumentChunkMatchDTO]:
        """Return chunks matching any query term in the body, header or owner profile.

        The query words are OR-ed: `"address proof"` finds chunks containing `"address"` or
        `"proof"`.
        """

    @abstractmethod
    async def search_by_vector(
        self,
        *,
        embedding: Embedding,
        embedding_model: EmbeddingModelName,
        limit: int,
        transaction: Transaction,
    ) -> list[DocumentChunkMatchDTO]:
        """Return the chunks whose embeddings are closest to the given one (cosine), best first.

        The score is the cosine similarity (`1 - cosine_distance`). Only compare embeddings
        from the same model, even when an older model had the same dimensions.
        """
