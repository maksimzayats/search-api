"""Split dev with the book builder, and replay thresholds on frozen Decisions answers."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from tools.advisor_book.split import _person_queries, assign

from experiments.decision_model.decisions_report import Archive
from experiments.decision_model.judge import BOOK, ROOT
from experiments.decision_model.tune_score import Ranking, prepared, queries, ranked, summary
from tests.evals.harness.dataset import Dataset, Query
from tests.evals.harness.metrics import score

OUT = ROOT / "runs/refine"
LOCAL = ROOT / "local/refine"
GATES = [i / 40 for i in range(4, 39)]


def save(path: Path, obj: object) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def split_dev() -> dict:
    dev = queries("clean", "dev")
    book = Dataset.load_unjudged(root=BOOK).model_copy(update={"queries": dev})
    labels = {q.id: q.relevant for q in dev}
    sides = assign(book=book, labels=labels)
    homes = _person_queries(book=book, labels=labels)
    for groups in ({q.id: q.metadata.family for q in dev}, homes):
        assert not (
            {v for k, v in groups.items() if sides[k] == "dev"}
            & {v for k, v in groups.items() if sides[k] == "test"}
        )
    halves = {
        name: [q.id for q in dev if sides[q.id] == side]
        for name, side in (("tune", "dev"), ("holdout", "test"))
    }

    demos = {"advisor_book-q006", "advisor_book-q067", "advisor_book-q076", "advisor_book-q097"}
    assert demos <= set(halves["tune"])
    families = {q.metadata.family for q in dev if q.id in demos}
    halves["fit"] = [
        q.id for q in dev if q.id in halves["tune"] and q.metadata.family not in families
    ]
    return halves


@cache
def subset(corpus: str, split: str) -> list[Query]:
    if split in ("dev", "test"):
        return queries(corpus, split)
    ids = json.loads((OUT / "split.json").read_bytes())[split]
    return [q for q in queries(corpus, "dev") if q.id in ids]


@dataclass
class Sample:
    corpus: str
    split: str
    rows: list[dict]
    calls: list[dict]

    def evaluate(self, gate: float, width: int = 100) -> tuple:
        selected = subset(self.corpus, self.split)
        ids = {q.id for q in selected}
        ranking = Ranking(cutoff=gate, weight=0.25)
        candidates = prepared(self.corpus, 100)
        results = [
            ranked({**r, "answers": r["answers"][:width]}, candidates[r["id"]][1][:width], ranking)
            for r in self.rows
            if r["id"] in ids
        ]
        outcomes = score(queries=selected, results=results)
        metrics = summary(outcomes)
        metrics["usd"] = sum(r["cost"] or 0 for r in self.calls if r["query"] in ids)
        metrics["count"] = len(ids)
        metrics["gate"] = gate
        return metrics, results, outcomes


@cache
def archive() -> Archive:
    return Archive.load(live=False)


def previous(alias: str, split: str = "dev", corpus: str = "clean") -> Sample:
    prefix = corpus if split == "test" else "dev"
    _, rows, calls = archive().get(prefix + "_" + alias)
    return Sample(corpus, split, rows, calls)


def curve(alias: str) -> list[dict]:
    sample = previous(alias)
    return [sample.evaluate(g)[0] for g in GATES]


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    LOCAL.mkdir(exist_ok=True)
    save(OUT / "split.json", split_dev())
    for split in ("tune", "holdout"):
        qs = subset("clean", split)
        print(split, len(qs), sum(not q.relevant for q in qs))
    for alias in ("paid", "pplx"):
        rows = curve(alias)
        save(OUT / f"{alias}_curve.json", rows)
        for r in rows:
            print(
                alias,
                r["gate"],
                *(round(r[k], 4) for k in ("ndcg", "precision", "failures", "empty")),
            )
