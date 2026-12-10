import asyncio
import logging
from dataclasses import dataclass
from types import TracebackType

from diwire import Injected
from fastembed.rerank.cross_encoder import TextCrossEncoder

from search_api.core.search.infrastructure.fastembed.reranker_settings import RerankerSettings
from search_api.core.shared.infrastructure.fastembed.fastembed_settings import FastembedSettings
from search_api.foundation.resource import Resource

logger = logging.getLogger(__name__)

# The loaded reranker model. The container provides it under this name, so
# `ioc/container.py` does not import fastembed.
type FastembedRerankerModel = TextCrossEncoder


@dataclass(kw_only=True, slots=True)
class FastembedRerankerModelResource(Resource[FastembedRerankerModel]):
    """Loads the reranker once, on first use. If it fails to load, loads the fallback model.

    The first load downloads the model files (about 1 GB for bge-reranker-base). Loading reads
    them from disk: blocking work, so it runs in a thread.
    """

    _reranker_settings: Injected[RerankerSettings]
    _fastembed_settings: Injected[FastembedSettings]

    async def __aenter__(self) -> FastembedRerankerModel:
        """Load the model, or the fallback model if the model fails to load.

        Raises:
            Exception: The load error of the model if no fallback model is set, or the load
                error of the fallback model.

        """
        try:
            return await self._load(model_name=self._reranker_settings.model)
        except Exception as error:
            # fastembed raises many error types here: ValueError for an unknown model, OSError
            # and HTTP errors for a failed download, onnxruntime errors for a broken file.
            fallback_model = self._reranker_settings.fallback_model
            if fallback_model is None:
                raise
            logger.warning(
                "Reranker %s failed to load (%s); loading %s instead",
                self._reranker_settings.model,
                type(error).__name__,
                fallback_model,
            )
            return await self._load(model_name=fallback_model)

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Nothing to close: the model holds only memory, freed with the container."""

    async def _load(self, *, model_name: str) -> FastembedRerankerModel:
        """Load one model in a worker thread."""
        return await asyncio.to_thread(
            TextCrossEncoder,
            model_name=model_name,
            cache_dir=self._fastembed_settings.cache_dir,
            threads=self._fastembed_settings.threads,
        )
