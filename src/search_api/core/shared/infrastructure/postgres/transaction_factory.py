from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from diwire import AsyncProvider, Injected
from sqlalchemy.ext.asyncio import AsyncSession

from search_api.core.shared.infrastructure.postgres.engine import PostgresEngine
from search_api.core.shared.infrastructure.postgres.transaction import PostgresTransaction
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class PostgresTransactionFactory(TransactionFactory):
    """Opens one SQLAlchemy session per transaction."""

    _engine: Injected[AsyncProvider[PostgresEngine]]

    @asynccontextmanager
    async def begin(self) -> AsyncIterator[Transaction]:
        """Open a transaction. Commit on normal exit, roll back on error."""
        engine = await self._engine()  # The same engine every time; created on the first call.
        async with AsyncSession(engine, expire_on_commit=False, autoflush=False) as session:
            transaction = PostgresTransaction(session=session)
            try:
                yield transaction
            except BaseException:
                await transaction.rollback()
                raise
            await transaction.commit()
