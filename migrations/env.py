"""Alembic environment: runs the migrations on Postgres with the async engine.

The URL comes from `config.attributes["postgres_url"]` when a caller (the tests) passes it,
otherwise from PostgresSettings (environment variable SEARCH_API_POSTGRES_URL).
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection, pool
from sqlalchemy.ext.asyncio import create_async_engine

from search_api.core.clients.infrastructure.postgres.client_model import ClientModel
from search_api.core.clients.infrastructure.postgres.document_chunk_model import (
    DocumentChunkModel,
)
from search_api.core.clients.infrastructure.postgres.document_model import DocumentModel
from search_api.core.shared.infrastructure.postgres.postgres_model import PostgresModel
from search_api.core.shared.infrastructure.postgres.postgres_settings import PostgresSettings

# Log as configured in alembic.ini ("Running upgrade ..."), and keep the loggers of the caller.
if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)

# Every model must be imported here, so its table is in PostgresModel.metadata for autogenerate.
MODELS = (ClientModel, DocumentModel, DocumentChunkModel)


def _postgres_url() -> str:
    """Return the URL from the caller's attributes, or from the environment."""
    url = context.config.attributes.get("postgres_url")
    if isinstance(url, str):
        return url
    return PostgresSettings().url.get_secret_value()


def _run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=PostgresModel.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def _run_migrations_online() -> None:
    engine = create_async_engine(_postgres_url(), poolclass=pool.NullPool)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_run_migrations)
    finally:
        await engine.dispose()  # Also after a failed connect or migration.


def _run_migrations_offline() -> None:
    """Print the SQL instead of running it (`alembic upgrade head --sql`)."""
    context.configure(
        url=_postgres_url(),
        target_metadata=PostgresModel.metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    _run_migrations_offline()
else:
    asyncio.run(_run_migrations_online())
