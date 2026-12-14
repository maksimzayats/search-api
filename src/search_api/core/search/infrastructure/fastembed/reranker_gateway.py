"""Local CPU implementation of `RerankerGateway` backed by a fastembed cross-encoder."""

import asyncio
import logging
import math
from dataclasses import dataclass

from diwire import AsyncProvider, Injected

from search_api.core.search.dtos.rerank_stop_dto import RerankStopDTO
from search_api.core.search.field_types import RerankScore, RerankText
from search_api.core.search.gateways.reranker_gateway import RerankerGateway
from search_api.core.search.infrastructure.fastembed.reranker_model import FastembedRerankerModel
from search_api.core.search.infrastructure.fastembed.reranker_settings import RerankerSettings
from search_api.core.shared.field_types import SearchText

logger = logging.getLogger(__name__)


@dataclass(kw_only=True, slots=True)
class FastembedRerankerGateway(RerankerGateway):
    """Scores from a local cross-encoder (`BAAI/bge-reranker-v2-m3-int8`), run on the CPU.

    The model computes in a worker thread, so requests do not block the event loop. The
    model outputs raw logits in `(-inf, +inf)`; `_sigmoid` maps each logit to `(0, 1)`.
    """

    _settings: Injected[RerankerSettings]
    _model: Injected[AsyncProvider[FastembedRerankerModel]]

    async def warm_up(self) -> None:
        """Load the model now (the first run also downloads it), so searches do not wait."""
        await self._model()

    async def rerank(
        self,
        *,
        query: SearchText,
        passages: list[RerankText],
        early_stop: RerankStopDTO | None = None,
    ) -> list[RerankScore] | None:
        """Score passages in order until early_stop, or return None after the timeout."""
        if not passages:
            return []
        model = await self._model()
        prediction = asyncio.to_thread(
            self._predict_scores,
            model=model,
            query=query,
            passages=passages,
            early_stop=early_stop,
        )
        try:
            return await asyncio.wait_for(prediction, timeout=self._settings.timeout_seconds)
        except TimeoutError:
            # The worker thread finishes in the background; its result is dropped.
            logger.warning(
                "Reranker timed out after %s s; documents keep their RRF order",
                self._settings.timeout_seconds,
            )
            return None

    def _predict_scores(
        self,
        *,
        model: FastembedRerankerModel,
        query: SearchText,
        passages: list[RerankText],
        early_stop: RerankStopDTO | None,
    ) -> list[RerankScore]:
        """Score one pair at a time without padding or running unused pairs."""
        scores = []
        for logit in model.rerank(query=query, documents=passages, batch_size=1):
            scores.append(self._sigmoid(logit=float(logit)))
            if early_stop is not None and early_stop.reached(scores=scores):
                break
        return scores

    def _sigmoid(self, *, logit: float) -> RerankScore:
        """Map an unbounded logit to `(0, 1)` without floating-point overflow.

        Splitting on `logit >= 0` avoids `OverflowError` from `math.exp(-logit)` when a
        nonsense query produces a very negative logit.
        """
        if logit >= 0:
            return 1 / (1 + math.exp(-logit))
        exp = math.exp(logit)
        return exp / (1 + exp)
