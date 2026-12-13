import math

import pytest

from tests.evals.harness.dataset import Grade, Query, QueryMetadata
from tests.evals.harness.metrics import MetricsRow, QueryOutcome, nearest_rank_percentile, score
from tests.evals.harness.run import HitResult, QueryResult


def _outcome(*, relevant: dict[str, Grade], hits: list[str]) -> QueryOutcome:
    query = Query(
        _id="unit-q01",
        text="x",
        relevant=relevant,
        metadata=QueryMetadata(
            type="semantic" if relevant else "negative",
            level=1,
            lang="en",
            split="dev",
            family="f-1",
            expect_empty=not relevant,
            note="",
        ),
    )
    # Scores deliberately increase down the list. Sorting by API score would invert it.
    result = QueryResult(
        id=query.id,
        status=200,
        latency_ms=1.0,
        hits=[
            HitResult(label=label, type="document", score=rank / 20, matched_by=["vector"])
            for rank, label in enumerate(hits, 1)
        ],
    )
    return score(queries=[query], results=[result])[0]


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


def test_grade_one_adds_gain_but_cannot_satisfy_recall_or_reciprocal_rank() -> None:
    outcome = _outcome(relevant={"wanted": 2, "related": 1}, hits=["related", "wanted"])

    assert outcome.recall(cut=1) == 0
    assert outcome.reciprocal_rank() == 1 / 2
    assert outcome.ndcg() == pytest.approx((1 + 3 / math.log2(3)) / (3 + 1 / math.log2(3)))


def test_rank_eleven_does_not_count() -> None:
    hits = [str(index) for index in range(10)] + ["wanted"]

    outcome = _outcome(relevant={"wanted": 2}, hits=hits)

    assert outcome.recall(cut=10) == 0
    assert outcome.reciprocal_rank() == 0
    assert outcome.ndcg() == 0
    assert outcome.verdict() == "miss"


def test_macro_precision_excludes_empty_results_but_recall_includes_them() -> None:
    outcomes = [
        _outcome(relevant={"a": 2}, hits=[]),
        _outcome(relevant={"a": 2}, hits=["a"]),
        _outcome(relevant={"a": 2}, hits=["a", "b", "c"]),
    ]

    row = MetricsRow.of_positive(group="example", outcomes=outcomes)

    assert row.precision == pytest.approx((1 + 1 / 3) / 2)
    assert row.recall[10] == pytest.approx(2 / 3)


def test_duplicate_hits_cannot_collapse_into_one_rank() -> None:
    with pytest.raises(AssertionError, match="unit-q01"):
        _outcome(relevant={"wanted": 2}, hits=["wanted", "wanted"])
