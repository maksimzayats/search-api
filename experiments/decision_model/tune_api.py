"""Collect typed responses on frozen candidates, retaining probabilities for offline tuning."""

import asyncio
import json
import math
import sys
from dataclasses import asdict, dataclass
from itertools import batched, chain
from pathlib import Path
from time import perf_counter

import httpx

from experiments.decision_model.judge import BOOK, ROOT, Decisions, Passage
from experiments.decision_model.measure import inputs, map_matches
from experiments.decision_model.router_api import CHAT, DECISIONS, chat, client, decisions
from experiments.decision_model.router_run import append, records
from experiments.decision_model.wide import wider_inputs
from tests.evals.harness.dataset import Dataset, Query

LOCAL = ROOT / "local/tune"
ART = ROOT / "runs/decisions"
LEDGER = LOCAL / "usage.jsonl"
MODELS = {
    "jev": "typesafe/jev-1.14",
    "drex": "nace-ai/drex-max-finance",
    "gemini": "google/gemini-decision-1",
    "luna": "openai/gpt-6-luna-decisions",
    "liquid": "liquid/d1.3-ultra",
    "pplx": "perplexity/pplx-decider-v1.3:free",
    "flash13": "perplexity/pplx-decider-flash-v1.3:free",
    "paid": "perplexity/pplx-decider-v1.2",
    "flash": "perplexity/pplx-decider-flash-v1.2",
    "morph": "morph/reflex",
    "solar": "upstage/solar-decide",
    "bison": "baseten/bison-1",
    "clef": "cloudflare/clef-flash",
    "ms": "microsoft/microsoft-decision-1.1",
}
HAIKU = "anthropic/claude-haiku-5.5"
DETAIL = {
    "0": (
        "Noise or a failed constraint, e.g. a profile matching only the name in a document request."
    ),
    "1": "Related help short of the answer, e.g. a water bill when seeking a gas bill.",
    "2": "This record itself answers the request, e.g. a payslip for proof of income.",
}


@dataclass(frozen=True)
class Format:
    kind: str = "choice"
    size: int = 10
    first: bool = False
    detailed: bool = False
    width: int = 30

    def request(self, alias: str, batch: tuple[Passage, ...], query: str) -> dict:
        body = decisions(MODELS[alias], batch, query, neutral=False)
        if self.first and alias != "morph":
            state = body["state"].removesuffix("\nSearch query: " + query)
            body["state"] = "Search query: " + query + "\n" + state
        for index, question in enumerate(body["questions"].values(), 1):
            question["type"] = self.kind
            if self.detailed:
                question["criteria"] = DETAIL
            if self.kind == "score":
                question["criteria"] = list(question["criteria"].values())
            if self.kind == "noul":
                question.pop("criteria")
                question["instructions"] = (
                    f"Does numbered passage {index} itself answer the query (grade 2)?"
                )
        return body


def candidates(book: Dataset, width: int) -> dict:
    if width == 30:
        return inputs(book, "B")
    return wider_inputs(book)


def normalized(answer: dict) -> float:
    if answer["type"] == "noul":
        return answer["noul"]
    if answer["type"] == "score":
        return answer["score"] / 2
    if answer["type"] != "choice" or answer["choice"] not in ("0", "1", "2"):
        msg = "choice"
        raise ValueError(msg)
    p = answer["probabilities"]
    if not math.isclose(sum(p.values()), 1, abs_tol=0.02):
        msg = "probabilities"
        raise ValueError(msg)
    return p.get("1", 0) / 2 + p.get("2", 0)


def decode(body: dict, batch: tuple[Passage, ...], kind: str) -> list[dict]:
    if kind == "haiku":
        reply = body["choices"][0]
        if reply["finish_reason"] != "stop":
            msg = "unfinished"
            raise ValueError(msg)
        matches = Decisions.model_validate_json(reply["message"]["content"]).matches
        return map_matches(matches, batch)
    answers = body["answers"]
    ordered = [answers[f"passage_{i}"] for i in range(1, len(batch) + 1)]
    for answer in ordered:
        if answer["type"] != kind or not 0 <= normalized(answer) <= 1.001:
            msg = "answer"
            raise ValueError(msg)
        answer.pop("legend", None)
    return ordered


@dataclass
class Meter:
    spent: float
    pending: int = 0
    ledger: Path = LEDGER
    cap: float = 12
    reservation: float = 0.01

    @classmethod
    def load(cls) -> Meter:
        # The account ledger confirmed HTTP 402 rejections incurred no charges.
        return cls(sum(r["charge"] for r in records(LEDGER) if r.get("status") != 402))

    async def send(self, api: httpx.AsyncClient, body: dict, row: dict) -> dict:
        if self.spent + (self.pending + 1) * self.reservation > self.cap:
            msg = "budget"
            raise RuntimeError(msg)
        self.pending += 1
        start = perf_counter()
        try:
            resp = await api.post(CHAT if body["model"] == HAIKU else DECISIONS, json=body)
            row["status"] = resp.status_code
            result = resp.json()
        except (httpx.HTTPError, ValueError) as err:
            row["error"] = type(err).__name__
            result = {}
        row["ms"] = round(1000 * (perf_counter() - start), 3)
        usage = result.get("usage") or {}
        details = usage.get("input_tokens_details") or usage.get("prompt_tokens_details") or {}
        row.update(
            provider=result.get("provider"),
            served=result.get("model"),
            cost=usage.get("cost"),
            cached=details.get("cached_tokens"),
            input=usage.get("input_tokens", usage.get("prompt_tokens")),
            output=usage.get("output_tokens", usage.get("completion_tokens")),
        )
        if result.get("error"):
            row["error"] = "api"
        row["charge"] = row["cost"]
        if row["charge"] is None:
            row["charge"] = 0 if row.get("status") in (400, 403, 404, 429) else 0.01
        self.spent += row["charge"]
        self.pending -= 1
        return result


