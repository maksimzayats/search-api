"""Environment configuration for the Anthropic HTTP client (API key, timeout, retries)."""

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from search_api.foundation.settings import Settings


class AnthropicSettings(BaseSettings, Settings):
    """Settings of the Anthropic API client.

    Read from `SEARCH_API_ANTHROPIC_*` variables, and the key from `ANTHROPIC_API_KEY`. Both may
    also come from a `.env` file in the working directory.

    Example:
        Unset `ANTHROPIC_API_KEY` -> `api_key=None` (documents are saved with `summary=None`).
        `ANTHROPIC_API_KEY=sk-ant-... SEARCH_API_ANTHROPIC_TIMEOUT_SECONDS=10` -> 10 s timeout.
    """

    model_config = SettingsConfigDict(
        env_prefix="SEARCH_API_ANTHROPIC_",
        env_file=".env",
        env_ignore_empty=True,
        extra="ignore",  # .env also holds variables of other settings classes.
    )

    api_key: SecretStr | None = Field(
        default=None,
        validation_alias="ANTHROPIC_API_KEY",
        description="Anthropic API key. None: no Anthropic calls, so no summaries. Never logged.",
    )
    timeout_seconds: float = Field(
        default=20.0,
        gt=0,
        description="Timeout of one request to the Anthropic API.",
    )
    max_retries: int = Field(
        default=1,
        ge=0,
        description="Retries after a failed request (the SDK retries only where it can help).",
    )
