from abc import abstractmethod

from search_api.core.search.dtos.search_result_dto import SearchResultDTO
from search_api.core.search.field_types import SearchText
from search_api.foundation.gateway import Gateway


class SearchGateway(Gateway):
    """Port for the search engine over clients and documents.

    Example:
        results = await gateway.search(text="NevisWealth")
    """

    __slots__ = ()

    @abstractmethod
    async def search(self, *, text: SearchText) -> list[SearchResultDTO]:
        """Return results that match the text, best match first."""
