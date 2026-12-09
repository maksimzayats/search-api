from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from search_api.core.shared.infrastructure.in_memory.transaction import InMemoryTransaction
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class InMemoryTransactionFactory(TransactionFactory):
    """Transaction factory for the in-memory repositories."""

    @asynccontextmanager
    async def begin(self) -> AsyncIterator[Transaction]:
        """Open a transaction. Commit on normal exit, roll back on error."""
        transaction = InMemoryTransaction()
        try:
            yield transaction
        except BaseException:
            await transaction.rollback()
            raise
        await transaction.commit()
