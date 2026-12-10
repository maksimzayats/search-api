import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from diwire import Injected
from fastembed import TextEmbedding

from search_api.settings import Settings

# The `chunks.embedding` column stores vectors of this model's size (384).
MODEL = "BAAI/bge-small-en-v1.5"
# From the model card: a search query gets this prefix, a stored passage gets none.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class Embedder(ABC):
    """Turns texts into vectors. Texts with a similar meaning get vectors that are close."""

    @abstractmethod
    async def embed_passages(self, *, texts: list[str]) -> list[list[float]]:
        """Return one vector per stored text, in the same order."""

    @abstractmethod
    async def embed_query(self, *, text: str) -> list[float]:
        """Return the vector of a search query."""


@dataclass(kw_only=True, slots=True)
class FastembedEmbedder(Embedder):
    """A local model on the CPU. It loads when the object is created (a 130 MB download once)."""

    _settings: Injected[Settings]
    _model: TextEmbedding = field(init=False)

    def __post_init__(self) -> None:
        self._model = TextEmbedding(MODEL, cache_dir=self._settings.model_cache_dir)

    async def embed_passages(self, *, texts: list[str]) -> list[list[float]]:
        # The model blocks, so it runs in a thread and the event loop stays free.
        return await asyncio.to_thread(self._embed, texts=texts)

    async def embed_query(self, *, text: str) -> list[float]:
        [vector] = await self.embed_passages(texts=[QUERY_PREFIX + text])
        return vector

    def _embed(self, *, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._model.embed(texts)]
