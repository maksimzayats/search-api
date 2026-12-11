from typing import Any

import pytest
from fastapi import FastAPI

# FastAPI supplies these validation responses.
FRAMEWORK_SCHEMAS = {"HTTPValidationError", "ValidationError"}


@pytest.fixture
def openapi(app: FastAPI) -> dict[str, Any]:
    return app.openapi()


@pytest.fixture
def components(openapi: dict[str, Any]) -> dict[str, Any]:
    schemas: dict[str, Any] = openapi["components"]["schemas"]
    return schemas


@pytest.fixture
def fields(components: dict[str, Any]) -> dict[str, Any]:
    return {
        f"{name}.{field}": schema
        for name, component in components.items()
        if name not in FRAMEWORK_SCHEMAS
        for field, schema in component.get("properties", {}).items()
    }


def _resolve(*, schema: dict[str, Any], components: dict[str, Any]) -> dict[str, Any]:
    """Follow reference chains. The outer schema takes precedence."""
    merged: dict[str, Any] = {}
    while True:
        merged = {**{k: v for k, v in schema.items() if k != "$ref"}, **merged}
        if "$ref" not in schema:
            return merged
        schema = components[schema["$ref"].rpartition("/")[2]]


def _descriptions(*, node: object, path: str) -> list[tuple[str, str]]:
    """Return every `description` text of the OpenAPI document, with the path to it."""
    if isinstance(node, list):
        return [
            found
            for index, child in enumerate(node)
            for found in _descriptions(node=child, path=f"{path}[{index}]")
        ]
    if not isinstance(node, dict):
        return []
    # A schema can have a property named `description`: that one is a dict, not a text.
    text = node.get("description")
    found = [(f"{path}.description", text)] if isinstance(text, str) else []
    for key, child in node.items():
        found += _descriptions(node=child, path=f"{path}.{key}")
    return found


def test_checks_the_public_components_from_the_task(fields: dict[str, Any]) -> None:
    assert {"Client.email", "Document.summary", "SearchHitResponseSchema.score"} <= fields.keys()


def test_schema_fields_are_documented(
    fields: dict[str, Any], components: dict[str, Any], subtests: pytest.Subtests
) -> None:
    for name, schema in fields.items():
        resolved = _resolve(schema=schema, components=components)
        with subtests.test(field=name):
            assert resolved.get("description"), f"{name} has no description; use a field type"
            assert resolved.get("examples"), f"{name} has no examples; use a field type"


def test_parameters_are_documented(
    openapi: dict[str, Any], components: dict[str, Any], subtests: pytest.Subtests
) -> None:
    parameters = [
        (f"{method.upper()} {path} {parameter['name']}", parameter)
        for path, operations in openapi["paths"].items()
        for method, operation in operations.items()
        for parameter in operation.get("parameters", [])
    ]
    assert parameters
    for name, parameter in parameters:
        with subtests.test(parameter=name):
            assert parameter.get("description"), f"{name} has no description"
            assert _resolve(schema=parameter["schema"], components=components).get("examples"), (
                f"{name} has no examples"
            )


def test_descriptions_have_no_code_examples(openapi: dict[str, Any]) -> None:
    descriptions = _descriptions(node=openapi, path="openapi")

    assert descriptions
    found = [path for path, text in descriptions if "Example:" in text]
    assert not found, (
        f"{found} contain 'Example:'. FastAPI and pydantic publish the docstrings of routes, "
        "schemas, and enums in /openapi.json. Keep the docstring to what an API user needs, "
        "and put the example for code readers in a comment below it"
    )
