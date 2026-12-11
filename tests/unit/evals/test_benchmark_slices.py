import pytest

from tests._support.benchmark_labels import LabelReview
from tests._support.benchmark_slice import SLICE_NAMES, BenchmarkSlice

SLICE_CASES = [pytest.param(name, id=name) for name in SLICE_NAMES]


@pytest.fixture
def benchmark_slice(slice_name: str) -> BenchmarkSlice:
    return BenchmarkSlice.load(name=slice_name)


@pytest.fixture
def label_review(slice_name: str) -> LabelReview:
    return LabelReview.load(name=slice_name)


@pytest.mark.parametrize("slice_name", SLICE_CASES)
def test_slice_file_is_consistent(benchmark_slice: BenchmarkSlice, slice_name: str) -> None:
    problems = benchmark_slice.problems()

    assert benchmark_slice.slice == slice_name
    assert not problems


@pytest.mark.parametrize("slice_name", SLICE_CASES)
def test_slice_meets_the_spec_minimums(benchmark_slice: BenchmarkSlice) -> None:
    gaps = benchmark_slice.coverage_gaps()

    assert not gaps


@pytest.mark.parametrize("slice_name", SLICE_CASES)
def test_final_labels_follow_the_label_review(
    benchmark_slice: BenchmarkSlice, label_review: LabelReview, slice_name: str
) -> None:
    problems = label_review.problems(benchmark_slice=benchmark_slice)

    assert label_review.slice == slice_name
    assert label_review.generator == slice_name
    assert not problems
