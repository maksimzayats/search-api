from abc import abstractmethod

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.field_types import ClientId, Email
from search_api.foundation.repository import Repository
from search_api.foundation.transaction import Transaction


class ClientRepository(Repository):
    """Port for client storage. Every method runs inside the given transaction."""

    __slots__ = ()

    @abstractmethod
    async def add(self, client: ClientEntity, *, transaction: Transaction) -> ClientEntity:
        """Store a new client and return it."""

    @abstractmethod
    async def get(self, client_id: ClientId, *, transaction: Transaction) -> ClientEntity | None:
        """Return the client with the given ID, or None."""

    @abstractmethod
    async def get_by_email(
        self,
        email: Email,
        *,
        transaction: Transaction,
    ) -> ClientEntity | None:
        """Return the client with this email, compared case-insensitively, or None."""
