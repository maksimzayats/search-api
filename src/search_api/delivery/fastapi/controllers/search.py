from dataclasses import dataclass
from typing import Annotated

from diwire import Injected
from fastapi import APIRouter, Query, status

from search_api.core.search.field_types import SearchText
from search_api.core.search.use_cases.search import SearchQuery, SearchUseCase
from search_api.delivery.fastapi.schemas.search_schema import SearchResultResponseSchema
from search_api.foundation.controller import Controller


@dataclass(kw_only=True, slots=True)
class SearchController(Controller[APIRouter]):
    """HTTP route for search across clients and documents.

    Example:
        controller.register(router)
    """

    _search_use_case: Injected[SearchUseCase]

    def register(self, registry: APIRouter) -> None:
        """Register the search route."""
        registry.add_api_route(
            path="/search",
            endpoint=self.search,
            methods=["GET"],
            status_code=status.HTTP_200_OK,
            summary="Search clients and documents",
        )

    async def search(
        self,
        q: Annotated[SearchText, Query(description="Free-text search query.")],
    ) -> list[SearchResultResponseSchema]:
        """Search clients and documents."""
        results = await self._search_use_case.execute(query=SearchQuery(text=q))
        return [SearchResultResponseSchema.from_dto(result) for result in results]
