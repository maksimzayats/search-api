from typing import Self

from search_api.core.search.dtos.search_result_dto import SearchResultDTO
from search_api.core.search.field_types import SearchResultId, SearchResultType, SearchScore
from search_api.foundation.schema import Schema


class SearchResultResponseSchema(Schema):
    """One item of the `GET /search` response.

    Example:
        SearchResultResponseSchema.from_dto(search_result_dto)
    """

    type: SearchResultType
    id: SearchResultId
    score: SearchScore

    @classmethod
    def from_dto(cls, dto: SearchResultDTO) -> Self:
        """Build the response item from a search result DTO."""
        return cls(type=dto.type, id=dto.id, score=dto.score)
