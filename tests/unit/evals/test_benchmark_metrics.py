import math

import pytest

from tests._support.benchmark_metrics import QueryOutcome, nearest_rank_percentile
from tests._support.benchmark_slice import BenchmarkQuery, Grade


def _outcome(*, relevant: dict[str, Grade], hits: list[str]) -> QueryOutcome:
    query = BenchmarkQuery(id="unit-q01", type="semantic", q="x", relevant=relevant, note="")
    return QueryOutcome(query=query, hits=hits, latency_ms=1.0)


def test_metrics_of_one_query_match_the_hand_calculation() -> None:
    outcome = _outcome(relevant={"a": 2, "b": 2, "c": 1}, hits=["x", "a", "c"])

    ndcg = outcome.ndcg()

    assert outcome.recall(cut=1) == 0
    assert outcome.recall(cut=3) == 1 / 2
    assert outcome.reciprocal_rank() == 1 / 2
    assert outcome.precision() == pytest.approx(2 / 3)
    assert outcome.noise() == ["x"]
    # Gains 0, 3, 1 at ranks 1, 2, 3 against the ideal order 3, 3, 1.
    dcg = 3 / math.log2(3) + 1 / math.log2(4)
    ideal = 3 / math.log2(2) + 3 / math.log2(3) + 1 / math.log2(4)
    assert ndcg == pytest.approx(dcg / ideal)


@pytest.mark.parametrize(
    ("relevant", "hits", "verdict"),
    [
        pytest.param({"a": 2}, ["x", "y", "a"], "ok", id="wanted-at-rank-3"),
        pytest.param({"a": 2}, ["x", "y", "z", "a"], "low", id="wanted-at-rank-4"),
        pytest.param({"a": 2, "c": 1}, ["c", "x"], "miss", id="only-an-acceptable-record"),
        pytest.param({"a": 2}, [], "miss", id="nothing-returned"),
        pytest.param({}, [], "ok", id="negative-returns-nothing"),
        pytest.param({}, ["x"], "false_hits", id="negative-returns-something"),
    ],
)
def test_verdict(relevant: dict[str, Grade], hits: list[str], verdict: str) -> None:
    outcome = _outcome(relevant=relevant, hits=hits)

    assert outcome.verdict() == verdict


def test_precision_is_undefined_without_hits() -> None:
    outcome = _outcome(relevant={"a": 2}, hits=[])

    assert outcome.precision() is None


def test_nearest_rank_percentile() -> None:
    numbers = [float(number) for number in range(1, 21)]

    assert nearest_rank_percentile(numbers=numbers, percent=50) == 10  # noqa: PLR2004
    assert nearest_rank_percentile(numbers=numbers, percent=95) == 19  # noqa: PLR2004
