"""Storage port for writing document chunks and running full-text and vector retrieval."""

from abc import abstractmethod

from search_api.core.clients.dtos.document_chunk_match_dto import DocumentChunkMatchDTO
from search_api.core.clients.entities.document_chunk_entity import DocumentChunkEntity
from search_api.core.shared.field_types import Embedding, EmbeddingModelName, SearchText
from search_api.foundation.repository import Repository
from search_api.foundation.transaction import Transaction


class DocumentChunkRepository(Repository):
    """Port for document chunk storage. Every method runs inside the given transaction.

    Example:
        `search_by_vector(embedding=query_vec, embedding_model=name, limit=20, transaction=tx)` ->
        top 20 chunks ranked by cosine similarity.
    """

    __slots__ = ()

    @abstractmethod
    async def add_many(
        self,
        *,
        chunks: list[DocumentChunkEntity],
        transaction: Transaction,
    ) -> None:
        """Store new chunks. Their document must exist, or be added in the same transaction.

        Example:
            `add_many(chunks=[chunk_0, chunk_1], transaction=tx)` -> inserts both chunk rows
            and lets Postgres populate their generated `content_tsv` column.
        """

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

        Example:
            `text="utility bill"`, `limit=20` -> chunks mentioning `"utility"` or `"bill"`,
            highest BM25 first. Matches may also come from title, summary or owner.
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

        Example:
            `embedding=embed_query("address proof")`, `limit=20` -> utility bill chunk ranks
            first with `score ~ 0.78` because its embedded passage includes the summary.
        """
