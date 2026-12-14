"""Local CPU implementation of `RerankerGateway` backed by a fastembed cross-encoder."""

import asyncio
import logging
import math
from dataclasses import dataclass

from diwire import AsyncProvider, Injected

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

    Example:
        `rerank(query="address proof", passages=[bill_passage, passport_passage])` ->
        raw logits `[-1.10, -4.82]` -> `[0.25, 0.008]`.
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
    ) -> list[RerankScore] | None:
        """Return one score from 0 to 1 per passage, or None after the timeout.

        Example:
            `passages=[]` -> `[]` (does not load the model).
            2 passages finishing in 1.8 s (< 15 s timeout) -> `[0.25, 0.008]`.
            Inference exceeding `timeout_seconds` -> logs a warning and returns `None` so
            `SearchUseCase` falls back to RRF order.
        """
        if not passages:
            return []
        model = await self._model()  # The same model every time; loaded on the first call.
        try:
            logits = await asyncio.wait_for(
                asyncio.to_thread(
                    self._predict_logits, model=model, query=query, passages=passages
                ),
                timeout=self._settings.timeout_seconds,
            )
        except TimeoutError:
            # The worker thread finishes in the background; its result is dropped.
            logger.warning(
                "Reranker timed out after %s s; documents keep their RRF order",
                self._settings.timeout_seconds,
            )
            return None
        return [self._sigmoid(logit=logit) for logit in logits]

    def _predict_logits(
        self,
        *,
        model: FastembedRerankerModel,
        query: SearchText,
        passages: list[RerankText],
    ) -> list[float]:
        """Run the blocking cross-encoder and return one raw logit per passage."""
        # A single long passage otherwise pads every other pair to its token count.
        return [
            float(logit) for logit in model.rerank(query=query, documents=passages, batch_size=1)
        ]

    def _sigmoid(self, *, logit: float) -> RerankScore:
        """Map an unbounded logit to `(0, 1)` without floating-point overflow.

        Splitting on `logit >= 0` avoids `OverflowError` from `math.exp(-logit)` when a
        nonsense query produces a very negative logit.

        Example:
            `logit=0.0` -> `0.5`, `logit=-1.10` -> `0.25`, `logit=-9.0` -> `0.00012`.
        """
        if logit >= 0:
            return 1 / (1 + math.exp(-logit))
        exp = math.exp(logit)
        return exp / (1 + exp)
