from abc import abstractmethod

from search_api.core.search.field_types import RerankText, SearchScore
from search_api.core.shared.field_types import SearchText
from search_api.foundation.gateway import Gateway


class DeciderGateway(Gateway):
    """Judge document relevance outside the database transaction."""

    __slots__ = ()

    @abstractmethod
    async def decide(
        self, *, query: SearchText, passages: list[RerankText]
    ) -> list[SearchScore] | None:
        """Return normalized grades in passage order, or None to use local ranking."""
