from typing import Any

import pytest

from search_api.delivery.fastapi.factory import FastAPIFactory
from search_api.ioc.container import create_container
from tests._support.unstarted_app_lifespan import unstarted_app_lifespan

OPENAPI: dict[str, Any] = (
    create_container()
    .resolve(FastAPIFactory)
    .create(
        lifespan=unstarted_app_lifespan,
    )
    .openapi()
)
COMPONENTS: dict[str, Any] = OPENAPI["components"]["schemas"]


def _resolve(*, schema: dict[str, Any]) -> dict[str, Any]:
    """Follow `$ref` chains (PEP 695 aliases become components). Outer keys win."""
    merged: dict[str, Any] = {}
    while True:
        merged = {**{k: v for k, v in schema.items() if k != "$ref"}, **merged}
        if "$ref" not in schema:
            return merged
        schema = COMPONENTS[schema["$ref"].rpartition("/")[2]]


# FastAPI's own error schemas. Every other object schema is ours, whatever its name: the
# factory publishes ClientResponseSchema as `Client`, for example.
FRAMEWORK_SCHEMAS = {"HTTPValidationError", "ValidationError"}
FIELDS = [
    (f"{name}.{field}", schema)
    for name, component in COMPONENTS.items()
    if name not in FRAMEWORK_SCHEMAS
    for field, schema in component.get("properties", {}).items()
]
PARAMETERS = [
    (f"{method.upper()} {path} {parameter['name']}", parameter)
    for path, operations in OPENAPI["paths"].items()
    for method, operation in operations.items()
    for parameter in operation.get("parameters", [])
]

FIELD_CASES = [pytest.param(name, schema, id=name) for name, schema in FIELDS]
PARAMETER_CASES = [pytest.param(name, parameter, id=name) for name, parameter in PARAMETERS]


class TestOpenAPI:
    def test_checks_the_public_components_from_the_task(self) -> None:
        names = {name for name, _ in FIELDS}

        assert {"Client.email", "Document.summary", "SearchHitResponseSchema.score"} <= names

    @pytest.mark.parametrize(("name", "schema"), FIELD_CASES)
    def test_schema_field_is_documented(self, name: str, schema: dict[str, Any]) -> None:
        resolved = _resolve(schema=schema)

        assert resolved.get("description"), f"{name} has no description; use a field type"
        assert resolved.get("examples"), f"{name} has no examples; use a field type"

    @pytest.mark.parametrize(("name", "parameter"), PARAMETER_CASES)
    def test_parameter_is_documented(self, name: str, parameter: dict[str, Any]) -> None:
        assert parameter.get("description"), f"{name} has no description"
        assert _resolve(schema=parameter["schema"]).get("examples"), f"{name} has no examples"
