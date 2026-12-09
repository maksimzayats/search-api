from uuid import uuid4

import pytest

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.exceptions.client_email_already_exists_error import (
    ClientEmailAlreadyExistsError,
)
from search_api.core.clients.infrastructure.postgres.client_repository import (
    PostgresClientRepository,
)
from search_api.core.shared.transactions.transaction_factory import TransactionFactory


def _client(*, email: str = "john.doe@neviswealth.com") -> ClientEntity:
    return ClientEntity(
        id=uuid4(),
        first_name="John",
        last_name="Doe",
        email=email,
        description="Retired engineer. Prefers low-risk ETFs.",
        social_links=("https://www.linkedin.com/in/johndoe",),
    )


class TestPostgresClientRepository:
    async def test_get_returns_the_added_client(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        repository = PostgresClientRepository()
        client = _client()
        async with transaction_factory.begin() as transaction:
            await repository.add(client=client, transaction=transaction)

        async with transaction_factory.begin() as transaction:
            stored = await repository.get(client_id=client.id, transaction=transaction)

        assert stored == client

    async def test_get_returns_none_for_unknown_id(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        repository = PostgresClientRepository()

        async with transaction_factory.begin() as transaction:
            stored = await repository.get(client_id=uuid4(), transaction=transaction)

        assert stored is None

    async def test_get_by_email_ignores_case(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        repository = PostgresClientRepository()
        client = _client(email="john.doe@neviswealth.com")
        async with transaction_factory.begin() as transaction:
            await repository.add(client=client, transaction=transaction)

        async with transaction_factory.begin() as transaction:
            stored = await repository.get_by_email(
                email="John.Doe@NevisWealth.COM",
                transaction=transaction,
            )

        assert stored == client

    async def test_add_with_same_email_in_other_case_raises_email_exists(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        repository = PostgresClientRepository()
        async with transaction_factory.begin() as transaction:
            await repository.add(
                client=_client(email="john.doe@neviswealth.com"), transaction=transaction
            )

        with pytest.raises(ClientEmailAlreadyExistsError) as error:
            async with transaction_factory.begin() as transaction:
                await repository.add(
                    client=_client(email="JOHN.DOE@neviswealth.com"),
                    transaction=transaction,
                )

        assert error.value.email == "JOHN.DOE@neviswealth.com"
