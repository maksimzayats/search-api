"""Lazy-loaded resource for the local fastembed text embedding model."""

import asyncio
from dataclasses import dataclass
from types import TracebackType

from diwire import Injected
from fastembed import TextEmbedding

from search_api.core.shared.infrastructure.fastembed.fastembed_settings import FastembedSettings
from search_api.foundation.resource import Resource

# The model of all stored embeddings. Its vectors have 384 dimensions; the `document_chunks`
# table stores exactly this size, so another model needs a migration.
EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"

# The loaded embedding model. The container provides it under this name, so
# `ioc/container.py` does not import fastembed.
type FastembedEmbeddingModel = TextEmbedding


@dataclass(kw_only=True, slots=True)
class FastembedEmbeddingModelResource(Resource[FastembedEmbeddingModel]):
    """Load the embedding model once, on first use.

    The first load downloads the model files (about 130 MB). Loading reads them from disk:
    blocking work, so it runs in a thread and does not stop the event loop.

    Example:
        The first `await self._model()` in `FastembedEmbeddingGateway` downloads
        `BAAI/bge-small-en-v1.5` into `cache_dir` (first run only), loads it, and returns the
        shared `TextEmbedding` instance. Later calls return the same instance.
    """

    _settings: Injected[FastembedSettings]

    async def __aenter__(self) -> FastembedEmbeddingModel:
        """Load the model in a worker thread and return it."""
        return await asyncio.to_thread(
            TextEmbedding,
            model_name=EMBEDDING_MODEL_NAME,
            cache_dir=self._settings.cache_dir,
            threads=self._settings.threads,
        )

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Release nothing explicitly: the model holds only RAM, freed with the container."""
