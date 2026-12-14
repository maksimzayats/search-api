"""DTO representing one document after reciprocal rank fusion across chunk retrievers."""

from dataclasses import dataclass

from search_api.core.clients.dtos.document_chunk_match_dto import DocumentChunkMatchDTO
from search_api.core.clients.field_types import ClientId, DocumentId
from search_api.core.search.field_types import MatchedBy, RrfScore, SearchScore
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class FusedDocumentDTO(DTO):
    """A document candidate after rank fusion, with its highest-scoring chunk."""

    document_id: DocumentId
    client_id: ClientId
    best_chunk: DocumentChunkMatchDTO
    rrf_score: RrfScore
    # rrf_score divided by its maximum (rank 1 in every list), so it lies in 0..1.
    normalized_rrf_score: SearchScore
    matched_by: MatchedBy
