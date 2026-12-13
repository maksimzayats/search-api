"""Collect default-pipeline results for pooling before any judgments are available."""

import pytest
from fastapi import status

from tests.evals.harness.dataset import DATASETS, Dataset
from tests.evals.harness.run import RUNS, EvalSettings, Run


@pytest.fixture
def dataset(variant: str) -> Dataset:
    return Dataset.load_unjudged(root=DATASETS / "advisor_book", variant=variant)


@pytest.fixture
def eval_settings() -> EvalSettings:
    return EvalSettings(variant="default", record_summaries=False, output=RUNS / "local")


@pytest.mark.eval
@pytest.mark.parametrize(
    "variant", [pytest.param("clean", id="clean"), pytest.param("ocr_bad", id="ocr_bad")]
)
async def test_collect_hits(measured_run: Run) -> None:
    assert measured_run.reranker_model
    assert all(result.status == status.HTTP_200_OK for result in measured_run.queries)
