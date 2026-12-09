from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from anthropic import AsyncAnthropic

from search_api.core.clients.infrastructure.anthropic.summary_settings import SummarySettings

# The app's Anthropic client (it holds an HTTP connection pool). The container provides it
# under this name, so `ioc/container.py` does not import the SDK.
type AnthropicClient = AsyncAnthropic


@asynccontextmanager
async def anthropic_client(*, settings: SummarySettings) -> AsyncIterator[AnthropicClient]:
    """Create the client on first use, and close it when the container closes.

    Registered with `container.add_context_manager(...)`. AnthropicSummaryGateway asks for the
    client only when an API key is set.

    Raises:
        ValueError: If no API key is set.

    """
    if settings.api_key is None:
        message = "Set ANTHROPIC_API_KEY to use the Anthropic client."
        raise ValueError(message)
    client = AsyncAnthropic(
        api_key=settings.api_key.get_secret_value(),
        timeout=settings.timeout_seconds,
        max_retries=settings.max_retries,
    )
    try:
        yield client
    finally:
        await client.close()
