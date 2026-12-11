"""Environment configuration for the PostgreSQL connection pool."""

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from search_api.foundation.settings import Settings


class PostgresSettings(BaseSettings, Settings):
    """Connection settings for Postgres, read from `SEARCH_API_POSTGRES_*` variables.

    The variables may also come from a `.env` file in the working directory. The defaults match
    `compose.yaml`, which publishes Postgres on port 5433.

    Example:
        `SEARCH_API_POSTGRES_URL=postgresql+asyncpg://user:pass@localhost:5433/search_api`
        and `SEARCH_API_POSTGRES_POOL_SIZE=10` -> engine keeps up to 10 pooled connections.
    """

    model_config = SettingsConfigDict(
        env_prefix="SEARCH_API_POSTGRES_",
        env_file=".env",
        extra="ignore",  # .env also holds variables of other settings classes.
    )

    url: SecretStr = Field(
        default=SecretStr("postgresql+asyncpg://search_api:search_api@127.0.0.1:5433/search_api"),
        description="SQLAlchemy URL of the database. Must use the asyncpg driver.",
    )
    pool_size: int = Field(
        default=5,
        ge=1,
        description="Number of connections the engine keeps open.",
    )
