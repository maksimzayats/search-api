from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from search_api.core.shared.infrastructure.postgres.postgres_settings import PostgresSettings

# The app's Postgres engine (connection pool). The container provides it under this name, so
# `ioc/container.py` does not import SQLAlchemy.
type PostgresEngine = AsyncEngine


@asynccontextmanager
async def postgres_engine(*, settings: PostgresSettings) -> AsyncIterator[PostgresEngine]:
    """Create the engine, and dispose it when the container closes.

    Registered with `container.add_context_manager(...)`. Creating the engine opens no
    connection; the pool connects on first use.
    """
    engine = create_async_engine(
        settings.url.get_secret_value(),
        pool_size=settings.pool_size,
        pool_pre_ping=True,
    )
    try:
        yield engine
    finally:
        await engine.dispose()
