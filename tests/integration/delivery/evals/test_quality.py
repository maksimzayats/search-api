"""Run the labelled search benchmark against an isolated, migrated Postgres."""

# ruff: noqa: T201 -- The eval command prints per-query results and aggregate metrics.
import math
import statistics
import time
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi import status
from httpx2 import AsyncClient
from pydantic import BaseModel, TypeAdapter

from tests._support.api_client_factory import ApiClientFactory

K = 3


class QueryCase(BaseModel):
    case: str
    q: str
    relevant: list[str]
    status: int
    require_hit: bool = False


@dataclass(frozen=True, kw_only=True, slots=True)
class Observation:
    case: QueryCase
    hits: list[str]
    latency_ms: float

    def recall(self) -> float:
        relevant = set(self.case.relevant)
        return len(relevant.intersection(self.hits[:K])) / len(relevant)

    def relevant_hits(self) -> int:
        return len(set(self.case.relevant).intersection(self.hits))

    def reciprocal_rank(self) -> float:
        return next(
            (1 / rank for rank, hit in enumerate(self.hits[:K], 1) if hit in self.case.relevant),
            0.0,
        )


@pytest.fixture
def cases(indexed_corpus: dict[str, str]) -> list[QueryCase]:
    path = Path(__file__).with_name("queries.json")
    queries = TypeAdapter(list[QueryCase]).validate_json(path.read_bytes())
    labels = set(indexed_corpus.values())
    for query in queries:
        assert set(query.relevant) <= labels, query.case
        assert not query.require_hit or query.relevant, query.case
        assert query.status == (
            status.HTTP_200_OK if query.q.strip() else status.HTTP_422_UNPROCESSABLE_CONTENT
        )
        assert not query.relevant or query.status == status.HTTP_200_OK
    return queries


async def _search(
    *, api_client: AsyncClient, case: QueryCase, labels: dict[str, str]
) -> Observation:
    started = time.perf_counter()
    response = await api_client.get("/search", params={"q": case.q, "limit": K})
    latency_ms = (time.perf_counter() - started) * 1000
    assert response.status_code == case.status, (case.case, response.text)
    hits: list[str] = []
    if case.status == status.HTTP_200_OK:
        hits = [labels[hit[hit["type"]]["id"]] for hit in response.json()]
        assert len(hits) <= K
        assert len(hits) == len(set(hits))
    return Observation(case=case, hits=hits, latency_ms=latency_ms)


def _report(*, observations: list[Observation]) -> None:
    valid = [obs for obs in observations if obs.case.status == status.HTTP_200_OK]
    positives = [obs for obs in valid if obs.case.relevant]
    negatives = [obs for obs in valid if not obs.case.relevant]
    timings = sorted(obs.latency_ms for obs in valid)
    for obs in observations:
        print(
            f"{obs.case.case:26} expected={obs.case.relevant} hits={obs.hits} "
            f"HTTP={obs.case.status} {obs.latency_ms:.1f} ms"
        )
    recall = statistics.mean(obs.recall() for obs in positives)
    mrr = statistics.mean(obs.reciprocal_rank() for obs in positives)
    returned = sum(len(obs.hits) for obs in valid)
    # Of all returned hits, the share that is labelled relevant for its query.
    precision = sum(obs.relevant_hits() for obs in valid) / max(returned, 1)
    p95 = timings[math.ceil(0.95 * len(timings)) - 1]
    print(f"Recall@{K}={recall:.4f}  MRR@{K}={mrr:.4f}  ({len(positives)} positive queries)")
    print(f"Precision@{K}={precision:.4f}  ({returned} returned hits)")
    print(
        f"Empty results={sum(not obs.hits for obs in negatives)}/{len(negatives)}  "
        f"Validation={len(observations) - len(valid)}/{len(observations) - len(valid)}"
    )
    print(
        f"Latency p50={statistics.median(timings):.1f} ms  p95={p95:.1f} ms  "
        f"({len(timings)} valid queries)"
    )


@pytest.mark.slow
async def test_search_quality(
    api_client_factory: ApiClientFactory,
    indexed_corpus: dict[str, str],
    cases: list[QueryCase],
    caplog: pytest.LogCaptureFixture,
) -> None:
    async with api_client_factory.create() as api_client:
        observations = [
            await _search(api_client=api_client, case=case, labels=indexed_corpus) for case in cases
        ]

    _report(observations=observations)
    assert "Reranker timed out" not in caplog.text
    for observation in observations:
        if observation.case.require_hit:
            assert observation.reciprocal_rank() > 0, observation.case.case
        if not observation.case.relevant:
            assert not observation.hits, observation.case.case
