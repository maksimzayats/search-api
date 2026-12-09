from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Any

from diwire import Injected
from fastapi import APIRouter, FastAPI

from search_api.delivery.fastapi.controllers.clients import ClientsController
from search_api.delivery.fastapi.controllers.search import SearchController
from search_api.delivery.fastapi.schemas.clients_schema import (
    ClientResponseSchema,
    DocumentResponseSchema,
)
from search_api.foundation.factory import Factory

# OpenAPI component names from TASK.md. FastAPI names components after the Python class,
# and our classes need the `Schema` suffix, so the factory renames them in the spec.
OPENAPI_COMPONENT_NAMES = {
    ClientResponseSchema.__name__: "Client",
    DocumentResponseSchema.__name__: "Document",
}
_REF_PREFIX = "#/components/schemas/"

# Runs around the app's life: code before `yield` at startup, code after it at shutdown.
type Lifespan = Callable[[FastAPI], AbstractAsyncContextManager[None]]


@dataclass(kw_only=True, slots=True)
class FastAPIFactory(Factory):
    """Build the FastAPI app and register all controllers."""

    _clients_controller: Injected[ClientsController]
    _search_controller: Injected[SearchController]

    def create(self, *, lifespan: Lifespan) -> FastAPI:
        """Return a new FastAPI app that runs `lifespan` at startup and shutdown."""
        app = FastAPI(title="Search API", version="0.1.0", redoc_url=None, lifespan=lifespan)

        clients_router = APIRouter(tags=["clients"])
        self._clients_controller.register(registry=clients_router)
        app.include_router(clients_router)

        search_router = APIRouter(tags=["search"])
        self._search_controller.register(registry=search_router)
        app.include_router(search_router)

        # FastAPI returns a cached `openapi_schema` when it is set.
        app.openapi_schema = self._rename_components(node=app.openapi())
        return app

    def _rename_components(self, *, node: Any) -> Any:  # noqa: ANN401
        """Rename components and every `$ref` to them, using OPENAPI_COMPONENT_NAMES."""
        if isinstance(node, list):
            return [self._rename_components(node=item) for item in node]
        if not isinstance(node, dict):
            return node
        renamed: dict[str, Any] = {}
        for key, value in node.items():
            if key == "$ref" and isinstance(value, str) and value.startswith(_REF_PREFIX):
                name = value.removeprefix(_REF_PREFIX)
                renamed[key] = _REF_PREFIX + OPENAPI_COMPONENT_NAMES.get(name, name)
            elif key == "schemas" and isinstance(value, dict):
                renamed[key] = {
                    OPENAPI_COMPONENT_NAMES.get(name, name): self._rename_components(node=schema)
                    for name, schema in value.items()
                }
            else:
                renamed[key] = self._rename_components(node=value)
        return renamed
