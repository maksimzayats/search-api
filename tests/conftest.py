from collections.abc import AsyncIterator, Iterator

import pytest
from diwire import Container
from testcontainers.community.postgres import PostgresContainer

from search_api.core.shared.infrastructure.postgres.postgres_settings import PostgresSettings
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.ioc.container import create_container
from tests._support.api_client_factory import ApiClientFactory
from tests._support.postgres_test_database import PostgresTestDatabase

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
async def empty_database(postgres_database: PostgresTestDatabase) -> PostgresTestDatabase:
    """Return the session database with all tables emptied for this test."""
    await postgres_database.empty_tables()
    return postgres_database


@pytest.fixture
def container(empty_database: PostgresTestDatabase) -> Container:
    """Return a fresh app container on the test database.

    Tests add overrides before they open an API client.
    """
    container = create_container()
    container.add_instance(empty_database.settings(), provides=PostgresSettings)
    return container


@pytest.fixture
def api_client_factory(container: Container) -> ApiClientFactory:
    """Return a factory that opens an HTTP client for the app built from `container`."""
    return ApiClientFactory(container=container)


@pytest.fixture
async def transaction_factory(
    empty_database: PostgresTestDatabase,
) -> AsyncIterator[TransactionFactory]:
    """Return the app's Postgres transaction factory, for arrange and assert steps."""
    async with empty_database.open_transaction_factory() as transaction_factory:
        yield transaction_factory
