"""Export OpenRouter runs and measure top-ten coverage against both review pools."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime
from math import ceil
from pathlib import Path

from experiments.decision_model.export import result
from experiments.decision_model.extended import extended_queries
from experiments.decision_model.judge import BOOK, ROOT
from experiments.decision_model.measure import inputs
from experiments.decision_model.router_run import LEDGER, MODELS, WORK, Job, records
from tests.evals.harness.dataset import Dataset
from tests.evals.harness.metrics import MetricsRow, score
from tests.evals.harness.run import Revision, Run

OUTPUT = ROOT / "runs/openrouter"


def write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")


def verify_requests(book: Dataset, job: Job, rows: list[dict]) -> None:
    prepared = inputs(book, job.arm)
    for row in rows:
        _, passages = prepared[row["id"]]
        offered = {(p.label, p.chunk) for p in passages}
        assert all((hit["label"], hit["chunk"]) in offered for hit in row["hits"])
        assert len({hit["label"] for hit in row["hits"]}) == len(row["hits"]) <= 10
        attempts = defaultdict(list)
        for call in row["requests"]:
            attempts[call["batch"]].append(call["attempt"])
            if "error" not in call:
                assert call["provider"]
                assert call["served"]
                assert call["cost"] is not None
        assert set(attempts) == set(range(ceil(len(passages) / job.batch_size)))
        assert all(seq == list(range(1, len(seq) + 1)) for seq in attempts.values())


def export(job: Job, calls: list[dict], revision: Revision) -> None:
    book = Dataset.load_unjudged(root=BOOK, variant=job.variant)
    rows = sorted(records(WORK / f"{job.name}.jsonl"), key=lambda row: row["id"])
    assert [row["id"] for row in rows] == sorted(q.id for q in book.queries)
    # Inherit the original arm's retrieval metadata only. Replace all results and model fields.
    header = Run.model_validate_json(
        (ROOT / "runs" / f"{job.variant}__{job.arm}.json").read_bytes()
    )
    run = header.model_copy(
        update={
            **revision.model_dump(),
            "ran_on": datetime.now(UTC).date().isoformat(),
            "reranker_model": MODELS[job.alias],
            "queries": [result(row) for row in rows],
        }
    )
    artifact = run.model_dump(mode="json")
    artifact["decision_model"] = {
        "arm": job.arm,
        "prompt": job.style,
        "batch_size": job.batch_size,
        "endpoint": job.endpoint,
        "model": MODELS[job.alias],
    }
    receipts = defaultdict(list)
    for call in calls:
        receipts[call["query"]].append({k: v for k, v in call.items() if k not in {"run", "query"}})
    for query, row in zip(artifact["queries"], rows, strict=True):
        details = receipts[query["id"]]
        assert details
        query["requests"] = details
        query["usage"] = {"calls": len(details), "usd": sum(r.get("cost") or 0 for r in details)}
        for hit, decision in zip(query["hits"], row["hits"], strict=True):
            hit.update(decision)
    path = OUTPUT / f"{job.name}.json"
    verify_requests(book, job, artifact["queries"])
    write(path, artifact)
    assert Run.model_validate_json(path.read_bytes()) == run


def covered_pairs() -> set[tuple[str, str]]:
    return {
        (row["query_id"], label)
        for path in (BOOK / "annotations/pool.jsonl", ROOT / "extra_pool.jsonl")
        for row in records(path)
        for label in row["candidates"]
    }


def metrics(path: Path, split: str) -> None:
    run = Run.model_validate_json(path.read_bytes())
    book = Dataset.load(root=BOOK, variant=run.corpus_variant)
    queries = extended_queries([q for q in book.queries if q.metadata.split == split])
    ids = {q.id for q in queries}
    results = [r for r in run.queries if r.id in ids]
    outcomes = score(queries=queries, results=results)
    positives = [o for o in outcomes if o.query.relevant]
    neg = [o for o in outcomes if not o.query.relevant]
    m = MetricsRow.of_positive(group=path.stem, outcomes=positives)
    covered = covered_pairs()
    pairs = {(r.id, label) for r in results for label in r.labels()[:10]}
    all_pairs = {(r.id, label) for r in run.queries for label in r.labels()[:10]}
    usage = [r["usage"]["usd"] for r in json.loads(path.read_bytes())["queries"] if r["id"] in ids]
    print(
        f"| {path.stem} | {m.ndcg:.3f} | {m.recall[3]:.3f} | {m.recall[10]:.3f} | "
        f"{m.failures}/{m.queries} | {m.precision:.3f} | "
        f"{sum(not o.hits for o in neg)}/{len(neg)} | "
        f"{m.p50_ms:.0f} | {m.p95_ms:.0f} | {1000 * sum(usage) / len(usage):.2f} | "
        f"{len(pairs & covered) / len(pairs):.1%} | {len(pairs - covered)}/{len(pairs)} | "
        f"{len(all_pairs - covered)}/{len(all_pairs)} |"
    )


def stats(calls: list[dict]) -> dict:
    return {
        "attempts": len(calls),
        "retries": sum(r["attempt"] > 1 for r in calls),
        "errors": dict(Counter(r["error"] for r in calls if "error" in r)),
        "status": dict(Counter(str(r.get("status")) for r in calls)),
        "exhausted": sum("error" in r and r["attempt"] == 3 for r in calls),
        "providers": dict(Counter(r["provider"] for r in calls if r.get("provider"))),
        "served": dict(Counter(r["served"] for r in calls if r.get("served"))),
        "usd": sum(r.get("cost") or 0 for r in calls),
    }


def save() -> None:
    OUTPUT.mkdir(exist_ok=True)
    revision = Revision.current()
    groups = defaultdict(list)
    for row in records(LEDGER):
        groups[row["run"]].append(row)
    probes = records(WORK / "probes.jsonl")
    report = {"probes": probes, "runs": {}}
    for name, calls in groups.items():
        variant, definition = name.split("__")
        arm, alias, style = definition.split("_")
        job = Job(alias, variant, arm, style, "all")
        report["runs"][name] = stats(calls)
        if alias == "luna" or style == "default":
            report.setdefault("aborted_dev", {})[name] = calls
        else:
            export(job, calls, revision)
    report["usd"] = sum(row.get("cost") or 0 for row in probes + records(LEDGER))
    (OUTPUT / "usage.json").write_text(json.dumps(report, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--export", action="store_true")
    if parser.parse_args().export:
        save()
    for split in ("test", "dev"):
        print(split)
        for variant in ("clean", "ocr_bad"):
            metrics(ROOT / "runs" / f"{variant}__B.json", split)
            for path in sorted(OUTPUT.glob(f"{variant}__*.json")):
                metrics(path, split)


if __name__ == "__main__":
    main()
