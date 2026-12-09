from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from search_api.foundation.settings import Settings


class PostgresSettings(BaseSettings, Settings):
    """Connection settings for Postgres, read from `SEARCH_API_POSTGRES_*` environment variables.

    The defaults match `compose.yaml`, which publishes Postgres on port 5433.
    """

    model_config = SettingsConfigDict(env_prefix="SEARCH_API_POSTGRES_")

    url: SecretStr = Field(
        default=SecretStr("postgresql+asyncpg://search_api:search_api@127.0.0.1:5433/search_api"),
        description="SQLAlchemy URL of the database. Must use the asyncpg driver.",
    )
    pool_size: int = Field(
        default=5,
        ge=1,
        description="Number of connections the engine keeps open.",
    )
