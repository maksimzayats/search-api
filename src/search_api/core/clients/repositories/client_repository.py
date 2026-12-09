from abc import abstractmethod

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.foundation.repository import Repository


class ClientRepository(Repository):
    """Port for client storage.

    Example:
        await repository.add(client=client_entity)
    """

    __slots__ = ()

    @abstractmethod
    async def add(self, *, client: ClientEntity) -> None:
        """Store a new client."""

    @abstractmethod
    async def get(self, *, client_id: str) -> ClientEntity | None:
        """Return the client with the given ID, or None."""
