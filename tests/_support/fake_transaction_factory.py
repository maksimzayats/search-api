from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class FakeTransaction(Transaction):
    """Transaction that writes "commit" or "rollback" to the factory's event list."""

    events: list[str]

    async def commit(self) -> None:
        self.events.append("commit")

    async def rollback(self) -> None:
        self.events.append("rollback")


@dataclass(kw_only=True, slots=True)
class FakeTransactionFactory(TransactionFactory):
    """Transaction factory that records "begin", "commit", and "rollback" in `events`.

    Register it with `container.add_instance(factory, provides=TransactionFactory)`.
    """

    events: list[str] = field(default_factory=list[str])

    @asynccontextmanager
    async def begin(self) -> AsyncIterator[Transaction]:
        self.events.append("begin")
        transaction = FakeTransaction(events=self.events)
        try:
            yield transaction
        except BaseException:
            await transaction.rollback()
            raise
        await transaction.commit()
