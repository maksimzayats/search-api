from dataclasses import dataclass

from search_api.core.search.dtos.search_result_dto import SearchResultDTO
from search_api.core.search.field_types import SearchText
from search_api.core.search.gateways.search_gateway import SearchGateway


@dataclass(kw_only=True, slots=True)
class StubSearchGateway(SearchGateway):
    """Search gateway that finds nothing. Placeholder until real search exists.

    Example:
        await StubSearchGateway().search(text="anything")  # []
    """

    async def search(self, *, text: SearchText) -> list[SearchResultDTO]:
        """Return no results."""
        del text
        return []
