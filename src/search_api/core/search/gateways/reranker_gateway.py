"""Port for cross-encoder reranking of document passages against a search query."""

from abc import abstractmethod

from search_api.core.search.dtos.rerank_stop_dto import RerankStopDTO
from search_api.core.search.field_types import RerankScore, RerankText
from search_api.core.shared.field_types import SearchText
from search_api.foundation.gateway import Gateway


class RerankerGateway(Gateway):
    """Port to a reranker (cross-encoder) that scores passages against a query.

    Never call it inside a transaction. An embedding model reads the query and a passage
    separately. A cross-encoder reads them together, so its score is accurate enough to order
    the documents and to drop nonsense matches (`RerankCutService`).

    Example:
        `rerank(query="address proof", passages=[utility_bill_passage, passport_passage])` ->
        `[0.25, 0.008]`.
    """

    __slots__ = ()

    @abstractmethod
    async def warm_up(self) -> None:
        """Load the model now, so that the first search does not wait for it."""

    @abstractmethod
    async def rerank(
        self,
        *,
        query: SearchText,
        passages: list[RerankText],
        early_stop: RerankStopDTO | None = None,
    ) -> list[RerankScore] | None:
        """Return scores from 0 to 1 in passage order.

        Without early_stop, return one score per passage. With early_stop, the
        gateway may return a prefix once the stopping conditions are met.

        Return `None` if the reranker does not answer in time. The caller then keeps its own
        order. Never raise for a timeout.

        Example:
            `query="xyzzy qwerty"`, `passages=[utility_bill_passage]` -> `[0.0001]` (dropped
            by `min_weak_rerank_score=0.02`). On timeout -> `None`.
        """
