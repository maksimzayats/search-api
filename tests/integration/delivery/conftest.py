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
    """Return a factory that opens an HTTP client for the app built from `container`."""
    return ApiClientFactory(container=container)


@pytest.fixture
def full_search_corpus() -> SearchCorpus:
    """Return the labelled eval corpus: three clients and seven documents (evals/corpus.json)."""
    path = Path(__file__).parent / "evals" / "corpus.json"
    corpus = SearchCorpus.model_validate_json(path.read_bytes())
    assert corpus.clients.keys().isdisjoint(corpus.documents)
    return corpus


@pytest.fixture
def search_corpus(full_search_corpus: SearchCorpus) -> SearchCorpus:
    """Return the records that `indexed_corpus` stores. A test module may override it."""
    return full_search_corpus


@pytest.fixture
async def indexed_corpus(
    container: Container, api_client_factory: ApiClientFactory, search_corpus: SearchCorpus
) -> dict[str, str]:
    """Index `search_corpus` through the public POST endpoints with the real local models.

    Return the label of every stored record by its generated ID. Only the summaries are
    replayed from the corpus file, so the run needs no Anthropic key.
    """
    container.add_instance(
        CorpusSummaryGateway(
            summaries={
                (doc.title, doc.content): doc.summary for doc in search_corpus.documents.values()
            }
        ),
        provides=SummaryGateway,
    )
    # No fallback model: if the reranker fails to load, the run fails and measures nothing else.
    container.add_instance(RerankerSettings.model_construct(fallback_model=None))
    await container.resolve(WarmUpModelsUseCase).execute()
    async with api_client_factory.create() as api_client:
        return await search_corpus.index(api_client=api_client)
