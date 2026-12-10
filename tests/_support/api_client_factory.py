from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx2
from asgi_lifespan import LifespanManager
from diwire import Container
from fastapi import FastAPI

from search_api.delivery.fastapi.factory import FastAPIFactory


@dataclass(frozen=True, kw_only=True, slots=True)
class ApiClientFactory:
    """Open an async HTTP client for the app built from the test container.

    Register overrides on the container first, then open the client around the act line:

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": "x"})
    """

    container: Container

    @asynccontextmanager
    async def create(self) -> AsyncIterator[httpx2.AsyncClient]:
        """Build the app, run its lifespan, and yield a client that calls it in process."""
        app = self.container.resolve(FastAPIFactory).create(lifespan=self._lifespan)
        async with LifespanManager(app) as manager:
            transport = httpx2.ASGITransport(app=manager.app)
            async with httpx2.AsyncClient(
                transport=transport, base_url="http://test"
            ) as api_client:
                yield api_client

    @asynccontextmanager
    async def _lifespan(self, _app: FastAPI) -> AsyncIterator[None]:
        """Close the container when the app stops, like `search_api/__main__.py` does."""
        try:
            yield
        finally:
            await self.container.aclose()
