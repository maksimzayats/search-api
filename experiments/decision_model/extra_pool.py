"""Build a blind review file from full top-ten runs, independent of scores or qrels."""

import json
from collections import defaultdict

from experiments.decision_model.judge import BOOK, ROOT
from experiments.decision_model.score import source
from tests.evals.harness.dataset import Dataset
from tests.evals.harness.run import Run

ARMS = ("default", "no_reranker", "B", "B_neutral", "A", "A_neutral")
CORPORA = ("clean", "ocr_bad")
type Pairs = set[tuple[str, str]]


def existing_pool(book: Dataset) -> Pairs:
    original = BOOK / "annotations" / "pool.jsonl"
    rows = [json.loads(line) for line in original.read_text().splitlines()]
    pairs = set()
    for query, row in zip(book.queries, rows, strict=True):
        assert (query.id, query.text) == (row["query_id"], row["text"])
        pairs.update((query.id, label) for label in row["candidates"])
    return pairs


def top_ten(book: Dataset, corpus: str, arm: str) -> Pairs:
    run = Run.model_validate_json(source(corpus, arm).read_bytes())
    assert run.corpus_variant == corpus
    assert run.dataset == book.name()
    assert sorted(r.id for r in run.queries) == sorted(q.id for q in book.queries)
    pairs = set()
    for result in run.queries:
        assert result.status == 200
        for label in result.labels()[:10]:
            assert label in book.clients or label in book.documents
            pairs.add((result.id, label))
    return pairs


def show_counts(name: str, clean: Pairs, bad: Pairs, dev: set[str]) -> None:
    counts = []
    for pairs in (clean, bad, clean | bad):
        dev_count = sum(qid in dev for qid, _ in pairs)
        counts.append(f"{dev_count} / {len(pairs) - dev_count} / {len(pairs)}")
    print(f"| {name} | " + " | ".join(counts) + " |")


def main() -> None:
    book = Dataset.load_unjudged(root=BOOK)
    original = existing_pool(book)
    dev = {q.id for q in book.queries if q.metadata.split == "dev"}
    all_clean = set()
    all_bad = set()
    for arm in ARMS:
        clean, bad = (top_ten(book, corpus, arm) - original for corpus in CORPORA)
        show_counts(arm, clean, bad, dev)
        all_clean.update(clean)
        all_bad.update(bad)
    show_counts("Union", all_clean, all_bad, dev)
    candidates = defaultdict(list)
    for qid, label in all_clean | all_bad:
        candidates[qid].append(label)
    print("Queries with new candidates", len(candidates))
    with (ROOT / "extra_pool.jsonl").open("w", encoding="utf-8") as output:
        for query in book.queries:
            row = {
                "query_id": query.id,
                "text": query.text,
                "candidates": sorted(candidates[query.id]),
            }
            output.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
