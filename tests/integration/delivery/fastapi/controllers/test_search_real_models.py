from collections import deque

import pytest
from diwire import Container
from fastapi import status

from search_api.core.clients.gateways.summary_gateway import SummaryGateway
from search_api.core.search.infrastructure.fastembed.reranker_settings import RerankerSettings
from search_api.core.search.use_cases.warm_up_models import WarmUpModelsUseCase
from tests._support.api_client_factory import ApiClientFactory
from tests.evals.harness.dataset import DATASETS, Dataset, RecordedSummaries
from tests.evals.harness.run import ReplaySummaryGateway, index


@pytest.fixture
async def indexed_corpus(container: Container, api_client_factory: ApiClientFactory) -> None:
    """Keep the original real-model regression on John and his three documents."""
    smoke = Dataset.load(root=DATASETS / "smoke")
    summaries = RecordedSummaries.load(dataset=smoke).summaries
    documents = {key: smoke.documents[key] for key in ("d-london-bill", "d-portfolio", "d-meeting")}
    subset = smoke.model_copy(
        update={
            "clients": {"c-john": smoke.clients["c-john"]},
            "documents": documents,
            "queries": [],
        }
    )
    gateway = ReplaySummaryGateway(
        pending=deque(
            (doc.title, doc.text, summaries[label].summary) for label, doc in documents.items()
        )
    )
    container.add_instance(gateway, provides=SummaryGateway)
    container.add_instance(RerankerSettings.model_construct(fallback_model=None))
    await container.resolve(WarmUpModelsUseCase).execute()
    async with api_client_factory.create() as api_client:
        indexed = await index(api_client=api_client, dataset=subset)

    assert indexed.summaries == {label: summaries[label] for label in documents}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            "address proof",
            [("document", "Utility bill, March 2026")],
            id="address-proof",
        ),
        pytest.param("NevisWealth", [("client", None)], id="neviswealth"),
        pytest.param("xqzv blorf", [], id="nonsense"),
    ],
)
@pytest.mark.usefixtures("indexed_corpus")
@pytest.mark.slow
async def test_search(
    api_client_factory: ApiClientFactory,
    text: str,
    expected: list[tuple[str, str | None]],
) -> None:
    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": text})

    assert response.status_code == status.HTTP_200_OK
    hits = response.json()
    assert [
        (hit["type"], hit["document"]["title"] if hit["document"] else None) for hit in hits
    ] == expected
