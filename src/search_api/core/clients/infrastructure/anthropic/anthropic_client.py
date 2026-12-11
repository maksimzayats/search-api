"""Lazy-created Anthropic async SDK client resource with managed connection teardown."""

from dataclasses import dataclass, field
from types import TracebackType

from anthropic import AsyncAnthropic
from diwire import Injected

from search_api.core.clients.infrastructure.anthropic.anthropic_settings import AnthropicSettings
from search_api.foundation.resource import Resource

# The app's Anthropic client (it holds an HTTP connection pool). The container provides it
# under this name, so `ioc/container.py` does not import the SDK.
type AnthropicClient = AsyncAnthropic


@dataclass(kw_only=True, slots=True)
class AnthropicClientResource(Resource[AnthropicClient]):
    """Create the Anthropic client on first use, and close it when the container closes.

    `AnthropicSummaryGateway` asks for the client only when `ANTHROPIC_API_KEY` is set, so
    running without a key never opens an HTTP pool or raises here.

    Example:
        The first `await self._client()` in `AnthropicSummaryGateway`, with
        `ANTHROPIC_API_KEY=sk-ant-...` set, creates the shared `AsyncAnthropic` client.
        `container.aclose()` closes its underlying `httpx` pool.
    """

    _settings: Injected[AnthropicSettings]
    _client: AnthropicClient | None = field(init=False, default=None)

    async def __aenter__(self) -> AnthropicClient:
        """Build the `AsyncAnthropic` client from settings.

        Raises:
            ValueError: If no API key is set.

        """
        if self._settings.api_key is None:
            message = "Set ANTHROPIC_API_KEY to use the Anthropic client."
            raise ValueError(message)
        self._client = AsyncAnthropic(
            api_key=self._settings.api_key.get_secret_value(),
            timeout=self._settings.timeout_seconds,
            max_retries=self._settings.max_retries,
        )
        return self._client

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the client and its HTTP connection pool."""
        if self._client is not None:
            await self._client.close()
