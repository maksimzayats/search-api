from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from diwire import Container
from fastapi.testclient import TestClient

from search_api.delivery.fastapi.factory import FastAPIFactory


@dataclass(frozen=True, kw_only=True, slots=True)
class ApiClientFactory:
    """Open an HTTP client for the app built from the test container.

    Register overrides on the container first, then open the client around the act line:

        with api_client_factory.create() as api_client:
            response = api_client.get("/search", params={"q": "x"})
    """

    container: Container

    @contextmanager
    def create(self) -> Iterator[TestClient]:
        """Build the app and yield a client. The app lifespan runs inside the block."""
        app = self.container.resolve(FastAPIFactory).create()
        with TestClient(app) as api_client:
            yield api_client
