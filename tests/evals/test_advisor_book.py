"""Measure the complete advisor book, reporting dev and test separately."""

import pytest

from tests.evals.harness.dataset import DATASETS, Dataset
from tests.evals.harness.metrics import score
from tests.evals.harness.report import positive_table
from tests.evals.harness.run import RUNS, EvalSettings, Run

ROOT = DATASETS / "advisor_book"
SPLITS = ("dev", "test")


@pytest.fixture
def dataset(variant: str) -> Dataset:
    return Dataset.load(root=ROOT, variant=variant)


@pytest.fixture
def eval_settings() -> EvalSettings:
    return EvalSettings(output=RUNS)


@pytest.mark.eval
@pytest.mark.skipif(
    not all((ROOT / "qrels" / f"{split}.tsv").is_file() for split in SPLITS),
    reason="Advisor book awaits final judgments in qrels/dev.tsv and qrels/test.tsv",
)
@pytest.mark.parametrize(
    "variant",
    [
        pytest.param("clean", id="clean"),
        pytest.param("ocr_mild", id="ocr_mild"),
        pytest.param("ocr_bad", id="ocr_bad"),
    ],
)
async def test_advisor_book(dataset: Dataset, measured_run: Run) -> None:
    outcomes = score(queries=dataset.queries, results=measured_run.queries)

    for split in SPLITS:
        group = [obs for obs in outcomes if obs.query.metadata.split == split]
        positives = [obs for obs in group if obs.query.relevant]
        negatives = [obs for obs in group if not obs.query.relevant]
        empty = sum(not obs.hits for obs in negatives)
        print(  # noqa: T201
            f"\n{dataset.variant} / {split}\n{positive_table(outcomes=positives)}\n"
            f"Negatives with no hits {empty}/{len(negatives)}"
        )
