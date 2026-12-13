"""Rank the saved Decisions distributions and evaluate on a single requested split."""

import json
from dataclasses import asdict, dataclass
from functools import cache

from experiments.decision_model.extended import extended_queries
from experiments.decision_model.judge import BOOK, Passage
from experiments.decision_model.router_report import covered_pairs
from experiments.decision_model.tune_api import LOCAL, Format, Job, candidates, normalized
from tests.evals.harness.dataset import Dataset, Query
from tests.evals.harness.metrics import MetricsRow, QueryOutcome, score
from tests.evals.harness.run import HitResult, QueryResult


@dataclass(frozen=True)
class Ranking:
    mode: str = "continuous"
    cutoff: float = 0.25
    weight: float = 0

    def key(self, answer: dict, rank: int) -> float:
        continuous = normalized(answer)
        if self.mode in ("argmax", "positive"):
            if answer["choice"] == "0":
                return -1
            if self.mode == "argmax":
                continuous = (int(answer["choice"]) + answer["confidence"]) / 3
        elif continuous < self.cutoff:
            return -1
        return (1 - self.weight) * continuous + self.weight / rank**0.5


def ranked(row: dict, passages: list[Passage], ranking: Ranking) -> QueryResult:
    hits = []
    for rank, (answer, passage) in enumerate(zip(row["answers"], passages, strict=True), 1):
        key = ranking.key(answer, rank)
        if key >= 0:
            hits.append(
                HitResult(
                    label=passage.label,
                    type="client" if passage.label.startswith("c-") else "document",
                    score=key,
                    matched_by=["decision"],
                )
            )
    return QueryResult(
        id=row["id"],
        status=200,
        latency_ms=row["latency_ms"],
        hits=sorted(hits, key=lambda h: -h.score)[:10],
    )


@cache
def prepared(corpus: str, width: int) -> dict:
    return candidates(Dataset.load_unjudged(root=BOOK, variant=corpus), width)


@cache
def queries(corpus: str, split: str) -> list[Query]:
    book = Dataset.load(root=BOOK, variant=corpus)
    return extended_queries([q for q in book.queries if q.metadata.split == split])


def summary(outcomes: list[QueryOutcome]) -> dict:
    pos = [o for o in outcomes if o.query.relevant]
    neg = [o for o in outcomes if not o.query.relevant]
    result = asdict(MetricsRow.of_positive(group="decisions", outcomes=pos))
    pairs = {(o.query.id, hit) for o in outcomes for hit in o.hits}
    missing = pairs - covered_pairs()
    result.update(
        empty=sum(not o.hits for o in neg),
        outside=len(missing),
        hits=len(pairs),
        judged=1 - len(missing) / len(pairs) if pairs else 0,
    )
    return result


def job_for(name: str) -> Job:
    saved = json.loads((LOCAL / f"{name}.json").read_bytes())
    return Job(fmt=Format(**saved.pop("fmt")), **saved)


def evaluate(job: Job, rows: list[dict], ranking: Ranking, calls: list[dict]) -> tuple:
    selection = prepared(job.corpus, job.fmt.width)
    results = [ranked(r, selection[r["id"]][1], ranking) for r in rows]
    outcomes = score(queries=queries(job.corpus, job.split), results=results)
    m = summary(outcomes)
    m.update(
        usd=sum(r["cost"] or 0 for r in calls),
        calls=len(calls),
        cached=sum(r["cached"] or 0 for r in calls),
    )
    return m, results, outcomes


def cells(m: dict, n: int) -> str:
    return (
        f"{m['ndcg']:.4f} | {m['recall'][3]:.3f} | {m['recall'][10]:.3f} | "
        f"{m['failures']} | {m['precision']:.3f} | {m['empty']} | "
        f"{m['p50_ms']:.0f} / {m['p95_ms']:.0f} | {1000 * m['usd'] / n:.2f} | "
        f"{m['judged']:.1%}"
    )


INITIAL = [("choice", Ranking("argmax")), ("choice", Ranking("positive"))]
INITIAL += [(key, Ranking()) for key in ("choice", "ordinal", "binary", "top", "single", "desc")]
