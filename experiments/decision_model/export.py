"""Convert local checkpoints to harness Run files, preserving tokens and quotes."""

import argparse
import json
from collections import Counter
from datetime import UTC, datetime

from experiments.decision_model.judge import BOOK, MODEL, ROOT
from experiments.decision_model.luna import sample
from experiments.decision_model.measure import LOCAL, NEUTRAL_DIR, SETTINGS, cost, select, spent
from search_api.core.search.settings.search_settings import SearchSettings
from tests.evals.harness.dataset import Dataset, RecordedSummaries
from tests.evals.harness.run import HitResult, QueryResult, Revision, Run


def result(row: dict) -> QueryResult:
    return QueryResult(
        id=row["id"],
        status=200,
        latency_ms=row["latency_ms"],
        hits=[
            HitResult(
                label=h["label"],
                type="client" if h["label"].startswith("c-") else "document",
                score=(h["grade"] + h["confidence"]) / 3,
                matched_by=["decision"],
            )
            for h in row["hits"]
        ],
    )


def export(book: Dataset, arm: str, revision: Revision, *, neutral: bool = False) -> float:
    directory = NEUTRAL_DIR if neutral else LOCAL
    source = directory / f"{book.variant}_{arm}.jsonl"
    rows = [json.loads(line) for line in source.read_text().splitlines()]
    if arm == "C":
        expected = sample(book)
    elif arm in ("A", "B"):
        expected = book.queries
    else:
        expected = select(book, arm, "pilot")
    assert sorted(row["id"] for row in rows) == sorted(q.id for q in expected)
    rows.sort(key=lambda row: row["id"])
    retrieve = arm != "A"
    settings = SearchSettings.model_construct(
        client_search_enabled=retrieve,
        vector_search_enabled=retrieve,
        full_text_search_enabled=retrieve,
        reranker_enabled=False,
        retriever_limit=100,
        document_candidate_limit=30,
    )
    ingest = (
        json.loads((ROOT / f"{book.variant}_candidates.json").read_text())["ingest"]
        if retrieve
        else []
    )
    run = Run(
        **revision.model_dump(),
        pipeline_variant="no_reranker",
        ran_on=datetime.now(UTC).date().isoformat(),
        embedding_model="BAAI/bge-small-en-v1.5" if retrieve else "none",
        reranker_model="gpt-6-luna" if arm == "C" else MODEL,
        summary_model=RecordedSummaries.load(dataset=book).model if retrieve else None,
        search_settings=settings,
        limit=10,
        dataset=book.name(),
        corpus_variant=book.variant,
        documents_without_summary=[] if retrieve else list(book.documents),
        ingest_ms=ingest,
        reranker_timeouts=0,
        queries=[result(row) for row in rows],
    )
    artifact = run.model_dump(mode="json")
    artifact["decision_model"] = {
        "arm": arm,
        "effort": "medium" if arm == "medium" else "low",
        "batch_size": SETTINGS.get(arm, 10),
    }
    for query, row in zip(artifact["queries"], rows, strict=True):
        query["usage"] = row["usage"]
        for hit, decision in zip(query["hits"], row["hits"], strict=True):
            hit.update({k: v for k, v in decision.items() if k != "label"})
    if neutral:
        artifact["decision_model"]["prompt"] = "neutral"
    name = f"{arm}_neutral" if neutral else arm
    path = ROOT / "runs" / f"{book.variant}__{name}.json"
    path.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n")
    assert Run.model_validate_json(path.read_bytes()) == run
    return sum(row["usage"].get("usd", 0) for row in rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--neutral", action="store_true")
    neutral = parser.parse_args().neutral
    directory = NEUTRAL_DIR if neutral else LOCAL
    revision = Revision.current()
    saved = 0
    for variant in ("clean", "ocr_bad"):
        book = Dataset.load_unjudged(root=BOOK, variant=variant)
        arms = (
            ["A", "B", "C", "single", "medium", "wide"]
            if variant == "clean" and not neutral
            else ["A", "B"]
        )
        for arm in arms:
            saved += export(book, arm, revision, neutral=neutral)
    ledger = directory / "calls.jsonl"
    calls = [json.loads(line) for line in ledger.read_text().splitlines()]
    probe = directory / "probe.json"
    probe_usd = cost(json.loads(probe.read_text())) if probe.exists() else 0
    summary = {
        "usage_usd": spent(directory),
        "runs_usd": saved,
        "probe_usd": probe_usd,
        "other_received_usd": spent(directory) - saved - probe_usd,
        "stop_reasons": Counter(r["stop"] for r in calls),
        "max_input": max(r["input"] + r["read"] + r["write"] for r in calls),
    }
    filename = "neutral_spend.json" if neutral else "spend.json"
    (ROOT / filename).write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
