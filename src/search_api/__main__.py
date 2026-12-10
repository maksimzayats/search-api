"""Composition root: builds the container and the app. Run with `python -m search_api`."""

import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from search_api.core.search.use_cases.load_models import LoadModelsCommand, LoadModelsUseCase
from search_api.delivery.fastapi.factory import FastAPIFactory
from search_api.ioc.container import get_container

# uvicorn configures only its own loggers. This shows the app's INFO messages too.
logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s: %(message)s")
logger = logging.getLogger(__name__)

container = get_container()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Load the local models before the app takes requests; close the container at shutdown.

    uvicorn accepts connections only after the startup part, so no request waits for a model.
    Closing the container disposes the Postgres engine and releases the models.
    """
    logger.info("Loading the local models. The first start downloads about 1.2 GB.")
    started = time.monotonic()
    await container.resolve(LoadModelsUseCase).execute(command=LoadModelsCommand())
    logger.info("Local models loaded in %.1f s. The API is ready.", time.monotonic() - started)
    yield
    await container.aclose()


app = container.resolve(FastAPIFactory).create(lifespan=lifespan)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
