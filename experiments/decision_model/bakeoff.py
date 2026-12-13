"""Apply a common format to the catalog on dev, then run only frozen finalists on test."""

import asyncio
import json
import sys
from dataclasses import asdict

from experiments.decision_model.cascade import MIX, run
from experiments.decision_model.router_run import records
from experiments.decision_model.tune_api import ART, LEDGER, MODELS, Format, Job, execute

TUNED = Format(kind="score", width=100)


def development() -> list[Job]:
    return [Job("dev_" + alias, TUNED, alias) for alias in MODELS if alias != "jev"]


def finalists() -> list[Job]:
    frozen = json.loads((ART / "selection.json").read_bytes())
    assert frozen["format"] == asdict(TUNED)
    assert frozen["ranking"] == asdict(MIX)
    return [
        Job(f"{corpus}_{alias}", TUNED, alias, corpus, "test")
        for alias in frozen["finalists"]
        for corpus in ("clean", "ocr_bad")
    ]


if __name__ == "__main__":
    split = sys.argv[1]
    assert split in ("dev", "resume", "test")
    if split == "resume":
        interrupted = {r["run"] for r in records(LEDGER) if r.get("status") == 402}
        asyncio.run(execute([job for job in development() if job.name in interrupted]))
    elif split == "dev":
        asyncio.run(execute(development()))
    else:
        jobs = finalists()
        asyncio.run(execute(jobs))
        for job in jobs:
            if job.alias == "jev":
                asyncio.run(run(job.name))
