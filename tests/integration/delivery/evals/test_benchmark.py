"""Run the three-slice benchmark on the real pipeline and write the results and the report.

    uv run pytest -m benchmark -s -q

Nothing here asserts search quality: the run measures, and `benchmark/REPORT.md` lists every
failure. `SEARCH_API_BENCHMARK_VARIANT=no_reranker` (or another variant) runs a diagnostic
with one part of the pipeline switched off. See EVALS.md.
"""

from datetime import UTC, datetime

import pytest
from diwire import Container
from fastapi import status

from search_api.core.clients.gateways.summary_gateway import SummaryGateway
from search_api.core.clients.infrastructure.anthropic.summary_settings import SummarySettings
from search_api.core.search.infrastructure.fastembed.reranker_settings import RerankerSettings
from search_api.core.search.use_cases.warm_up_models import WarmUpModelsUseCase
from tests._support.api_client_factory import ApiClientFactory
from tests._support.benchmark_report import BenchmarkReport
from tests._support.benchmark_run import (
    SEARCH_SETTINGS_OF_VARIANT,
    BenchmarkApi,
    BenchmarkSettings,
    IndexedSlice,
    RecordedSummaries,
    SliceRun,
)
from tests._support.benchmark_slice import ALL_SLICE_NAMES, BENCHMARK_ROOT, BenchmarkSlice
from tests._support.search_corpus import CorpusSummaryGateway

SLICE_CASES = [pytest.param(name, id=name) for name in ALL_SLICE_NAMES]


@pytest.fixture
def benchmark_settings() -> BenchmarkSettings:
    return BenchmarkSettings()


@pytest.fixture
def benchmark_slice(slice_name: str) -> BenchmarkSlice:
    return BenchmarkSlice.load(name=slice_name)


@pytest.fixture
def summary_model(container: Container, benchmark_settings: BenchmarkSettings) -> str:
    """Return the name of the model that wrote the summaries of this run."""
    if benchmark_settings.record_summaries:
        return container.resolve(SummarySettings).model
    return RecordedSummaries.load().model


@pytest.fixture
async def benchmark_container(
    container: Container, benchmark_settings: BenchmarkSettings, benchmark_slice: BenchmarkSlice
) -> Container:
    """Return the app container prepared for the run, with the real local models loaded.

    Recording: the app's own Claude gateway stays in place. Otherwise the summaries recorded
    from Claude are replayed, so the run is repeatable and needs no key. The variant
    `no_summaries` replays no summary at all.
    """
    if not benchmark_settings.record_summaries:
        summaries = RecordedSummaries.load().summaries[benchmark_slice.slice]
        with_summaries = benchmark_settings.variant != "no_summaries"
        container.add_instance(
            CorpusSummaryGateway(
                summaries={
                    (document.title, document.content): summaries[label] if with_summaries else None
                    for label, document in benchmark_slice.documents.items()
                }
            ),
            provides=SummaryGateway,
        )
    container.add_instance(SEARCH_SETTINGS_OF_VARIANT[benchmark_settings.variant])
    # No fallback model: if the reranker fails to load, the run fails and measures nothing else.
    container.add_instance(RerankerSettings.model_construct(fallback_model=None))
    await container.resolve(WarmUpModelsUseCase).execute()
    return container


@pytest.fixture
def api_client_factory(benchmark_container: Container) -> ApiClientFactory:
    """In this module, the API client runs on the prepared benchmark container."""
    return ApiClientFactory(container=benchmark_container)


@pytest.fixture
async def indexed_slice(
    api_client_factory: ApiClientFactory, benchmark_slice: BenchmarkSlice
) -> IndexedSlice:
    """Index the slice through the public POST endpoints."""
    async with api_client_factory.create() as api_client:
        return await BenchmarkApi.index(api_client=api_client, benchmark_slice=benchmark_slice)


@pytest.fixture
def recorded_summaries(
    benchmark_settings: BenchmarkSettings,
    benchmark_slice: BenchmarkSlice,
    indexed_slice: IndexedSlice,
    summary_model: str,
) -> None:
    """When recording, save what Claude wrote for this slice next to the other slices."""
    if not benchmark_settings.record_summaries:
        return
    today = datetime.now(tz=UTC).date().isoformat()
    recorded = RecordedSummaries(model=summary_model, recorded_on=today, summaries={})
    if (BENCHMARK_ROOT / "summaries.json").exists():
        recorded = RecordedSummaries.load().model_copy(
            update={"model": summary_model, "recorded_on": today}
        )
    recorded.summaries[benchmark_slice.slice] = indexed_slice.summaries
    recorded.save()


@pytest.fixture
def unmeasured_run(
    benchmark_settings: BenchmarkSettings, benchmark_slice: BenchmarkSlice, summary_model: str
) -> SliceRun:
    """Return the record of this run with its header filled in and nothing measured yet."""
    return SliceRun(
        slice=benchmark_slice.slice,
        variant=benchmark_settings.variant,
        ran_on=datetime.now(tz=UTC).date().isoformat(),
        summary_model=summary_model,
        documents_without_summary=[],
        ingest_ms=[],
        reranker_timeouts=0,
        queries=[],
    )


@pytest.mark.benchmark
@pytest.mark.parametrize("slice_name", SLICE_CASES)
@pytest.mark.usefixtures("recorded_summaries")
async def test_run_slice(
    api_client_factory: ApiClientFactory,
    benchmark_slice: BenchmarkSlice,
    indexed_slice: IndexedSlice,
    unmeasured_run: SliceRun,
    caplog: pytest.LogCaptureFixture,
) -> None:
    async with api_client_factory.create() as api_client:
        results = [
            await BenchmarkApi.search(
                api_client=api_client, query=query, labels_by_id=indexed_slice.labels_by_id
            )
            for query in benchmark_slice.queries
        ]

    run = unmeasured_run.model_copy(
        update={
            "documents_without_summary": sorted(
                label for label, summary in indexed_slice.summaries.items() if summary is None
            ),
            "ingest_ms": indexed_slice.ingest_ms,
            "reranker_timeouts": caplog.text.count("Reranker timed out"),
            "queries": results,
        }
    )
    run.save()
    assert [result.status for result in results] == [status.HTTP_200_OK] * len(results)


@pytest.fixture
def report() -> BenchmarkReport:
    return BenchmarkReport.load()


@pytest.mark.benchmark
def test_write_report(report: BenchmarkReport) -> None:
    markdown = report.markdown()

    (BENCHMARK_ROOT / "REPORT.md").write_text(markdown, encoding="utf-8")
    print(markdown)  # noqa: T201  The command shows the report.
    assert report.runs
