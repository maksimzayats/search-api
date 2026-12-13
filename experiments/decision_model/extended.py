"""Verify the blind review trail and build sparse experiment-only qrels."""

import csv
from collections import Counter, defaultdict
from pathlib import Path

from experiments.decision_model.extra_pool import existing_pool
from experiments.decision_model.judge import BOOK, ROOT
from experiments.decision_model.router_run import records
from tests.evals.harness.dataset import Dataset, Query

EXTENDED = ROOT / "qrels_extended"
type Grades = dict[tuple[str, str], int]


def review(name: str) -> Grades:
    lines = records(ROOT / f"{name}.jsonl")
    assert len(lines) == len({row["query_id"] for row in lines})
    return {
        (row["query_id"], label): grade for row in lines for label, grade in row["labels"].items()
    }


def verify(book: Dataset) -> Grades:
    pool = records(ROOT / "extra_pool.jsonl")
    final = records(ROOT / "extra-final.jsonl")
    assert [row["query_id"] for row in pool] == [row["query_id"] for row in final]
    pairs = {(r["query_id"], label) for r in pool for label in r["candidates"]}
    assert len(pairs) == 3396
    assert pairs.isdisjoint(existing_pool(book))
    fable = review("labels-extra-by-fable")
    astra = review("labels-extra-by-astra")
    assert pairs == fable.keys() == astra.keys()
    disputes = {pair for pair in pairs if astra[pair] != fable[pair]}
    listed = {
        (r["query_id"], label)
        for r in records(ROOT / "extra_disputed.jsonl")
        for label in r["candidates"]
    }
    neon = review("extra-adjudication-by-neon")
    assert len(disputes) == 73
    assert disputes == listed == neon.keys()
    merged = fable | neon
    assert Counter(merged.values()) == {0: 3302, 1: 94}
    added = review("extra-final")
    assert added == {pair: grade for pair, grade in merged.items() if grade}
    return added


def build() -> None:
    book = Dataset.load(root=BOOK)
    added = verify(book)
    EXTENDED.mkdir(exist_ok=True)
    total = 0
    for split in ("dev", "test"):
        ids = {q.id for q in book.queries if q.metadata.split == split}
        original = (BOOK / f"qrels/{split}.tsv").read_text()
        extra = [
            f"{qid}\t{label}\t{grade}\n"
            for (qid, label), grade in sorted(added.items())
            if qid in ids
        ]
        (EXTENDED / f"{split}.tsv").write_text(original.rstrip("\n") + "\n" + "".join(extra))
        print(split, len(extra), "additional grade 1 pairs")
        total += len(extra)
    assert total == len(added)


def load_split(path: Path) -> dict[str, dict[str, int]]:
    grades = defaultdict(dict)
    with path.open() as source:
        for row in csv.DictReader(source, delimiter="\t"):
            qid = row["query-id"]
            label = row["corpus-id"]
            assert label not in grades[qid]
            grades[qid][label] = int(row["score"])
    return grades


def extended_queries(queries: list[Query]) -> list[Query]:
    grades = load_split(EXTENDED / "dev.tsv") | load_split(EXTENDED / "test.tsv")
    updated = []
    for query in queries:
        relevant = grades.get(query.id, {})
        assert query.relevant.items() <= relevant.items()
        assert bool(query.relevant) == bool(relevant)
        updated.append(query.model_copy(update={"relevant": relevant}))
    return updated


if __name__ == "__main__":
    build()
