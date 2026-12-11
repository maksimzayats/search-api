from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI


@asynccontextmanager
async def unstarted_app_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Leave model startup and resource cleanup to the fixtures that own the container."""
    yield
