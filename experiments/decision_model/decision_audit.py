"""Cross-check frozen rankings, receipt coverage and the separate phase spend."""

import json
from collections import Counter, defaultdict
from math import ceil

from experiments.decision_model.judge import ROOT
from experiments.decision_model.tune_api import ART, Job
from experiments.decision_model.tune_score import prepared, queries


def validate_width(job: Job) -> None:
    original = json.loads((ROOT / f"{job.corpus}_candidates.json").read_bytes())["queries"]
    selection = prepared(job.corpus, job.fmt.width)
    for q in queries(job.corpus, job.split):
        _, passages = selection[q.id]
        expected = original[q.id][1]
        assert [[p.label, p.chunk] for p in passages[: len(expected)]] == expected
        assert len({p.label for p in passages}) == len(passages)
        if job.fmt.width == 100:
            assert len(passages) == 100


def check_rows(job: Job, rows: list[dict], success: list[dict]) -> None:
    eligible = {q.id for q in queries(job.corpus, job.split)}
    ids = {r["id"] for r in rows}
    assert len(ids) == len(rows)
    assert ids <= eligible
    batches = defaultdict(list)
    for c in success:
        assert c["query"] in eligible
        assert c["cost"] is not None
        assert c["provider"]
        assert c["served"]
        batches[c["query"]].append(c["batch"])
    for row in rows:
        count = ceil(len(row["answers"]) / job.fmt.size)
        expected = (
            set(range(count)) if "reviewed" not in row else ({-1} if row["reviewed"] else set())
        )
        assert set(batches[row["id"]]) == expected
        if job.split == "test":
            assert len(batches[row["id"]]) == len(expected)


def stats(job: Job, rows: list[dict], calls: list[dict]) -> dict:
    direct = [c for c in calls if c["run"] == job.name]
    success = [c for c in direct if "error" not in c]
    check_rows(job, rows, success)
    return {
        "complete_queries": len(rows),
        "requests": len(direct),
        "status": dict(Counter(str(c.get("status")) for c in direct)),
        "retries": sum(c["attempt"] > 1 for c in direct),
        "errors": dict(Counter(c["error"] for c in direct if "error" in c)),
        "provider": dict(Counter(c["provider"] for c in success)),
        "model": dict(Counter(c["served"] for c in success)),
        "input": sum(c["input"] or 0 for c in direct),
        "cached": sum(c["cached"] or 0 for c in direct),
        "cache_reported": sum(c["cached"] is not None for c in direct),
        "usd": sum(c["cost"] or 0 for c in direct),
    }


def audit(usage: dict) -> None:
    total = sum(v["usd"] for v in usage.values())
    assert total <= 12
    (ART / "usage.json").write_text(json.dumps({"usd": total, "jobs": usage}, indent=2) + "\n")
