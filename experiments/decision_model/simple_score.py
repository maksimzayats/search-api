"""Tune only the whole-book inclusion threshold and verify all batch receipts."""

import json
from dataclasses import dataclass

from experiments.decision_model.decision_audit import stats
from experiments.decision_model.refine import GATES
from experiments.decision_model.router_run import records
from experiments.decision_model.simple import LEDGER, SELECTION, Trial, candidates, trials
from experiments.decision_model.tune_api import normalized
from experiments.decision_model.tune_score import Ranking, cells, queries, ranked, summary
from tests.evals.harness.metrics import score


@dataclass
class Results:
    job: Trial
    rows: list[dict]
    usage: dict

    @classmethod
    def checked(cls, job: Trial, rows: list[dict], calls: list[dict]) -> Results:
        pool = candidates(job.arm, job.corpus, job.split)
        assert {q.id for q in queries(job.corpus, job.split)} == {r["id"] for r in rows}
        usage = stats(job, rows, calls)
        collapsed = []
        for row in rows:
            passages = pool[row["id"]][1]
            best = {}
            for passage, answer in zip(passages, row["answers"], strict=True):
                old = best.get(passage.label)
                if old is None or normalized(answer) > normalized(old[1]):
                    best[passage.label] = passage, answer
            if job.arm == "L":
                assert len(best) == len(passages) <= 100
            collapsed.append(
                {
                    **row,
                    "passages": [p for p, _ in best.values()],
                    "answers": [a for _, a in best.values()],
                }
            )
        return cls(job, collapsed, usage)

    def evaluate(self, gate: float) -> tuple:
        qs = queries(self.job.corpus, self.job.split)
        ranking = Ranking(cutoff=gate, weight=0.25 if self.job.arm == "L" else 0)
        results = [ranked(r, r["passages"], ranking) for r in self.rows]
        outcomes = score(queries=qs, results=results)
        m = summary(outcomes)
        m.update(gate=gate, usd=self.usage["usd"])
        return m, results, outcomes


def selection(dev: dict[str, Results]) -> dict:
    curve = [dev["A"].evaluate(g)[0] for g in [0.2, *[v for v in GATES if v != 0.2]]]
    eligible = [m for m in curve if m["precision"] >= 0.72]
    best = max(eligible, key=lambda m: m["ndcg"])
    return {
        "model": "perplexity/pplx-decider-v1.2",
        "batch": 10,
        "L": {"gate": 0.2, "weight": 0.25, "dev": dev["L"].evaluate(0.2)[0]},
        "A": {"gate": best["gate"], "weight": 0, "dev": best},
        "rule": "Highest whole-book clean dev nDCG at precision >= 0.72, prefer 0.20 on ties.",
        "curve": curve,
    }


def freeze() -> None:
    calls = records(LEDGER)
    dev = {job.arm: Results.checked(job, records(job.path), calls) for job in trials("dev")}
    settings = selection(dev)
    for row in settings["curve"]:
        print(row["gate"], cells(row, 120))
    for arm in dev:
        print(arm, settings[arm]["gate"], cells(settings[arm]["dev"], 120))
    with SELECTION.open("x") as handle:
        json.dump(settings, handle, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    freeze()
