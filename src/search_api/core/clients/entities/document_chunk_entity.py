from dataclasses import dataclass

from search_api.core.clients.field_types import (
    ChunkContent,
    ChunkIndex,
    ClientId,
    DocumentChunkId,
    DocumentId,
)
from search_api.core.shared.field_types import Embedding, EmbeddingModelName
from search_api.foundation.entity import Entity


@dataclass(frozen=True, kw_only=True, slots=True)
class DocumentChunkEntity(Entity):
    """One part of a document's text, with its embedding. Search uses chunks, not documents."""

    id: DocumentChunkId
    document_id: DocumentId
    client_id: ClientId
    chunk_index: ChunkIndex
    content: ChunkContent
    embedding: Embedding
    embedding_model: EmbeddingModelName
