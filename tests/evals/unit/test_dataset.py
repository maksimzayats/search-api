"""Protect the frozen slice checks and the common file format without running models."""

import json
import shutil
from collections import Counter
from pathlib import Path

import pytest
from fastapi import status

from tests.evals.harness.dataset import (
    ALL_SLICE_NAMES,
    DATASETS,
    SLICE_NAMES,
    SYNTHETIC,
    Dataset,
    RecordedSummaries,
)
from tests.evals.harness.labels import LabelReview

SLICE_CASES = [pytest.param(name, id=name) for name in ALL_SLICE_NAMES]
MINIMUM_QUERIES = Counter(
    {
        "exact_name": 6,
        "partial": 5,
        "typo": 6,
        "semantic": 8,
        "multilingual": 5,
        "document_type": 6,
        "scoped": 5,
        "ambiguous": 4,
        "negative": 6,
    }
)
LONG_DOCUMENT_CHARS = 2500
MINIMUM_LONG_DOCUMENTS = 6
SMOKE_CASES = 15


@pytest.fixture
def book(slice_name: str) -> Dataset:
    return Dataset.load(root=SYNTHETIC / slice_name)


@pytest.mark.parametrize("slice_name", SLICE_CASES)
def test_slice_file_is_consistent(book: Dataset, slice_name: str) -> None:
    split = "dev" if slice_name in SLICE_NAMES else "test"

    recordings = RecordedSummaries.load(dataset=book)

    assert all(label.startswith("c-") for label in book.clients)
    assert all(label.startswith("d-") for label in book.documents)
    assert len({client.email.lower() for client in book.clients.values()}) == len(book.clients)
    assert all(query.id.startswith(f"{slice_name}-") for query in book.queries)
    assert all(query.metadata.split == split for query in book.queries)
    assert all(
        query.metadata.expect_empty == (query.metadata.type == "negative") for query in book.queries
    )
    assert all(entry.summary for entry in recordings.summaries.values())


@pytest.mark.parametrize("slice_name", SLICE_CASES)
def test_slice_meets_the_spec_minimums(book: Dataset) -> None:
    counts = Counter(query.metadata.type for query in book.queries)
    long_documents = sum(len(doc.text) > LONG_DOCUMENT_CHARS for doc in book.documents.values())

    assert counts.keys() == MINIMUM_QUERIES.keys()
    assert counts >= MINIMUM_QUERIES
    assert long_documents >= MINIMUM_LONG_DOCUMENTS


@pytest.mark.parametrize("slice_name", SLICE_CASES)
def test_final_labels_follow_the_label_review(book: Dataset, slice_name: str) -> None:
    review = LabelReview.load(name=slice_name)

    problems = review.problems(dataset=book)

    assert review.slice == slice_name
    assert not problems


def test_smoke_checks_keep_validation_distinct_from_empty_searches() -> None:
    smoke = Dataset.load(root=DATASETS / "smoke")

    recordings = RecordedSummaries.load(dataset=smoke)

    assert len(smoke.queries) == SMOKE_CASES
    assert {query.text for query in smoke.queries if query.metadata.require_hit} == {
        "NevisWealth",
        "address proof",
    }
    assert {label for label, entry in recordings.summaries.items() if not entry.summary} == {
        "d-dividend",
        "d-payout",
    }
    for query in smoke.queries:
        expected = (
            status.HTTP_200_OK if query.text.strip() else status.HTTP_422_UNPROCESSABLE_CONTENT
        )
        assert query.metadata.status == expected
        assert query.text.strip() or query.metadata.expect_empty


@pytest.fixture
def mixed_book(tmp_path: Path) -> Path:
    """Give two queries separate splits and a complete second corpus with the same IDs."""
    root = shutil.copytree(DATASETS / "smoke", tmp_path / "example")
    queries = (root / "queries.jsonl").read_text().splitlines()
    second = json.loads(queries[2])
    second["metadata"]["split"] = "test"
    (root / "queries.jsonl").write_text(queries[0] + "\n" + json.dumps(second) + "\n")
    rows = (root / "qrels/dev.tsv").read_text().splitlines()
    (root / "qrels/dev.tsv").write_text(f"{rows[0]}\n{rows[1]}\n")
    (root / "qrels/test.tsv").write_text(f"{rows[0]}\n{rows[3]}\n")
    return root


@pytest.mark.parametrize(
    "variant", [pytest.param("ocr_mild", id="mild"), pytest.param("ocr_bad", id="bad")]
)
def test_variant_selects_matching_text_and_recordings_across_both_splits(
    mixed_book: Path, variant: str
) -> None:
    clean = Dataset.load(root=mixed_book)
    recordings = RecordedSummaries.load(dataset=clean)
    text = (mixed_book / "corpus/clean.jsonl").read_text()
    (mixed_book / f"corpus/{variant}.jsonl").write_text(text.replace("84.20 GBP", "84.2O GBP"))

    noisy = Dataset.load(root=mixed_book, variant=variant)
    recordings.save(dataset=noisy)

    assert noisy.queries[0].relevant == {"c-john": 2}
    assert noisy.queries[1].relevant == {"c-maria": 2}
    assert noisy.documents.keys() == clean.documents.keys()
    assert noisy.summaries_path() == mixed_book / f"summaries/{variant}.json"
    with pytest.raises(AssertionError, match="d-london-bill"):
        RecordedSummaries.load(dataset=noisy)


def test_qrels_cannot_cross_splits(mixed_book: Path) -> None:
    shutil.copyfile(mixed_book / "qrels/test.tsv", mixed_book / "qrels/dev.tsv")

    with pytest.raises(AssertionError, match="smoke-q03"):
        Dataset.load(root=mixed_book)


def test_incomplete_ocr_corpus_is_rejected_even_if_missing_documents_are_unjudged(
    mixed_book: Path,
) -> None:
    first = (mixed_book / "corpus/clean.jsonl").read_text().splitlines()[0]
    (mixed_book / "corpus/ocr_bad.jsonl").write_text(first + "\n")

    with pytest.raises(AssertionError, match="Incomplete corpus variant"):
        Dataset.load(root=mixed_book, variant="ocr_bad")


def test_advisor_manifest_reserves_the_product_examples_for_dev() -> None:
    book = Dataset.load_unjudged(root=DATASETS / "advisor_book")

    examples = [query.id for query in book.queries if query.metadata.dev_only]

    assert examples == ["advisor_book-q001", "advisor_book-q002", "advisor_book-q221"]
    assert all(
        query.metadata.dev_only == ("Must be dev" in query.metadata.note) for query in book.queries
    )


@pytest.mark.parametrize(
    "variant",
    [
        pytest.param("clean", id="clean"),
        pytest.param("ocr_mild", id="ocr_mild"),
        pytest.param("ocr_bad", id="ocr_bad"),
    ],
)
def test_advisor_recordings_cover_the_full_corpus(variant: str) -> None:
    book = Dataset.load_unjudged(root=DATASETS / "advisor_book", variant=variant)

    recordings = RecordedSummaries.load(dataset=book)

    assert all(entry.summary for entry in recordings.summaries.values())
