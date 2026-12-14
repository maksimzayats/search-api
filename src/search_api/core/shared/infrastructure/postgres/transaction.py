"""Postgres-specific transaction wrapper and session extractor."""

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class PostgresTransaction(Transaction):
    """A Postgres transaction: wraps one open SQLAlchemy `AsyncSession`.

    Created only by `PostgresTransactionFactory.begin()`. Use cases treat it as an opaque
    `Transaction` and pass it into repository methods.
    """

    session: AsyncSession


def postgres_session(*, transaction: Transaction) -> AsyncSession:
    """Return the session or raise TypeError if DI supplied a different transaction."""
    if not isinstance(transaction, PostgresTransaction):
        message = (
            f"Postgres repositories need a PostgresTransaction, got {type(transaction).__name__}."
        )
        raise TypeError(message)
    return transaction.session
