from dataclasses import dataclass

from diwire import Injected

from search_api.core.search.dtos.search_hit_dto import SearchHitDTO
from search_api.core.search.field_types import SearchText
from search_api.core.search.gateways.search_gateway import SearchGateway
from search_api.foundation.query import Query
from search_api.foundation.result import Result
from search_api.foundation.use_case import UseCase


@dataclass(frozen=True, kw_only=True, slots=True)
class SearchQuery(Query):
    """Input for a search across clients and documents.

    Example:
        SearchQuery(text="address proof")
    """

    text: SearchText


class SearchResult(Result):
    """Output of a search: the hits, best match first.

    Example:
        SearchResult(hits=[hit])
    """

    hits: list[SearchHitDTO]


@dataclass(kw_only=True, slots=True)
class SearchUseCase(UseCase):
    """Search clients and documents.

    Example:
        results = await use_case.execute(query=SearchQuery(text="NevisWealth"))
    """

    _search_gateway: Injected[SearchGateway]

    async def execute(self, *, query: SearchQuery) -> SearchResult:
        """Return the search hits for the query."""
        hits = await self._search_gateway.search(text=query.text)
        return SearchResult(hits=hits)
