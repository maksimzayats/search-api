from dataclasses import dataclass

import pytest
from diwire import Container

from search_api.core.search.dtos.rerank_stop_dto import RerankStopDTO
from search_api.core.search.field_types import RerankScore, RerankText
from search_api.core.search.gateways.reranker_gateway import RerankerGateway
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.search.use_cases.warm_up_models import WarmUpModelsResult, WarmUpModelsUseCase
from search_api.core.shared.field_types import (
    Embedding,
    EmbeddingModelName,
    EmbeddingText,
    SearchText,
)
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from tests._support.stored_data import default_search_settings


@dataclass(kw_only=True, slots=True)
class FakeEmbeddingGateway(EmbeddingGateway):
    loaded: bool = False

    async def warm_up(self) -> None:
        self.loaded = True

    def model_name(self) -> EmbeddingModelName:
        return "fake-embedding-model"

    async def embed_passages(self, *, texts: list[EmbeddingText]) -> list[Embedding]:
        raise NotImplementedError

    async def embed_query(self, *, text: EmbeddingText) -> Embedding:
        raise NotImplementedError


@dataclass(kw_only=True, slots=True)
class FakeRerankerGateway(RerankerGateway):
    loaded: bool = False

    async def warm_up(self) -> None:
        self.loaded = True

    async def rerank(
        self,
        *,
        query: SearchText,
        passages: list[RerankText],
        early_stop: RerankStopDTO | None = None,
    ) -> list[RerankScore] | None:
        raise NotImplementedError


@pytest.fixture
def embedding_gateway() -> FakeEmbeddingGateway:
    return FakeEmbeddingGateway()


@pytest.fixture
def reranker_gateway() -> FakeRerankerGateway:
    return FakeRerankerGateway()


@pytest.fixture
def use_case(
    *,
    app_container: Container,
    reranker_enabled: bool,
    embedding_gateway: FakeEmbeddingGateway,
    reranker_gateway: FakeRerankerGateway,
) -> WarmUpModelsUseCase:
    app_container.add_instance(
        default_search_settings(reranker_enabled=reranker_enabled), provides=SearchSettings
    )
    app_container.add_instance(embedding_gateway, provides=EmbeddingGateway)
    app_container.add_instance(reranker_gateway, provides=RerankerGateway)
    return app_container.resolve(WarmUpModelsUseCase)


@pytest.mark.parametrize(
    "reranker_enabled",
    [
        pytest.param(True, id="reranker-on"),
        pytest.param(False, id="reranker-off"),
    ],
)
async def test_loads_the_embedding_model_and_the_reranker_only_if_enabled(
    *,
    use_case: WarmUpModelsUseCase,
    embedding_gateway: FakeEmbeddingGateway,
    reranker_gateway: FakeRerankerGateway,
    reranker_enabled: bool,
) -> None:
    result = await use_case.execute()

    assert result == WarmUpModelsResult(
        embedding_model="fake-embedding-model",
        reranker_loaded=reranker_enabled,
    )
    assert embedding_gateway.loaded is True
    assert reranker_gateway.loaded is reranker_enabled