def checked_decode(reply: dict, batch: tuple[Passage, ...], kind: str, row: dict) -> list[dict]:
    if "error" not in row:
        try:
            return decode(reply, batch, kind)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            row["error"] = "schema-" + type(exc).__name__
    return []


def terminal(row: dict, attempt: int, split: str) -> bool:
    if split == "dev" and row.get("status") == 429:
        return True
    return row.get("status") in (400, 401, 402, 403, 404) or attempt == 3


def check_errors(replies: list) -> None:
    for reply in replies:
        if isinstance(reply, Exception):
            raise reply


class UnavailableError(Exception):
    """Stop a bad route before fanning out more questions."""


@dataclass
class Job:
    name: str
    fmt: Format
    alias: str = "jev"
    corpus: str = "clean"
    split: str = "dev"

    @property
    def path(self) -> Path:
        return LOCAL / (self.name + ".jsonl")

    def save_config(self) -> None:
        config = LOCAL / (self.name + ".json")
        if config.exists():
            assert json.loads(config.read_text()) == asdict(self)
        config.write_text(json.dumps(asdict(self)))

    async def call(
        self,
        api: httpx.AsyncClient,
        meter: Meter,
        query: Query,
        index: int,
        batch: tuple[Passage, ...],
    ) -> list[dict]:
        kind = self.fmt.kind
        if index == -1:
            kind = "haiku"
            body = chat(HAIKU, batch, query.text, neutral=False)
            body["reasoning"] = {"effort": "low"}
        else:
            body = self.fmt.request(self.alias, batch, query.text)
        for attempt in (1, 2, 3):
            row = {
                "run": self.name,
                "query": query.id,
                "batch": index,
                "attempt": attempt,
                "model": body["model"],
            }
            reply = await meter.send(api, body, row)
            parsed = checked_decode(reply, batch, kind, row)
            append(meter.ledger, row)
            if "error" not in row:
                return parsed
            if terminal(row, attempt, self.split):
                raise UnavailableError((self.name, row.get("status"), row["error"]))
            await asyncio.sleep({429: 20}.get(row.get("status"), attempt))
        raise AssertionError

    async def collect(
        self,
        api: httpx.AsyncClient,
        meter: Meter,
        query: Query,
        prepared: tuple[float, list[Passage]],
    ) -> None:
        retrieval, passages = prepared
        start = perf_counter()
        batches = batched(passages, self.fmt.size, strict=False)
        replies = await asyncio.gather(
            *(self.call(api, meter, query, i, batch) for i, batch in enumerate(batches)),
            return_exceptions=True,
        )
        check_errors(replies)
        elapsed = round(retrieval + 1000 * (perf_counter() - start), 3)
        append(
            self.path,
            {"id": query.id, "latency_ms": elapsed, "answers": list(chain.from_iterable(replies))},
        )

    async def run(self, api: httpx.AsyncClient, meter: Meter, limit: int) -> None:
        book = Dataset.load_unjudged(root=BOOK, variant=self.corpus)
        prepared = candidates(book, self.fmt.width)
        self.save_config()
        done = {r["id"] for r in records(self.path)}
        pending = iter(
            [q for q in book.queries if q.metadata.split == self.split and q.id not in done]
        )
        if not done:
            first = next(pending)
            await self.collect(api, meter, first, prepared[first.id])
        workers = min(limit, max(1, 90 // math.ceil(self.fmt.width / self.fmt.size)))
        stopped = asyncio.Event()

        async def worker() -> None:
            for query in pending:
                if stopped.is_set():
                    return
                try:
                    await self.collect(api, meter, query, prepared[query.id])
                except Exception:
                    stopped.set()
                    raise

        replies = await asyncio.gather(*(worker() for _ in range(workers)), return_exceptions=True)
        check_errors(replies)


async def execute(jobs: list[Job], *, limit: int = 10) -> None:
    catalog = json.loads((LOCAL / "models.json").read_text())["data"]
    assert set(MODELS.values()) <= {r["id"] for r in catalog}
    meter = Meter.load()
    async with client() as api:
        for job in jobs:
            print("starting", job, round(meter.spent, 4))
            try:
                await job.run(api, meter, limit)
            except UnavailableError as exc:
                print("unavailable", exc)
            print("finished", job.name, len(records(job.path)), round(meter.spent, 4))


if __name__ == "__main__":
    jobs = []
    for spec in sys.argv[1:]:
        name, kind, size, first, detail, width = spec.split(":")
        jobs.append(Job(name, Format(kind, int(size), first == "1", detail == "1", int(width))))
    asyncio.run(execute(jobs))
