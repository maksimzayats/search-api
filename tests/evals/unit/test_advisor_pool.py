"""Check that pooling includes every source and hides how each record got there."""

import json
from pathlib import Path

from tools.advisor_book.annotations import read_labels
from tools.advisor_book.pool import NAME_TYPES, PoolStats, write_pool

from tests.evals.harness.dataset import DATASETS, Dataset


def test_pool_unions_both_runs_and_expands_only_name_queries(tmp_path: Path) -> None:
    smoke = Dataset.load(root=DATASETS / "smoke")
    book = smoke.model_copy(update={"queries": [smoke.queries[0], smoke.queries[4]]})
    output = tmp_path / "pool.jsonl"

    stats = write_pool(
        book=book,
        labels={"smoke-q01": {"c-john": 2}, "smoke-q05": {"d-portfolio": 2, "d-dividend": 0}},
        clean={"smoke-q01": {"c-jane"}, "smoke-q05": {"d-meeting", "d-portfolio"}},
        bad={"smoke-q01": {"c-jane", "d-passport"}, "smoke-q05": {"d-payout"}},
        output=output,
    )

    assert [json.loads(line) for line in output.read_text().splitlines()] == [
        {
            "query_id": "smoke-q01",
            "text": "NevisWealth",
            "candidates": ["c-jane", "c-john", "c-maria", "d-passport"],
        },
        {
            "query_id": "smoke-q05",
            "text": "equities and bonds",
            "candidates": ["d-dividend", "d-meeting", "d-payout", "d-portfolio"],
        },
    ]
    assert stats == PoolStats(
        minimum=4, median=4, maximum=4, pairs=8, search_without_writer=4, search_only=3
    )


def test_committed_pool_is_blind_complete_and_sorted() -> None:
    book = Dataset.load_unjudged(root=DATASETS / "advisor_book")
    annotations = book.root / "annotations"
    labels = read_labels(path=annotations / "generator.jsonl", book=book)
    records = book.clients.keys() | book.documents.keys()

    rows = [json.loads(line) for line in (annotations / "pool.jsonl").read_text().splitlines()]

    for query, row in zip(book.queries, rows, strict=True):
        assert row.keys() == {"query_id", "text", "candidates"}
        assert row["query_id"] == query.id
        assert row["text"] == query.text
        candidates = set(row["candidates"])
        assert row["candidates"] == sorted(candidates)
        assert labels[query.id].keys() <= candidates <= records
        if query.metadata.type in NAME_TYPES:
            assert book.clients.keys() <= candidates
