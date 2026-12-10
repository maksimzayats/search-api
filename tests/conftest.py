from collections.abc import AsyncIterator, Iterator

import pytest
from alembic import command
from alembic.config import Config
from diwire import Container
from sqlalchemy import text
from testcontainers.community.postgres import PostgresContainer

from search_api.container import create_container
from search_api.database import Database
from search_api.embedder import Embedder
from search_api.repositories import ClientRepository, DocumentRepository
from search_api.reranker import Reranker
from search_api.settings import Settings
from search_api.summarizer import Summarizer
from tests.support import FakeEmbedder, FakeReranker, FakeSummarizer


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """Start one Postgres for the whole test session and run the migrations. Needs Docker."""
    with PostgresContainer("pgvector/pgvector:pg18", driver="asyncpg") as postgres:
        url = postgres.get_connection_url()
        config = Config("alembic.ini")
        config.set_main_option("sqlalchemy.url", url)
        command.upgrade(config, "head")
        yield url


@pytest.fixture
async def container(database_url: str) -> AsyncIterator[Container]:
    """Return the app container on an empty database, with fakes for Claude and the models.

    A test that needs another fake registers it before it opens the API client:
    `container.add_instance(FakeReranker(scores_by_title={...}), provides=Reranker)`.
    """
    container = create_container()
    container.add_instance(
        Settings(database_url=database_url, anthropic_api_key=None, model_cache_dir=None),
    )
    container.add_instance(FakeSummarizer(), provides=Summarizer)
    container.add_instance(FakeEmbedder(), provides=Embedder)
    container.add_instance(FakeReranker(), provides=Reranker)
    database = container.resolve(Database)
    async with database.transaction() as session:
        await session.execute(text("TRUNCATE clients CASCADE"))
    yield container
    await database.close()


@pytest.fixture
def database(container: Container) -> Database:
    return container.resolve(Database)


@pytest.fixture
def clients(container: Container) -> ClientRepository:
    return container.resolve(ClientRepository)


@pytest.fixture
def documents(container: Container) -> DocumentRepository:
    return container.resolve(DocumentRepository)
