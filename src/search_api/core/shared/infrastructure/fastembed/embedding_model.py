"""Lazy-loaded resource for the local fastembed text embedding model."""

import asyncio
from dataclasses import dataclass
from threading import Lock
from types import TracebackType

from diwire import Injected
from fastembed import TextEmbedding
from fastembed.common.model_description import ModelSource, PoolingType

from search_api.core.shared.infrastructure.fastembed.fastembed_settings import FastembedSettings
from search_api.foundation.resource import Resource

# The model of all stored embeddings. Its vectors have 384 dimensions; the `document_chunks`
# table stores exactly this size. Changing dimensions needs a migration.
EMBEDDING_MODEL_NAME = "intfloat/multilingual-e5-small"
_REGISTRATION_LOCK = Lock()

# The loaded embedding model. The container provides it under this name, so
# `ioc/container.py` does not import fastembed.
type FastembedEmbeddingModel = TextEmbedding


@dataclass(kw_only=True, slots=True)
class FastembedEmbeddingModelResource(Resource[FastembedEmbeddingModel]):
    """Load the embedding model once, on first use.

    The first load downloads the model files (about 487 MB). Loading reads them from disk:
    blocking work, so it runs in a thread and does not stop the event loop.

    Example:
        The first `await self._model()` in `FastembedEmbeddingGateway` downloads
        `intfloat/multilingual-e5-small` into `cache_dir`, loads it and returns the
        shared `TextEmbedding` instance. Later calls return the same instance.
    """

    _settings: Injected[FastembedSettings]

    async def __aenter__(self) -> FastembedEmbeddingModel:
        """Load the model in a worker thread and return it."""
        return await asyncio.to_thread(self._load)

    def _load(self) -> FastembedEmbeddingModel:
        """Register E5-small once per process, even when two containers start together."""
        # Fastembed ships E5-large but needs the pooling recipe for the small checkpoint.
        with _REGISTRATION_LOCK:
            registered = TextEmbedding.list_supported_models()
            if not any(entry["model"] == EMBEDDING_MODEL_NAME for entry in registered):
                TextEmbedding.add_custom_model(
                    model=EMBEDDING_MODEL_NAME,
                    sources=ModelSource(hf=EMBEDDING_MODEL_NAME),
                    model_file="onnx/model.onnx",
                    pooling=PoolingType.MEAN,
                    normalization=True,
                    dim=384,
                )
        return TextEmbedding(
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
