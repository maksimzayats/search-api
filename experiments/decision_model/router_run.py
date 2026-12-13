"""Run one or more OpenRouter jobs sequentially, with parallel queries within each job."""

import asyncio
import json
import sys
from dataclasses import dataclass
from itertools import batched
from pathlib import Path
from time import perf_counter

import httpx

from experiments.decision_model.judge import BOOK, ROOT, Decisions, Match, Passage
from experiments.decision_model.measure import inputs, map_matches, rank
from experiments.decision_model.router_api import CHAT, DECISIONS, MODELS, chat, client, decisions
from tests.evals.harness.dataset import Dataset, Query

WORK = ROOT / "local/router"
LEDGER = WORK / "calls.jsonl"
LIMIT = 15
# Upper allowance for one in-flight request including 4,096 output and short-context prices.
RESERVE = 0.02
ATTEMPTS = 3


def records(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def append(path: Path, row: dict) -> None:
    with path.open("a") as output:
        output.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


@dataclass(frozen=True)
class Job:
    alias: str
    variant: str
    arm: str
    style: str
    split: str

    @property
    def name(self) -> str:
        return f"{self.variant}__{self.arm}_{self.alias}_{self.style}"

    @property
    def batch_size(self) -> int:
        return 30 if self.arm == "A" else 10

    @property
    def endpoint(self) -> str:
        return DECISIONS if self.alias.startswith("jev") else CHAT

    def payload(self, batch: tuple[Passage, ...], query: Query) -> dict:
        build = decisions if self.endpoint == DECISIONS else chat
        return build(MODELS[self.alias], batch, query.text, neutral=self.style == "neutral")


def jev_matches(body: dict, size: int) -> list[Match]:
    answers = body["answers"]
    if len(answers) != size:
        raise ValueError(len(answers))
    found = []
    for index in range(1, size + 1):
        answer = answers[f"passage_{index}"]
        if answer["type"] != "choice" or answer["choice"] not in ("0", "1", "2"):
            raise ValueError(index)
        grade = int(answer["choice"])
        if grade:
            found.append(
                Match(
                    number=index,
                    grade=grade,
                    confidence=answer["confidence"],
                    answers_query=grade == 2,
                    evidence="",
                )
            )
    return found


def decode(body: dict, batch: tuple[Passage, ...], job: Job) -> list[dict]:
    if job.endpoint == DECISIONS:
        matches = jev_matches(body, len(batch))
    else:
        choice = body["choices"][0]
        if choice["finish_reason"] != "stop":
            raise ValueError(choice["finish_reason"])
        matches = Decisions.model_validate_json(choice["message"]["content"], strict=True).matches
    return map_matches(matches, batch)


async def send(api: httpx.AsyncClient, job: Job, payload: dict, receipt: dict) -> dict:
    start = perf_counter()
    try:
        response = await api.post(job.endpoint, json=payload)
        receipt["status"] = response.status_code
        body = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        receipt["error"] = type(exc).__name__
        return {}
    finally:
        receipt["ms"] = round((perf_counter() - start) * 1000, 3)
    usage = body.get("usage") or {}
    receipt.update(
        provider=body.get("provider"),
        served=body.get("model"),
        cost=usage.get("cost"),
        input=usage.get("input_tokens", usage.get("prompt_tokens")),
        output=usage.get("output_tokens", usage.get("completion_tokens")),
    )
    if response.status_code != 200 or "error" in body:
        receipt["error"] = "api"
    return body


@dataclass
class Budget:
    spent: float
    pending: int = 0

    @classmethod
    def load(cls) -> Budget:
        rows = records(WORK / "probes.jsonl") + records(LEDGER)
        return cls(sum(cls.charge(row) for row in rows))

    @staticmethod
    def charge(row: dict) -> float:
        if row.get("cost") is not None:
            return row["cost"]
        return 0 if row.get("status") in (400, 404, 429) else RESERVE

    def reserve(self) -> None:
        if self.spent + (self.pending + 1) * RESERVE > LIMIT:
            raise RuntimeError(LIMIT)
        self.pending += 1

    def settle(self, row: dict) -> None:
        self.spent += self.charge(row)
        self.pending -= 1
        append(LEDGER, row)


async def backoff(receipt: dict, attempt: int) -> None:
    if receipt.get("status") == 429:
        print("429", receipt["run"], receipt["query"], attempt, flush=True)
        if attempt + 1 == ATTEMPTS:
            raise RuntimeError(429)
        await asyncio.sleep(35)
    elif attempt + 1 < ATTEMPTS:
        await asyncio.sleep(0.5 * 2**attempt)


@dataclass
class Runner:
    api: httpx.AsyncClient
    budget: Budget
    job: Job

    async def classify(self, query: Query, index: int, batch: tuple[Passage, ...]) -> list[dict]:
        payload = self.job.payload(batch, query)
        for attempt in range(ATTEMPTS):
            receipt = {
                "run": self.job.name,
                "query": query.id,
                "batch": index,
                "attempt": attempt + 1,
            }
            self.budget.reserve()
            body = await send(self.api, self.job, payload, receipt)
            hits = []
            if "error" not in receipt:
                try:
                    hits = decode(body, batch, self.job)
                except (ValueError, KeyError, TypeError, IndexError) as exc:
                    receipt["error"] = "schema"
                    receipt["detail"] = type(exc).__name__
            self.budget.settle(receipt)
            if "error" not in receipt:
                return hits
            await backoff(receipt, attempt)
        return []

    async def measure(
        self, query: Query, prepared: tuple[float, list[Passage]], output: Path
    ) -> None:
        ms, passages = prepared
        start = perf_counter()
        batches = batched(passages, self.job.batch_size, strict=False)
        replies = await asyncio.gather(
            *(self.classify(query, i, batch) for i, batch in enumerate(batches))
        )
        hits = rank([hit for reply in replies for hit in reply], passages)
        elapsed = round(ms + 1000 * (perf_counter() - start), 3)
        append(output, {"id": query.id, "latency_ms": elapsed, "hits": hits})
        print(self.job.name, query.id, elapsed, len(hits), round(self.budget.spent, 5))

    async def run(self) -> None:
        book = Dataset.load_unjudged(root=BOOK, variant=self.job.variant)
        output = WORK / f"{self.job.name}.jsonl"
        done = {row["id"] for row in records(output)}
        pending = iter(
            [q for q in book.queries if q.metadata.split == self.job.split and q.id not in done]
        )
        prepared = inputs(book, self.job.arm)

        async def worker() -> None:
            for query in pending:
                await self.measure(query, prepared[query.id], output)

        width = 5 if self.job.arm == "A" else 10
        await asyncio.gather(*(worker() for _ in range(width)))


async def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    budget = Budget.load()
    async with client() as api:
        for spec in sys.argv[1:]:
            job = Job(*spec.split(":"))
            await Runner(api, budget, job).run()


if __name__ == "__main__":
    asyncio.run(main())
