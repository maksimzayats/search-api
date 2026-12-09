from dataclasses import dataclass

from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class InMemoryTransaction(Transaction):
    """Transaction for the in-memory repositories. Commit and rollback do nothing yet.

    In-memory writes apply at once. A real database transaction comes with the database.
    """

    async def commit(self) -> None:
        """Do nothing: in-memory writes are already applied."""

    async def rollback(self) -> None:
        """Do nothing: the in-memory repositories cannot undo writes."""
