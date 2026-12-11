"""Role base class for opaque storage transaction handles."""


class Transaction:
    """Role: an open storage transaction. Use cases pass it to every repository call.

    Get one only from `TransactionFactory.begin()`. It commits on normal exit and rolls back
    on an error; nothing else may end the transaction, so the role has no `commit()`.

    Example:
        `async with transaction_factory.begin() as tx:` yields a `PostgresTransaction`
        passed to `client_repository.add(client=..., transaction=tx)`.
    """

    __slots__ = ()
