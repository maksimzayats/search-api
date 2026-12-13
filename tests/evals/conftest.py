"""Shared API traversal for any dataset, including the smaller smoke check."""

from datetime import UTC, datetime

import pytest
from diwire import Container

from search_api.core.clients.gateways.summary_gateway import SummaryGateway
from search_api.core.clients.infrastructure.anthropic.summary_settings import SummarySettings
from search_api.core.search.infrastructure.fastembed.reranker_settings import RerankerSettings
from search_api.core.search.use_cases.warm_up_models import WarmUpModelsUseCase
from tests._support.api_client_factory import ApiClientFactory
from tests.evals.harness.dataset import Dataset, RecordedSummaries
from tests.evals.harness.run import (
    SEARCH_SETTINGS,
    EvalSettings,
    IndexedDataset,
    PipelineConfig,
    QueryResult,
    ReplaySummaryGateway,
    Revision,
    Run,
    index,
    search,
)


@pytest.fixture(scope="session")
def revision() -> Revision:
    return Revision.current()


@pytest.fixture
def eval_settings() -> EvalSettings:
    return EvalSettings()


@pytest.fixture
def search_limit() -> int:
    return 10


@pytest.fixture
def summaries(
    container: Container, dataset: Dataset, eval_settings: EvalSettings
) -> RecordedSummaries | None:
    if eval_settings.record_summaries:
        assert eval_settings.variant == "default"
        return None
    recorded = None
    if eval_settings.variant != "no_summaries":
        recorded = RecordedSummaries.load(dataset=dataset)
    gateway = ReplaySummaryGateway.for_dataset(dataset=dataset, recorded=recorded)
    container.add_instance(gateway, provides=SummaryGateway)
    return recorded


@pytest.fixture
def summary_model(
    container: Container, eval_settings: EvalSettings, summaries: RecordedSummaries | None
) -> str | None:
    if eval_settings.record_summaries:
        return container.resolve(SummarySettings).model
    return summaries.model if summaries else None


@pytest.fixture
async def pipeline(
    container: Container,
    eval_settings: EvalSettings,
    summary_model: str | None,
    search_limit: int,
) -> PipelineConfig:
    reranker_settings = RerankerSettings.model_construct(fallback_model=None)
    container.add_instance(SEARCH_SETTINGS[eval_settings.variant])
    container.add_instance(reranker_settings)
    models = await container.resolve(WarmUpModelsUseCase).execute()
    return PipelineConfig(
        pipeline_variant=eval_settings.variant,
        ran_on=datetime.now(tz=UTC).date().isoformat(),
        embedding_model=models.embedding_model,
        reranker_model=reranker_settings.model if models.reranker_loaded else None,
        summary_model=summary_model,
        search_settings=SEARCH_SETTINGS[eval_settings.variant],
        limit=search_limit,
    )


@pytest.fixture
async def indexed_dataset(
    api_client_factory: ApiClientFactory,
    dataset: Dataset,
    summaries: RecordedSummaries | None,
    pipeline: PipelineConfig,
    eval_settings: EvalSettings,
) -> IndexedDataset:
    """Warm up before timing and replay summaries unless explicitly recording."""
    async with api_client_factory.create() as api_client:
        indexed = await index(api_client=api_client, dataset=dataset)

    if eval_settings.record_summaries:
        assert pipeline.summary_model is not None
        indexed.record(dataset=dataset, model=pipeline.summary_model)
    elif summaries is None:
        assert all(entry.summary is None for entry in indexed.summaries.values())
    else:
        assert indexed.summaries == summaries.summaries
    return indexed


@pytest.fixture
async def observations(
    api_client_factory: ApiClientFactory,
    dataset: Dataset,
    indexed_dataset: IndexedDataset,
    pipeline: PipelineConfig,
    caplog: pytest.LogCaptureFixture,
) -> tuple[list[QueryResult], int]:
    async with api_client_factory.create() as api_client:
        results = [
            await search(
                api_client=api_client,
                query=query,
                labels_by_id=indexed_dataset.labels_by_id,
                limit=pipeline.limit,
            )
            for query in dataset.queries
        ]

    return results, caplog.text.count("Reranker timed out")


@pytest.fixture
def run(
    revision: Revision,
    dataset: Dataset,
    indexed_dataset: IndexedDataset,
    pipeline: PipelineConfig,
    observations: tuple[list[QueryResult], int],
) -> Run:
    results, timeouts = observations
    return Run(
        **revision.model_dump(),
        **pipeline.model_dump(),
        dataset=dataset.name(),
        corpus_variant=dataset.variant,
        documents_without_summary=[
            label for label, entry in indexed_dataset.summaries.items() if entry.summary is None
        ],
        ingest_ms=indexed_dataset.ingest_ms,
        reranker_timeouts=timeouts,
        queries=results,
    )


@pytest.fixture
def measured_run(run: Run, eval_settings: EvalSettings) -> Run:
    run.save(output=eval_settings.output)
    for result in run.queries:
        assert len(result.hits) <= run.limit, result.id
    return run
