import math
from dataclasses import dataclass
from uuid import uuid4

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.field_types import SocialLinks
from search_api.core.clients.infrastructure.postgres.document_chunk_model import (
    EMBEDDING_DIMENSIONS,
)
from search_api.core.clients.repositories.client_repository import (
    ClientRepository,
)
from search_api.core.clients.repositories.document_chunk_repository import DocumentChunkRepository
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.shared.field_types import Embedding
from search_api.core.shared.transactions.transaction_factory import TransactionFactory


@dataclass(frozen=True, slots=True, kw_only=True)
class StoredData:
    """Arrange and inspect rows with the same repository ports as the application."""

    clients: ClientRepository
    documents: DocumentRepository
    chunks: DocumentChunkRepository
    transaction_factory: TransactionFactory

    async def add_client(
        self,
        *,
        first_name: str = "John",
        last_name: str = "Doe",
        email: str = "john.doe@neviswealth.com",
        description: str | None = None,
        social_links: SocialLinks = (),
    ) -> ClientEntity:
        """Store a client with the real repository and return it. Defaults: John Doe."""
        client = ClientEntity(
            id=uuid4(),
            first_name=first_name,
            last_name=last_name,
            email=email,
            description=description,
            social_links=social_links,
        )
        async with self.transaction_factory.begin() as transaction:
            await self.clients.add(client=client, transaction=transaction)
        return client


def unit_vector(*, weights: dict[int, float]) -> Embedding:
    """Return a 384-dimension unit vector with the given weights on the given axes."""
    length = math.sqrt(sum(weight * weight for weight in weights.values()))
    return tuple(weights.get(axis, 0.0) / length for axis in range(EMBEDDING_DIMENSIONS))


def default_search_settings(**overrides: object) -> SearchSettings:
    """Return SearchSettings with the code defaults and the given overrides.

    `model_construct` skips the environment and `.env`, so a developer's local settings do
    not change the test.
    """
    return SearchSettings.model_construct().model_copy(update=overrides)
