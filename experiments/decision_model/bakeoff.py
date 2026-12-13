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
    return [
        Job("dev_" + alias, TUNED, alias) for alias in MODELS if alias not in ("jev", "flash13")
    ]


def finalists() -> list[Job]:
    frozen = json.loads((ART / "selection.json").read_bytes())
    assert frozen["format"] == asdict(TUNED)
    assert frozen["ranking"] == asdict(MIX)
    return [
        Job(f"{corpus}_{alias}", TUNED, alias, corpus, "test")
        for alias in frozen["finalists"]
        for corpus in ("clean", "ocr_bad")
    ]


async def measure_finalists() -> None:
    selected = finalists()
    limited = json.loads((ART / "selection.json").read_bytes())["limited"]
    for job in selected:
        await execute([job], limit=2 if job.alias in limited else 10)
        if len(records(job.path)) != 115:
            raise RuntimeError(job.name)
        if job.alias == "jev":
            await run(job.name)


if __name__ == "__main__":
    split = sys.argv[1]
    assert split in ("dev", "resume", "retry", "paid", "test", "flash13", "control")
    if split in ("resume", "retry"):
        status = 402 if split == "resume" else 429
        interrupted = {r["run"] for r in records(LEDGER) if r.get("status") == status}
        jobs = [job for job in development() if job.name in interrupted]
        asyncio.run(execute(jobs, limit=2 if status == 429 else 10))
    elif split == "control":
        asyncio.run(execute([Job("ocr_bad_untuned", Format(), "jev", "ocr_bad", "test")]))
    elif split == "flash13":
        asyncio.run(execute([Job("dev_flash13", TUNED, "flash13")]))
    elif split == "paid":
        asyncio.run(execute([j for j in development() if j.alias in ("paid", "flash")]))
    elif split == "dev":
        asyncio.run(execute(development()))
    else:
        asyncio.run(measure_finalists())
