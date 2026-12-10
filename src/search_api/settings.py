from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration, read from environment variables or from a `.env` file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # The default matches compose.yaml, which publishes Postgres on port 5433.
    database_url: str = "postgresql+asyncpg://search_api:search_api@127.0.0.1:5433/search_api"
    # Without a key, documents get no summary.
    anthropic_api_key: SecretStr | None = None
    # Folder for the downloaded models. None: a folder in the system temp directory.
    model_cache_dir: str | None = None
