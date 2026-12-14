"""Use case for creating and storing a new wealth-advisor client."""

from dataclasses import dataclass
from uuid import uuid4

from diwire import Injected

from search_api.core.clients.dtos.client_dto import ClientDTO
from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.field_types import (
    ClientDescription,
    Email,
    FirstName,
    LastName,
    SocialLinks,
)
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.foundation.command import Command
from search_api.foundation.result import Result
from search_api.foundation.use_case import UseCase


@dataclass(frozen=True, kw_only=True, slots=True)
class CreateClientCommand(Command):
    """Input for creating a client."""

    first_name: FirstName
    last_name: LastName
    email: Email
    description: ClientDescription | None = None
    social_links: SocialLinks = ()


class CreateClientResult(Result):
    """Output of creating a client: the newly persisted client with its generated UUID."""

    client: ClientDTO


@dataclass(kw_only=True, slots=True)
class CreateClientUseCase(UseCase):
    """Create and store a new client."""

    _client_repository: Injected[ClientRepository]
    _transaction_factory: Injected[TransactionFactory]

    async def execute(self, *, command: CreateClientCommand) -> CreateClientResult:
        """Create the client and return it.

        Raises:
            ClientEmailAlreadyExistsError: If another client has the same email (any case).
                The repository raises it from the unique index, so two requests at once
                cannot both pass.
        """
        async with self._transaction_factory.begin() as transaction:
            new_client = ClientEntity(
                id=uuid4(),
                first_name=command.first_name,
                last_name=command.last_name,
                email=command.email,
                description=command.description,
                social_links=command.social_links,
            )
            client = await self._client_repository.add(client=new_client, transaction=transaction)

        return CreateClientResult(client=ClientDTO.from_entity(entity=client))
