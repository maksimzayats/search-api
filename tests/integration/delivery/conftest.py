from pathlib import Path

import pytest
from diwire import Container

from search_api.core.clients.gateways.summary_gateway import SummaryGateway
from search_api.core.search.infrastructure.fastembed.reranker_settings import RerankerSettings
from search_api.core.search.use_cases.warm_up_models import WarmUpModelsUseCase
from tests._support.api_client_factory import ApiClientFactory
from tests._support.search_corpus import CorpusSummaryGateway, SearchCorpus


@pytest.fixture
def api_client_factory(container: Container) -> ApiClientFactory:
    return ApiClientFactory(container=container)


@pytest.fixture
def full_search_corpus() -> SearchCorpus:
    path = Path(__file__).parent / "evals" / "corpus.json"
    corpus = SearchCorpus.model_validate_json(path.read_bytes())
    assert corpus.clients.keys().isdisjoint(corpus.documents)
    return corpus


@pytest.fixture
def search_corpus(full_search_corpus: SearchCorpus) -> SearchCorpus:
    return full_search_corpus


@pytest.fixture
async def indexed_corpus(
    container: Container, api_client_factory: ApiClientFactory, search_corpus: SearchCorpus
) -> dict[str, str]:
    container.add_instance(
        CorpusSummaryGateway(
            summaries={
                (doc.title, doc.content): doc.summary for doc in search_corpus.documents.values()
            }
        ),
        provides=SummaryGateway,
    )
    container.add_instance(RerankerSettings.model_construct(fallback_model=None))
    await container.resolve(WarmUpModelsUseCase).execute()
    async with api_client_factory.create() as api_client:
        return await search_corpus.index(api_client=api_client)
