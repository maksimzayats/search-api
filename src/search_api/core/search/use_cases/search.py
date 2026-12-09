from dataclasses import dataclass

from diwire import Injected

from search_api.core.search.dtos.search_result_dto import SearchResultDTO
from search_api.core.search.field_types import SearchText
from search_api.core.search.gateways.search_gateway import SearchGateway
from search_api.foundation.query import Query
from search_api.foundation.use_case import UseCase


@dataclass(frozen=True, kw_only=True, slots=True)
class SearchQuery(Query):
    """Input for a search across clients and documents.

    Example:
        SearchQuery(text="address proof")
    """

    text: SearchText


@dataclass(kw_only=True, slots=True)
class SearchUseCase(UseCase):
    """Search clients and documents.

    Example:
        results = await use_case.execute(query=SearchQuery(text="NevisWealth"))
    """

    _search_gateway: Injected[SearchGateway]

    async def execute(self, *, query: SearchQuery) -> list[SearchResultDTO]:
        """Return search results for the query."""
        return await self._search_gateway.search(text=query.text)
