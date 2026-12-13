"""Measure ten parallel real-time Haiku batches on the same wide candidates."""

import asyncio
import sys
from dataclasses import dataclass
from itertools import batched, chain
from time import perf_counter

from anthropic import AsyncAnthropic
from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict

from experiments.decision_model.judge import SYSTEM, Passage, request
from experiments.decision_model.measure import cost, send
from experiments.decision_model.refine import LOCAL, subset
from experiments.decision_model.router_run import append, records
from experiments.decision_model.tune_score import prepared
from tests.evals.harness.dataset import Query

LEDGER = LOCAL / "anthropic.jsonl"
INSTRUCTIONS = (
    SYSTEM.split("Use sparse output.")[0]
    + """
Apply the grading instructions to each numbered passage separately. How well does
that passage answer the search query? The ordered levels are:
0. Noise or unlisted under the rules.
1. A fair related result.
2. What the advisor came for.
For each passage return one number in [0,2], the expected grade (probability of
grade 1 plus twice the probability of grade 2). Use fractional scores for uncertainty.
Return exactly ten scores in passage order, including zeros.
"""
)


class Scores(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scores: list[float]


def parse_scores(text: str) -> list[dict]:
    scores = Scores.model_validate_json(text, strict=True).scores
    if len(scores) != 10 or not all(0 <= s <= 2 for s in scores):
        raise ValueError(len(scores))
    return [{"type": "score", "score": s} for s in scores]


@dataclass
class Runner:
    client: AsyncAnthropic
    tag: str
    spent: float
    pending: int = 0

    async def grade(self, query: Query, index: int, group: tuple[Passage, ...]) -> list[dict]:
        params = request(group, query.text, "low")
        params["messages"][0]["content"][0].pop("cache_control")
        params["system"] = INSTRUCTIONS
        params["output_config"]["format"]["schema"] = Scores.model_json_schema()
        for attempt in range(1, 4):
            # Upper allowance for this batch, including 4,096 generated tokens.
            if self.spent + (self.pending + 1) * 0.006 >= 5:
                raise RuntimeError(self.spent)
            self.pending += 1
            start = perf_counter()
            message = await send(self.client, f"{self.tag}/{query.id}", params)
            usage = message.usage.model_dump()
            usd = cost(usage)
            self.pending -= 1
            self.spent += usd
            row = {
                "query": query.id,
                "batch": index,
                "run": self.tag,
                "attempt": attempt,
                "stop": message.stop_reason,
                "cost": usd,
                "usage": usage,
                "ms": round((perf_counter() - start) * 1000, 3),
            }
            if message.stop_reason == "end_turn":
                try:
                    answers = parse_scores(
                        "".join(b.text for b in message.content if b.type == "text")
                    )
                except ValueError:
                    row["error"] = "schema"
                else:
                    append(LEDGER, row)
                    return answers
            append(LEDGER, row)
        raise RuntimeError(query.id)

    async def measure(self, query: Query, selection: tuple) -> None:
        retrieval, passages = selection
        start = perf_counter()
        replies = await asyncio.gather(
            *(self.grade(query, i, g) for i, g in enumerate(batched(passages, 10, strict=True)))
        )
        latency = round(retrieval + (perf_counter() - start) * 1000, 3)
        append(
            LOCAL / f"{self.tag}.jsonl",
            {"id": query.id, "latency_ms": latency, "answers": list(chain.from_iterable(replies))},
        )
        print(self.tag, query.id, latency, round(self.spent, 6))


async def run(api: AsyncAnthropic, corpus: str, split: str) -> None:
    runner = Runner(api, f"{corpus}_{split}_haiku", sum(r["cost"] for r in records(LEDGER)))
    done = {r["id"] for r in records(LOCAL / f"{runner.tag}.jsonl")}
    tasks = iter([q for q in subset(corpus, split) if q.id not in done])
    selection = prepared(corpus, 100)

    async def worker() -> None:
        for q in tasks:
            await runner.measure(q, selection[q.id])

    await asyncio.gather(*(worker() for _ in range(5)))


async def main() -> None:
    async with AsyncAnthropic(
        api_key=dotenv_values(".env")["ANTHROPIC_API_KEY"], max_retries=6
    ) as api:
        for arg in sys.argv[1:]:
            corpus, split = arg.split(":")
            await run(api, corpus, split)


if __name__ == "__main__":
    asyncio.run(main())
