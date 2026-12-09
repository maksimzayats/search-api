from dataclasses import dataclass

from diwire import Injected
from fastapi import APIRouter, FastAPI

from search_api.delivery.fastapi.controllers.clients import ClientsController
from search_api.delivery.fastapi.controllers.search import SearchController
from search_api.foundation.factory import Factory


@dataclass(kw_only=True, slots=True)
class FastAPIFactory(Factory):
    """Build the FastAPI app and register all controllers.

    Example:
        app = container.resolve(FastAPIFactory)()
    """

    _clients_controller: Injected[ClientsController]
    _search_controller: Injected[SearchController]

    def __call__(self) -> FastAPI:
        """Return a new FastAPI app."""
        app = FastAPI(title="Search API", version="0.1.0", redoc_url=None)

        clients_router = APIRouter(tags=["clients"])
        self._clients_controller.register(clients_router)
        app.include_router(clients_router)

        search_router = APIRouter(tags=["search"])
        self._search_controller.register(search_router)
        app.include_router(search_router)

        return app
