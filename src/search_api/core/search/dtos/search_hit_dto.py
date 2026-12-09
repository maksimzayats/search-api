from dataclasses import dataclass

from search_api.core.search.field_types import SearchHitId, SearchHitType, SearchScore
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class SearchHitDTO(DTO):
    """One search hit: a client or a document."""

    type: SearchHitType
    id: SearchHitId
    score: SearchScore
