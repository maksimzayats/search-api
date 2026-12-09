from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import pytest
from diwire import Container
from fastapi import status

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.field_types import ClientId, Email
from search_api.core.clients.infrastructure.in_memory.client_repository import (
    InMemoryClientRepository,
)
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.shared.infrastructure.in_memory.transaction import InMemoryTransaction
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.foundation.transaction import Transaction
from tests._support.api_client_factory import ApiClientFactory
from tests._support.fake_transaction_factory import FakeTransactionFactory

VALID_CLIENT = {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}


@dataclass(kw_only=True, slots=True)
class FakeClientRepository(ClientRepository):
    clients: dict[ClientId, ClientEntity]

    async def add(self, client: ClientEntity, *, transaction: Transaction) -> ClientEntity:
        del transaction
        self.clients[client.id] = client
        return client

    async def get(self, client_id: ClientId, *, transaction: Transaction) -> ClientEntity | None:
        del transaction
        return self.clients.get(client_id)

    async def get_by_email(
        self,
        email: Email,
        *,
        transaction: Transaction,
    ) -> ClientEntity | None:
        del transaction
        return next((c for c in self.clients.values() if c.email == email), None)


class TestClientsController:
    async def test_create_client_stores_and_returns_client(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
    ) -> None:
        repository = FakeClientRepository(clients={})
        container.add_instance(repository, provides=ClientRepository)

        async with api_client_factory.create() as api_client:
            response = await api_client.post("/clients", json=VALID_CLIENT)

        assert response.status_code == status.HTTP_201_CREATED
        assert {key: response.json()[key] for key in VALID_CLIENT} == VALID_CLIENT
        assert [str(client_id) for client_id in repository.clients] == [response.json()["id"]]

    async def test_create_client_commits_one_transaction(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
    ) -> None:
        transaction_factory = FakeTransactionFactory()
        container.add_instance(transaction_factory, provides=TransactionFactory)

        async with api_client_factory.create() as api_client:
            response = await api_client.post("/clients", json=VALID_CLIENT)

        assert response.status_code == status.HTTP_201_CREATED
        assert transaction_factory.events == ["begin", "commit"]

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
        container: Container,
        api_client_factory: ApiClientFactory,
    ) -> None:
        repository = InMemoryClientRepository()
        await repository.add(
            ClientEntity(
                id=uuid4(),
                first_name="John",
                last_name="Doe",
                email="john.doe@neviswealth.com",
            ),
            transaction=InMemoryTransaction(),
        )
        container.add_instance(repository, provides=ClientRepository)
        transaction_factory = FakeTransactionFactory()
        container.add_instance(transaction_factory, provides=TransactionFactory)
        body = {**VALID_CLIENT, "email": "John.Doe@NevisWealth.com"}

        async with api_client_factory.create() as api_client:
            response = await api_client.post("/clients", json=body)

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.json() == {"detail": "A client with this email already exists."}
        assert transaction_factory.events == ["begin", "rollback"]

    async def test_add_document_to_existing_client(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
    ) -> None:
        client = ClientEntity(id=uuid4(), first_name="John", last_name="Doe", email="j@x.com")
        container.add_instance(
            FakeClientRepository(clients={client.id: client}),
            provides=ClientRepository,
        )

        async with api_client_factory.create() as api_client:
            response = await api_client.post(
                f"/clients/{client.id}/documents",
                json={"title": "Utility bill", "content": "Electricity bill for March."},
            )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["client_id"] == str(client.id)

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
            ("email", "not-an-email"),
            ("first_name", "   "),
            ("social_links", ["ftp://example.com"]),
            ("social_links", ["https://example.com"] * 21),
        ],
        ids=["bad-email", "blank-first-name", "non-http-link", "too-many-links"],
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
