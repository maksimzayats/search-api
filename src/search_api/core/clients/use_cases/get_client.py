"""Use case for fetching a single client by UUID."""

from dataclasses import dataclass

from diwire import Injected

from search_api.core.clients.dtos.client_dto import ClientDTO
from search_api.core.clients.exceptions.client_not_found_error import ClientNotFoundError
from search_api.core.clients.field_types import ClientId
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.foundation.query import Query
from search_api.foundation.result import Result
from search_api.foundation.use_case import UseCase


@dataclass(frozen=True, kw_only=True, slots=True)
class GetClientQuery(Query):
    """Input for reading one client.

    Example:
        `GetClientQuery(client_id=UUID("8d0c1a52-4b6e-4f2a-9d43-1c2f3e4a5b6c"))`.
    """

    client_id: ClientId


class GetClientResult(Result):
    """Output of reading one client.

    Example:
        `GetClientResult(client=ClientDTO(id=..., first_name="John", ...))`.
    """

    client: ClientDTO


@dataclass(kw_only=True, slots=True)
class GetClientUseCase(UseCase):
    """Return one stored client by ID.

    Example:
        `GetClientQuery(client_id=john_id)` -> `GetClientResult(client=john_dto)`, or
        `ClientNotFoundError` when absent.
    """

    _client_repository: Injected[ClientRepository]
    _transaction_factory: Injected[TransactionFactory]

    async def execute(self, *, query: GetClientQuery) -> GetClientResult:
        """Return the client with the given ID.

        Example:
            Known `client_id` -> `GetClientResult(client=ClientDTO(...))`.
            Unknown `client_id` -> raises `ClientNotFoundError`.

        Raises:
            ClientNotFoundError: If the client does not exist.

        """
        async with self._transaction_factory.begin() as transaction:
            client = await self._client_repository.get(
                client_id=query.client_id,
                transaction=transaction,
            )
        if client is None:
            raise ClientNotFoundError(client_id=query.client_id)

        return GetClientResult(client=ClientDTO.from_entity(entity=client))
