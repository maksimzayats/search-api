"""Postgres-specific transaction wrapper and session extractor."""

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class PostgresTransaction(Transaction):
    """A Postgres transaction: wraps one open SQLAlchemy `AsyncSession`.

    Created only by `PostgresTransactionFactory.begin()`. Use cases treat it as an opaque
    `Transaction` and pass it into repository methods.

    Example:
        `PostgresTransaction(session=async_session)` -> unwrapped inside
        `PostgresClientRepository.add` via `postgres_session(transaction=transaction)`.
    """

    session: AsyncSession


def postgres_session(*, transaction: Transaction) -> AsyncSession:
    """Return the SQLAlchemy session of a Postgres transaction.

    Postgres repositories call this first. Any other `Transaction` subclass is a DI wiring
    error.

    Example:
        `postgres_session(transaction=PostgresTransaction(session=s))` -> `s`.
        `postgres_session(transaction=Transaction())` -> raises `TypeError`.

    Raises:
        TypeError: If the transaction is not a `PostgresTransaction`.

    """
    if not isinstance(transaction, PostgresTransaction):
        message = (
            f"Postgres repositories need a PostgresTransaction, got {type(transaction).__name__}."
        )
        raise TypeError(message)
    return transaction.session
