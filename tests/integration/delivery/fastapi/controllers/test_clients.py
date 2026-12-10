from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import status

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.infrastructure.postgres.client_repository import (
    PostgresClientRepository,
)
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from tests._support.api_client_factory import ApiClientFactory

VALID_CLIENT = {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}


async def _add_client(
    *,
    client: ClientEntity,
    transaction_factory: TransactionFactory,
) -> None:
    async with transaction_factory.begin() as transaction:
        await PostgresClientRepository().add(client=client, transaction=transaction)


class TestClientsController:
    async def test_create_client_stores_and_returns_client(
        self,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        body = {**VALID_CLIENT, "social_links": ["https://www.linkedin.com/in/johndoe"]}

        async with api_client_factory.create() as api_client:
            response = await api_client.post("/clients", json=body)

        assert response.status_code == status.HTTP_201_CREATED
        assert {key: response.json()[key] for key in body} == body
        async with transaction_factory.begin() as transaction:
            stored = await PostgresClientRepository().get(
                client_id=UUID(response.json()["id"]),
                transaction=transaction,
            )
        assert stored == ClientEntity(
            id=UUID(response.json()["id"]),
            first_name="John",
            last_name="Doe",
            email="john.doe@neviswealth.com",
            social_links=("https://www.linkedin.com/in/johndoe",),
        )

    async def test_create_client_location_header_points_to_the_new_client(
        self,
        api_client_factory: ApiClientFactory,
    ) -> None:
        async with api_client_factory.create() as api_client:
            created = await api_client.post("/clients", json=VALID_CLIENT)
            fetched = await api_client.get(created.headers["location"])

        assert created.status_code == status.HTTP_201_CREATED
        assert created.headers["location"] == f"/clients/{created.json()['id']}"
        assert fetched.status_code == status.HTTP_200_OK
        assert fetched.json() == created.json()

    async def test_get_client_returns_the_client(
        self,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        client = ClientEntity(
            id=uuid4(),
            first_name="John",
            last_name="Doe",
            email="john.doe@neviswealth.com",
            description="Prefers low-risk ETFs.",
            social_links=("https://www.linkedin.com/in/johndoe",),
        )
        await _add_client(client=client, transaction_factory=transaction_factory)

        async with api_client_factory.create() as api_client:
            response = await api_client.get(f"/clients/{client.id}")

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {
            "id": str(client.id),
            "first_name": "John",
            "last_name": "Doe",
            "email": "john.doe@neviswealth.com",
            "description": "Prefers low-risk ETFs.",
            "social_links": ["https://www.linkedin.com/in/johndoe"],
        }

    async def test_get_unknown_client_returns_404(
        self,
        api_client_factory: ApiClientFactory,
    ) -> None:
        async with api_client_factory.create() as api_client:
            response = await api_client.get(f"/clients/{uuid4()}")

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json() == {"detail": "Client not found."}

    async def test_create_client_omits_absent_description(
        self,
        api_client_factory: ApiClientFactory,
    ) -> None:
        async with api_client_factory.create() as api_client:
            response = await api_client.post("/clients", json=VALID_CLIENT)

        assert response.status_code == status.HTTP_201_CREATED
        assert "description" not in response.json()

    async def test_create_client_returns_description_when_given(
        self,
        api_client_factory: ApiClientFactory,
    ) -> None:
        body = {**VALID_CLIENT, "description": "Prefers low-risk ETFs."}

        async with api_client_factory.create() as api_client:
            response = await api_client.post("/clients", json=body)

        assert response.json()["description"] == "Prefers low-risk ETFs."

    async def test_duplicate_email_in_other_case_returns_409(
        self,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        existing = ClientEntity(
            id=uuid4(),
            first_name="John",
            last_name="Doe",
            email="john.doe@neviswealth.com",
        )
        await _add_client(client=existing, transaction_factory=transaction_factory)
        body = {**VALID_CLIENT, "email": "John.Doe@NevisWealth.com"}

        async with api_client_factory.create() as api_client:
            response = await api_client.post("/clients", json=body)

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.json() == {"detail": "A client with this email already exists."}
        async with transaction_factory.begin() as transaction:
            stored = await PostgresClientRepository().get_by_email(
                email="john.doe@neviswealth.com",
                transaction=transaction,
            )
        assert stored == existing

    async def test_document_for_unknown_client_returns_404(
        self,
        api_client_factory: ApiClientFactory,
    ) -> None:
        async with api_client_factory.create() as api_client:
            response = await api_client.post(
                f"/clients/{uuid4()}/documents",
                json={"title": "Utility bill", "content": "..."},
            )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    async def test_malformed_client_id_returns_422(
        self,
        api_client_factory: ApiClientFactory,
    ) -> None:
        async with api_client_factory.create() as api_client:
            response = await api_client.post(
                "/clients/not-a-uuid/documents",
                json={"title": "Utility bill", "content": "..."},
            )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            pytest.param("email", "not-an-email", id="bad-email"),
            pytest.param("first_name", "   ", id="blank-first-name"),
            pytest.param("social_links", ["ftp://example.com"], id="non-http-link"),
            pytest.param("social_links", ["https://example.com"] * 21, id="too-many-links"),
        ],
    )
    async def test_invalid_client_field_returns_422(
        self,
        api_client_factory: ApiClientFactory,
        field: str,
        value: Any,  # noqa: ANN401
    ) -> None:
        body = {**VALID_CLIENT, field: value}

        async with api_client_factory.create() as api_client:
            response = await api_client.post("/clients", json=body)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["detail"][0]["loc"][:2] == ["body", field]

    async def test_strips_whitespace_from_names(
        self,
        api_client_factory: ApiClientFactory,
    ) -> None:
        body = {**VALID_CLIENT, "first_name": "  John "}

        async with api_client_factory.create() as api_client:
            response = await api_client.post("/clients", json=body)

        assert response.json()["first_name"] == "John"
