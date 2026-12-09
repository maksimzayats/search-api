from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from sqlalchemy import text

from search_api.core.shared.infrastructure.postgres.engine import PostgresEngine, postgres_engine
from search_api.core.shared.infrastructure.postgres.postgres_model import PostgresModel
from search_api.core.shared.infrastructure.postgres.postgres_settings import PostgresSettings
from search_api.core.shared.infrastructure.postgres.transaction_factory import (
    PostgresTransactionFactory,
)

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


@dataclass(frozen=True, kw_only=True, slots=True)
class PostgresTestDatabase:
    """The Postgres database of the test session (one testcontainer for all tests).

    The `postgres_database` fixture migrates it once. The `container` and
    `transaction_factory` fixtures empty all tables before each test.
    """

    url: str

    def settings(self) -> PostgresSettings:
        """Return settings that point the app at this database."""
        return PostgresSettings(url=SecretStr(self.url))

    def migrate(self) -> None:
        """Run all Alembic migrations, like the `migrate` service in compose.yaml does."""
        config = Config(ALEMBIC_INI)
        config.attributes["postgres_url"] = self.url
        command.upgrade(config, "head")

    async def empty_tables(self) -> None:
        """Delete all rows from every table of the models."""
        table_names = ", ".join(PostgresModel.metadata.tables)
        async with (
            postgres_engine(settings=self.settings()) as engine,
            engine.begin() as connection,
        ):
            await connection.execute(text(f"TRUNCATE {table_names} CASCADE"))

    @asynccontextmanager
    async def open_transaction_factory(self) -> AsyncIterator[PostgresTransactionFactory]:
        """Yield the app's transaction factory on its own engine, for arrange and assert steps."""
        async with postgres_engine(settings=self.settings()) as engine:

            async def provide_engine() -> PostgresEngine:
                return engine

            yield PostgresTransactionFactory(_engine=provide_engine)
