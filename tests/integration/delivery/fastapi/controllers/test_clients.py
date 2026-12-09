from typing import Any
from uuid import uuid4

import pytest
from diwire import Container
from fastapi import status
from fastapi.testclient import TestClient

from search_api.delivery.fastapi.factory import FastAPIFactory


class TestClientsController:
    def test_creates_client_and_adds_document(self, container: Container) -> None:
        client = TestClient(container.resolve(FastAPIFactory).create())

        created = client.post(
            "/clients",
            json={"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"},
        )
        client_id = created.json()["id"]
        document = client.post(
            f"/clients/{client_id}/documents",
            json={"title": "Utility bill", "content": "Electricity bill for March."},
        )

        assert created.status_code == status.HTTP_201_CREATED
        assert document.status_code == status.HTTP_201_CREATED
        assert document.json()["client_id"] == client_id

    def test_document_for_unknown_client_returns_404(self, container: Container) -> None:
        client = TestClient(container.resolve(FastAPIFactory).create())

        response = client.post(
            f"/clients/{uuid4()}/documents",
            json={"title": "Utility bill", "content": "..."},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_malformed_client_id_returns_422(self, container: Container) -> None:
        client = TestClient(container.resolve(FastAPIFactory).create())

        response = client.post(
            "/clients/not-a-uuid/documents",
            json={"title": "Utility bill", "content": "..."},
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("email", "not-an-email"),
            ("first_name", "   "),
            ("social_links", ["ftp://example.com"]),
            ("social_links", ["https://example.com"] * 21),
        ],
        ids=["bad-email", "blank-first-name", "non-http-link", "too-many-links"],
    )
    def test_invalid_client_field_returns_422(
        self,
        container: Container,
        field: str,
        value: Any,  # noqa: ANN401
    ) -> None:
        client = TestClient(container.resolve(FastAPIFactory).create())
        body = {"first_name": "John", "last_name": "Doe", "email": "john@neviswealth.com"}

        response = client.post("/clients", json={**body, field: value})

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["detail"][0]["loc"][:2] == ["body", field]

    def test_strips_whitespace_from_names(self, container: Container) -> None:
        client = TestClient(container.resolve(FastAPIFactory).create())

        response = client.post(
            "/clients",
            json={"first_name": "  John ", "last_name": "Doe", "email": "john@neviswealth.com"},
        )

        assert response.json()["first_name"] == "John"
