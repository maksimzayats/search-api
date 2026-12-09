from dataclasses import dataclass, field

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.field_types import ClientId, Email
from search_api.core.clients.repositories.client_repository import ClientRepository


@dataclass(kw_only=True, slots=True)
class InMemoryClientRepository(ClientRepository):
    """Client repository that keeps clients in process memory.

    Example:
        repository = InMemoryClientRepository()
    """

    _clients: dict[ClientId, ClientEntity] = field(
        default_factory=dict[ClientId, ClientEntity],
    )

    async def add(self, *, client: ClientEntity) -> None:
        """Store a new client."""
        self._clients[client.id] = client

    async def get(self, *, client_id: ClientId) -> ClientEntity | None:
        """Return the client with the given ID, or None."""
        return self._clients.get(client_id)

    async def get_by_email(self, *, email: Email) -> ClientEntity | None:
        """Return the client with this email, compared case-insensitively, or None."""
        wanted = email.casefold()
        return next(
            (client for client in self._clients.values() if client.email.casefold() == wanted),
            None,
        )
