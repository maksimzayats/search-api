import asyncio
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from diwire import Injected
from fastembed.rerank.cross_encoder import TextCrossEncoder

from search_api.settings import Settings

MODEL = "BAAI/bge-reranker-base"


class Reranker(ABC):
    """Scores how well each passage answers a query."""

    @abstractmethod
    async def rerank(self, *, query: str, passages: list[str]) -> list[float]:
        """Return one score from 0 to 1 per passage, in the same order."""


@dataclass(kw_only=True, slots=True)
class FastembedReranker(Reranker):
    """A local cross-encoder on the CPU. It loads when the object is created (a 1 GB download once).

    A cross-encoder reads the query and the passage together. That is slower than comparing
    two vectors, but more accurate, and its score can tell a real match from noise.
    """

    _settings: Injected[Settings]
    _model: TextCrossEncoder = field(init=False)

    def __post_init__(self) -> None:
        self._model = TextCrossEncoder(MODEL, cache_dir=self._settings.model_cache_dir)

    async def rerank(self, *, query: str, passages: list[str]) -> list[float]:
        # The model blocks, so it runs in a thread and the event loop stays free.
        return await asyncio.to_thread(self._rerank, query=query, passages=passages)

    def _rerank(self, *, query: str, passages: list[str]) -> list[float]:
        logits = self._model.rerank(query, passages)
        return [1 / (1 + math.exp(-logit)) for logit in logits]  # Sigmoid: logit -> 0..1.
