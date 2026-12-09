from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.exceptions.client_email_already_exists_error import (
    ClientEmailAlreadyExistsError,
)
from search_api.core.clients.field_types import ClientId, Email
from search_api.core.clients.infrastructure.postgres.client_model import (
    CLIENT_EMAIL_UNIQUE_INDEX,
    ClientModel,
)
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.shared.infrastructure.postgres.integrity_errors import violated_constraint
from search_api.core.shared.infrastructure.postgres.transaction import postgres_session
from search_api.foundation.transaction import Transaction


@dataclass(kw_only=True, slots=True)
class PostgresClientRepository(ClientRepository):
    """Client repository on the Postgres `clients` table."""

    async def add(self, *, client: ClientEntity, transaction: Transaction) -> ClientEntity:
        """Store a new client and return it.

        Raises:
            ClientEmailAlreadyExistsError: If another client has the same email (any case).

        """
        session = postgres_session(transaction=transaction)
        session.add(self._to_model(client=client))
        try:
            await session.flush()  # Flush here, so a duplicate email fails here, not at commit.
        except IntegrityError as error:
            if violated_constraint(error=error) == CLIENT_EMAIL_UNIQUE_INDEX:
                raise ClientEmailAlreadyExistsError(email=client.email) from error
            raise
        return client

    async def get(self, *, client_id: ClientId, transaction: Transaction) -> ClientEntity | None:
        """Return the client with the given ID, or None."""
        session = postgres_session(transaction=transaction)
        model = await session.get(ClientModel, client_id)
        if model is None:
            return None
        return self._to_entity(model=model)

    async def get_by_email(
        self,
        *,
        email: Email,
        transaction: Transaction,
    ) -> ClientEntity | None:
        """Return the client with this email, compared case-insensitively, or None."""
        session = postgres_session(transaction=transaction)
        statement = select(ClientModel).where(func.lower(ClientModel.email) == email.lower())
        model = await session.scalar(statement)
        if model is None:
            return None
        return self._to_entity(model=model)

    def _to_model(self, *, client: ClientEntity) -> ClientModel:
        return ClientModel(
            id=client.id,
            first_name=client.first_name,
            last_name=client.last_name,
            email=client.email,
            description=client.description,
            social_links=list(client.social_links),
        )

    def _to_entity(self, *, model: ClientModel) -> ClientEntity:
        return ClientEntity(
            id=model.id,
            first_name=model.first_name,
            last_name=model.last_name,
            email=model.email,
            description=model.description,
            social_links=tuple(model.social_links),
        )
