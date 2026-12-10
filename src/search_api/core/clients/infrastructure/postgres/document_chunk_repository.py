from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Float, Row, Text, cast, func, literal, select, type_coerce
from sqlalchemy.dialects.postgresql import REGCONFIG, TSQUERY

from search_api.core.clients.dtos.document_chunk_match_dto import DocumentChunkMatchDTO
from search_api.core.clients.entities.document_chunk_entity import DocumentChunkEntity
from search_api.core.clients.infrastructure.postgres.document_chunk_model import (
    TEXT_SEARCH_CONFIG,
    DocumentChunkModel,
)
from search_api.core.clients.repositories.document_chunk_repository import (
    DocumentChunkRepository,
)
from search_api.core.shared.field_types import Embedding, SearchText
from search_api.core.shared.infrastructure.postgres.transaction import postgres_session
from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class PostgresDocumentChunkRepository(DocumentChunkRepository):
    """Document chunk repository on the Postgres `document_chunks` table."""

    async def add_many(
        self,
        *,
        chunks: list[DocumentChunkEntity],
        transaction: Transaction,
    ) -> None:
        """Store new chunks. Their document must exist, or be added in the same transaction."""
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
        """Return chunks that contain any word of the text (full-text search), best first.

        `plainto_tsquery` stems the words, drops stop words, and joins them with AND
        ("'address' & 'proof'"). Replacing " & " with " | " ORs them, so a chunk needs only
        one word. `ts_rank_cd` ranks chunks with more and closer matches higher. The GIN
        index on `content_tsv` serves the `@@` match.
        """
        session = postgres_session(transaction=transaction)
        and_query = func.plainto_tsquery(literal(TEXT_SEARCH_CONFIG, REGCONFIG), text)
        or_query = cast(func.replace(cast(and_query, Text), " & ", " | "), TSQUERY)
        rank = type_coerce(func.ts_rank_cd(DocumentChunkModel.content_tsv, or_query), Float)
        statement = (
            select(
                DocumentChunkModel.id,
                DocumentChunkModel.document_id,
                DocumentChunkModel.client_id,
                DocumentChunkModel.chunk_index,
                DocumentChunkModel.content,
                rank.label("score"),
            )
            .where(DocumentChunkModel.content_tsv.bool_op("@@")(or_query))
            .order_by(rank.desc(), DocumentChunkModel.id)
            .limit(limit)
        )
        rows = await session.execute(statement)
        return [self._chunk_match_from_row(row=row) for row in rows]

    async def search_by_vector(
        self,
        *,
        embedding: Embedding,
        limit: int,
        transaction: Transaction,
    ) -> list[DocumentChunkMatchDTO]:
        """Return the chunks whose embeddings are closest to the given one (cosine), best first.

        Ordered by cosine distance only, so Postgres can use the HNSW index (another sort key
        would turn it off). The score is the cosine similarity: 1 - distance.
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
            .order_by(distance)
            .limit(limit)
        )
        rows = await session.execute(statement)
        return [self._chunk_match_from_row(row=row) for row in rows]

    def _chunk_match_from_row(
        self, *, row: Row[UUID, UUID, UUID, int, str, float]
    ) -> DocumentChunkMatchDTO:
        """Map a search row (all chunk columns but the embedding, plus a score) to a match."""
        return DocumentChunkMatchDTO(
            chunk_id=row.id,
            document_id=row.document_id,
            client_id=row.client_id,
            chunk_index=row.chunk_index,
            content=row.content,
            score=float(row.score),
        )

    def _to_model(self, *, chunk: DocumentChunkEntity) -> DocumentChunkModel:
        return DocumentChunkModel(
            id=chunk.id,
            document_id=chunk.document_id,
            client_id=chunk.client_id,
            chunk_index=chunk.chunk_index,
            content=chunk.content,
            embedding=list(chunk.embedding),
            embedding_model=chunk.embedding_model,
        )
