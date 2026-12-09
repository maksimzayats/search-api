from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from search_api.foundation.settings import Settings


class SummarySettings(BaseSettings, Settings):
    """Settings of the document summary LLM.

    Read from `SEARCH_API_SUMMARY_*` variables, and the key from `ANTHROPIC_API_KEY`. Both may
    also come from a `.env` file in the working directory. Without a key, documents get no
    summary.
    """

    model_config = SettingsConfigDict(
        env_prefix="SEARCH_API_SUMMARY_",
        env_file=".env",
        extra="ignore",  # .env also holds variables of other settings classes.
    )

    api_key: SecretStr | None = Field(
        default=None,
        validation_alias="ANTHROPIC_API_KEY",
        description="Anthropic API key. None: summaries are off. Never logged.",
    )
    model: str = Field(
        default="claude-haiku-5-5",
        min_length=1,
        description="Claude model that writes the summaries.",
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
