import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastembed import TextEmbedding

from search_api.core.shared.infrastructure.fastembed.fastembed_settings import FastembedSettings

# The model of all stored embeddings. Its vectors have 384 dimensions; the `document_chunks`
# table stores exactly this size, so another model needs a migration.
EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"

# The loaded embedding model. The container provides it under this name, so
# `ioc/container.py` does not import fastembed.
type FastembedEmbeddingModel = TextEmbedding


@asynccontextmanager
async def fastembed_embedding_model(
    *,
    settings: FastembedSettings,
) -> AsyncIterator[FastembedEmbeddingModel]:
    """Load the model once, on first use, and release it when the container closes.

    Registered with `container.add_context_manager(...)`. Loading downloads the model files on
    the first run (about 130 MB) and reads them from disk: blocking work, so it runs in a
    thread and does not stop the event loop.
    """
    model = await asyncio.to_thread(
        TextEmbedding,
        model_name=EMBEDDING_MODEL_NAME,
        cache_dir=settings.cache_dir,
        threads=settings.threads,
    )
    try:
        yield model
    finally:
        del model
