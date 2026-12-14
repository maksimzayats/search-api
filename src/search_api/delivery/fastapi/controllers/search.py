"""FastAPI controller for the unified `GET /search` endpoint."""

from dataclasses import dataclass
from typing import Annotated

from diwire import Injected
from fastapi import APIRouter, Query, status

from search_api.core.search.field_types import SearchLimit
from search_api.core.search.use_cases.search import SearchQuery, SearchUseCase
from search_api.core.shared.field_types import SearchText
from search_api.delivery.fastapi.schemas.search_schema import SearchHitResponseSchema
from search_api.foundation.controller import Controller


@dataclass(kw_only=True, slots=True)
class SearchController(Controller[APIRouter]):
    """HTTP route for search across clients and documents.

    Example:
        `GET /search?q=NevisWealth` -> `[{"type": "client", "score": 1.0, ...}]`.
        `GET /search?q=address%20proof&limit=5` -> `[{"type": "document", "score": 0.365, ...}]`.
    """

    _search_use_case: Injected[SearchUseCase]

    def register(self, *, registry: APIRouter) -> None:
        """Register the `GET /search` route on `registry`."""
        registry.add_api_route(
            path="/search",
            endpoint=self.search,
            methods=["GET"],
            status_code=status.HTTP_200_OK,
            summary="Search clients and documents",
            description=(
                "Returns clients that match by name, email, or description (typos allowed, "
                "accents ignored), and documents that match by content or meaning. Full-text "
                "search also checks the title, summary and owner's name, email and description. "
                "A matching term may be absent from the snippet. Hits are sorted by `score`. "
                "For name or email matches, a returned client precedes their own documents. "
                "Each document hit carries its owner in `client`. An empty array means no hits. "
                "If reranking times out, documents keep their fused ranking without a "
                "relevance filter, so unrelated documents can appear."
            ),
        )

    async def search(
        self,
        *,
        q: Annotated[SearchText, Query(description="Free-text search query.")],
        limit: Annotated[SearchLimit, Query(description="Maximum number of hits.")] = 10,
    ) -> list[SearchHitResponseSchema]:
        """Search clients and documents, returning up to `limit` ranked hits."""
        # Example: `q="address proof", limit=10` -> calls `SearchUseCase.execute` and
        # serializes each `SearchHitDTO` as a `SearchHitResponseSchema`.
        result = await self._search_use_case.execute(query=SearchQuery(text=q, limit=limit))
        return [SearchHitResponseSchema.from_dto(dto=hit) for hit in result.hits]
