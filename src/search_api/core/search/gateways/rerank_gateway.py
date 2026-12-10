from abc import abstractmethod

from search_api.core.search.field_types import RerankScore, RerankText
from search_api.core.shared.field_types import SearchText
from search_api.foundation.gateway import Gateway


class RerankGateway(Gateway):
    """Port to a reranker (cross-encoder) that scores passages against a query.

    Never call it inside a transaction.
    """

    __slots__ = ()

    @abstractmethod
    async def load_model(self) -> None:
        """Load the model now, so that the first search does not wait for it."""

    @abstractmethod
    async def rerank(
        self,
        *,
        query: SearchText,
        passages: list[RerankText],
    ) -> list[RerankScore] | None:
        """Return one score from 0 to 1 per passage, in the same order.

        Return None if the reranker does not answer in time. The caller then keeps its own
        order. Never raise for a timeout.
        """
