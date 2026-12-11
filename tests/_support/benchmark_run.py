"""Files of one benchmark run: the recorded summaries and the raw results per slice."""

from pathlib import Path
from typing import Literal, Self

from httpx2 import AsyncClient
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

from search_api.core.search.settings.search_settings import SearchSettings
from tests._support.benchmark_metrics import SEARCH_LIMIT, QueryOutcome
from tests._support.benchmark_slice import BENCHMARK_ROOT, BenchmarkQuery, BenchmarkSlice

SUMMARIES_PATH = BENCHMARK_ROOT / "summaries.json"
RESULTS_ROOT = BENCHMARK_ROOT / "results"
# Runs of the code before the search fixes of 11 December 2026 (commit 99c29ec), kept so that
# the report can show before and after. To freeze a new baseline, copy the result files here.
BASELINE_ROOT = RESULTS_ROOT / "baseline"

# A variant switches one part of the pipeline off, to measure what that part adds or costs.
# - default: the system as shipped. Only this run is the benchmark result.
# - no_threshold: the reranker orders the documents but drops none (every cut is 0).
# - no_reranker: the documents keep the fusion (RRF) order.
# - no_summaries: every document is stored without a summary, as without an Anthropic key.
type BenchmarkVariant = Literal["default", "no_threshold", "no_reranker", "no_summaries"]
DEFAULT_VARIANT: BenchmarkVariant = "default"
SEARCH_SETTINGS_OF_VARIANT: dict[BenchmarkVariant, SearchSettings] = {
    "default": SearchSettings.model_construct(),
    "no_threshold": SearchSettings.model_construct(
        min_rerank_score=0.0, min_weak_rerank_score=0.0, min_weak_rerank_ratio=0.0
    ),
    "no_reranker": SearchSettings.model_construct(reranker_enabled=False),
    "no_summaries": SearchSettings.model_construct(),
}


class BenchmarkSettings(BaseSettings):
    """Switches of the benchmark run, read from `SEARCH_API_BENCHMARK_*` variables."""

    model_config = SettingsConfigDict(env_prefix="SEARCH_API_BENCHMARK_")

    # True: call Claude for every summary (needs ANTHROPIC_API_KEY) and save the answers to
    # summaries.json. False: replay summaries.json, so the run needs no key.
    record_summaries: bool = False
    # Which part of the pipeline to switch off. Use the diagnostic variants in replay mode.
    variant: BenchmarkVariant = DEFAULT_VARIANT


class RecordedSummaries(BaseModel):
    """The summaries that Claude wrote for the benchmark documents, by slice and label."""

    model: str
    recorded_on: str
    summaries: dict[str, dict[str, str | None]]

    @classmethod
    def load(cls) -> Self:
        return cls.model_validate_json(SUMMARIES_PATH.read_bytes())

    def save(self) -> None:
        SUMMARIES_PATH.write_text(self.model_dump_json(indent=2) + "\n", encoding="utf-8")


class HitResult(BaseModel):
    label: str
    type: str
    score: float
    matched_by: list[str]


class QueryResult(BaseModel):
    id: str
    status: int
    latency_ms: float
    hits: list[HitResult]


class SliceRun(BaseModel):
    """Everything one run measured on one slice. The report is computed from these files."""

    slice: str
    variant: BenchmarkVariant = DEFAULT_VARIANT
    ran_on: str
    summary_model: str
    documents_without_summary: list[str]
    ingest_ms: list[float]
    reranker_timeouts: int
    queries: list[QueryResult]

    @classmethod
    def path(cls, *, name: str, variant: BenchmarkVariant) -> Path:
        """Return `results/<slice>.json`, or `results/<variant>/<slice>.json` for a diagnostic."""
        if variant == DEFAULT_VARIANT:
            return RESULTS_ROOT / f"{name}.json"
        return RESULTS_ROOT / variant / f"{name}.json"

    @classmethod
    def load(cls, *, name: str, variant: BenchmarkVariant = DEFAULT_VARIANT) -> Self:
        return cls.model_validate_json(cls.path(name=name, variant=variant).read_bytes())

    @classmethod
    def load_baseline(cls, *, name: str) -> Self:
        return cls.model_validate_json((BASELINE_ROOT / f"{name}.json").read_bytes())

    def save(self) -> None:
        path = self.path(name=self.slice, variant=self.variant)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json(indent=1) + "\n", encoding="utf-8")

    def outcomes(self, *, benchmark_slice: BenchmarkSlice) -> list[QueryOutcome]:
        """Pair every result with its labelled query."""
        results = {result.id: result for result in self.queries}
        return [
            QueryOutcome(
                query=query,
                hits=[hit.label for hit in results[query.id].hits],
                latency_ms=results[query.id].latency_ms,
            )
            for query in benchmark_slice.queries
        ]


class IndexedSlice(BaseModel):
    """What indexing a slice through the API gave back."""

    labels_by_id: dict[str, str]
    summaries: dict[str, str | None]
    ingest_ms: list[float]


class BenchmarkApi:
    """The two things the benchmark does through the public HTTP API: index and search."""

    @staticmethod
    async def index(*, api_client: AsyncClient, benchmark_slice: BenchmarkSlice) -> IndexedSlice:
        """Create every client and document of the slice with the two POST endpoints."""
        client_ids: dict[str, str] = {}
        for label, client in benchmark_slice.clients.items():
            response = await api_client.post("/clients", json=client.model_dump(mode="json"))
            response.raise_for_status()
            client_ids[label] = response.json()["id"]

        indexed = IndexedSlice(
            labels_by_id={client_id: label for label, client_id in client_ids.items()},
            summaries={},
            ingest_ms=[],
        )
        for label, document in benchmark_slice.documents.items():
            response = await api_client.post(
                f"/clients/{client_ids[document.owner]}/documents",
                json={"title": document.title, "content": document.content},
            )
            response.raise_for_status()
            indexed.labels_by_id[response.json()["id"]] = label
            indexed.summaries[label] = response.json()["summary"]
            indexed.ingest_ms.append(response.elapsed.total_seconds() * 1000)
        return indexed

    @staticmethod
    async def search(
        *, api_client: AsyncClient, query: BenchmarkQuery, labels_by_id: dict[str, str]
    ) -> QueryResult:
        """Run one query with the default limit and name every hit by its label."""
        response = await api_client.get("/search", params={"q": query.q, "limit": SEARCH_LIMIT})
        hits = response.json() if response.is_success else []
        return QueryResult(
            id=query.id,
            status=response.status_code,
            latency_ms=response.elapsed.total_seconds() * 1000,
            hits=[
                HitResult(
                    label=labels_by_id[hit[hit["type"]]["id"]],
                    type=hit["type"],
                    score=hit["score"],
                    matched_by=hit["matched_by"],
                )
                for hit in hits
            ],
        )
