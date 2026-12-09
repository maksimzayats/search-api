from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import pytest
from diwire import Container
from fastapi import status

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.field_types import ClientId
from search_api.core.clients.repositories.client_repository import ClientRepository
from tests._support.api_client_factory import ApiClientFactory

VALID_CLIENT = {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}


@dataclass(kw_only=True, slots=True)
class FakeClientRepository(ClientRepository):
    clients: dict[ClientId, ClientEntity]

    async def add(self, *, client: ClientEntity) -> None:
        self.clients[client.id] = client

    async def get(self, *, client_id: ClientId) -> ClientEntity | None:
        return self.clients.get(client_id)


class TestClientsController:
    def test_create_client_stores_and_returns_client(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
    ) -> None:
        repository = FakeClientRepository(clients={})
        container.add_instance(repository, provides=ClientRepository)

        with api_client_factory.create() as api_client:
            response = api_client.post("/clients", json=VALID_CLIENT)

        assert response.status_code == status.HTTP_201_CREATED
        assert {key: response.json()[key] for key in VALID_CLIENT} == VALID_CLIENT
        assert [str(client_id) for client_id in repository.clients] == [response.json()["id"]]

    def test_add_document_to_existing_client(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
    ) -> None:
        client = ClientEntity(id=uuid4(), first_name="John", last_name="Doe", email="j@x.com")
        container.add_instance(
            FakeClientRepository(clients={client.id: client}),
            provides=ClientRepository,
        )

        with api_client_factory.create() as api_client:
            response = api_client.post(
                f"/clients/{client.id}/documents",
                json={"title": "Utility bill", "content": "Electricity bill for March."},
            )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["client_id"] == str(client.id)

    def test_document_for_unknown_client_returns_404(
        self,
        api_client_factory: ApiClientFactory,
    ) -> None:
        with api_client_factory.create() as api_client:
            response = api_client.post(
                f"/clients/{uuid4()}/documents",
                json={"title": "Utility bill", "content": "..."},
            )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_malformed_client_id_returns_422(self, api_client_factory: ApiClientFactory) -> None:
        with api_client_factory.create() as api_client:
            response = api_client.post(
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
        api_client_factory: ApiClientFactory,
        field: str,
        value: Any,  # noqa: ANN401
    ) -> None:
        body = {**VALID_CLIENT, field: value}

        with api_client_factory.create() as api_client:
            response = api_client.post("/clients", json=body)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["detail"][0]["loc"][:2] == ["body", field]

    def test_strips_whitespace_from_names(self, api_client_factory: ApiClientFactory) -> None:
        body = {**VALID_CLIENT, "first_name": "  John "}

        with api_client_factory.create() as api_client:
            response = api_client.post("/clients", json=body)

        assert response.json()["first_name"] == "John"
