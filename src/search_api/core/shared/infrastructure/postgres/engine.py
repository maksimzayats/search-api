from dataclasses import dataclass, field
from types import TracebackType

from diwire import Injected
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from search_api.core.shared.infrastructure.postgres.postgres_settings import PostgresSettings
from search_api.foundation.resource import Resource

# The app's Postgres engine (connection pool). The container provides it under this name, so
# `ioc/container.py` does not import SQLAlchemy.
type PostgresEngine = AsyncEngine


@dataclass(kw_only=True, slots=True)
class PostgresEngineResource(Resource[PostgresEngine]):
    """Creates the Postgres engine on first use, and disposes it when the container closes.

    Creating the engine opens no connection; the pool connects on first use.
    """

    _settings: Injected[PostgresSettings]
    _engine: PostgresEngine | None = field(init=False, default=None)

    async def __aenter__(self) -> PostgresEngine:
        """Create the engine."""
        self._engine = create_async_engine(
            self._settings.url.get_secret_value(),
            pool_size=self._settings.pool_size,
            pool_pre_ping=True,
        )
        return self._engine

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close every pooled connection."""
        if self._engine is not None:
            await self._engine.dispose()
