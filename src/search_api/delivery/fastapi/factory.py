from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass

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

# A node of the OpenAPI document (parsed JSON).
type OpenApiNode = dict[str, OpenApiNode] | list[OpenApiNode] | str | int | float | bool | None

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

        spec = app.openapi()
        spec["components"]["schemas"] = {
            self._component_name(name=name): schema
            for name, schema in spec["components"]["schemas"].items()
        }
        # FastAPI returns a cached `openapi_schema` when it is set.
        app.openapi_schema = {key: self._rename_refs(node=child) for key, child in spec.items()}
        return app

    def _rename_refs(self, *, node: OpenApiNode) -> OpenApiNode:
        """Return the node with every `$ref` to a renamed component updated, at any depth."""
        if isinstance(node, list):
            return [self._rename_refs(node=element) for element in node]
        if not isinstance(node, dict):
            return node
        return {
            key: self._renamed_ref(ref=child)
            if key == "$ref" and isinstance(child, str)
            else self._rename_refs(node=child)
            for key, child in node.items()
        }

    def _renamed_ref(self, *, ref: str) -> str:
        """Return the `$ref` with the new component name, if it points to a component."""
        if not ref.startswith(_REF_PREFIX):
            return ref
        return _REF_PREFIX + self._component_name(name=ref.removeprefix(_REF_PREFIX))

    def _component_name(self, *, name: str) -> str:
        """Return the published name of a component: the TASK.md name, or the class name."""
        return OPENAPI_COMPONENT_NAMES.get(name, name)
