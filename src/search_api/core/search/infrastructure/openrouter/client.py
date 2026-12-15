from dataclasses import dataclass, field
from types import TracebackType

import httpx2

from search_api.foundation.resource import Resource

type OpenRouterClient = httpx2.AsyncClient


@dataclass(kw_only=True, slots=True)
class OpenRouterClientResource(Resource[OpenRouterClient]):
    """Reuse connections across searches and close the pool on shutdown."""

    _client: OpenRouterClient | None = field(init=False, default=None)

    async def __aenter__(self) -> OpenRouterClient:
        """Open the pool on the first decision request."""
        self._client = httpx2.AsyncClient(base_url="https://openrouter.ai/api/")
        return self._client

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close all connections."""
        if self._client is not None:
            await self._client.aclose()
