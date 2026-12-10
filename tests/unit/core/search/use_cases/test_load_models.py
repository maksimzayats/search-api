from dataclasses import dataclass

import pytest

from search_api.core.search.field_types import RerankScore, RerankText
from search_api.core.search.gateways.rerank_gateway import RerankGateway
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.search.use_cases.load_models import (
    LoadModelsCommand,
    LoadModelsResult,
    LoadModelsUseCase,
)
from search_api.core.shared.field_types import (
    Embedding,
    EmbeddingModelName,
    EmbeddingText,
    SearchText,
)
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway


@dataclass(kw_only=True, slots=True)
class FakeEmbeddingGateway(EmbeddingGateway):
    loaded: bool = False

    async def load_model(self) -> None:
        self.loaded = True

    def model_name(self) -> EmbeddingModelName:
        return "fake-embedding-model"

    async def embed_passages(self, *, texts: list[EmbeddingText]) -> list[Embedding]:
        raise NotImplementedError

    async def embed_query(self, *, text: EmbeddingText) -> Embedding:
        raise NotImplementedError


@dataclass(kw_only=True, slots=True)
class FakeRerankGateway(RerankGateway):
    loaded: bool = False

    async def load_model(self) -> None:
        self.loaded = True

    async def rerank(
        self,
        *,
        query: SearchText,
        passages: list[RerankText],
    ) -> list[RerankScore] | None:
        raise NotImplementedError


class TestLoadModelsUseCase:
    @pytest.mark.parametrize(
        "reranker_enabled",
        [
            pytest.param(True, id="reranker-on"),
            pytest.param(False, id="reranker-off"),
        ],
    )
    async def test_loads_the_embedding_model_and_the_reranker_only_if_enabled(
        self,
        reranker_enabled: bool,  # noqa: FBT001  pytest passes parameters by keyword.
    ) -> None:
        embedding_gateway = FakeEmbeddingGateway()
        rerank_gateway = FakeRerankGateway()
        use_case = LoadModelsUseCase(
            _settings=SearchSettings.model_construct(reranker_enabled=reranker_enabled),
            _embedding_gateway=embedding_gateway,
            _rerank_gateway=rerank_gateway,
        )

        result = await use_case.execute(command=LoadModelsCommand())

        assert result == LoadModelsResult(
            embedding_model_loaded=True,
            reranker_loaded=reranker_enabled,
        )
        assert embedding_gateway.loaded is True
        assert rerank_gateway.loaded is reranker_enabled
