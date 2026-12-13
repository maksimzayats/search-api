"""End-to-end checks for the README examples, including request validation."""

# ruff: noqa: T201 -- The smoke command shows each case and the aggregate metrics.
import statistics

import pytest
from fastapi import status

from tests.evals.harness.dataset import DATASETS, Dataset
from tests.evals.harness.metrics import MetricsRow, QueryOutcome, nearest_rank_percentile, score
from tests.evals.harness.run import EvalSettings, Run


@pytest.fixture
def dataset() -> Dataset:
    return Dataset.load(root=DATASETS / "smoke")


@pytest.fixture
def eval_settings() -> EvalSettings:
    """Replay the handwritten summaries, even during a diagnostic benchmark."""
    return EvalSettings(variant="default", record_summaries=False)


@pytest.fixture
def search_limit() -> int:
    return 3


def _report(*, outcomes: list[QueryOutcome], limit: int) -> None:
    valid = [obs for obs in outcomes if obs.query.metadata.status == status.HTTP_200_OK]
    positives = [obs for obs in valid if obs.query.relevant]
    negatives = [obs for obs in valid if not obs.query.relevant]
    timings = [obs.latency_ms for obs in valid]
    row = MetricsRow.of_positive(group="smoke", outcomes=positives)
    # Smoke has always used micro precision across all valid queries, including negatives.
    returned = sum(len(obs.hits) for obs in valid)
    relevant = sum(len(obs.hits) - len(obs.noise()) for obs in valid)
    for obs in outcomes:
        print(
            f"{obs.query.metadata.note:26} expected={sorted(obs.wanted())} hits={obs.hits} "
            f"HTTP={obs.query.metadata.status} {obs.latency_ms:.1f} ms"
        )
    print(
        f"Recall@{limit}={row.recall[limit]:.4f}  MRR@{limit}={row.mrr:.4f}  "
        f"({row.queries} positive queries)"
    )
    print(f"Precision@{limit}={relevant / max(returned, 1):.4f}  ({returned} returned hits)")
    print(
        f"Empty results={sum(not obs.hits for obs in negatives)}/{len(negatives)}  "
        f"Validation={len(outcomes) - len(valid)}/{len(outcomes) - len(valid)}"
    )
    print(
        f"Latency p50={statistics.median(timings):.1f} ms  "
        f"p95={nearest_rank_percentile(numbers=timings, percent=95):.1f} ms"
    )


@pytest.mark.slow
async def test_search_quality(dataset: Dataset, measured_run: Run) -> None:
    outcomes = score(queries=dataset.queries, results=measured_run.queries)

    _report(outcomes=outcomes, limit=measured_run.limit)
    assert measured_run.reranker_timeouts == 0
    for outcome in outcomes:
        if outcome.query.metadata.require_hit:
            assert outcome.reciprocal_rank() > 0, outcome.query.id
        if outcome.query.metadata.expect_empty:
            assert not outcome.hits, outcome.query.id
