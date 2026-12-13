"""Score the same saved rankings against both pools, including every partial run."""

import json
from dataclasses import asdict
from pathlib import Path
from statistics import mean

from experiments.decision_model.extended import extended_queries, verify
from experiments.decision_model.extra_pool import existing_pool
from experiments.decision_model.judge import BOOK, ROOT
from experiments.decision_model.router_report import OUTPUT, covered_pairs
from experiments.decision_model.score import source
from tests.evals.harness.dataset import Dataset, Query
from tests.evals.harness.metrics import MetricsRow, QueryOutcome, paired_ndcg_p_value, score
from tests.evals.harness.run import Run


def paths(variant: str) -> list[Path]:
    controls = [source(variant, name) for name in ("default", "no_reranker", "no_summaries")]
    runs = sorted((ROOT / "runs").glob(f"{variant}__*.json"))
    return list(dict.fromkeys([*controls, *runs, *sorted(OUTPUT.glob(f"{variant}__*.json"))]))


def precision_ceiling(positives: list[QueryOutcome], pool: set[tuple[str, str]]) -> float:
    """Bound precision by counting only reviewed noise, without imputing any grades."""
    return mean(
        1 - sum((outcome.query.id, hit) in pool for hit in outcome.noise()) / len(outcome.hits)
        for outcome in positives
        if outcome.hits
    )


def evaluate(queries: list[Query], run: Run, baseline: Run, pool: set[tuple[str, str]]) -> dict:
    ids = {q.id for q in queries}
    results = [row for row in run.queries if row.id in ids]
    outcomes = score(queries=queries, results=results)
    control = score(queries=queries, results=[row for row in baseline.queries if row.id in ids])
    positive = [o for o in outcomes if o.query.relevant]
    negative = [o for o in outcomes if not o.query.relevant]
    metrics = asdict(MetricsRow.of_positive(group=run.corpus_variant, outcomes=positive))
    pairs = {(row.id, hit) for row in results for hit in row.labels()[:10]}
    metrics.update(
        correct_empty=sum(not o.hits for o in negative),
        negatives=len(negative),
        hits=len(pairs),
        outside_pool=len(pairs - pool),
        judged=len(pairs & pool) / len(pairs),
        precision_ceiling=precision_ceiling(positive, pool),
        paired_p_vs_default=paired_ndcg_p_value(before=control, after=outcomes),
    )
    return metrics


def compare(book: Dataset, path: Path, baseline: Run) -> dict:
    run = Run.model_validate_json(path.read_bytes())
    ids = {r.id for r in run.queries}
    assert ids <= {q.id for q in book.queries}
    scores = {}
    for split in ("dev", "test"):
        queries = [q for q in book.queries if q.metadata.split == split and q.id in ids]
        if not queries:
            continue
        old = evaluate(queries, run, baseline, existing_pool(book))
        new = evaluate(extended_queries(queries), run, baseline, covered_pairs())
        for key in ("recall", "mrr", "failures", "correct_empty", "hits", "p50_ms", "p95_ms"):
            assert old[key] == new[key], (path, split, key)
        assert new["precision"] >= old["precision"]
        assert new["precision"] <= new["precision_ceiling"] <= old["precision_ceiling"]
        scores[split] = {"original": old, "extended": new}
    return scores


def cells(split: dict) -> str:
    if not split:
        return "— | — | —"
    old = split["original"]
    new = split["extended"]
    return (
        f"{old['ndcg']:.3f} → {new['ndcg']:.3f} | "
        f"{old['precision']:.3f} → {new['precision']:.3f} | "
        f"{old['judged']:.1%} → {new['judged']:.1%}"
    )


def main() -> None:
    output = {}
    for variant in ("clean", "ocr_bad"):
        book = Dataset.load(root=BOOK, variant=variant)
        verify(book)
        baseline = Run.model_validate_json(source(variant, "default").read_bytes())
        for path in paths(variant):
            name = path.stem.split("@")[0]
            summary = compare(book, path, baseline)
            output[name] = summary
            print(
                f"| {name} | {cells(summary.get('dev', {}))} | {cells(summary.get('test', {}))} |"
            )
    (ROOT / "paired_scores.json").write_text(json.dumps(output, indent=2) + "\n")


if __name__ == "__main__":
    main()
