"""Time concurrent calls, keep the paid usage ledger, and checkpoint whole queries."""

import asyncio
import json
import sys
from collections import Counter
from itertools import batched
from pathlib import Path
from time import perf_counter

from anthropic import AsyncAnthropic, RateLimitError
from anthropic.types import Message
from dotenv import dotenv_values

from experiments.decision_model.judge import (
    BOOK,
    ROOT,
    Decisions,
    Match,
    Passage,
    passages,
    request,
)
from tests.evals.harness.dataset import Dataset, Query

LOCAL = ROOT / "local"
LEDGER = LOCAL / "calls.jsonl"
PILOT = [1, 2, 5, 14, 27, 52, 75, 88, 99, 111, 138, 153, 169, 187, 221]
SETTINGS = {"A": 30, "B": 10, "single": 1, "medium": 10, "wide": 30}


def cost(usage: dict) -> float:
    return (
        0.10 * usage["input_tokens"]
        + 0.125 * (usage["cache_creation_input_tokens"] or 0)
        + 0.01 * (usage["cache_read_input_tokens"] or 0)
        + 0.50 * usage["output_tokens"]
    ) / 1e6


def spent() -> float:
    probe = LOCAL / "probe.json"
    total = cost(json.loads(probe.read_text())) if probe.exists() else 0
    if LEDGER.exists():
        total += sum(json.loads(line)["usd"] for line in LEDGER.read_text().splitlines())
    return total


def record(message: Message, tag: str) -> dict:
    usage = message.usage.model_dump()
    receipt = {
        "tag": tag,
        "stop": message.stop_reason,
        "usd": cost(usage),
        "input": usage["input_tokens"],
        "output": usage["output_tokens"],
        "read": usage["cache_read_input_tokens"] or 0,
        "write": usage["cache_creation_input_tokens"] or 0,
        "thinking": usage["output_tokens_details"]["thinking_tokens"] or 0,
    }
    with LEDGER.open("a") as ledger:
        ledger.write(json.dumps(receipt) + "\n")
    return receipt


def parse(message: Message, batch: tuple[Passage, ...]) -> list[dict]:
    if message.stop_reason != "end_turn":
        raise ValueError(message.stop_reason)
    body = "".join(block.text for block in message.content if block.type == "text")
    matches = Decisions.model_validate_json(body).matches
    return map_matches(matches, batch)


def map_matches(matches: list[Match], batch: tuple[Passage, ...]) -> list[dict]:
    seen = set()
    hits = []
    for match in matches:
        if not 1 <= match.number <= len(batch) or match.number in seen:
            raise ValueError(match.number)
        seen.add(match.number)
        passage = batch[match.number - 1]
        hits.append(
            dict(label=passage.label, chunk=passage.chunk, **match.model_dump(exclude={"number"}))
        )
    return hits


async def send(client: AsyncAnthropic, tag: str, params: dict) -> Message:
    while True:
        try:
            return await client.messages.create(**params)
        except RateLimitError:
            print(tag, "429 after SDK retries, cooling down")
            await asyncio.sleep(20)


async def judge(
    client: AsyncAnthropic, tag: str, batch: tuple[Passage, ...], query: str, arm: str
) -> tuple[list[dict], Counter]:
    params = request(batch, query, "medium" if arm == "medium" else "low")
    if arm != "A":
        params["messages"][0]["content"][0].pop("cache_control")
    usage = Counter(calls=0)
    for attempt in range(3):
        message = await send(client, tag, params)
        receipt = record(message, tag)
        usage.update({key: num for key, num in receipt.items() if key not in {"stop", "tag"}})
        usage["calls"] += 1
        try:
            return parse(message, batch), usage
        except ValueError as exc:
            print(tag, message.stop_reason, type(exc).__name__, attempt)
            if message.stop_reason == "refusal":
                return [], usage
            if message.stop_reason == "max_tokens":
                params["max_tokens"] = 8192
    raise RuntimeError(tag)


def select(book: Dataset, arm: str, split: str) -> list[Query]:
    queries = [
        q for q in book.queries if q.metadata.split == ("dev" if split == "pilot" else split)
    ]
    if split == "pilot":
        ids = [2, 75, 153, 187, 221] if arm == "single" else PILOT
        return [q for q in queries if int(q.id[-3:]) in ids]
    return queries


def inputs(book: Dataset, arm: str) -> dict:
    records = passages(book, summaries=arm != "A")
    if arm == "A":
        all_passages = [p for group in records.values() for p in group]
        return {q.id: (0, all_passages) for q in book.queries}
    candidates = json.loads((ROOT / f"{book.variant}_candidates.json").read_text())["queries"]
    return {
        qid: (ms, [records[label][chunk] for label, chunk in pairs])
        for qid, (ms, pairs) in candidates.items()
    }


def rank(hits: list[dict], batch: list[Passage]) -> list[dict]:
    by_record = {p.label: None for p in batch}
    for hit in sorted(hits, key=lambda h: (h["grade"], h["confidence"])):
        by_record[hit["label"]] = hit
    return sorted(
        filter(None, by_record.values()), key=lambda h: (h["grade"], h["confidence"]), reverse=True
    )[:10]


async def measure(
    client: AsyncAnthropic,
    arm: str,
    query: Query,
    prepared: tuple[float, list[Passage]],
    path: Path,
) -> None:
    retrieval_ms, batch = prepared
    tag = f"{path.stem}/{query.id}"
    start = perf_counter()
    responses = await asyncio.gather(
        *(
            judge(client, tag, group, query.text, arm)
            for group in batched(batch, SETTINGS[arm], strict=False)
        )
    )
    usage = sum((receipt for _, receipt in responses), Counter())
    hits = rank([hit for matches, _ in responses for hit in matches], batch)
    ms = round(1000 * (perf_counter() - start) + retrieval_ms, 3)
    row = {"id": query.id, "latency_ms": ms, "usage": dict(usage), "hits": hits}
    with path.open("a") as target:
        target.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(tag, ms, len(hits), round(usage["usd"], 6), usage["read"])


async def run(client: AsyncAnthropic, variant: str, arm: str, split: str, width: int) -> None:
    book = Dataset.load_unjudged(root=BOOK, variant=variant)
    prepared = inputs(book, arm)
    path = LOCAL / f"{variant}_{arm}.jsonl"
    done = (
        {json.loads(line)["id"] for line in path.read_text().splitlines()}
        if path.exists()
        else set()
    )
    pending = [q for q in select(book, arm, split) if q.id not in done]
    queue = iter(pending)
    # Reserve for every in-flight query, including retries and unmetered cancellations.
    calls = max(
        (len(list(batched(group, SETTINGS[arm], strict=False))) for _, group in prepared.values()),
        default=0,
    )

    async def worker() -> None:
        for q in queue:
            if spent() + width * calls * 3 * 0.017 > 38:
                reason = "Budget exhausted"
                raise RuntimeError(reason)
            await measure(client, arm, q, prepared[q.id], path)

    await asyncio.gather(*(worker() for _ in range(width)))


async def main() -> None:
    LOCAL.mkdir(exist_ok=True)
    async with AsyncAnthropic(
        api_key=dotenv_values(".env")["ANTHROPIC_API_KEY"], max_retries=6
    ) as client:
        for job in sys.argv[1:]:
            variant, arm, split, width = job.split(":")
            await run(client, variant, arm, split, int(width))
            print("Spent", spent())


if __name__ == "__main__":
    asyncio.run(main())
