"""Record the exact pipeline and the ranked API responses, independently of judgments."""

import shutil
import subprocess
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Self

from httpx2 import AsyncClient
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

from search_api.core.clients.field_types import DocumentContent, DocumentSummary, DocumentTitle
from search_api.core.clients.gateways.summary_gateway import SummaryGateway
from search_api.core.search.settings.search_settings import SearchSettings
from tests.evals.harness.dataset import Dataset, Query, RecordedSummaries, Summary

RUNS = Path(__file__).resolve().parents[1] / "runs"
type Pipeline = Literal["default", "no_threshold", "no_reranker", "no_summaries"]
SEARCH_SETTINGS: dict[Pipeline, SearchSettings] = {
    "default": SearchSettings.model_construct(),
    "no_threshold": SearchSettings.model_construct(
        min_rerank_score=0.0, min_weak_rerank_score=0.0, min_weak_rerank_ratio=0.0
    ),
    "no_reranker": SearchSettings.model_construct(reranker_enabled=False),
    "no_summaries": SearchSettings.model_construct(),
}


class EvalSettings(BaseSettings):
    """Keep the existing environment switches for diagnostics and explicit live recording."""

    model_config = SettingsConfigDict(env_prefix="SEARCH_API_BENCHMARK_")
    variant: Pipeline = "default"
    record_summaries: bool = False
    output: Path = RUNS / "local"


class Revision(BaseModel):
    git_sha: str
    dirty: bool

    @classmethod
    def current(cls) -> Self:
        # Read once before indexing so subsequent output files cannot change the flag.
        git = shutil.which("git")
        assert git is not None
        return cls(
            git_sha=subprocess.check_output([git, "rev-parse", "HEAD"], text=True).strip(),  # noqa: S603
            dirty=bool(subprocess.check_output([git, "status", "--porcelain"])),  # noqa: S603
        )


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

    def labels(self) -> list[str]:
        return [hit.label for hit in self.hits]


class PipelineConfig(BaseModel):
    pipeline_variant: Pipeline
    ran_on: str
    embedding_model: str
    reranker_model: str | None
    summary_model: str | None
    search_settings: SearchSettings
    limit: int


class Run(Revision, PipelineConfig):
    dataset: str
    corpus_variant: str
    documents_without_summary: list[str]
    ingest_ms: list[float]
    reranker_timeouts: int
    queries: list[QueryResult]

    def save(self, *, output: Path) -> Path:
        filename = f"{self.corpus_variant}__{self.pipeline_variant}@{self.git_sha[:7]}.json"
        path = output / self.dataset / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json(indent=2) + "\n", encoding="utf-8")
        return path


@dataclass(kw_only=True, slots=True)
class ReplaySummaryGateway(SummaryGateway):
    """POSTs are sequential. Identical texts can have distinct recordings by document ID."""

    pending: deque[tuple[str, str, str | None]]

    @classmethod
    def for_dataset(cls, *, dataset: Dataset, recorded: RecordedSummaries | None) -> Self:
        pending = deque(
            (doc.title, doc.text, recorded.summaries[label].summary if recorded else None)
            for label, doc in dataset.documents.items()
        )
        return cls(pending=pending)

    async def summarize(self, *, title: DocumentTitle, content: DocumentContent) -> DocumentSummary:
        expected_title, expected_content, summary = self.pending.popleft()
        assert (title, content) == (expected_title.strip(), expected_content)
        return summary


class IndexedDataset(BaseModel):
    labels_by_id: dict[str, str]
    summaries: dict[str, Summary]
    ingest_ms: list[float]

    def record(self, *, dataset: Dataset, model: str) -> None:
        assert all(entry.summary is not None for entry in self.summaries.values()), (
            "Some summaries failed. Check ANTHROPIC_API_KEY. Existing recordings left intact."
        )
        RecordedSummaries(
            model=model,
            recorded_on=datetime.now(tz=UTC).date().isoformat(),
            summaries=self.summaries,
        ).save(dataset=dataset)


async def index(*, api_client: AsyncClient, dataset: Dataset) -> IndexedDataset:
    client_ids: dict[str, str] = {}
    for label, client in dataset.clients.items():
        body = client.model_dump(mode="json", exclude={"id", "metadata"})
        response = await api_client.post("/clients", json=body)
        response.raise_for_status()
        client_ids[label] = response.json()["id"]

    indexed = IndexedDataset(
        labels_by_id={client_id: label for label, client_id in client_ids.items()},
        summaries={},
        ingest_ms=[],
    )
    for label, document in dataset.documents.items():
        response = await api_client.post(
            f"/clients/{client_ids[document.metadata.client_id]}/documents",
            json={"title": document.title, "content": document.text},
        )
        response.raise_for_status()
        indexed.labels_by_id[response.json()["id"]] = label
        indexed.summaries[label] = Summary(
            content_sha256=document.content_sha256(), summary=response.json()["summary"]
        )
        indexed.ingest_ms.append(response.elapsed.total_seconds() * 1000)
    return indexed


async def search(
    *, api_client: AsyncClient, query: Query, labels_by_id: dict[str, str], limit: int
) -> QueryResult:
    response = await api_client.get("/search", params={"q": query.text, "limit": limit})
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
