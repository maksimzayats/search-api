"""Ask Haiku only about the highest-ranked uncertain candidates, reusing stage one."""

import asyncio
import sys
from time import perf_counter

import httpx

from experiments.decision_model.judge import BOOK, Passage
from experiments.decision_model.router_api import client
from experiments.decision_model.router_run import append, records
from experiments.decision_model.tune_api import Job, Meter
from experiments.decision_model.tune_score import Ranking, job_for, prepared
from tests.evals.harness.dataset import Dataset, Query

MIX = Ranking(cutoff=0.10, weight=0.25)


def uncertain(answers: list[dict]) -> list[int]:
    eligible = [
        i for i, a in enumerate(answers) if a["confidence"] < 0.4 and MIX.key(a, i + 1) >= 0
    ]
    return sorted(eligible, key=lambda i: -MIX.key(answers[i], i + 1))[:5]


async def review(
    api: httpx.AsyncClient, meter: Meter, job: Job, query: Query, source: tuple[dict, list[Passage]]
) -> None:
    row, passages = source
    start = perf_counter()
    indexes = uncertain(row["answers"])
    subset = tuple(passages[i] for i in indexes)
    hits = await job.call(api, meter, query, -1, subset) if subset else []
    by_id = {hit["label"]: hit["grade"] for hit in hits}
    for i in indexes:
        row["answers"][i] = {"type": "score", "score": by_id.get(passages[i].label, 0)}
    extra = round((perf_counter() - start) * 1000, 3)
    row.update(reviewed=indexes, hits=hits, extra_ms=extra, latency_ms=row["latency_ms"] + extra)
    append(job.path, row)


async def run(name: str) -> None:
    base = job_for(name)
    job = Job(name + "_cascade", base.fmt, base.alias, base.corpus, base.split)
    job.save_config()
    meter = Meter.load()
    book = Dataset.load_unjudged(root=BOOK, variant=base.corpus)
    selection = prepared(base.corpus, base.fmt.width)
    rows = {r["id"]: r for r in records(base.path)}
    done = {r["id"] for r in records(job.path)}
    pending = iter([q for q in book.queries if q.metadata.split == base.split and q.id not in done])
    async with client() as api:

        async def worker() -> None:
            for q in pending:
                await review(api, meter, job, q, (rows[q.id], selection[q.id][1]))

        await asyncio.gather(*(worker() for _ in range(9)))
    print(name, len(records(job.path)), meter.spent)


if __name__ == "__main__":
    asyncio.run(run(sys.argv[1]))
