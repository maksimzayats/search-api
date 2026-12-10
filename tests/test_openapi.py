from typing import Any

import pytest
from diwire import Container

from search_api.api import Api


@pytest.fixture
async def openapi(container: Container) -> dict[str, Any]:
    return container.resolve(Api).create_app().openapi()


class TestOpenAPI:
    async def test_has_the_three_routes_of_the_task(self, openapi: dict[str, Any]) -> None:
        routes = {
            (method, path) for path, operations in openapi["paths"].items() for method in operations
        }

        assert routes == {
            ("post", "/clients"),
            ("post", "/clients/{id}/documents"),
            ("get", "/search"),
        }

    async def test_documents_the_error_responses(self, openapi: dict[str, Any]) -> None:
        paths = openapi["paths"]

        assert set(paths["/clients"]["post"]["responses"]) == {"201", "409", "422"}
        assert set(paths["/clients/{id}/documents"]["post"]["responses"]) == {"201", "404", "422"}
        assert set(paths["/search"]["get"]["responses"]) == {"200", "422"}

    @pytest.mark.parametrize(
        ("name", "fields"),
        [
            pytest.param(
                "Client",
                {"id", "first_name", "last_name", "email", "description", "social_links"},
                id="client",
            ),
            pytest.param(
                "Document",
                {"id", "client_id", "title", "content", "summary", "created_at"},
                id="document",
            ),
            pytest.param("SearchHit", {"type", "score", "client", "document"}, id="search-hit"),
        ],
    )
    async def test_response_model_has_its_fields(
        self,
        openapi: dict[str, Any],
        name: str,
        fields: set[str],
    ) -> None:
        component = openapi["components"]["schemas"][name]

        assert set(component["properties"]) == fields
