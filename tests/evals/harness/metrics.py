"""Ranking metrics of the search benchmark. Pure functions of the labels and the hits."""

import math
import statistics
from dataclasses import dataclass
from typing import Self

import ir_measures as ir
from scipy.stats import ttest_rel  # type: ignore[import-untyped]

from tests.evals.harness.dataset import TOP_GRADE, Query
from tests.evals.harness.run import QueryResult

SEARCH_LIMIT = 10
RECALL_CUTS = (1, 3, 5, 10)
RECALL = {cut: ir.R(rel=TOP_GRADE) @ cut for cut in RECALL_CUTS}
NDCG = ir.nDCG(gains={1: 1, 2: 3}) @ SEARCH_LIMIT
# trec_eval exposes reciprocal rank without a cutoff. Truncate the ranked input below.
RR = ir.RR(rel=TOP_GRADE)


def score(*, queries: list[Query], results: list[QueryResult]) -> list[QueryOutcome]:
    """Score in API order. A client can precede a higher-scoring document."""
    by_id = {result.id: result for result in results}
    assert len(by_id) == len(results)
    assert len(by_id) == len(queries)
    assert by_id.keys() == {query.id for query in queries}
    for query in queries:
        result = by_id[query.id]
        assert result.status == query.metadata.status, query.id
        assert len(set(result.labels())) == len(result.hits), query.id
    positives = [query for query in queries if query.relevant]
    scores: dict[str, dict[ir.Measure, float]] = {query.id: {} for query in queries}
    qrels: dict[str, dict[str, int]] = {query.id: dict(query.relevant) for query in positives}
    ranked = {
        query.id: {
            label: 1 / rank for rank, label in enumerate(by_id[query.id].labels()[:SEARCH_LIMIT], 1)
        }
        for query in positives
    }
    if positives:
        for metric in ir.pytrec_eval.iter_calc(
            measures=[*RECALL.values(), RR, NDCG], qrels=qrels, run=ranked
        ):
            scores[metric.query_id][metric.measure] = metric.value
    return [
        QueryOutcome(
            query=query,
            hits=by_id[query.id].labels()[:SEARCH_LIMIT],
            latency_ms=by_id[query.id].latency_ms,
            scores=scores[query.id],
        )
        for query in queries
    ]


@dataclass(frozen=True, kw_only=True, slots=True)
class QueryOutcome:
    """What one query returned: the labels of the hits, best first, and how long it took."""

    query: Query
    hits: list[str]
    latency_ms: float
    scores: dict[ir.Measure, float]

    def wanted(self) -> set[str]:
        """Return the records of grade 2: the ones the advisor came for."""
        return {label for label, grade in self.query.relevant.items() if grade == TOP_GRADE}

    def recall(self, *, cut: int) -> float:
        return self.scores[RECALL[cut]]

    def reciprocal_rank(self) -> float:
        return self.scores[RR]

    def ndcg(self) -> float:
        return self.scores[NDCG]

    def noise(self) -> list[str]:
        """Return the hits of grade 0: records that the labels call wrong to show."""
        return [hit for hit in self.hits if hit not in self.query.relevant]

    def precision(self) -> float | None:
        """Return the share of hits with grade 1 or 2, or None if nothing came back."""
        if not self.hits:
            return None
        return 1 - len(self.noise()) / len(self.hits)

    def verdict(self) -> str:
        """Return `ok`, or how the query failed.

        - `miss`: no record of grade 2 in the 10 hits.
        - `low`: the first record of grade 2 is below rank 3.
        - `false_hits`: a negative query returned something.
        """
        if not self.query.relevant:
            return "false_hits" if self.hits else "ok"
        rank = self.reciprocal_rank()
        if rank == 0:
            return "miss"
        return "ok" if rank >= 1 / 3 else "low"


@dataclass(frozen=True, kw_only=True, slots=True)
class MetricsRow:
    """The averages of one group of queries (one slice, or one query type)."""

    group: str
    queries: int
    recall: dict[int, float]
    mrr: float
    ndcg: float
    precision: float | None
    failures: int
    p50_ms: float
    p95_ms: float

    @classmethod
    def of_positive(cls, *, group: str, outcomes: list[QueryOutcome]) -> Self:
        """Average the outcomes of queries that have at least one record of grade 2."""
        precisions = [value for outcome in outcomes if (value := outcome.precision()) is not None]
        return cls(
            group=group,
            queries=len(outcomes),
            recall={
                cut: statistics.mean(outcome.recall(cut=cut) for outcome in outcomes)
                for cut in RECALL_CUTS
            },
            mrr=statistics.mean(outcome.reciprocal_rank() for outcome in outcomes),
            ndcg=statistics.mean(outcome.ndcg() for outcome in outcomes),
            precision=statistics.mean(precisions) if precisions else None,
            failures=sum(outcome.verdict() != "ok" for outcome in outcomes),
            p50_ms=statistics.median(outcome.latency_ms for outcome in outcomes),
            p95_ms=nearest_rank_percentile(
                numbers=[outcome.latency_ms for outcome in outcomes], percent=95
            ),
        )


def nearest_rank_percentile(*, numbers: list[float], percent: int) -> float:
    ordered = sorted(numbers)
    return ordered[math.ceil(percent / 100 * len(ordered)) - 1]


def paired_ndcg_p_value(*, before: list[QueryOutcome], after: list[QueryOutcome]) -> float:
    """Two-sided paired t-test on nDCG@10 for the same positive queries."""
    previous = {obs.query.id: obs.ndcg() for obs in before if obs.query.relevant}
    current = {obs.query.id: obs.ndcg() for obs in after if obs.query.relevant}
    assert previous.keys() == current.keys()
    if previous == current:
        return 1.0
    paired = [current[query_id] for query_id in previous]
    return float(ttest_rel(a=list(previous.values()), b=paired).pvalue)
