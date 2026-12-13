from collections.abc import AsyncIterator, Iterator

import pytest
from diwire import Container
from testcontainers.community.postgres import PostgresContainer

from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.clients.repositories.document_chunk_repository import DocumentChunkRepository
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.shared.infrastructure.postgres.engine import PostgresEngine
from search_api.core.shared.infrastructure.postgres.postgres_settings import PostgresSettings
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.ioc.container import create_container
from tests._support.api_client_factory import ApiClientFactory
from tests._support.postgres_test_database import PostgresTestDatabase
from tests._support.stored_data import StoredData


@pytest.fixture
def app_container() -> Container:
    """Start with the same registrations as the application, without opening resources."""
    container = create_container()
    container.add_instance(SearchSettings.model_construct())
    return container


@pytest.fixture
async def model_container(app_container: Container) -> AsyncIterator[Container]:
    """Close lazy model resources even when a test fails."""
    try:
        yield app_container
    finally:
        await app_container.aclose()


@pytest.fixture
def api_client_factory(container: Container) -> ApiClientFactory:
    """Return a factory that opens an HTTP client for the app built from `container`."""
    return ApiClientFactory(container=container)


# The same image as compose.yaml.
POSTGRES_IMAGE = "pgvector/pgvector:pg18"


@pytest.fixture(scope="session")
def postgres_database() -> Iterator[PostgresTestDatabase]:
    """Start one Postgres container for the whole test session and migrate it.

    Needs a running Docker. Architecture tests do not use this fixture.
    """
    with PostgresContainer(POSTGRES_IMAGE, driver="asyncpg") as postgres:
        database = PostgresTestDatabase(url=postgres.get_connection_url())
        database.migrate()
        yield database


@pytest.fixture
async def container(
    app_container: Container, postgres_database: PostgresTestDatabase
) -> AsyncIterator[Container]:
    """Return the app container on the test database, with all tables emptied.

    The arrange step, the HTTP request, and the database assertions of a test share this one
    container. Register overrides with `container.add_instance(...)` before the API client opens.
    """
    app_container.add_instance(postgres_database.settings(), provides=PostgresSettings)
    try:
        engine = await app_container.aresolve(PostgresEngine)
        await postgres_database.empty_tables(engine=engine)
        yield app_container
    finally:
        await app_container.aclose()


# The port fixtures below resolve what the app registered for each port. mypy sees the resolve
# of an abstract class as `Any`, so each fixture narrows it with an assert.


@pytest.fixture
def transaction_factory(container: Container) -> TransactionFactory:
    component = container.resolve(TransactionFactory)
    assert isinstance(component, TransactionFactory)
    return component


@pytest.fixture
def client_repository(container: Container) -> ClientRepository:
    component = container.resolve(ClientRepository)
    assert isinstance(component, ClientRepository)
    return component


@pytest.fixture
def document_repository(container: Container) -> DocumentRepository:
    component = container.resolve(DocumentRepository)
    assert isinstance(component, DocumentRepository)
    return component


@pytest.fixture
def chunk_repository(container: Container) -> DocumentChunkRepository:
    component = container.resolve(DocumentChunkRepository)
    assert isinstance(component, DocumentChunkRepository)
    return component


@pytest.fixture
def stored_data(
    client_repository: ClientRepository,
    document_repository: DocumentRepository,
    chunk_repository: DocumentChunkRepository,
    transaction_factory: TransactionFactory,
) -> StoredData:
    """Return the helper that arranges and reads rows through the app's own repositories."""
    return StoredData(
        clients=client_repository,
        documents=document_repository,
        chunks=chunk_repository,
        transaction_factory=transaction_factory,
    )
