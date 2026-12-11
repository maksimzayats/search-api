"""DTO carrying a single document chunk returned by a full-text or vector retriever."""

from dataclasses import dataclass

from search_api.core.clients.field_types import (
    ChunkContent,
    ChunkIndex,
    ChunkMatchScore,
    ClientId,
    DocumentChunkId,
    DocumentId,
)
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class DocumentChunkMatchDTO(DTO):
    """A chunk that one retriever (full-text or vector) found, without its 384-float embedding.

    Omitting the embedding keeps search reads light; only chunk order matters to RRF fusion.

    Example:
        Vector query for `"address proof"` ->
        `DocumentChunkMatchDTO(chunk_id=..., document_id=..., client_id=..., chunk_index=0,
        content="Electricity bill from Iberdrola...", score=0.78)`.
    """

    chunk_id: DocumentChunkId
    document_id: DocumentId
    client_id: ClientId
    chunk_index: ChunkIndex
    content: ChunkContent
    score: ChunkMatchScore
