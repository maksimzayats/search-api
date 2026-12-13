"""Pool clean and bad OCR search results with the writer's candidates for blind review."""

import argparse
import json
import statistics
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path

from tests.evals.harness.dataset import Dataset
from tests.evals.harness.metrics import SEARCH_LIMIT
from tests.evals.harness.run import RUNS, Run

from tools.advisor_book.annotations import Labels, read_labels
from tools.advisor_book.records import BOOK

NAME_TYPES = {"exact_name", "partial", "typo", "email_domain", "description"}
type Hits = dict[str, set[str]]


def _hits(*, book: Dataset, path: Path, variant: str, sha: str) -> Hits:
    """Require complete API observations from the default pipeline at a single revision."""
    run = Run.model_validate_json(path.read_bytes())
    if (
        run.dataset != book.name()
        or run.corpus_variant != variant
        or not run.git_sha.startswith(sha)
    ):
        message = f"Wrong book, corpus or revision in {path}"
        raise ValueError(message)
    if run.pipeline_variant != "default" or run.limit != SEARCH_LIMIT:
        message = f"Expected a default top-{SEARCH_LIMIT} run in {path}"
        raise ValueError(message)
    if not run.reranker_model or not run.summary_model or run.documents_without_summary:
        message = f"Missing reranker or summaries in {path}"
        raise ValueError(message)
    if [result.id for result in run.queries] != [query.id for query in book.queries]:
        message = f"Query manifest mismatch in {path}"
        raise ValueError(message)
    if any(result.status != HTTPStatus.OK for result in run.queries):
        message = f"Failed query in {path}"
        raise ValueError(message)
    return {result.id: set(result.labels()[:SEARCH_LIMIT]) for result in run.queries}


@dataclass(frozen=True, kw_only=True)
class PoolStats:
    """Count both search hits absent from the writer and hits unique to search."""

    minimum: int
    median: float
    maximum: int
    pairs: int
    search_without_writer: int
    search_only: int


def write_pool(*, book: Dataset, labels: Labels, clean: Hits, bad: Hits, output: Path) -> PoolStats:
    """Export only the query text, ID and sorted union, never scores or provenance."""
    sizes = []
    lines = []
    search_without_writer = 0
    search_only = 0
    for query in book.queries:
        hits = clean[query.id] | bad[query.id]
        if unknown := hits - book.clients.keys() - book.documents.keys():
            message = f"Unknown hits for {query.id}: {sorted(unknown)}"
            raise ValueError(message)
        writer = labels[query.id].keys()
        clients = set(book.clients) if query.metadata.type in NAME_TYPES else set()
        candidates = sorted(writer | hits | clients)
        sizes.append(len(candidates))
        search_without_writer += len(hits - writer)
        search_only += len(hits - writer - clients)
        row = {"query_id": query.id, "text": query.text, "candidates": candidates}
        lines.append(json.dumps(row, ensure_ascii=False) + "\n")
    output.write_text("".join(lines), encoding="utf-8")
    return PoolStats(
        minimum=min(sizes),
        median=statistics.median(sizes),
        maximum=max(sizes),
        pairs=sum(sizes),
        search_without_writer=search_without_writer,
        search_only=search_only,
    )


def build_pool(*, sha: str, root: Path, output: Path) -> PoolStats:
    """Read the observations collected by tests/evals/collect_advisor_book.py."""
    book = Dataset.load_unjudged(root=BOOK)
    labels = read_labels(path=BOOK / "annotations/generator.jsonl", book=book)
    results = {
        variant: _hits(
            book=book,
            path=root / f"{variant}__default@{sha[:7]}.json",
            variant=variant,
            sha=sha,
        )
        for variant in ("clean", "ocr_bad")
    }
    return write_pool(
        book=book, labels=labels, clean=results["clean"], bad=results["ocr_bad"], output=output
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sha", help="Seven-character or full SHA of the two search runs")
    parser.add_argument("--root", type=Path, default=RUNS / "local/advisor_book")
    parser.add_argument("--output", type=Path, default=BOOK / "annotations/pool.jsonl")
    args = parser.parse_args()
    print(build_pool(sha=args.sha, root=args.root, output=args.output))  # noqa: T201
