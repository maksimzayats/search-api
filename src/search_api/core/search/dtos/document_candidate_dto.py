"""DTO pairing a rank-fused document candidate with its full document row and owner client."""

from dataclasses import dataclass

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.search.dtos.fused_document_dto import FusedDocumentDTO
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class DocumentCandidateDTO(DTO):
    """Everything needed to rerank a document after the transaction closes."""

    fused_document: FusedDocumentDTO
    document: DocumentEntity
    owner: ClientEntity
