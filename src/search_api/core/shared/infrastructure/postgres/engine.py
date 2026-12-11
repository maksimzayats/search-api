"""Lazy-created SQLAlchemy async engine resource for PostgreSQL."""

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
    """Create the Postgres engine on first use, and dispose it when the container closes.

    Creating the engine opens no socket; asyncpg connects lazily on the first query.

    Example:
        `PostgresSettings(url="postgresql+asyncpg://.../search_api", pool_size=5)` ->
        `AsyncEngine` with `pool_pre_ping=True` (detects dropped DB connections before use).
    """

    _settings: Injected[PostgresSettings]
    _engine: PostgresEngine | None = field(init=False, default=None)

    async def __aenter__(self) -> PostgresEngine:
        """Create and store the async SQLAlchemy engine."""
        self._engine = create_async_engine(
            self._settings.url.get_secret_value(),
            pool_size=self._settings.pool_size,
            # Verify idle connections with a lightweight ping before handing them out.
            pool_pre_ping=True,
        )
        return self._engine

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close every pooled connection when the container shuts down."""
        if self._engine is not None:
            await self._engine.dispose()
