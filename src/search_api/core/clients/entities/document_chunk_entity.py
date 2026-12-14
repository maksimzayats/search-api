"""Domain entity for one searchable chunk of a client document."""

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
    """One part of a document's text (~1200 chars), paired with its 384-float embedding.

    Search queries chunks rather than whole documents so long files stay within the embedding
    model's 512-token window and snippets point to the best-matching section.

    Example:
        `DocumentChunkEntity(id=..., document_id=..., client_id=..., chunk_index=0,
        content="Electricity bill for 12 Baker Street...", embedding=(0.012, -0.034, ...),
        embedding_model="intfloat/multilingual-e5-small")`.
    """

    id: DocumentChunkId
    document_id: DocumentId
    client_id: ClientId
    chunk_index: ChunkIndex
    content: ChunkContent
    embedding: Embedding
    embedding_model: EmbeddingModelName
