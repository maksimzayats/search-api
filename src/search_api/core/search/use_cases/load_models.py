from dataclasses import dataclass

from diwire import Injected

from search_api.core.search.gateways.rerank_gateway import RerankGateway
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.shared.field_types import EmbeddingModelName
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.foundation.result import Result
from search_api.foundation.use_case import UseCase


class LoadModelsResult(Result):
    """Output of loading the local models: which models are loaded now."""

    embedding_model: EmbeddingModelName
    reranker_loaded: bool


@dataclass(kw_only=True, slots=True)
class LoadModelsUseCase(UseCase):
    """Load the embedding model and the reranker, so that no request waits for them.

    The app runs this at startup. On the first run, loading also downloads the models (about
    1.2 GB). The reranker loads only if the search uses it (`reranker_enabled`). The use case
    has no input, so it takes no command.
    """

    _settings: Injected[SearchSettings]
    _embedding_gateway: Injected[EmbeddingGateway]
    _rerank_gateway: Injected[RerankGateway]

    async def execute(self) -> LoadModelsResult:
        """Load the models and return which ones are loaded."""
        await self._embedding_gateway.load_model()
        if self._settings.reranker_enabled:
            await self._rerank_gateway.load_model()
        return LoadModelsResult(
            embedding_model=self._embedding_gateway.model_name(),
            reranker_loaded=self._settings.reranker_enabled,
        )
