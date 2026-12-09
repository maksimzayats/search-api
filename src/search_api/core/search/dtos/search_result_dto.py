from dataclasses import dataclass

from search_api.core.search.enums.search_result_type_enum import SearchResultTypeEnum
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class SearchResultDTO(DTO):
    """One search hit: a client or a document.

    Example:
        SearchResultDTO(type=SearchResultTypeEnum.CLIENT, id="c1", score=0.9)
    """

    type: SearchResultTypeEnum
    id: str
    score: float
