from dataclasses import dataclass

from search_api.core.search.field_types import SearchResultId, SearchResultType, SearchScore
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class SearchResultDTO(DTO):
    """One search hit: a client or a document.

    Example:
        SearchResultDTO(type=SearchResultTypeEnum.CLIENT, id=client_id, score=0.9)
    """

    type: SearchResultType
    id: SearchResultId
    score: SearchScore
