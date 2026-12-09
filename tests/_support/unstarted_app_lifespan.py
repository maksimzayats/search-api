from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI


@asynccontextmanager
async def unstarted_app_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Lifespan for tests that build the app only to inspect it and never start it."""
    yield
