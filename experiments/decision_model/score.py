"""Re-score committed runs without a database, model downloads, or paid calls."""

import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from experiments.decision_model.judge import BOOK, ROOT
from experiments.decision_model.measure import PILOT, inputs
from tests.evals.harness.dataset import Dataset
from tests.evals.harness.metrics import MetricsRow, QueryOutcome, paired_ndcg_p_value, score
from tests.evals.harness.run import RUNS, HitResult, QueryResult, Run

REFERENCE = RUNS / "advisor_book"
PROMPT_ARMS = ("default", "no_reranker", "B", "B_neutral", "A", "A_neutral")
ARMS = ("default", "no_reranker", "no_summaries", "B", "A")


def source(corpus: str, arm: str) -> Path:
    if arm == "no_summaries":
        return REFERENCE / f"{corpus}__{arm}@bc5aac3.json"
    if arm == "default" or (arm == "no_reranker" and corpus == "clean"):
        return REFERENCE / f"{corpus}__{arm}@17c8bbb.json"
    return ROOT / "runs" / f"{corpus}__{arm}.json"


def usage(rows: list[dict]) -> str:
    if "usage" not in rows[0]:
        return "0 | 0 | 0 | 0 | 0"
    calls = mean(row["usage"]["calls"] for row in rows)
    if "usd" not in rows[0]["usage"]:
        return f"— | — | — | — | {calls:.2f}"

    def average(key: str) -> float:
        return mean(row["usage"].get(key, 0) for row in rows)

    tokens = average("input") + average("write") + average("read")
    usd = average("usd")
    return f"{usd:.6f} | {usd * 1000:.2f} | {tokens:.0f} | {average('output'):.0f} | {calls:.2f}"


def compare(book: Dataset, ids: set[str], arms: tuple[str, ...]) -> dict[str, list[QueryOutcome]]:
    queries = [q for q in book.queries if q.id in ids]
    outcomes = {}
    for arm in arms:
        path = source(book.variant, arm)
        run = Run.model_validate_json(path.read_bytes())
        results = [r for r in run.queries if r.id in ids]
        assert all(len(r.hits) <= 10 for r in results)
        rows = [r for r in json.loads(path.read_bytes())["queries"] if r["id"] in ids]
        outcomes[arm] = score(queries=queries, results=results)
        positive = [o for o in outcomes[arm] if o.query.relevant]
        neg = [o for o in outcomes[arm] if not o.query.relevant]
        m = MetricsRow.of_positive(group=arm, outcomes=positive)
        p = paired_ndcg_p_value(before=outcomes["default"], after=outcomes[arm])
        print(
            f"| {book.variant} {arm} | {m.recall[1]:.3f} | {m.recall[3]:.3f} | "
            f"{m.recall[10]:.3f} | "
            f"{m.mrr:.3f} | {m.ndcg:.3f} | {m.precision:.3f} | {m.failures}/{len(positive)} | "
            f"{sum(not o.hits for o in neg)}/{len(neg)} | {m.p50_ms:.0f} | {m.p95_ms:.0f} | "
            f"{usage(rows)} | {p:.4g} |"
        )
    return outcomes


def breakdown(outcomes: dict[str, list[QueryOutcome]]) -> None:
    by_type = defaultdict(lambda: defaultdict(list))
    for arm, group in outcomes.items():
        for outcome in group:
            if outcome.query.relevant:
                by_type[outcome.query.metadata.type][arm].append(outcome)
    for kind, arms in by_type.items():
        values = []
        for arm in ("default", "B", "A"):
            row = MetricsRow.of_positive(group=kind, outcomes=arms[arm])
            values.append(f"{row.ndcg:.3f} / {row.recall[10]:.3f} / {row.failures}")
        print(f"| {kind} | {row.queries} | " + " | ".join(values) + " |")


def compare_candidate_order(book: Dataset, reranked: list[QueryOutcome]) -> None:
    """Isolate B's decision step by scoring the exact same candidates in retrieval order."""
    batches = inputs(book, "B")
    queries = [o.query for o in reranked]
    results = []
    for query in queries:
        ms, passages = batches[query.id]
        hits = [
            HitResult(
                label=p.label,
                type="client" if p.label in book.clients else "document",
                score=1 / rank,
                matched_by=["retrieval"],
            )
            for rank, p in enumerate(passages[:10], 1)
        ]
        results.append(QueryResult(id=query.id, status=200, latency_ms=ms, hits=hits))
    raw = score(queries=queries, results=results)
    print(MetricsRow.of_positive(group="Before B", outcomes=[o for o in raw if o.query.relevant]))
    print("B vs retrieval order p", paired_ndcg_p_value(before=raw, after=reranked))


