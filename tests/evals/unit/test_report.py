"""Rescore fixed responses only. Live benchmarks impose no quality floor."""

import pytest

from tests.evals.harness.dataset import SYNTHETIC, Dataset
from tests.evals.harness.metrics import MetricsRow, score
from tests.evals.harness.report import ARCHIVE, SLICE_SETS, ArchivedRun, BenchmarkReport
from tests.evals.harness.run import RUNS


@pytest.mark.parametrize(
    ("group", "expected"),
    [
        pytest.param("benchmark", "149 0.69 0.77 0.78 0.78 0.75 0.67 29 18/18", id="dev"),
        pytest.param("holdout", "97 0.66 0.73 0.75 0.78 0.73 0.72 21 12/12", id="test"),
    ],
)
def test_frozen_december_11_hits_reproduce_published_after_column(
    group: str, expected: str
) -> None:
    outcomes = []
    for name in SLICE_SETS[group]:
        book = Dataset.load(root=SYNTHETIC / name)
        path = ARCHIVE / "default" / f"{name}.json"
        archived = ArchivedRun.model_validate_json(path.read_bytes())
        outcomes.extend(score(queries=book.queries, results=archived.queries))

    positive = [obs for obs in outcomes if obs.query.relevant]
    negative = [obs for obs in outcomes if not obs.query.relevant]
    row = MetricsRow.of_positive(group=group, outcomes=positive)

    assert row.precision is not None
    assert (
        f"{row.queries} {row.recall[1]:.2f} {row.recall[3]:.2f} {row.recall[10]:.2f} "
        f"{row.mrr:.2f} {row.ndcg:.2f} {row.precision:.2f} {row.failures} "
        f"{sum(not obs.hits for obs in negative)}/{len(negative)}"
    ) == expected


def test_migration_report_keeps_the_two_books_of_held_out_queries_separate_from_dev() -> None:
    report = BenchmarkReport.load(root=RUNS / "synthetic_v1", sha="9ff089d")

    markdown = report.markdown()

    assert (
        "| **benchmark** | 149 | 0.69 | 0.77 | 0.78 | 0.78 | 0.78 | 0.75 | 0.67 | 29 |" in markdown
    )
    assert "| **holdout** | 97 | 0.66 | 0.73 | 0.75 | 0.75 | 0.78 | 0.73 | 0.72 | 21 |" in markdown
    assert "Regressions (0)" in markdown
    assert "holdout_fable-q51" in markdown
