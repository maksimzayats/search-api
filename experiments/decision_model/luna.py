"""Optional matched clean test subset through the local read-only CLI."""

import asyncio
import json
from collections import defaultdict
from hashlib import sha256
from itertools import batched
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from experiments.decision_model.judge import BOOK, SCHEMA, SYSTEM, Decisions, Passage, prompt
from experiments.decision_model.measure import LOCAL, inputs, map_matches, rank
from tests.evals.harness.dataset import Dataset, Query


def sample(book: Dataset) -> list[Query]:
    """One of each type plus a second query from each of the five largest types."""
    groups = defaultdict(list)
    for query in book.queries:
        if query.metadata.split == "test":
            groups[query.metadata.type].append(query)
    ordered = sorted(groups, key=lambda kind: (-len(groups[kind]), kind))
    chosen = []
    for index, kind in enumerate(ordered):
        by_hash = sorted(groups[kind], key=lambda q: sha256(q.id.encode()).hexdigest())
        chosen.extend(by_hash[: 2 if index < 5 else 1])
    return chosen


async def classify(query: Query, group: tuple[Passage, ...]) -> list[dict]:
    with TemporaryDirectory(dir=LOCAL) as directory:
        root = Path(directory)
        (root / "schema.json").write_text(json.dumps(SCHEMA))
        proc = await asyncio.create_subprocess_exec(
            "codex",
            "exec",
            "--ephemeral",
            "--ignore-user-config",
            "--skip-git-repo-check",
            "--sandbox",
            "read-only",
            "-c",
            'model_reasoning_effort="low"',
            "-c",
            'service_tier="fast"',
            "-c",
            "project_doc_max_bytes=0",
            "-m",
            "gpt-6-luna",
            "--output-schema",
            "schema.json",
            "-o",
            "result.json",
            "-",
            cwd=root,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        instruction = "This is a classification call. Do not use any tools or read any files.\n"
        body = instruction + SYSTEM + "\n" + prompt(group) + "\nSearch query: " + query.text
        _, err = await proc.communicate(body.encode())
        if proc.returncode:
            raise RuntimeError(err[-500:].decode(errors="replace"))
        decisions = Decisions.model_validate_json((root / "result.json").read_bytes())
        return map_matches(decisions.matches, group)


async def main() -> None:
    LOCAL.mkdir(exist_ok=True)
    path = LOCAL / "clean_C.jsonl"
    done = (
        {json.loads(line)["id"] for line in path.read_text().splitlines()}
        if path.exists()
        else set()
    )
    book = Dataset.load_unjudged(root=BOOK)
    candidates = inputs(book, "B")
    for query in sample(book):
        if query.id in done:
            continue
        ms, batch = candidates[query.id]
        start = perf_counter()
        replies = await asyncio.gather(
            *(classify(query, g) for g in batched(batch, 10, strict=False))
        )
        hits = rank([h for reply in replies for h in reply], batch)
        elapsed = round(ms + 1000 * (perf_counter() - start), 3)
        row = {
            "id": query.id,
            "latency_ms": elapsed,
            "usage": {"calls": len(replies)},
            "hits": hits,
        }
        with path.open("a") as output:
            output.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(query.id, elapsed, len(hits))


if __name__ == "__main__":
    asyncio.run(main())
