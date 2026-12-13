"""Freeze on dev, export harness runs and replay metrics offline from compressed responses."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from functools import cache
from pathlib import Path

from experiments.decision_model.bakeoff import TUNED, development, finalists
from experiments.decision_model.cascade import MIX
from experiments.decision_model.decision_audit import audit, stats, validate_width
from experiments.decision_model.judge import ROOT
from experiments.decision_model.router_report import OUTPUT, write
from experiments.decision_model.router_run import records
from experiments.decision_model.score import source
from experiments.decision_model.tune_api import ART, LEDGER, MODELS, Format, Job
from experiments.decision_model.tune_score import (
    INITIAL,
    Ranking,
    cells,
    evaluate,
    job_for,
    queries,
    summary,
)
from tests.evals.harness.metrics import QueryOutcome, paired_ndcg_p_value, score
from tests.evals.harness.run import QueryResult, Revision, Run


def variants() -> list[tuple[str, Ranking]]:
    grid = [
        (name, Ranking(weight=w))
        for name in ("ordinal", "rich", "wide", "richwide")
        for w in (0, 0.10, 0.25, 0.50)
    ]
    cuts = [("wide", Ranking(cutoff=c, weight=0.25)) for c in (0.10, 0.15, 0.20, 0.30, 0.35)]
    mix = [("wide", Ranking(cutoff=0.10, weight=w)) for w in (0, 0.10, 0.20, 0.30, 0.40, 0.50)]
    return list(
        dict.fromkeys(INITIAL + grid + cuts + mix + [("ordinal", MIX), ("wide_cascade", MIX)])
    )


def calls_by_job(ledger: list[dict]) -> dict:
    by_name = defaultdict(list)
    for row in ledger:
        by_name[row["run"]].append(row)
    return by_name


def pack() -> None:
    ledger = records(LEDGER)
    items = {}
    for name in calls_by_job(ledger):
        job = job_for(name)
        items[name] = {"job": asdict(job), "rows": records(job.path)}
    payload = {"receipts": ledger, "measurements": items}
    encoded = json.dumps(payload, separators=(",", ":")).encode()
    (ART / "measurements.json.gz").write_bytes(gzip.compress(encoded, mtime=0))


@dataclass
class Archive:
    measurements: dict
    calls: dict

    @classmethod
    def load(cls, *, live: bool) -> Archive:
        if live:
            return cls({}, calls_by_job(records(LEDGER)))
        contents = json.loads(gzip.decompress((ART / "measurements.json.gz").read_bytes()))
        return cls(contents["measurements"], calls_by_job(contents["receipts"]))

    def get(self, name: str) -> tuple[Job, list[dict], list[dict]]:
        if self.measurements:
            saved = self.measurements[name]
            config = saved["job"].copy()
            job = Job(fmt=Format(**config.pop("fmt")), **config)
            rows = saved["rows"]
        else:
            job = job_for(name)
            rows = records(job.path)
        calls = list(self.calls[name])
        if name.endswith("_cascade"):
            calls += self.calls[name.removesuffix("_cascade")]
        return job, rows, calls


def leaders(db: Archive) -> dict:
    scores = {}
    for job in [Job("wide_cascade", TUNED), *development()]:
        saved, rows, calls = db.get(job.name)
        assert saved == job
        if len(rows) == 120:
            m, _, _ = evaluate(job, rows, MIX, calls)
            scores[job.alias] = m["ndcg"]
        else:
            assert any("error" in r for r in calls)
    # Apply the same top-three rule across the expanded dev field.
    top = sorted(scores, key=scores.get, reverse=True)[:3]
    assert len(top) == 3
    return {
        "format": asdict(TUNED),
        "ranking": asdict(MIX),
        "dev_ndcg": scores,
        "finalists": list(dict.fromkeys([*top, "jev"])),
        "limited": sorted(
            j.alias for j in development() if any(c.get("status") == 429 for c in db.calls[j.name])
        ),
        "jev": "cascade, also report its input rankings without extra model calls",
    }


@cache
def control(corpus: str, split: str, arm: str) -> tuple[dict, list[QueryOutcome]]:
    path = OUTPUT / f"{corpus}__B_jev14_rules.json" if arm == "untuned" else source(corpus, arm)
    selected = queries(corpus, split)
    ids = {q.id for q in selected}
    results = [r for r in Run.model_validate_json(path.read_bytes()).queries if r.id in ids]
    outcomes = score(queries=selected, results=results)
    m = summary(outcomes)
    m["usd"] = sum(
        r.get("usage", {}).get("usd", 0)
        for r in json.loads(path.read_bytes())["queries"]
        if r["id"] in ids
    )
    return m, outcomes


def run_file(path: Path, job: Job, ranking: Ranking, results: list[QueryResult]) -> None:
    header = Run.model_validate_json((ROOT / "runs" / f"{job.corpus}__B.json").read_bytes())
    if job.fmt.width == 100:
        header = header.model_copy(
            update={
                "search_settings": header.search_settings.model_copy(
                    update={"retriever_limit": 400, "document_candidate_limit": 100}
                )
            }
        )
    run = header.model_copy(
        update={
            **Revision.current().model_dump(),
            "ran_on": datetime.now(UTC).date().isoformat(),
            "reranker_model": MODELS[job.alias],
            "queries": sorted(results, key=lambda r: r.id),
        }
    )
    payload = run.model_dump(mode="json")
    payload["decision_model"] = {"job": asdict(job), "ranking": asdict(ranking)}
    write(path, payload)
    assert Run.model_validate_json(path.read_bytes()) == run


@dataclass
class Report:
    db: Archive
    export: bool
    scores: dict

    def add(self, name: str, ranking: Ranking, ident: str) -> dict:
        job, rows, calls = self.db.get(name)
        m, results, outcomes = evaluate(job, rows, ranking, calls)
        _, baseline = control(job.corpus, job.split, "default")
        m["paired_p_vs_default"] = paired_ndcg_p_value(before=baseline, after=outcomes)
        self.scores[ident] = {"metrics": m, "name": name, "ranking": asdict(ranking)}
        if self.export:
            run_file(ART / f"{ident}.json", job, ranking, results)
        return m

    def tune(self) -> None:
        previous, _ = control("clean", "dev", "untuned")
        print("| Previous Jev | — | — |", cells(previous, 120), "|")
        for index, (name, ranking) in enumerate(variants(), 1):
            ident = f"tune_{index:02d}_{name}"
            m = self.add(name, ranking, ident)
            gate = ranking.cutoff if ranking.mode == "continuous" else ranking.mode
            print(f"| {index}. {name} | {gate} | {ranking.weight} | {cells(m, 120)} |")

    def bake(self) -> None:
        for name in ["wide", "wide_cascade", *[j.name for j in development()], "dev_flash13"]:
            if name not in self.db.calls:
                continue
            job, rows, calls = self.db.get(name)
            if len(rows) < 120:
                print(
                    "skipped",
                    name,
                    len(rows),
                    Counter((r.get("status"), r.get("error")) for r in calls),
                )
                continue
            m = self.add(
                name, MIX, "bake_" + job.alias + ("_cascade" if name.endswith("_cascade") else "")
            )
            print(f"| {name} | {cells(m, 120)} |")

    def direct_pricing(self) -> None:
        for name, rate in (
            ("dev_pplx", 0.02),
            ("dev_flash13", 0.01),
            ("clean_pplx", 0.02),
            ("ocr_bad_pplx", 0.02),
        ):
            if name not in self.db.calls:
                continue
            _, rows, calls = self.db.get(name)
            if len(rows) not in (115, 120):
                continue
            tokens = sum(c.get("input") or 0 for c in calls) / len(rows)
            print(
                f"{name} {tokens:.2f} input per query at {rate}/M = {tokens * rate / 1000:.5f}/1k"
            )

    def test_job(self, job: Job) -> None:
        names = [job.name]
        if job.alias == "jev":
            names.append(job.name + "_cascade")
        for name in names:
            m = self.add(name, MIX, "test_" + name)
            print(f"| {name} | {cells(m, 115)} |")

    def reference(self, corpus: str, arm: str) -> dict:
        if corpus == "ocr_bad" and arm == "untuned":
            return self.add("ocr_bad_untuned", Ranking("argmax"), "test_ocr_bad_untuned")
        return control(corpus, "test", arm)[0]

    def test(self) -> None:
        for corpus in ("clean", "ocr_bad"):
            for arm in ("default", "B", "untuned"):
                m = self.reference(corpus, arm)
                print(f"| {corpus} {arm} | {cells(m, 115)} |")
            for job in finalists():
                if job.corpus == corpus:
                    self.test_job(job)


def load_measurements(mode: str) -> Archive:
    if mode in ("export", "checkpoint"):
        pack()
    db = Archive.load(live=mode == "dev")
    if mode in ("export", "checkpoint"):
        validate_width(Job("audit", TUNED))
        if mode == "export":
            for corpus in ("clean", "ocr_bad"):
                validate_width(Job("audit", TUNED, "jev", corpus, "test"))
        audit({name: stats(*db.get(name)) for name in db.calls})
    return db


def freeze() -> None:
    selection = leaders(Archive.load(live=True))
    with (ART / "selection.json").open("x") as target:
        json.dump(selection, target, indent=2)
        target.write("\n")
    print(selection)


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "replay"
    ART.mkdir(exist_ok=True)
    if mode == "freeze":
        freeze()
        return
    db = load_measurements(mode)
    report = Report(db, mode in ("export", "checkpoint"), {})
    report.tune()
    report.bake()
    if mode not in ("dev", "checkpoint") and (ART / "selection.json").exists():
        assert leaders(db) == json.loads((ART / "selection.json").read_bytes())
        report.test()
    report.direct_pricing()
    if report.export:
        (ART / "metrics.json").write_text(json.dumps(report.scores, indent=2) + "\n")


if __name__ == "__main__":
    main()