def diagnostics(book: Dataset, outcomes: dict[str, list[QueryOutcome]]) -> None:
    for arm in ("B", "A"):
        batches = inputs(book, arm)
        records = {
            row["id"]: row for row in json.loads(source(book.variant, arm).read_bytes())["queries"]
        }
        recovered = lost = outside = verbatim = hits = reads = writes = total = 0
        for baseline, current in zip(outcomes["default"], outcomes[arm], strict=True):
            qid = current.query.id
            passages = {(p.label, p.chunk): p.text for p in batches[qid][1]}
            row = records[qid]
            receipt = row["usage"]
            reads += receipt.get("read", 0)
            writes += receipt.get("write", 0)
            total += receipt["input"] + receipt.get("read", 0) + receipt.get("write", 0)
            for hit in row["hits"]:
                text = passages[hit["label"], hit["chunk"]]
                verbatim += bool(hit["evidence"]) and hit["evidence"] in text
                hits += 1
            if current.query.relevant:
                outside += not current.wanted().intersection(label for label, _ in passages)
                recovered += baseline.verdict() != "ok" and current.verdict() == "ok"
                lost += baseline.verdict() == "ok" and current.verdict() != "ok"
        print(
            arm,
            "recovered/lost",
            recovered,
            lost,
            "no wanted candidate",
            outside,
            "exact quotes",
            verbatim,
            hits,
            "read/write/total",
            reads,
            writes,
            total,
        )
    print("A vs B p", paired_ndcg_p_value(before=outcomes["B"], after=outcomes["A"]))


def prompt_deltas(outcomes: dict[str, list[QueryOutcome]]) -> None:
    """Use unrounded positive-query means to measure gains over the same baseline."""
    rows = {
        name: MetricsRow.of_positive(group=name, outcomes=[o for o in group if o.query.relevant])
        for name, group in outcomes.items()
    }
    baseline = rows["default"]
    for arm in ("B", "A"):
        rules = rows[arm]
        neutral = rows[arm + "_neutral"]
        rules_gain = rules.ndcg - baseline.ndcg
        neutral_gain = neutral.ndcg - baseline.ndcg
        recall_share = (neutral.recall[10] - baseline.recall[10]) / (
            rules.recall[10] - baseline.recall[10]
        )
        p = paired_ndcg_p_value(before=outcomes[arm], after=outcomes[arm + "_neutral"])
        print(
            f"| {arm} | {rules_gain:+.3f} | {neutral_gain:+.3f} | "
            f"{neutral_gain / rules_gain:.1%} | {recall_share:.1%} | "
            f"{baseline.failures - neutral.failures}/{baseline.failures - rules.failures} | "
            f"{p:.4g} |"
        )


def prompt_check() -> None:
    """Report full prompt comparisons separately from the original diagnostics."""
    for split in ("test", "dev"):
        for variant in ("clean", "ocr_bad"):
            book = Dataset.load(root=BOOK, variant=variant)
            ids = {q.id for q in book.queries if q.metadata.split == split}
            print(split, variant)
            outcomes = compare(book, ids, PROMPT_ARMS)
            prompt_deltas(outcomes)


def main() -> None:
    for variant in ("clean", "ocr_bad"):
        book = Dataset.load(root=BOOK, variant=variant)
        for split in ("dev", "test"):
            print(split)
            ids = {q.id for q in book.queries if q.metadata.split == split}
            outcomes = compare(book, ids, ARMS)
            if split == "test":
                compare_candidate_order(book, outcomes["B"])
                diagnostics(book, outcomes)
                if variant == "clean":
                    breakdown(outcomes)
        if variant == "clean":
            print("Luna subset")
            luna = Run.model_validate_json(source(variant, "C").read_bytes())
            compare(book, {r.id for r in luna.queries}, (*ARMS, "C"))
            print("Pilot")
            for numbers in [PILOT, [2, 75, 153, 187, 221]]:
                ids = {q.id for q in book.queries if int(q.id[-3:]) in numbers}
                arms = (*ARMS, "medium", "wide") if len(ids) == 15 else (*ARMS, "single")
                compare(book, ids, arms)


if __name__ == "__main__":
    main()
    prompt_check()
