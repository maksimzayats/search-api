"""Composition root: builds the container and the app. Run with `python -m search_api`."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from search_api.delivery.fastapi.factory import FastAPIFactory
from search_api.ioc.container import get_container

container = get_container()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Close the container when the app stops: this disposes the Postgres engine."""
    yield
    await container.aclose()


app = container.resolve(FastAPIFactory).create(lifespan=lifespan)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
