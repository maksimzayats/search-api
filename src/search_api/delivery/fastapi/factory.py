"""Factory that builds the `FastAPI` application, attaches routes, and cleans OpenAPI names."""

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
from search_api.delivery.fastapi.schemas.search_schema import SEARCH_RESPONSE_EXAMPLE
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
    """Build the FastAPI app, register all controllers, and publish TASK.md schema names.

    Example:
        `factory.create(lifespan=lifespan)` -> `FastAPI` instance serving `/clients`,
        `/clients/{id}/documents`, `/search`, and `/openapi.json` where
        `ClientResponseSchema` is published as `Client` and `DocumentResponseSchema` as
        `Document`.
    """

    _clients_controller: Injected[ClientsController]
    _search_controller: Injected[SearchController]

    def create(self, *, lifespan: Lifespan) -> FastAPI:
        """Return a new FastAPI app that runs `lifespan` at startup and shutdown.

        Rewrites `app.openapi_schema` once at build time so every `$ref` points to the
        TASK.md names (`Client`, `Document`) instead of internal `*ResponseSchema` names.
        """
        app = FastAPI(title="Search API", version="0.1.0", redoc_url=None, lifespan=lifespan)

        clients_router = APIRouter(tags=["clients"])
        self._clients_controller.register(registry=clients_router)
        app.include_router(clients_router)

        search_router = APIRouter(tags=["search"])
        self._search_controller.register(registry=search_router)
        app.include_router(search_router)

        spec = app.openapi()
        # FastAPI strips nulls from route examples. Both hit types have required null fields.
        search_response = spec["paths"]["/search"]["get"]["responses"]["200"]
        search_response["content"]["application/json"]["example"] = SEARCH_RESPONSE_EXAMPLE
        spec["components"]["schemas"] = {
            self._component_name(name=name): schema
            for name, schema in spec["components"]["schemas"].items()
        }
        # FastAPI returns a cached `openapi_schema` when it is set.
        app.openapi_schema = {key: self._rename_refs(node=child) for key, child in spec.items()}
        return app

    def _rename_refs(self, *, node: OpenApiNode) -> OpenApiNode:
        """Recursively rewrite `$ref` strings inside an OpenAPI dict/list tree.

        Example:
            `{"$ref": "#/components/schemas/ClientResponseSchema"}` ->
            `{"$ref": "#/components/schemas/Client"}`.
        """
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
        """Rewrite one `$ref` string if it points under `#/components/schemas/`.

        Example:
            `"#/components/schemas/DocumentResponseSchema"` -> `"#/components/schemas/Document"`.
        """
        if not ref.startswith(_REF_PREFIX):
            return ref
        return _REF_PREFIX + self._component_name(name=ref.removeprefix(_REF_PREFIX))

    def _component_name(self, *, name: str) -> str:
        """Return the published OpenAPI component name (`ClientResponseSchema` -> `Client`)."""
        return OPENAPI_COMPONENT_NAMES.get(name, name)
