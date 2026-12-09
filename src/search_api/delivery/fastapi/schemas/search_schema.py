from typing import Self

from search_api.core.search.dtos.search_result_dto import SearchResultDTO
from search_api.core.search.enums.search_result_type_enum import SearchResultTypeEnum
from search_api.foundation.schema import Schema


class SearchResultResponseSchema(Schema):
    """One item of the `GET /search` response.

    Example:
        SearchResultResponseSchema(type="client", id="c1", score=0.9)
    """

    type: SearchResultTypeEnum
    id: str
    score: float

    @classmethod
    def from_dto(cls, dto: SearchResultDTO) -> Self:
        """Build the response item from a search result DTO."""
        return cls(type=dto.type, id=dto.id, score=dto.score)
