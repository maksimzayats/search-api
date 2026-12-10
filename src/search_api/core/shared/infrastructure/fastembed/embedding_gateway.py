import asyncio
from dataclasses import dataclass

from diwire import AsyncProvider, Injected

from search_api.core.shared.field_types import Embedding, EmbeddingModelName, EmbeddingText
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.core.shared.infrastructure.fastembed.embedding_model import (
    EMBEDDING_MODEL_NAME,
    FastembedEmbeddingModel,
)

# Instruction for short retrieval queries, from the bge-small-en-v1.5 model card. Passages get
# no instruction. fastembed does not add it, so this gateway does.
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "


@dataclass(kw_only=True, slots=True)
class FastembedEmbeddingGateway(EmbeddingGateway):
    """Embeddings from BAAI/bge-small-en-v1.5, run locally on the CPU with fastembed.

    The model computes in a worker thread, so requests do not block the event loop.
    onnxruntime sessions are safe to call from several threads at once.
    """

    _model: Injected[AsyncProvider[FastembedEmbeddingModel]]

    async def warm_up(self) -> None:
        """Load the model now (the first run also downloads it), so requests do not wait."""
        await self._model()

    def model_name(self) -> EmbeddingModelName:
        """Return the name of the model, stored next to every embedding."""
        return EMBEDDING_MODEL_NAME

    async def embed_passages(self, *, texts: list[EmbeddingText]) -> list[Embedding]:
        """Return one normalized 384-dimension embedding per text, in the same order."""
        if not texts:
            return []
        model = await self._model()  # The same model every time; loaded on the first call.
        return await asyncio.to_thread(self._embed, model=model, texts=texts)

    async def embed_query(self, *, text: EmbeddingText) -> Embedding:
        """Return the embedding of a search query, with the model's query instruction."""
        model = await self._model()
        embeddings = await asyncio.to_thread(
            self._embed,
            model=model,
            texts=[QUERY_INSTRUCTION + text],
        )
        return embeddings[0]

    def _embed(
        self,
        *,
        model: FastembedEmbeddingModel,
        texts: list[EmbeddingText],
    ) -> list[Embedding]:
        """Run the model (blocking). fastembed normalizes bge vectors to length 1."""
        return [tuple(float(component) for component in vector) for vector in model.embed(texts)]
