from abc import ABC, abstractmethod
from contextlib import AbstractAsyncContextManager

from search_api.foundation.factory import Factory
from search_api.foundation.transaction import Transaction


class TransactionFactory(Factory, ABC):
    """Port that opens storage transactions.

    `begin()` yields a Transaction. On normal exit it commits; on an error it rolls back
    and re-raises:

        async with self._transaction_factory.begin() as transaction:
            client = await self._client_repository.add(client=client, transaction=transaction)
    """

    __slots__ = ()

    @abstractmethod
    def begin(self) -> AbstractAsyncContextManager[Transaction]:
        """Open a transaction. Commit on normal exit, roll back on error."""
