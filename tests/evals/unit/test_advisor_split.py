"""Exercise the split on the generator's provisional judgments in a scratch book."""

import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import pytest
from tools.advisor_book.records import BOOK
from tools.advisor_book.split import write_split

from tests.evals.harness.dataset import TOP_GRADE, Dataset, Query

GENERATOR = BOOK / "annotations/generator.jsonl"
MAX_TOTAL_GAP = 10


@pytest.fixture
def trial(tmp_path: Path) -> Dataset:
    shutil.copyfile(BOOK / "clients.jsonl", tmp_path / "clients.jsonl")
    (tmp_path / "corpus").mkdir()
    shutil.copyfile(BOOK / "corpus/clean.jsonl", tmp_path / "corpus/clean.jsonl")

    write_split(labels_path=GENERATOR, output=tmp_path)

    return Dataset.load(root=tmp_path)


def test_families_stay_together_and_product_examples_stay_in_dev(trial: Dataset) -> None:
    sides: dict[str, set[str]] = defaultdict(set)
    for query in trial.queries:
        sides[query.metadata.family].add(query.metadata.split)

    assert all(len(splits) == 1 for splits in sides.values())
    assert all(query.metadata.split == "dev" for query in trial.queries if query.metadata.dev_only)


def _wanted_households(*, book: Dataset, query: Query) -> set[str]:
    households = set()
    for record, grade in query.relevant.items():
        if grade != TOP_GRADE:
            continue
        document = book.documents.get(record)
        owner = document.metadata.client_id if document else record
        households.add(book.clients[owner].metadata.household)
    return households


def test_households_stay_together_and_person_queries_are_balanced(trial: Dataset) -> None:
    sides: dict[str, set[str]] = defaultdict(set)
    counts: Counter[str] = Counter()
    for query in trial.queries:
        households = _wanted_households(book=trial, query=query)
        if len(households) == 1:
            sides[households.pop()].add(query.metadata.split)
            counts[query.metadata.split] += 1

    assert sides["h-023"] == {"dev"}
    assert all(len(splits) == 1 for splits in sides.values())
    assert abs(counts["dev"] - counts["test"]) <= 1


def test_kind_queries_and_negatives_are_balanced_within_each_type(trial: Dataset) -> None:
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for query in trial.queries:
        if len(_wanted_households(book=trial, query=query)) != 1:
            counts[query.metadata.type][query.metadata.split] += 1

    totals = Counter(query.metadata.split for query in trial.queries)

    assert "negative" in counts
    assert all(abs(row["dev"] - row["test"]) <= 1 for row in counts.values())
    assert abs(totals["dev"] - totals["test"]) <= MAX_TOTAL_GAP


def test_every_positive_keeps_its_grade_two_and_all_other_judgments(trial: Dataset) -> None:
    rows = [json.loads(line) for line in GENERATOR.read_text().splitlines()]
    expected = {row["query_id"]: row["labels"] for row in rows}

    assert {query.id: query.relevant for query in trial.queries} == expected
    for query in trial.queries:
        if query.metadata.expect_empty:
            assert not query.relevant
        else:
            assert TOP_GRADE in query.relevant.values()


def test_explicit_zeroes_and_label_row_order_do_not_change_the_split(trial: Dataset) -> None:
    rows = [json.loads(line) for line in GENERATOR.read_text().splitlines()]
    for row in rows:
        row["labels"].setdefault("c-001", 0)
    labels = trial.root / "labels.jsonl"
    labels.write_text("".join(json.dumps(row) + "\n" for row in reversed(rows)))
    repeat = trial.root / "repeat"

    write_split(labels_path=labels, output=repeat, root=trial.root)

    for filename in ("queries.jsonl", "qrels/dev.tsv", "qrels/test.tsv"):
        assert (repeat / filename).read_bytes() == (trial.root / filename).read_bytes()


def test_missing_grade_two_is_rejected_before_writing(tmp_path: Path) -> None:
    rows = [json.loads(line) for line in GENERATOR.read_text().splitlines()]
    rows[0]["labels"] = {}
    labels = tmp_path / "incomplete.jsonl"
    labels.write_text("".join(json.dumps(row) + "\n" for row in rows))

    with pytest.raises(ValueError, match="No grade 2 for advisor_book-q001"):
        write_split(labels_path=labels, output=tmp_path)

    assert not (tmp_path / "queries.jsonl").exists()
    assert not (tmp_path / "qrels").exists()
