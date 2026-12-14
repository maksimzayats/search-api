"""Storage port for reading, writing, and trigram-searching client records."""

from abc import abstractmethod

from search_api.core.clients.dtos.client_match_dto import ClientMatchDTO
from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.field_types import ClientId, ClientMatchScore
from search_api.core.shared.field_types import SearchText
from search_api.foundation.repository import Repository
from search_api.foundation.transaction import Transaction


class ClientRepository(Repository):
    """Port for client storage. Every method runs inside the given transaction.

    Example:
        `search_by_trigram(text="NevisWealth", min_score=0.5, limit=10, transaction=tx)` ->
        `[ClientMatchDTO(client=john, matched_field=EMAIL, score=1.0)]`.
    """

    __slots__ = ()

    @abstractmethod
    async def add(self, *, client: ClientEntity, transaction: Transaction) -> ClientEntity:
        """Store a new client and return it.

        Example:
            `add(client=ClientEntity(first_name="John", email="john.doe@neviswealth.com", ...))`
            -> inserts row and returns `client`, or raises `ClientEmailAlreadyExistsError`.
        """

    @abstractmethod
    async def get(self, *, client_id: ClientId, transaction: Transaction) -> ClientEntity | None:
        """Return the client with the given ID, or None.

        Example:
            `get(client_id=john_id, transaction=tx)` -> `ClientEntity(...)` or `None`.
        """

    @abstractmethod
    async def get_many(
        self,
        *,
        client_ids: list[ClientId],
        transaction: Transaction,
    ) -> list[ClientEntity]:
        """Return the clients with the given IDs, in any order. Unknown IDs are skipped.

        Example:
            `get_many(client_ids=[john_id, missing_id], transaction=tx)` -> `[john_entity]`.
        """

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
        For a two-word name with an exact surname, a single adjacent swap in a first
        name of at least four characters scores at least 0.8.
        Accents are ignored. Clients below `min_score` are left out. On equal scores a name
        match comes before an email match, an email match before a description match, and
        then the lower ID first. `is_name_query` is true on a match when every word of the
        text matches that client's name or email.

        Example:
            `text="NevisWelth"`, `min_score=0.5` -> matches `john.doe@neviswealth.com` with
            `matched_field=EMAIL` and `score=0.64`.
            `text="jurgen bottcher"` -> matches Jürgen Böttcher with `score=1.0`.
        """
