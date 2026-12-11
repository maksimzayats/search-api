"""Unified search-hit DTO representing either a matched client or a matched document."""

from dataclasses import dataclass

from search_api.core.search.dtos.search_hit_client_dto import SearchHitClientDTO
from search_api.core.search.dtos.search_hit_document_dto import SearchHitDocumentDTO
from search_api.core.search.field_types import MatchedBy, MatchedField, SearchHitType, SearchScore
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class SearchHitDTO(DTO):
    """One search hit: a client, or a document paired with its owner in `client`.

    Example:
        Client hit for `"NevisWealth"`: `type=CLIENT, score=1.0, matched_by=(TRIGRAM,),
        matched_field=EMAIL, client=john, document=None`.
        Document hit for `"address proof"`: `type=DOCUMENT, score=0.365,
        matched_by=(VECTOR,), matched_field=None, client=john, document=bill_preview`.
    """

    type: SearchHitType
    score: SearchScore
    matched_by: MatchedBy
    matched_field: MatchedField
    client: SearchHitClientDTO
    document: SearchHitDocumentDTO | None
