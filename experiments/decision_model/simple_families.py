"""Separate candidate starvation from ranking errors for each query, type and family."""

from collections import defaultdict
from statistics import mean

from experiments.decision_model.simple import candidates
from experiments.decision_model.tune_score import prepared
from tests.evals.harness.metrics import QueryOutcome


def detail(outcome: QueryOutcome, labels: set[str]) -> dict:
    desired = outcome.wanted()
    relevant = set(outcome.query.relevant)
    found = len(labels & desired)
    return {
        "size": len(labels),
        "wanted_found": found,
        "relevant_found": len(labels & relevant),
        "pool_r2": found / len(desired) if desired else None,
        "pool_r1": len(labels & relevant) / len(relevant) if relevant else None,
        "ndcg": outcome.ndcg() if desired else None,
        "r3": outcome.recall(cut=3) if desired else None,
        "r10": outcome.recall(cut=10) if desired else None,
        "precision": outcome.precision(),
        "empty": not outcome.hits,
        "failed": outcome.verdict() != "ok",
    }


def group(rows: list[dict], arm: str) -> dict:
    members = [r[arm] for r in rows]
    positive = [r[arm] for r in rows if r["wanted"]]
    result = {
        "mean_candidates": mean(m["size"] for m in members),
        "no_candidates": sum(not m["size"] for m in members),
        "no_wanted": sum(not m["wanted_found"] for m in positive),
        "failures": sum(m["failed"] for m in positive),
        "correct_empty": sum(r[arm]["empty"] for r in rows if not r["wanted"]),
    }
    for metric in ("pool_r2", "pool_r1", "ndcg", "r3", "r10", "precision"):
        values = [m[metric] for m in positive if m[metric] is not None]
        result[metric] = mean(values) if values else None
    return result


def summarize(rows: list[dict]) -> dict:
    return {
        "queries": len(rows),
        "positives": sum(bool(r["wanted"]) for r in rows),
        **{arm: group(rows, arm) for arm in ("hybrid", "L", "A")},
    }


def breakdown(corpus: str, split: str, outcomes: dict) -> dict:
    pools = {
        "hybrid": prepared(corpus, 100),
        "L": candidates("L", corpus, split),
        "A": candidates("A", corpus, split),
    }
    by_id = {arm: {o.query.id: o for o in outcomes[arm]} for arm in pools}
    groups = {"type": defaultdict(list), "family": defaultdict(list)}
    rows = []
    for outcome in outcomes["hybrid"]:
        q = outcome.query
        row = {
            "id": q.id,
            "text": q.text,
            "type": q.metadata.type,
            "family": q.metadata.family,
            "wanted": len(outcome.wanted()),
            "relevant": len(q.relevant),
        }
        for arm, inputs in pools.items():
            labels = {p.label for p in inputs[q.id][1]}
            row[arm] = detail(by_id[arm][q.id], labels)
        rows.append(row)
        for key, grouping in groups.items():
            grouping[row[key]].append(row)
    return {
        "all": summarize(rows),
        "queries": rows,
        **{key: {k: summarize(v) for k, v in g.items()} for key, g in groups.items()},
    }
