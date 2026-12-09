from dataclasses import dataclass, field

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.field_types import ClientId, Email
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class InMemoryClientRepository(ClientRepository):
    """Client repository that keeps clients in process memory."""

    _clients: dict[ClientId, ClientEntity] = field(
        default_factory=dict[ClientId, ClientEntity],
    )

    async def add(self, client: ClientEntity, *, transaction: Transaction) -> ClientEntity:
        """Store a new client and return it."""
        del transaction  # In-memory writes do not need the transaction.
        self._clients[client.id] = client
        return client

    async def get(self, client_id: ClientId, *, transaction: Transaction) -> ClientEntity | None:
        """Return the client with the given ID, or None."""
        del transaction
        return self._clients.get(client_id)

    async def get_by_email(
        self,
        email: Email,
        *,
        transaction: Transaction,
    ) -> ClientEntity | None:
        """Return the client with this email, compared case-insensitively, or None."""
        del transaction
        wanted = email.casefold()
        return next(
            (client for client in self._clients.values() if client.email.casefold() == wanted),
            None,
        )
