"""Role base class for storage ports and Postgres adapters."""

from abc import ABC


class Repository(ABC):  # noqa: B024
    """Role: storage port (abstract) or storage adapter (concrete).

    Every public repository method takes `transaction: Transaction` as its last keyword-only
    argument, so the calling use case controls commit and rollback boundaries.

    Example:
        `ClientRepository` (port) -> `PostgresClientRepository` (adapter) reads and writes
        rows in the `clients` table.
    """

    __slots__ = ()
