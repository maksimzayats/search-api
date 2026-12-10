from abc import abstractmethod

from search_api.core.clients.dtos.client_match_dto import ClientMatchDTO
from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.field_types import ClientId, ClientMatchScore, Email
from search_api.core.shared.field_types import SearchText
from search_api.foundation.repository import Repository
from search_api.foundation.transaction import Transaction


class ClientRepository(Repository):
    """Port for client storage. Every method runs inside the given transaction."""

    __slots__ = ()

    @abstractmethod
    async def add(self, *, client: ClientEntity, transaction: Transaction) -> ClientEntity:
        """Store a new client and return it."""

    @abstractmethod
    async def get(self, *, client_id: ClientId, transaction: Transaction) -> ClientEntity | None:
        """Return the client with the given ID, or None."""

    @abstractmethod
    async def get_by_email(
        self,
        *,
        email: Email,
        transaction: Transaction,
    ) -> ClientEntity | None:
        """Return the client with this email, compared case-insensitively, or None."""

    @abstractmethod
    async def get_many(
        self,
        *,
        client_ids: list[ClientId],
        transaction: Transaction,
    ) -> list[ClientEntity]:
        """Return the clients with the given IDs, in any order. Unknown IDs are skipped."""

    @abstractmethod
    async def search_by_trigram(
        self,
        *,
        text: SearchText,
        min_score: ClientMatchScore,
        limit: int,
        transaction: Transaction,
    ) -> list[ClientMatchDTO]:
        """Return clients whose name, email, or description matches the text, best first.

        The score is the trigram word similarity of the best field, so typos still match.
        Clients below `min_score` are left out.
        """
