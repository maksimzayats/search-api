"""Unified search-hit DTO representing either a matched client or a matched document."""

from dataclasses import dataclass

from search_api.core.search.dtos.search_hit_client_dto import SearchHitClientDTO
from search_api.core.search.dtos.search_hit_document_dto import SearchHitDocumentDTO
from search_api.core.search.field_types import MatchedBy, MatchedField, SearchHitType, SearchScore
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class SearchHitDTO(DTO):
    """One search hit: a client, or a document paired with its owner in `client`."""

    type: SearchHitType
    score: SearchScore
    matched_by: MatchedBy
    matched_field: MatchedField
    client: SearchHitClientDTO
    document: SearchHitDocumentDTO | None
