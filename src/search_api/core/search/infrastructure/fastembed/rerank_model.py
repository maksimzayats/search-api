import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastembed.rerank.cross_encoder import TextCrossEncoder

from search_api.core.search.infrastructure.fastembed.reranker_settings import RerankerSettings
from search_api.core.shared.infrastructure.fastembed.fastembed_settings import FastembedSettings

logger = logging.getLogger(__name__)

# The loaded reranker model. The container provides it under this name, so
# `ioc/container.py` does not import fastembed.
type FastembedRerankModel = TextCrossEncoder


@asynccontextmanager
async def fastembed_rerank_model(
    *,
    reranker_settings: RerankerSettings,
    fastembed_settings: FastembedSettings,
) -> AsyncIterator[FastembedRerankModel]:
    """Load the reranker once, on first use, and release it when the container closes.

    Registered with `container.add_context_manager(...)`. Loading downloads the model files on
    the first run (about 1 GB for bge-reranker-base) and reads them from disk: blocking work,
    so it runs in a thread. If the model fails to load, the fallback model is loaded instead.
    """
    try:
        model = await _load(model_name=reranker_settings.model, settings=fastembed_settings)
    except Exception as error:
        # fastembed raises many error types here: ValueError for an unknown model, OSError
        # and HTTP errors for a failed download, onnxruntime errors for a broken file.
        if reranker_settings.fallback_model is None:
            raise
        logger.warning(
            "Reranker %s failed to load (%s); loading %s instead",
            reranker_settings.model,
            type(error).__name__,
            reranker_settings.fallback_model,
        )
        model = await _load(
            model_name=reranker_settings.fallback_model,
            settings=fastembed_settings,
        )
    try:
        yield model
    finally:
        del model


async def _load(*, model_name: str, settings: FastembedSettings) -> FastembedRerankModel:
    return await asyncio.to_thread(
        TextCrossEncoder,
        model_name=model_name,
        cache_dir=settings.cache_dir,
        threads=settings.threads,
    )
