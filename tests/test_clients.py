from uuid import UUID

import pytest
from diwire import Container
from fastapi import status

from search_api.database import ClientRow, Database
from search_api.repositories import ClientRepository
from tests.support import add_client, open_api_client


class TestCreateClient:
    async def test_stores_and_returns_the_client(
        self,
        container: Container,
        database: Database,
    ) -> None:
        body = {
            "first_name": "John",
            "last_name": "Doe",
            "email": "john.doe@neviswealth.com",
            "description": "Retired engineer. Prefers low-risk ETFs.",
            "social_links": ["https://www.linkedin.com/in/johndoe"],
        }

        async with open_api_client(container=container) as api_client:
            response = await api_client.post("/clients", json=body)

        assert response.status_code == status.HTTP_201_CREATED
        client_id = response.json()["id"]
        assert response.json() == {**body, "id": client_id}
        async with database.transaction() as session:
            stored = await session.get(ClientRow, UUID(client_id))
        assert stored is not None
        assert stored.email == "john.doe@neviswealth.com"

    async def test_description_and_social_links_are_optional(self, container: Container) -> None:
        body = {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}

        async with open_api_client(container=container) as api_client:
            response = await api_client.post("/clients", json=body)

        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["description"] is None
        assert response.json()["social_links"] == []

    async def test_strips_whitespace_around_names(self, container: Container) -> None:
        body = {"first_name": "  John ", "last_name": "Doe\n", "email": "john.doe@neviswealth.com"}

        async with open_api_client(container=container) as api_client:
            response = await api_client.post("/clients", json=body)

        assert response.status_code == status.HTTP_201_CREATED
        assert (response.json()["first_name"], response.json()["last_name"]) == ("John", "Doe")

    async def test_same_email_in_another_letter_case_returns_409(
        self,
        container: Container,
        clients: ClientRepository,
    ) -> None:
        await add_client(clients=clients, email="john.doe@neviswealth.com")
        body = {"first_name": "Johnny", "last_name": "Doe", "email": "John.Doe@NevisWealth.com"}

        async with open_api_client(container=container) as api_client:
            response = await api_client.post("/clients", json=body)

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.json() == {"detail": "A client with this email already exists."}

    @pytest.mark.parametrize(
        "body",
        [
            pytest.param(
                {"first_name": "John", "last_name": "Doe", "email": "not-an-email"},
                id="bad-email",
            ),
            pytest.param(
                {"first_name": "   ", "last_name": "Doe", "email": "john.doe@neviswealth.com"},
                id="blank-first-name",
            ),
            pytest.param(
                {"first_name": "John", "email": "john.doe@neviswealth.com"},
                id="no-last-name",
            ),
        ],
    )
    async def test_invalid_body_returns_422(
        self,
        container: Container,
        body: dict[str, str],
    ) -> None:
        async with open_api_client(container=container) as api_client:
            response = await api_client.post("/clients", json=body)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
