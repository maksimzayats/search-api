from abc import ABC, abstractmethod


class Transaction(ABC):
    """Role: an open storage transaction. Use cases pass it to every repository call.

    Get one only from `TransactionFactory.begin()`, which commits or rolls back for you.
    """

    __slots__ = ()

    @abstractmethod
    async def commit(self) -> None:
        """Make all writes of this transaction permanent."""

    @abstractmethod
    async def rollback(self) -> None:
        """Discard all writes of this transaction."""
