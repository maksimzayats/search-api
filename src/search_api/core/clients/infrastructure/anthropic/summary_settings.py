"""Environment configuration selecting the Claude model used for document summaries."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from search_api.foundation.settings import Settings


class SummarySettings(BaseSettings, Settings):
    """Settings of the document summary, read from `SEARCH_API_SUMMARY_*` variables.

    The variables may also come from a `.env` file in the working directory. The Anthropic
    client has its own `AnthropicSettings`.

    Example:
        `SEARCH_API_SUMMARY_MODEL=claude-haiku-5-5` -> passed as `model=` to
        `client.messages.create(...)`.
    """

    model_config = SettingsConfigDict(
        env_prefix="SEARCH_API_SUMMARY_",
        env_file=".env",
        extra="ignore",  # .env also holds variables of other settings classes.
    )

    model: str = Field(
        default="claude-haiku-5-5",
        min_length=1,
        description="Claude model that writes the summaries.",
    )
