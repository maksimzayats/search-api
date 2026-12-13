"""Measure each independent book in a fresh database."""

import pytest

from tests.evals.harness.dataset import ALL_SLICE_NAMES, SYNTHETIC, Dataset
from tests.evals.harness.run import Run


@pytest.fixture
def dataset(slice_name: str) -> Dataset:
    return Dataset.load(root=SYNTHETIC / slice_name)


@pytest.mark.eval
@pytest.mark.parametrize("slice_name", [pytest.param(name, id=name) for name in ALL_SLICE_NAMES])
async def test_run_slice(measured_run: Run) -> None:
    assert measured_run.queries
