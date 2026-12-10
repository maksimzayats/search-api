import asyncio
from uuid import uuid4

import pytest

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.enums.client_matched_field_enum import ClientMatchedFieldEnum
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


async def _add_in_own_transaction(
    *,
    client: ClientEntity,
    transaction_factory: TransactionFactory,
) -> ClientEntity:
    async with transaction_factory.begin() as transaction:
        return await PostgresClientRepository().add(client=client, transaction=transaction)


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

    async def test_concurrent_adds_with_the_same_email_store_one_client(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        first = _client(email="john.doe@neviswealth.com")
        second = _client(email="John.Doe@NevisWealth.com")

        outcomes = await asyncio.gather(
            _add_in_own_transaction(client=first, transaction_factory=transaction_factory),
            _add_in_own_transaction(client=second, transaction_factory=transaction_factory),
            return_exceptions=True,
        )

        assert sorted(type(outcome).__name__ for outcome in outcomes) == [
            "ClientEmailAlreadyExistsError",
            "ClientEntity",
        ]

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


class TestPostgresClientRepositorySearch:
    async def test_search_scores_the_best_field_and_skips_weak_matches(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        repository = PostgresClientRepository()
        john = _client(email="john.doe@neviswealth.com")
        jane = ClientEntity(id=uuid4(), first_name="Jane", last_name="Roe", email="jr@example.com")
        async with transaction_factory.begin() as transaction:
            await repository.add(client=john, transaction=transaction)
            await repository.add(client=jane, transaction=transaction)

        async with transaction_factory.begin() as transaction:
            matches = await repository.search_by_trigram(
                text="NevisWealth",
                min_score=0.5,
                limit=10,
                transaction=transaction,
            )

        assert [(match.client, match.matched_field, match.score) for match in matches] == [
            (john, ClientMatchedFieldEnum.EMAIL, 1.0),
        ]

    @pytest.mark.parametrize(
        ("text", "matched_field"),
        [
            pytest.param("Doe", ClientMatchedFieldEnum.NAME, id="name-wins-a-tie-with-email"),
            pytest.param("low-risk ETFs", ClientMatchedFieldEnum.DESCRIPTION, id="description"),
        ],
    )
    async def test_search_reports_the_matched_field(
        self,
        transaction_factory: TransactionFactory,
        text: str,
        matched_field: ClientMatchedFieldEnum,
    ) -> None:
        repository = PostgresClientRepository()
        john = _client()
        async with transaction_factory.begin() as transaction:
            await repository.add(client=john, transaction=transaction)

        async with transaction_factory.begin() as transaction:
            matches = await repository.search_by_trigram(
                text=text,
                min_score=0.5,
                limit=10,
                transaction=transaction,
            )

        assert [match.matched_field for match in matches] == [matched_field]

    async def test_search_returns_nothing_below_min_score(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        repository = PostgresClientRepository()
        async with transaction_factory.begin() as transaction:
            await repository.add(client=_client(), transaction=transaction)

        async with transaction_factory.begin() as transaction:
            matches = await repository.search_by_trigram(
                text="xqzv blorf",
                min_score=0.5,
                limit=10,
                transaction=transaction,
            )

        assert matches == []

    async def test_get_many_returns_known_clients_only(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        repository = PostgresClientRepository()
        john = _client()
        async with transaction_factory.begin() as transaction:
            await repository.add(client=john, transaction=transaction)

        async with transaction_factory.begin() as transaction:
            clients = await repository.get_many(
                client_ids=[john.id, uuid4()],
                transaction=transaction,
            )

        assert clients == [john]
