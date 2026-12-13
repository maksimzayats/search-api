"""Select a prompt on tune only, audit receipts, and replay the frozen comparisons."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from experiments.decision_model.decisions_report import control
from experiments.decision_model.haiku_wide import LEDGER as ANTHROPIC
from experiments.decision_model.judge import MODEL, ROOT
from experiments.decision_model.prompt_trial import LEDGER, TRIALS
from experiments.decision_model.refine import (
    LOCAL,
    OUT,
    Sample,
    archive,
    curve,
    previous,
    save,
    split_dev,
    subset,
)
from experiments.decision_model.rescore import precision_ceiling
from experiments.decision_model.router_report import covered_pairs, write
from experiments.decision_model.router_run import records
from experiments.decision_model.tune_api import MODELS
from experiments.decision_model.tune_score import cells
from tests.evals.harness.metrics import paired_ndcg_p_value
from tests.evals.harness.run import QueryResult, Revision, Run


@dataclass
class Responses:
    rows: dict
    calls: dict

    @classmethod
    def read(cls, *, live: bool = False) -> Responses:
        if live:
            return cls({}, by_job(records(LEDGER) + records(ANTHROPIC)))
        data = json.loads(gzip.decompress((OUT / "responses.json.gz").read_bytes()))
        return cls(data["rows"], by_job(data["calls"]))

    def sample(self, corpus: str, split: str, style: str) -> Sample:
        tag = f"{corpus}_{split}_{style}"
        rows = self.rows[tag] if self.rows else records(LOCAL / f"{tag}.jsonl")
        return Sample(corpus, split, rows, self.calls[tag])


def by_job(ledger: list[dict]) -> dict:
    calls = defaultdict(list)
    for row in ledger:
        calls[row["run"]].append(row)
    return calls


def compare_prompts(split: str, styles: list[str], db: Responses) -> dict:
    reference = previous("paid", split)
    metrics, _, baseline = reference.evaluate(0.2)
    results = {"original": metrics}
    for style in styles:
        m, _, outcomes = db.sample("clean", split, style).evaluate(0.2)
        m["paired_p"] = paired_ndcg_p_value(before=baseline, after=outcomes)
        results[style] = m
    for style, m in results.items():
        print(f"| {split} {style} | {cells(m, m['count'])} |")
    return results


def pick(tune: dict) -> str:
    def key(style: str) -> tuple:
        m = tune[style]
        return m["empty"], m["precision"] >= 0.72, m["ndcg"]

    return max(TRIALS, key=key)


def choose() -> None:
    tune = compare_prompts("fit", list(TRIALS), Responses.read(live=True))
    style = pick(tune)
    print(style)
    with (OUT / "winner.json").open("x") as target:
        json.dump({"style": style, "tune": tune}, target, indent=2)
        target.write("\n")


def check_holdout(db: Responses) -> dict:
    style = json.loads((OUT / "winner.json").read_bytes())["style"]
    return compare_prompts("holdout", list(dict.fromkeys([style, "neutral"])), db)


def check_haiku(db: Responses) -> None:
    data = db.sample("clean", "dev", "haiku")
    for gate in (0.1, 0.2):
        for width in (30, 100):
            m, _, _ = data.evaluate(gate, width)
            print("Haiku", gate, width, cells(m, m["count"]))


def validate_rows(tag: str, rows: list[dict], calls: list[dict]) -> None:
    corpus, split, _ = tag.rsplit("_", 2)
    query_ids = {q.id for q in subset(corpus, split)}
    assert {r["id"] for r in rows} == query_ids
    assert len(rows) == len(query_ids)
    assert all(len(r["answers"]) == 100 for r in rows)
    successful = Counter(
        (r["query"], r["batch"])
        for r in calls
        if "error" not in r and r.get("stop", "end_turn") == "end_turn"
    )
    assert successful == Counter((qid, batch) for qid in query_ids for batch in range(10))


def pack() -> None:
    groups = records(LEDGER)
    messages = records(ANTHROPIC)
    ledger = groups + messages
    cooldowns = Counter(
        line.split("/", 1)[0]
        for path in LOCAL.glob("haiku-*.log")
        for line in path.read_text().splitlines()
        if "429 after SDK retries" in line
    )
    rows = {}
    for name, calls in by_job(ledger).items():
        rows[name] = records(LOCAL / f"{name}.jsonl")
        validate_rows(name, rows[name], calls)
    spending = {
        "openrouter": sum(r["cost"] or 0 for r in groups),
        "anthropic": sum(r["cost"] for r in messages),
        "jobs": {
            name: {
                "usd": sum(r["cost"] or 0 for r in calls),
                "attempts": len(calls),
                "application_retries": sum(r["attempt"] > 1 for r in calls),
                "schema_failures": sum(r.get("error", "").startswith("schema") for r in calls),
                "logged_sdk_cooldowns": cooldowns[name],
            }
            for name, calls in by_job(ledger).items()
        },
    }
    assert spending["openrouter"] < 3.5
    assert spending["anthropic"] <= 5
    save(OUT / "usage.json", spending)
    encoded = json.dumps({"rows": rows, "calls": ledger}, separators=(",", ":")).encode()
    (OUT / "responses.json.gz").write_bytes(gzip.compress(encoded, mtime=0))


def export_run(
    path: Path, model: str, corpus: str, results: list[QueryResult], definition: dict
) -> None:
    template = ROOT / "runs/decisions" / f"test_{corpus}_paid.json"
    header = Run.model_validate_json(template.read_bytes())
    run = header.model_copy(
        update={
            **Revision.current().model_dump(),
            "ran_on": datetime.now(UTC).date().isoformat(),
            "reranker_model": model,
            "queries": sorted(results, key=lambda r: r.id),
        }
    )
    payload = run.model_dump(mode="json")
    payload["decision_model"] = definition
    write(path, payload)
    assert Run.model_validate_json(path.read_bytes()) == run


@dataclass
class Scoring:
    db: Responses
    export: bool
    scores: dict

    def measure(self, sample: Sample, style: str, gate: float, width: int = 100) -> tuple:
        m, results, outcomes = sample.evaluate(gate, width)
        key = f"{sample.corpus}_{sample.split}_{style}_{gate:.3f}_{width}"
        model = MODEL if style == "haiku" else MODELS["pplx" if style == "pplx" else "paid"]
        pos = [o for o in outcomes if o.query.relevant]
        m["empty_positives"] = sum(not o.hits for o in pos)
        m["precision_ceiling"] = precision_ceiling(pos, covered_pairs())
        if sample.split in ("dev", "test"):
            _, base = control(sample.corpus, sample.split, "default")
            _, original = control(sample.corpus, sample.split, "B")
            m["p_vs_default"] = paired_ndcg_p_value(before=base, after=outcomes)
            m["p_vs_original_haiku"] = paired_ndcg_p_value(before=original, after=outcomes)
        if width == 30:
            for k in ("p50_ms", "p95_ms", "usd"):
                m[k] = None
            results = [r.model_copy(update={"latency_ms": 0.0}) for r in results]
        m = self.scores.setdefault(key, m)
        if self.export:
            definition = {
                "style": style,
                "weight": 0.25,
                "gate": gate,
                "width": width,
                "batch_size": 10,
                "prefix_only": width == 30,
            }
            export_run(OUT / f"run_{key}.json", model, sample.corpus, results, definition)
        return m, outcomes

    def prompt_checks(self) -> None:
        tune = compare_prompts("fit", list(TRIALS), self.db)
        assert pick(tune) == json.loads((OUT / "winner.json").read_bytes())["style"]
        for split, group in (("fit", tune), ("holdout", check_holdout(self.db))):
            for style, metrics in group.items():
                trial = (
                    previous("paid", split)
                    if style == "original"
                    else self.db.sample("clean", split, style)
                )
                m, _ = self.measure(trial, style, 0.2)
                assert metrics["ndcg"] == m["ndcg"]
                m.update(metrics)

    def wide(self, corpus: str, split: str, gate: float) -> dict:
        outcomes = {}
        for style in ("haiku", "paid"):
            trial = (
                previous("paid", split, corpus)
                if style == "paid"
                else self.db.sample(corpus, split, "haiku")
            )
            for width in (30, 100):
                m, group = self.measure(trial, style, gate, width)
                outcomes[style, width] = group
                print(
                    f"{corpus} {split} {style} {gate} {width}",
                    round(m["ndcg"], 5),
                    round(m["precision"], 4),
                    m["failures"],
                )
            m["p_width"] = paired_ndcg_p_value(before=outcomes[style, 30], after=group)
        m["p_vs_haiku100"] = paired_ndcg_p_value(before=outcomes["haiku", 100], after=group)
        return outcomes

    def test(self, corpus: str, selection: dict) -> None:
        for arm in ("default", "B"):
            metrics, _ = control(corpus, "test", arm)
            print(f"| {corpus} {arm} | {cells(metrics, 115)} |")
        self.wide(corpus, "test", 0.1)
        comparison = self.wide(corpus, "test", 0.2)
        original = comparison["paid", 100]
        print(
            f"| {corpus} Haiku 100 |",
            cells(self.scores[f"{corpus}_test_haiku_0.200_100"], 115),
            "|",
        )
        for alias in ("paid", "pplx"):
            trial = previous(alias, "test", corpus)
            _, old = self.measure(trial, alias, 0.10)
            for gate in selection[alias]:
                m, group = self.measure(trial, alias, gate)
                m["p_vs_old_gate"] = paired_ndcg_p_value(before=old, after=group)
                print(f"| {corpus} {alias} {gate} | {cells(m, 115)} |")
        style = json.loads((OUT / "winner.json").read_bytes())["style"]
        m, group = self.measure(self.db.sample(corpus, "test", style), style, 0.2)
        m["paired_p"] = paired_ndcg_p_value(before=original, after=group)
        print(f"| {corpus} {style} | {cells(m, 115)} |")
        job, rows, calls = archive().get(corpus + "_jev_cascade")
        m, _, _ = Sample(corpus, job.split, rows, calls).evaluate(0.1)
        print(f"| {corpus} Jev cascade | {cells(m, 115)} |")


def verify_selection(settings: dict) -> None:
    assert split_dev() == json.loads((OUT / "split.json").read_bytes())
    for alias in ("paid", "pplx"):
        sweep = curve(alias)
        assert json.loads(json.dumps(sweep)) == json.loads(
            (OUT / f"{alias}_curve.json").read_bytes()
        )
        eligible = [r for r in sweep if r["precision"] >= 0.72]
        primary = max(eligible, key=lambda r: r["ndcg"])
        secondary = next(r for r in sweep if r["precision"] >= 0.80 and r["empty"] == 8)
        assert [primary["gate"], secondary["gate"]] == settings[alias]


def replay(*, export: bool) -> None:
    if export:
        pack()
    settings = json.loads((OUT / "selection.json").read_bytes())
    verify_selection(settings)
    report = Scoring(Responses.read(), export, {})
    report.prompt_checks()
    for gate in settings["haiku"]:
        report.wide("clean", "dev", gate)
    for corpus in ("clean", "ocr_bad"):
        report.test(corpus, settings)
    if export:
        save(OUT / "metrics.json", report.scores)
    else:
        assert json.loads(json.dumps(report.scores)) == json.loads(
            (OUT / "metrics.json").read_bytes()
        )


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "replay"
    if command == "choose":
        choose()
    elif command == "holdout":
        check_holdout(Responses.read(live=True))
    elif command == "haiku":
        check_haiku(Responses.read(live=True))
    else:
        replay(export=command == "export")
