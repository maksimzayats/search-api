"""Export harness runs, candidate coverage, paired comparisons and linear cost scenarios."""

import gzip
import json
import sys
from datetime import UTC, datetime
from math import ceil
from statistics import mean

from experiments.decision_model.decisions_report import control
from experiments.decision_model.lexical import OUT, SETTINGS
from experiments.decision_model.refine import previous, save
from experiments.decision_model.rescore import precision_ceiling
from experiments.decision_model.router_report import covered_pairs, write
from experiments.decision_model.router_run import records
from experiments.decision_model.score import source
from experiments.decision_model.simple import CAP, LEDGER, SELECTION, candidates, trials
from experiments.decision_model.simple_families import breakdown
from experiments.decision_model.simple_score import Results, selection
from experiments.decision_model.tune_score import cells
from tests.evals.harness.metrics import paired_ndcg_p_value
from tests.evals.harness.run import Revision, Run

ARCHIVE = OUT / "responses.json.gz"
SETUPS = [("clean", "dev"), ("clean", "test"), ("ocr_bad", "test")]


def pack() -> None:
    jobs = trials("dev") + trials("test")
    calls = records(LEDGER)
    assert {r["run"] for r in calls} == {j.name for j in jobs}
    assert sum(r["charge"] for r in calls) <= CAP
    rows = {j.name: records(j.path) for j in jobs}
    encoded = json.dumps({"calls": calls, "rows": rows}, separators=(",", ":")).encode()
    ARCHIVE.write_bytes(gzip.compress(encoded, mtime=0))


def collect() -> dict:
    payload = json.loads(gzip.decompress(ARCHIVE.read_bytes()))
    return {
        j.name: Results.checked(j, payload["rows"][j.name], payload["calls"])
        for j in trials("dev") + trials("test")
    }


def harness(trial: Results, rows: list, settings: dict, *, export: bool) -> None:
    job = trial.job
    path = OUT / f"run_{job.name}.json"
    ranked = sorted(rows, key=lambda r: r.id)
    if export:
        template = source(job.corpus, "A" if job.arm == "A" else "B")
        header = Run.model_validate_json(template.read_bytes()).model_dump(mode="json")
        if job.arm == "L":
            frozen = OUT / f"lexical_{job.corpus}_{job.split}.json"
            header.update(
                search_settings=SETTINGS.model_dump(),
                ingest_ms=json.loads(frozen.read_bytes())["ingest"],
            )
        header.update(
            **Revision.current().model_dump(),
            ran_on=datetime.now(UTC).date().isoformat(),
            embedding_model="none",
            reranker_model=settings["model"],
            queries=[r.model_dump(mode="json") for r in ranked],
            decision_model={
                "arm": job.arm,
                "gate": settings[job.arm]["gate"],
                "weight": settings[job.arm]["weight"],
                "batch": settings["batch"],
            },
        )
        write(path, header)
    assert Run.model_validate_json(path.read_bytes()).queries == ranked


def controls(corpus: str, split: str) -> tuple:
    metrics, groups = {}, {}
    for arm in ("default", "B"):
        m, group = control(corpus, split, arm)
        ids = {o.query.id for o in group}
        rows = json.loads(source(corpus, arm).read_bytes())["queries"]
        usage = [r.get("usage", {}) for r in rows if r["id"] in ids]
        m["input"] = sum(r.get(k, 0) for r in usage for k in ("read", "write", "input"))
        m["calls"] = sum(r.get("calls", 0) for r in usage)
        metrics[arm], groups[arm] = m, group
    hybrid = previous("paid", split, corpus)
    m, _, group = hybrid.evaluate(0.20)
    m["input"] = sum(c["input"] or 0 for c in hybrid.calls)
    m["calls"] = len(hybrid.calls)
    metrics["hybrid"], groups["hybrid"] = m, group
    return metrics, groups


def compare(metrics: dict, groups: dict) -> None:
    for arm, m in metrics.items():
        positives = [o for o in groups[arm] if o.query.relevant]
        m["precision_ceiling"] = precision_ceiling(positives, covered_pairs())
        m["empty_positives"] = sum(not o.hits for o in positives)
        for ref in ("default", "hybrid", "B"):
            m[f"p_vs_{ref}"] = paired_ndcg_p_value(before=groups[ref], after=groups[arm])
        n = len(groups[arm])
        print(f"| {arm} | {cells(m, n)} | {m['input'] / n:,.0f} | {m['calls'] / n:.2f} |")


def scenarios(trial: Results) -> dict:
    n = len(trial.rows)
    # Count the original passages before reducing multiple chunks to one record.
    pool = candidates("A", trial.job.corpus, trial.job.split)
    chunks = len(pool[trial.rows[0]["id"]][1])
    assert trial.usage["requests"] - trial.usage["retries"] == n * ceil(chunks / 10)
    avg_ms = mean(r["latency_ms"] for r in trial.rows)
    return {
        str(scale): {
            "passages": chunks * scale,
            "calls": ceil(chunks * scale / 10),
            "input": round(trial.usage["input"] * scale / n),
            "usd": trial.usage["usd"] * scale / n,
            "mean_seconds_at_fixed_parallelism": avg_ms * scale / 1000,
        }
        for scale in (1, 10, 100)
    }


def replay(*, export: bool) -> None:
    if export:
        pack()
    runs = collect()
    settings = json.loads(SELECTION.read_bytes())
    dev = {v.job.arm: v for v in runs.values() if v.job.split == "dev"}
    assert json.loads(json.dumps(selection(dev))) == settings
    jobs = {key: v.usage for key, v in runs.items()}
    total = sum(m["usd"] for m in jobs.values())
    assert total <= CAP
    files = {"usage": {"usd": total, "jobs": jobs}}
    for corpus, split in SETUPS:
        tag = f"{corpus}_{split}"
        print(tag)
        metrics, groups = controls(corpus, split)
        for arm in ("L", "A"):
            trial = runs[f"{arm}_{tag}"]
            m, rows, outcomes = trial.evaluate(settings[arm]["gate"])
            harness(trial, rows, settings, export=export)
            m.update(input=trial.usage["input"], calls=trial.usage["requests"])
            metrics[arm], groups[arm] = m, outcomes
        compare(metrics, groups)
        files[tag] = {
            "metrics": metrics,
            "scenarios": scenarios(runs[f"A_{tag}"]),
            **breakdown(corpus, split, groups),
        }
    for name, contents in files.items():
        path = OUT / f"{name}.json"
        if export:
            save(path, contents)
        assert json.loads(path.read_bytes()) == json.loads(json.dumps(contents))
    print("USD", total)


if __name__ == "__main__":
    replay(export=sys.argv[1:] == ["export"])
