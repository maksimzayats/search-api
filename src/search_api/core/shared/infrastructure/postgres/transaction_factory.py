"""Postgres adapter for `TransactionFactory` backed by SQLAlchemy async sessions."""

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
    """Open one SQLAlchemy `AsyncSession` and transaction block per `begin()` call.

    Example:
        Two repository writes inside one `async with factory.begin() as tx:` (adding a
        document and its chunks) commit together or roll back together if either fails.
    """

    _engine: Injected[AsyncProvider[PostgresEngine]]

    @asynccontextmanager
    async def begin(self) -> AsyncIterator[Transaction]:
        """Open a transaction. Commit on normal exit, roll back on error.

        `autoflush=False` ensures repositories control when SQL runs (each write calls
        `await session.flush()` explicitly so constraint errors happen inside `add()`).
        `expire_on_commit=False` keeps ORM attributes readable if inspected after commit.
        """
        engine = await self._engine()  # The same engine every time; created on the first call.
        session = AsyncSession(engine, expire_on_commit=False, autoflush=False)
        async with session, session.begin():  # Commits on normal exit, rolls back on an error.
            yield PostgresTransaction(session=session)
