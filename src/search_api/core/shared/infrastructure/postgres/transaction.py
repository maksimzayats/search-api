from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class PostgresTransaction(Transaction):
    """A Postgres transaction: one SQLAlchemy session. Get it from PostgresTransactionFactory."""

    session: AsyncSession


def postgres_session(*, transaction: Transaction) -> AsyncSession:
    """Return the session of a Postgres transaction.

    Postgres repositories call this first. Any other transaction is a wiring error.

    Raises:
        TypeError: If the transaction is not a PostgresTransaction.

    """
    if not isinstance(transaction, PostgresTransaction):
        message = (
            f"Postgres repositories need a PostgresTransaction, got {type(transaction).__name__}."
        )
        raise TypeError(message)
    return transaction.session
