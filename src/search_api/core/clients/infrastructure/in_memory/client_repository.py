from dataclasses import dataclass, field

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.repositories.client_repository import ClientRepository


@dataclass(kw_only=True, slots=True)
class InMemoryClientRepository(ClientRepository):
    """Client repository that keeps clients in process memory.

    Example:
        repository = InMemoryClientRepository()
    """

    _clients: dict[str, ClientEntity] = field(default_factory=dict[str, ClientEntity])

    async def add(self, *, client: ClientEntity) -> None:
        """Store a new client."""
        self._clients[client.id] = client

    async def get(self, *, client_id: str) -> ClientEntity | None:
        """Return the client with the given ID, or None."""
        return self._clients.get(client_id)
