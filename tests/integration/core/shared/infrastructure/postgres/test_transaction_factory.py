from dataclasses import dataclass
from uuid import uuid4

import pytest

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.repositories.client_repository import (
    ClientRepository,
)
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class FakeTransaction(Transaction):
    async def commit(self) -> None:
        pass

    async def rollback(self) -> None:
        pass


class FakeWriteError(Exception):
    pass


@pytest.fixture
def foreign_transaction() -> FakeTransaction:
    return FakeTransaction()


def _client() -> ClientEntity:
    return ClientEntity(id=uuid4(), first_name="John", last_name="Doe", email="j@x.com")


async def _add_then_fail(
    *,
    client_repository: ClientRepository,
    client: ClientEntity,
    transaction_factory: TransactionFactory,
) -> None:
    async with transaction_factory.begin() as transaction:
        await client_repository.add(client=client, transaction=transaction)
        raise FakeWriteError


async def test_commits_on_normal_exit(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
) -> None:
    client = _client()

    async with transaction_factory.begin() as transaction:
        await client_repository.add(client=client, transaction=transaction)

    async with transaction_factory.begin() as transaction:
        stored = await client_repository.get(client_id=client.id, transaction=transaction)
    assert stored == client


async def test_rolls_back_on_error(
    client_repository: ClientRepository,
    transaction_factory: TransactionFactory,
) -> None:
    client = _client()

    with pytest.raises(FakeWriteError):
        await _add_then_fail(
            client_repository=client_repository,
            client=client,
            transaction_factory=transaction_factory,
        )

    async with transaction_factory.begin() as transaction:
        stored = await client_repository.get(client_id=client.id, transaction=transaction)
    assert stored is None


async def test_postgres_repository_rejects_other_transactions(
    client_repository: ClientRepository,
    foreign_transaction: FakeTransaction,
) -> None:
    with pytest.raises(TypeError, match="need a PostgresTransaction, got FakeTransaction"):
        await client_repository.get(client_id=uuid4(), transaction=foreign_transaction)
