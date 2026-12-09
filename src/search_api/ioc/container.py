from diwire import Container, DependencyRegistrationPolicy, MissingPolicy

from search_api.core.clients.infrastructure.postgres.client_repository import (
    PostgresClientRepository,
)
from search_api.core.clients.infrastructure.postgres.document_repository import (
    PostgresDocumentRepository,
)
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.clients.use_cases.add_client_document import AddClientDocumentUseCase
from search_api.core.clients.use_cases.create_client import CreateClientUseCase
from search_api.core.search.gateways.search_gateway import SearchGateway
from search_api.core.search.infrastructure.stub.search_gateway import StubSearchGateway
from search_api.core.search.use_cases.search import SearchUseCase
from search_api.core.shared.infrastructure.postgres.engine import PostgresEngine, postgres_engine
from search_api.core.shared.infrastructure.postgres.postgres_settings import PostgresSettings
from search_api.core.shared.infrastructure.postgres.transaction_factory import (
    PostgresTransactionFactory,
)
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.delivery.fastapi.controllers.clients import ClientsController
from search_api.delivery.fastapi.controllers.search import SearchController
from search_api.delivery.fastapi.factory import FastAPIFactory


def get_container() -> Container:
    """Create the app container.

    Every component is registered here with `container.add(...)`, and a resource that must be
    closed with `container.add_context_manager(...)`. The container does not register anything
    on its own: resolving a class that is not listed here is an error. Every resolved object
    lives as long as the container. `container.aclose()` closes the resources.
    """
    container = Container(
        missing_policy=MissingPolicy.ERROR,
        dependency_registration_policy=DependencyRegistrationPolicy.IGNORE,
    )

    # Settings and resources.
    container.add(PostgresSettings, dependencies={})  # Reads the environment on first resolve.
    container.add_context_manager(postgres_engine, provides=PostgresEngine)

    # Ports -> implementations.
    container.add(PostgresTransactionFactory, provides=TransactionFactory)
    container.add(PostgresClientRepository, provides=ClientRepository)
    container.add(PostgresDocumentRepository, provides=DocumentRepository)
    container.add(StubSearchGateway, provides=SearchGateway)

    # Use cases.
    container.add(CreateClientUseCase)
    container.add(AddClientDocumentUseCase)
    container.add(SearchUseCase)

    # HTTP delivery.
    container.add(ClientsController)
    container.add(SearchController)
    container.add(FastAPIFactory)

    return container
