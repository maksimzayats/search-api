"""Ranking metrics of the search benchmark. Pure functions of the labels and the hits."""

import math
import statistics
from dataclasses import dataclass
from typing import Self

from tests._support.benchmark_slice import BenchmarkQuery

TOP_GRADE = 2
SEARCH_LIMIT = 10
RECALL_CUTS = (1, 3, 5, 10)


@dataclass(frozen=True, kw_only=True, slots=True)
class QueryOutcome:
    """What one query returned: the labels of the hits, best first, and how long it took."""

    query: BenchmarkQuery
    hits: list[str]
    latency_ms: float

    def wanted(self) -> set[str]:
        """Return the records of grade 2: the ones the advisor came for."""
        return {label for label, grade in self.query.relevant.items() if grade == TOP_GRADE}

    def recall(self, *, cut: int) -> float:
        wanted = self.wanted()
        return len(wanted.intersection(self.hits[:cut])) / len(wanted)

    def reciprocal_rank(self) -> float:
        wanted = self.wanted()
        return next((1 / rank for rank, hit in enumerate(self.hits, 1) if hit in wanted), 0.0)

    def ndcg(self) -> float:
        """Return nDCG over the returned hits, with gain 2^grade - 1 (3 for grade 2, 1 for 1)."""
        gains = [self._gain(grade=self.query.relevant.get(hit, 0)) for hit in self.hits]
        ideal = sorted(
            (self._gain(grade=grade) for grade in self.query.relevant.values()), reverse=True
        )
        return self._dcg(gains=gains) / self._dcg(gains=ideal[:SEARCH_LIMIT])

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

    def _gain(self, *, grade: int) -> float:
        return float(2**grade - 1)

    def _dcg(self, *, gains: list[float]) -> float:
        return sum(gain / math.log2(position + 1) for position, gain in enumerate(gains, 1))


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
