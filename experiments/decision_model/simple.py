"""Run frozen paid Decisions on the lexical pool and the unfiltered book."""

import asyncio
import json
import sys
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import httpx

from experiments.decision_model.judge import BOOK, ROOT, Passage, passages
from experiments.decision_model.lexical import OUT
from experiments.decision_model.measure import inputs
from experiments.decision_model.router_api import client
from experiments.decision_model.router_run import append, records
from experiments.decision_model.tune_api import Format, Job, Meter, check_errors
from tests.evals.harness.dataset import Dataset, Query

LOCAL = ROOT / "local/simple"
LEDGER = LOCAL / "receipts.jsonl"
SELECTION = OUT / "selection.json"
CAP = 2.49


@cache
def candidates(arm: str, corpus: str, split: str) -> dict:
    book = Dataset.load_unjudged(root=BOOK, variant=corpus)
    if arm == "A":
        return inputs(book, "A")
    assert arm == "L"
    pool = passages(book, summaries=True)
    frozen = json.loads((OUT / f"lexical_{corpus}_{split}.json").read_bytes())["queries"]
    return {
        qid: (ms, [pool[label][chunk] for label, chunk in pairs])
        for qid, (ms, pairs) in frozen.items()
    }


@dataclass
class Trial(Job):
    arm: str = "L"
    completed: dict = field(default_factory=dict)

    @property
    def path(self) -> Path:
        return LOCAL / f"{self.name}.jsonl"

    @property
    def checkpoint(self) -> Path:
        return LOCAL / f"{self.name}_batches.jsonl"

    async def call(
        self,
        api: httpx.AsyncClient,
        meter: Meter,
        query: Query,
        index: int,
        batch: tuple[Passage, ...],
    ) -> list[dict]:
        if (query.id, index) in self.completed:
            return self.completed[query.id, index]
        answers = await super().call(api, meter, query, index, batch)
        append(self.checkpoint, {"id": query.id, "batch": index, "answers": answers})
        return answers

    async def measure(self, api: httpx.AsyncClient, meter: Meter) -> None:
        self.completed = {(r["id"], r["batch"]): r["answers"] for r in records(self.checkpoint)}
        done = {r["id"] for r in records(self.path)}
        pool = candidates(self.arm, self.corpus, self.split)
        book = Dataset.load_unjudged(root=BOOK, variant=self.corpus)
        selected = [q for q in book.queries if q.metadata.split == self.split]
        pending = iter(q for q in selected if q.id not in done)
        stop = asyncio.Event()

        async def worker() -> None:
            for q in pending:
                if stop.is_set():
                    return
                try:
                    await self.collect(api, meter, q, pool[q.id])
                except Exception:
                    stop.set()
                    raise
                print(self.name, q.id, round(meter.spent, 6))

        workers = 2 if self.arm == "A" else 9
        tasks = await asyncio.gather(*(worker() for _ in range(workers)), return_exceptions=True)
        check_errors(tasks)
        assert len(records(self.path)) == len(selected)


def trials(split: str) -> list[Trial]:
    corpora = ["clean"] if split == "dev" else ["clean", "ocr_bad"]
    return [
        Trial(f"{arm}_{c}_{split}", Format(kind="score", width=100), "paid", c, split, arm)
        for arm in ("L", "A")
        for c in corpora
    ]


async def main(split: str) -> None:
    assert split in ("dev", "test")
    if split == "test":
        assert SELECTION.exists()
    LOCAL.mkdir(exist_ok=True, parents=True)
    spent = sum(r["charge"] for r in records(LEDGER))
    async with client() as api:
        account = (await api.get("v1/credits")).raise_for_status().json()["data"]
        available = account["total_credits"] - account["total_usage"]
        # Reserve 100k input tokens per outstanding ten-passage batch at $0.02/M.
        meter = Meter(
            spent, ledger=LEDGER, cap=min(CAP, spent + available - 0.25), reservation=0.002
        )
        for job in trials(split):
            await job.measure(api, meter)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
