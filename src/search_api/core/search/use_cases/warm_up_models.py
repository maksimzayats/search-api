"""Startup use case that preloads local embedding and reranker models before HTTP traffic."""

from dataclasses import dataclass

from diwire import Injected

from search_api.core.search.gateways.reranker_gateway import RerankerGateway
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.shared.field_types import EmbeddingModelName
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.foundation.result import Result
from search_api.foundation.use_case import UseCase


class WarmUpModelsResult(Result):
    """Output of loading the local models: which models are loaded now.

    Example:
        `WarmUpModelsResult(embedding_model="intfloat/multilingual-e5-small", reranker_loaded=True)`
    """

    embedding_model: EmbeddingModelName
    reranker_loaded: bool


@dataclass(kw_only=True, slots=True)
class WarmUpModelsUseCase(UseCase):
    """Load the embedding model and the reranker, so that no request waits for them.

    Called from the FastAPI `lifespan` at startup. On the first run, loading also downloads
    the models (about 1.1 GB). The reranker loads only when `reranker_enabled` is True.
    The use case has no input, so it takes no command.

    Example:
        With default settings -> downloads/loads `intfloat/multilingual-e5-small` and
        `BAAI/bge-reranker-v2-m3-int8`, returning `WarmUpModelsResult(..., reranker_loaded=True)`
    """

    _settings: Injected[SearchSettings]
    _embedding_gateway: Injected[EmbeddingGateway]
    _reranker_gateway: Injected[RerankerGateway]

    async def execute(self) -> WarmUpModelsResult:
        """Load the enabled local models and report what was loaded.

        Example:
            `reranker_enabled=False` -> loads only the embedding model and returns
            `WarmUpModelsResult(embedding_model="intfloat/multilingual-e5-small",
            reranker_loaded=False)`.
        """
        await self._embedding_gateway.warm_up()
        if self._settings.reranker_enabled:
            await self._reranker_gateway.warm_up()
        return WarmUpModelsResult(
            embedding_model=self._embedding_gateway.model_name(),
            reranker_loaded=self._settings.reranker_enabled,
        )
