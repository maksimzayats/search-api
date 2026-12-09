from typing import Self

from search_api.core.search.dtos.search_hit_dto import SearchHitDTO
from search_api.core.search.field_types import SearchHitId, SearchHitType, SearchScore
from search_api.foundation.schema import Schema


class SearchHitResponseSchema(Schema):
    """One item of the `GET /search` response.

    Example:
        SearchHitResponseSchema.from_dto(search_hit_dto)
    """

    type: SearchHitType
    id: SearchHitId
    score: SearchScore

    @classmethod
    def from_dto(cls, dto: SearchHitDTO) -> Self:
        """Build the response item from a search hit DTO."""
        return cls(type=dto.type, id=dto.id, score=dto.score)
