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
    """A chunk that one retriever (full-text or vector) found, without its embedding."""

    chunk_id: DocumentChunkId
    document_id: DocumentId
    client_id: ClientId
    chunk_index: ChunkIndex
    content: ChunkContent
    score: ChunkMatchScore
