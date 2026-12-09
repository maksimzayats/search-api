from diwire import Container
from fastapi import status
from fastapi.testclient import TestClient

from search_api.delivery.fastapi.factory import FastAPIFactory


class TestClientsController:
    def test_creates_client_and_adds_document(self, container: Container) -> None:
        client = TestClient(container.resolve(FastAPIFactory)())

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
        client = TestClient(container.resolve(FastAPIFactory)())

        response = client.post(
            "/clients/unknown/documents",
            json={"title": "Utility bill", "content": "..."},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_invalid_email_returns_422(self, container: Container) -> None:
        client = TestClient(container.resolve(FastAPIFactory)())

        response = client.post(
            "/clients",
            json={"first_name": "John", "last_name": "Doe", "email": "not-an-email"},
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
