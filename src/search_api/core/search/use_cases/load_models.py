from dataclasses import dataclass

from diwire import Injected

from search_api.core.search.gateways.rerank_gateway import RerankGateway
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.foundation.command import Command
from search_api.foundation.result import Result
from search_api.foundation.use_case import UseCase


@dataclass(frozen=True, kw_only=True, slots=True)
class LoadModelsCommand(Command):
    """Input for loading the local models before the app takes requests. No fields."""


class LoadModelsResult(Result):
    """Output of loading the local models: which models are loaded now."""

    embedding_model_loaded: bool
    reranker_loaded: bool


@dataclass(kw_only=True, slots=True)
class LoadModelsUseCase(UseCase):
    """Load the embedding model and the reranker, so that no request waits for them.

    The app runs this at startup. On the first run, loading also downloads the models (about
    1.2 GB). The reranker loads only if the search uses it (`reranker_enabled`).
    """

    _settings: Injected[SearchSettings]
    _embedding_gateway: Injected[EmbeddingGateway]
    _rerank_gateway: Injected[RerankGateway]

    async def execute(self, *, command: LoadModelsCommand) -> LoadModelsResult:
        """Load the models and return which ones are loaded."""
        del command  # No fields: the settings decide which models to load.
        await self._embedding_gateway.load_model()
        if self._settings.reranker_enabled:
            await self._rerank_gateway.load_model()
        return LoadModelsResult(
            embedding_model_loaded=True,
            reranker_loaded=self._settings.reranker_enabled,
        )
