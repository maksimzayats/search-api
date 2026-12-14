"""Composition root: builds the DI container, warms up models, and starts the FastAPI app.

Run with `uv run python -m search_api` (serves on `http://127.0.0.1:8000`, Swagger at `/docs`).
Only this module resolves from the container and closes it at shutdown.
"""

import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from search_api.core.search.use_cases.warm_up_models import WarmUpModelsUseCase
from search_api.delivery.fastapi.factory import FastAPIFactory
from search_api.ioc.container import create_container

# uvicorn configures only its own loggers. This shows the app's INFO messages too.
logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s: %(message)s")
logger = logging.getLogger(__name__)

container = create_container()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Load the local models before the app takes requests; close the container at shutdown.

    uvicorn accepts connections only after the startup part finishes, so no request waits for
    a model download. Closing the container in `finally` disposes the Postgres pool and
    Anthropic client even if startup fails partway through.

    Example:
        Startup logs `"Loaded intfloat/multilingual-e5-small and the reranker in 12.4 s. The API is
        ready."`, yields to serve HTTP requests, then awaits `container.aclose()` on SIGTERM.
    """
    try:
        logger.info("Loading the local models. The first start downloads about 1.1 GB.")
        started = time.monotonic()
        result = await container.resolve(WarmUpModelsUseCase).execute()
        logger.info(
            "Loaded %s%s in %.1f s. The API is ready.",
            result.embedding_model,
            " and the reranker" if result.reranker_loaded else "",
            time.monotonic() - started,
        )
        yield
    finally:
        await container.aclose()  # Also after a failed startup: closes what is already open.


app = container.resolve(FastAPIFactory).create(lifespan=lifespan)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000, access_log=False)
