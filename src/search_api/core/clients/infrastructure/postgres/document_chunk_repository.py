"""Postgres implementation of `DocumentChunkRepository` (full-text GIN + pgvector HNSW)."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Float, Row, select, type_coerce
from sqlalchemy import text as sql_text

from search_api.core.clients.dtos.document_chunk_match_dto import DocumentChunkMatchDTO
from search_api.core.clients.entities.document_chunk_entity import DocumentChunkEntity
from search_api.core.clients.infrastructure.postgres.document_chunk_model import (
    DocumentChunkModel,
)
from search_api.core.clients.repositories.document_chunk_repository import (
    DocumentChunkRepository,
)
from search_api.core.shared.field_types import Embedding, EmbeddingModelName, SearchText
from search_api.core.shared.infrastructure.postgres.transaction import postgres_session
from search_api.foundation.transaction import Transaction

# The GIN filters cover three independently maintained fields. Use the same
# normalized lexemes for candidate selection and scoring, including punctuation.
FULL_TEXT_SEARCH = sql_text("""
    WITH terms AS (
        SELECT lexeme, CAST(array_to_tsvector(ARRAY[lexeme])::text AS tsquery) AS term
        FROM unnest(advisor_terms(:query))
    ), matching AS (
        SELECT chunks.id FROM terms JOIN document_chunks chunks ON chunks.content_tsv @@ term
        UNION
        SELECT chunks.id FROM terms JOIN documents ON header_tsv @@ term
        JOIN document_chunks chunks ON chunks.document_id = documents.id
        UNION
        SELECT chunks.id FROM terms JOIN clients ON profile_tsv @@ term
        JOIN documents ON documents.client_id = clients.id
        JOIN document_chunks chunks ON chunks.document_id = documents.id
    ), corpus AS (
        SELECT count(*) AS total, avg(length(content_tsv)) AS average_length
        FROM document_chunks
    ), passages AS MATERIALIZED (
        -- Filter before expanding vectors. Otherwise the planner can unnest
        -- all chunks, including those with no matching terms.
        SELECT chunks.id, length(content_tsv) AS body_length,
               header_tsv || content_tsv || profile_tsv AS passage
        FROM matching
        JOIN document_chunks chunks ON chunks.id = matching.id
        JOIN documents ON documents.id = chunks.document_id
        JOIN clients ON clients.id = documents.client_id
    ), frequencies AS (
        SELECT passages.id, body_length,
               count(*) OVER (PARTITION BY terms.lexeme) AS frequency,
               -- Title counts twice, owner notes a quarter, other occurrences once.
               cardinality(weights) + cardinality(array_positions(weights, 'A'))
                 - 0.75 * cardinality(array_positions(weights, 'C')) AS occurrences
        FROM passages
        CROSS JOIN LATERAL unnest(passage) AS token
        JOIN terms ON terms.lexeme = token.lexeme
    ), scores AS (
        -- BM25 with k1 = 1.2 and b = 0.75. A stop-word-only body can have length zero.
        SELECT id, sum(
            ln((total + 1.0) / (frequency + 0.5)) * occurrences * 2.2
            / (occurrences + 1.2 * (0.25 + 0.75 * body_length / greatest(average_length, 1)))
        )::float8 AS score
        FROM frequencies CROSS JOIN corpus
        GROUP BY id
    )
    SELECT chunks.id, document_id, client_id, chunk_index, content, score
    FROM scores JOIN document_chunks chunks USING (id)
    ORDER BY score DESC, document_id, chunk_index
    LIMIT :limit
""")


@dataclass(kw_only=True, slots=True)
class PostgresDocumentChunkRepository(DocumentChunkRepository):
    """Document chunk repository on the Postgres `document_chunks` table.

    Provides bulk chunk inserts plus the two document retrievers (`search_by_full_text` and
    `search_by_vector`) whose ranked lists are merged by `RankFusionService`.

    Example:
        `search_by_full_text(text="utility bill", limit=20, transaction=tx)` -> top 20 chunks
        matching `'util' | 'bill'`, ordered by BM25.
    """

    async def add_many(
        self,
        *,
        chunks: list[DocumentChunkEntity],
        transaction: Transaction,
    ) -> None:
        """Store new chunks. Their document must exist, or be added in the same transaction.

        Example:
            `add_many(chunks=[chunk_0, chunk_1], transaction=tx)` -> flushes both rows into
            `document_chunks` immediately so FK/unique errors surface before commit.
        """
        session = postgres_session(transaction=transaction)
        session.add_all([self._to_model(chunk=chunk) for chunk in chunks])
        await session.flush()  # Flush here, so a constraint violation fails here, not at commit.

    async def search_by_full_text(
        self,
        *,
        text: SearchText,
        limit: int,
        transaction: Transaction,
    ) -> list[DocumentChunkMatchDTO]:
        """Rank chunks by BM25 over the body, document header and client profile.

        The unit of retrieval and of document frequency is a chunk. Count a term
        just once per matching chunk for IDF, even when it occurs in several fields.
        Use the number of distinct body lexemes as a cheap length estimate. This
        keeps a long owner description from penalizing every document they own.
        """
        session = postgres_session(transaction=transaction)
        rows = await session.execute(FULL_TEXT_SEARCH, {"query": text, "limit": limit})
        return [self._chunk_match_from_row(row=row) for row in rows]

    async def search_by_vector(
        self,
        *,
        embedding: Embedding,
        embedding_model: EmbeddingModelName,
        limit: int,
        transaction: Transaction,
    ) -> list[DocumentChunkMatchDTO]:
        """Return the chunks whose embeddings are closest to the given one (cosine), best first.

        Ordered by cosine distance only, so Postgres can use the HNSW index (adding a second
        sort key would force a sequential scan). Returned score is cosine similarity:
        `1 - distance`.

        Example:
            `embedding=embed_query("address proof")` against a chunk with cosine distance
            `0.22` -> `DocumentChunkMatchDTO(..., score=0.78)`.
        """
        session = postgres_session(transaction=transaction)
        distance = DocumentChunkModel.embedding.cosine_distance(list(embedding))
        similarity = type_coerce(1 - distance, Float)
        statement = (
            select(
                DocumentChunkModel.id,
                DocumentChunkModel.document_id,
                DocumentChunkModel.client_id,
                DocumentChunkModel.chunk_index,
                DocumentChunkModel.content,
                similarity.label("score"),
            )
            .where(DocumentChunkModel.embedding_model == embedding_model)
            .order_by(distance)
            .limit(limit)
        )
        rows = await session.execute(statement)
        return [self._chunk_match_from_row(row=row) for row in rows]

    def _chunk_match_from_row(
        self, *, row: Row[UUID, UUID, UUID, int, str, float]
    ) -> DocumentChunkMatchDTO:
        """Map a search row (all chunk columns except the 384-float embedding, plus score)."""
        return DocumentChunkMatchDTO(
            chunk_id=row.id,
            document_id=row.document_id,
            client_id=row.client_id,
            chunk_index=row.chunk_index,
            content=row.content,
            score=float(row.score),
        )

    def _to_model(self, *, chunk: DocumentChunkEntity) -> DocumentChunkModel:
        """Convert `DocumentChunkEntity` to `DocumentChunkModel` (`embedding`: tuple -> list)."""
        return DocumentChunkModel(
            id=chunk.id,
            document_id=chunk.document_id,
            client_id=chunk.client_id,
            chunk_index=chunk.chunk_index,
            content=chunk.content,
            embedding=list(chunk.embedding),
            embedding_model=chunk.embedding_model,
        )
