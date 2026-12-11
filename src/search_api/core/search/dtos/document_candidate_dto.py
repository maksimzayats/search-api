"""DTO pairing a rank-fused document candidate with its full document row and owner client."""

from dataclasses import dataclass

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.search.dtos.fused_document_dto import FusedDocumentDTO
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class DocumentCandidateDTO(DTO):
    """A fused document enriched with its stored `DocumentEntity` and owning `ClientEntity`.

    Built inside `SearchUseCase._find_document_candidates` so the reranker has `title`,
    `summary`, and `best_chunk.content` without touching the database again.

    Example:
        `DocumentCandidateDTO(fused_document=fused_bill, document=bill_entity,
        owner=john_entity)` -> fed to `DocumentPassageService.build` for reranking.
    """

    fused_document: FusedDocumentDTO
    document: DocumentEntity
    owner: ClientEntity
