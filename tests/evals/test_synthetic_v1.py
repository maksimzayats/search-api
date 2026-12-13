"""Measure each independent book in a fresh database."""

import pytest

from tests.evals.harness.dataset import ALL_SLICE_NAMES, SYNTHETIC, Dataset
from tests.evals.harness.metrics import MetricsRow, score
from tests.evals.harness.report import BenchmarkReport
from tests.evals.harness.run import EvalSettings, Run


@pytest.fixture
def dataset(slice_name: str) -> Dataset:
    return Dataset.load(root=SYNTHETIC / slice_name)


@pytest.fixture(scope="module")
def completed_slices() -> set[str]:
    return set()


@pytest.mark.eval
@pytest.mark.parametrize("slice_name", [pytest.param(name, id=name) for name in ALL_SLICE_NAMES])
async def test_run_slice(
    dataset: Dataset, measured_run: Run, eval_settings: EvalSettings, completed_slices: set[str]
) -> None:
    outcomes = score(queries=dataset.queries, results=measured_run.queries)

    positives = [outcome for outcome in outcomes if outcome.query.relevant]
    row = MetricsRow.of_positive(group=dataset.name(), outcomes=positives)
    print(row)  # noqa: T201
    completed_slices.add(dataset.root.name)
    if completed_slices == set(ALL_SLICE_NAMES):
        root = eval_settings.output / "synthetic_v1"
        report = BenchmarkReport.load(
            root=root, sha=measured_run.git_sha, pipeline=eval_settings.variant
        )
        print(report.write(root=root))  # noqa: T201
