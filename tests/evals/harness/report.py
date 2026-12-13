"""The benchmark report: tables per slice and per query type, and every failed query."""

import argparse
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Self, get_args

from pydantic import BaseModel

from tests.evals.harness.dataset import (
    ALL_SLICE_NAMES,
    HOLDOUT_SLICE_NAMES,
    SLICE_NAMES,
    SYNTHETIC,
    Dataset,
    QueryType,
)
from tests.evals.harness.metrics import (
    RECALL_CUTS,
    MetricsRow,
    QueryOutcome,
    nearest_rank_percentile,
    paired_ndcg_p_value,
    score,
)
from tests.evals.harness.run import RUNS, Pipeline, QueryResult, Run

ARCHIVE = RUNS / "synthetic_v1/archive"
LONG_DOCUMENT_CHARS = 2500
QUERY_TYPES: tuple[str, ...] = get_args(QueryType.__value__)
VARIANTS: tuple[Pipeline, ...] = get_args(Pipeline.__value__)
# The two sets of slices that the report keeps apart: rules were chosen on the first only.
SLICE_SETS: dict[str, tuple[str, ...]] = {
    "benchmark": SLICE_NAMES,
    "holdout": HOLDOUT_SLICE_NAMES,
}
METRICS_HEADER = (
    "| Group | Queries | "
    + " | ".join(f"Recall@{cut}" for cut in RECALL_CUTS)
    + " | MRR@10 | nDCG@10 | Precision | Failed | p50 ms | p95 ms |\n"
    + "|---|---:|"
    + "---:|" * (len(RECALL_CUTS) + 6)
)
CHANGE_RECALL_CUTS = (1, 3, 10)
CHANGE_HEADER = (
    "| Type | Queries | Recall@1 | Recall@3 | Recall@10 | MRR@10 | Precision | Failed | p50 ms |\n"
    "|---|---:|---:|---:|---:|---:|---:|---:|---:|"
)
FAILURE_HITS_SHOWN = 5


def positive_table(*, outcomes: list[QueryOutcome]) -> str:
    """Report positive queries by type and overall for one split or set of slices."""
    groups = {
        query_type: [obs for obs in outcomes if obs.query.metadata.type == query_type]
        for query_type in QUERY_TYPES
    }
    return _metrics_table(groups={**groups, "**all**": outcomes})


def _metrics_table(*, groups: dict[str, list[QueryOutcome]]) -> str:
    rows = [
        MetricsRow.of_positive(group=group, outcomes=outcomes)
        for group, outcomes in groups.items()
        if outcomes
    ]
    return "\n".join([METRICS_HEADER, *(_metrics_line(row=row) for row in rows)])


def _metrics_line(*, row: MetricsRow) -> str:
    recall = " | ".join(f"{row.recall[cut]:.2f}" for cut in RECALL_CUTS)
    precision = "n/a" if row.precision is None else f"{row.precision:.2f}"
    return (
        f"| {row.group} | {row.queries} | {recall} | {row.mrr:.2f} | {row.ndcg:.2f} | "
        f"{precision} | {row.failures} | {row.p50_ms:.0f} | {row.p95_ms:.0f} |"
    )


class ArchivedRun(BaseModel):
    """Only the API observations are needed from the original December 11 files."""

    queries: list[QueryResult]


def _archived(*, book: Dataset, variant: str) -> list[QueryOutcome]:
    path = ARCHIVE / variant / f"{book.root.name}.json"
    run = ArchivedRun.model_validate_json(path.read_bytes())
    return score(queries=book.queries, results=run.queries)


def _read_run(*, root: Path, name: str, sha: str, pipeline: Pipeline) -> Run:
    path = root / name / f"clean__{pipeline}@{sha[:7]}.json"
    run = Run.model_validate_json(path.read_bytes())
    assert run.git_sha.startswith(sha), path
    assert run.dataset == f"synthetic_v1/{name}", path
    assert run.corpus_variant == "clean", path
    assert run.pipeline_variant == pipeline, path
    return run


def _variants(*, root: Path, sha: str, books: list[Dataset]) -> dict[str, list[QueryOutcome]]:
    """Use all slices from this commit or all from the published archive for a row."""
    rows: dict[str, list[QueryOutcome]] = {}
    for variant in VARIANTS:
        filename = f"clean__{variant}@{sha[:7]}.json"
        if all((root / book.root.name / filename).exists() for book in books):
            runs = [
                _read_run(root=root, name=book.root.name, sha=sha, pipeline=variant)
                for book in books
            ]
            rows[variant] = [
                outcome
                for book, run in zip(books, runs, strict=True)
                for outcome in score(queries=book.queries, results=run.queries)
            ]
        elif all((ARCHIVE / variant / f"{book.root.name}.json").exists() for book in books):
            rows[f"{variant} (archived)"] = [
                outcome for book in books for outcome in _archived(book=book, variant=variant)
            ]
    return rows


@dataclass(frozen=True, kw_only=True, slots=True)
class BenchmarkReport:
    """The slices, their runs, and the outcome of every query."""

    slices: dict[str, Dataset]
    runs: dict[str, Run]
    outcomes: dict[str, list[QueryOutcome]]
    # The same queries on the code before the search fixes, for the slices that have such a run.
    baseline: dict[str, list[QueryOutcome]]
    # Per slice set, its slices pooled, for every variant that has results for all of them.
    variant_outcomes: dict[str, dict[str, list[QueryOutcome]]]

    @classmethod
    def load(cls, *, root: Path, sha: str, pipeline: Pipeline = "default") -> Self:
        """Read one whole run by commit. Never pool the newest file of each slice."""
        slices = {name: Dataset.load(root=SYNTHETIC / name) for name in ALL_SLICE_NAMES}
        runs = {
            name: _read_run(root=root, name=name, sha=sha, pipeline=pipeline)
            for name in ALL_SLICE_NAMES
        }
        assert len({run.git_sha for run in runs.values()}) == 1
        return cls(
            slices=slices,
            runs=runs,
            outcomes={
                name: score(queries=book.queries, results=runs[name].queries)
                for name, book in slices.items()
            },
            baseline={
                name: _archived(book=book, variant="baseline") for name, book in slices.items()
            },
            variant_outcomes={
                group: _variants(root=root, sha=sha, books=[slices[name] for name in names])
                for group, names in SLICE_SETS.items()
            },
        )

    def write(self, *, root: Path) -> str:
        markdown = self.markdown()
        (root / "REPORT.md").write_text(markdown, encoding="utf-8")
        return markdown

    def markdown(self) -> str:
        first_run = next(iter(self.runs.values()))
        parts = [
            "# Synthetic v1 search report",
            "Generated by `uv run pytest -m eval -s -q`. See EVALS.md for the method.",
            (
                f"Run on {first_run.ran_on} at `{first_run.git_sha[:7]}` "
                f"({'dirty' if first_run.dirty else 'clean'} working tree), "
                f"pipeline `{first_run.pipeline_variant}`. "
                f"Summary model: `{first_run.summary_model or 'disabled'}`."
            ),
            (
                "`benchmark` pools the three dev books used for tuning. "
                "`holdout` pools the two frozen test books."
            ),
            "## Corpus",
            self._corpus_table(),
            "## Queries with an answer, per slice",
            _metrics_table(groups=self._groups_per_slice(positive_only=True)),
            *self._per_type_sections(),
            "## Negative queries (nothing in the slice answers them)",
            self._negative_table(),
            "## Baseline and current run by slice",
            self._slice_changes(),
            *self._change_sections(),
            *self._variant_sections(),
            "## Failed queries per slice and type (failed/all)",
            self._failure_matrix(),
            "## Every failed query",
            self._failure_list(),
        ]
        return "\n\n".join(parts) + "\n"

    def _pooled(self, *, names: tuple[str, ...]) -> list[QueryOutcome]:
        return [outcome for name in names for outcome in self.outcomes[name]]

    def _pooled_baseline(self, *, names: tuple[str, ...]) -> list[QueryOutcome]:
        return [outcome for name in names for outcome in self.baseline[name]]

    def _groups_per_slice(self, *, positive_only: bool) -> dict[str, list[QueryOutcome]]:
        """Return every slice, and after the slices of a set the set pooled."""
        groups: dict[str, list[QueryOutcome]] = {}
        for set_name, names in SLICE_SETS.items():
            groups.update({name: self.outcomes[name] for name in names})
            groups[f"**{set_name}**"] = self._pooled(names=names)
        if not positive_only:
            return groups
        return {group: self._positive(outcomes=outcomes) for group, outcomes in groups.items()}

    def _positive(self, *, outcomes: list[QueryOutcome]) -> list[QueryOutcome]:
        return [outcome for outcome in outcomes if outcome.query.relevant]

    def _of_type(self, *, outcomes: list[QueryOutcome], query_type: str) -> list[QueryOutcome]:
        return [outcome for outcome in outcomes if outcome.query.metadata.type == query_type]

    def _corpus_table(self) -> str:
        lines = [
            (
                "| Slice | Clients | Documents | Not English | Over 2500 chars | No summary | "
                "Queries | Reranker timeouts | Ingest p50 ms |"
            ),
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for name in ALL_SLICE_NAMES:
            documents = self.slices[name].documents.values()
            run = self.runs[name]
            lines.append(
                f"| {name} | {len(self.slices[name].clients)} | {len(documents)} | "
                f"{sum(document.metadata.lang != 'en' for document in documents)} | "
                f"{sum(len(document.text) > LONG_DOCUMENT_CHARS for document in documents)} | "
                f"{len(run.documents_without_summary)} | {len(run.queries)} | "
                f"{run.reranker_timeouts} | {statistics.median(run.ingest_ms):.0f} |"
            )
        return "\n".join(lines)

    def _per_type_sections(self) -> list[str]:
        sections: list[str] = []
        for set_name, names in SLICE_SETS.items():
            pooled = self._positive(outcomes=self._pooled(names=names))
            sections += [
                f"## Queries with an answer, per query type: {set_name}",
                positive_table(outcomes=pooled),
            ]
        return sections

    def _negative_table(self) -> str:
        lines = [
            "| Slice | Queries | Returned nothing | Returned something | Hits returned | p50 ms |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for group, all_outcomes in self._groups_per_slice(positive_only=False).items():
            outcomes = [outcome for outcome in all_outcomes if not outcome.query.relevant]
            clean = sum(not outcome.hits for outcome in outcomes)
            p50_ms = nearest_rank_percentile(
                numbers=[outcome.latency_ms for outcome in outcomes], percent=50
            )
            lines.append(
                f"| {group} | {len(outcomes)} | {clean} | {len(outcomes) - clean} | "
                f"{sum(len(outcome.hits) for outcome in outcomes)} | {p50_ms:.0f} |"
            )
        return "\n".join(lines)

    def _slice_changes(self) -> str:
        lines = [
            "| Slice | Positive | Recall@10 | MRR@10 | nDCG@10 | Failed | Correct empty |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for name in ALL_SLICE_NAMES:
            before = self.baseline[name]
            after = self.outcomes[name]
            old = MetricsRow.of_positive(group=name, outcomes=self._positive(outcomes=before))
            new = MetricsRow.of_positive(group=name, outcomes=self._positive(outcomes=after))
            empty_before = sum(not obs.hits for obs in before if not obs.query.relevant)
            empty_after = sum(not obs.hits for obs in after if not obs.query.relevant)
            lines.append(
                f"| {name} | {new.queries} | {old.recall[10]:.2f} → {new.recall[10]:.2f} | "
                f"{old.mrr:.2f} → {new.mrr:.2f} | {old.ndcg:.2f} → {new.ndcg:.2f} | "
                f"{old.failures} → {new.failures} | "
                f"{empty_before} → {empty_after} of {len(after) - new.queries} |"
            )
        return "\n".join(lines)

    def _change_sections(self) -> list[str]:
        """Compare this run with the baseline run, for every set that has a full baseline."""
        sections: list[str] = []
        for set_name, names in SLICE_SETS.items():
            if not all(name in self.baseline for name in names):
                continue
            before = self._pooled_baseline(names=names)
            after = self._pooled(names=names)
            sections += [
                f"## Before and after: {set_name}",
                (
                    "Each pair compares the original baseline at 99c29ec with this run. "
                    "CPU load affects the timings."
                ),
                self._change_table(before=before, after=after),
                self._changed_queries(before=before, after=after),
                (
                    "Two-sided paired t-test on positive queries, nDCG@10 "
                    f"p = {paired_ndcg_p_value(before=before, after=after):.4g}."
                ),
            ]
        return sections

    def _change_table(self, *, before: list[QueryOutcome], after: list[QueryOutcome]) -> str:
        lines = [CHANGE_HEADER]
        lines += [
            self._change_line(
                group=query_type,
                before=self._of_type(outcomes=before, query_type=query_type),
                after=self._of_type(outcomes=after, query_type=query_type),
            )
            for query_type in QUERY_TYPES
            if query_type != "negative" and self._of_type(outcomes=after, query_type=query_type)
        ]
        lines.append(
            self._change_line(
                group="**all with an answer**",
                before=self._positive(outcomes=before),
                after=self._positive(outcomes=after),
            )
        )
        lines.append(
            self._negative_change_line(
                before=self._of_type(outcomes=before, query_type="negative"),
                after=self._of_type(outcomes=after, query_type="negative"),
            )
        )
        return "\n".join(lines)

    def _change_line(
        self, *, group: str, before: list[QueryOutcome], after: list[QueryOutcome]
    ) -> str:
        old = MetricsRow.of_positive(group=group, outcomes=before)
        new = MetricsRow.of_positive(group=group, outcomes=after)
        recall = " | ".join(
            f"{old.recall[cut]:.2f} → {new.recall[cut]:.2f}" for cut in CHANGE_RECALL_CUTS
        )
        return (
            f"| {group} | {new.queries} | {recall} | {old.mrr:.2f} → {new.mrr:.2f} | "
            f"{old.precision or 0:.2f} → {new.precision or 0:.2f} | "
            f"{old.failures} → {new.failures} | {old.p50_ms:.0f} → {new.p50_ms:.0f} |"
        )

    def _negative_change_line(
        self, *, before: list[QueryOutcome], after: list[QueryOutcome]
    ) -> str:
        """For queries without an answer, `Failed` counts the ones that returned something."""
        old_p50 = statistics.median(outcome.latency_ms for outcome in before)
        new_p50 = statistics.median(outcome.latency_ms for outcome in after)
        return (
            f"| negative | {len(after)} | - | - | - | - | - | "
            f"{sum(bool(outcome.hits) for outcome in before)} → "
            f"{sum(bool(outcome.hits) for outcome in after)} | {old_p50:.0f} → {new_p50:.0f} |"
        )

    def _changed_queries(self, *, before: list[QueryOutcome], after: list[QueryOutcome]) -> str:
        """List the queries whose verdict changed, and the misses that now show wrong hits."""
        was_ok = {outcome.query.id: outcome.verdict() == "ok" for outcome in before}
        was_empty = {outcome.query.id: not outcome.hits for outcome in before}
        fixed = [o for o in after if o.verdict() == "ok" and not was_ok[o.query.id]]
        broken = [o for o in after if o.verdict() != "ok" and was_ok[o.query.id]]
        wrong = [o for o in after if o.verdict() != "ok" and o.hits and was_empty[o.query.id]]
        return (
            f"Fixed ({len(fixed)}): {self._query_names(outcomes=fixed)}\n\n"
            f"Regressions ({len(broken)}): {self._query_names(outcomes=broken)}\n\n"
            f"Returned nothing before, and now a list without a wanted record ({len(wrong)}): "
            f"{self._query_names(outcomes=wrong)}"
        )

    def _query_names(self, *, outcomes: list[QueryOutcome]) -> str:
        names = [f"{outcome.query.id} `{outcome.query.text}`" for outcome in outcomes]
        return ", ".join(names) or "none"

    def _variant_sections(self) -> list[str]:
        """One table per slice set: the shipped pipeline and runs with one part off."""
        sections = [
            "## Diagnostic variants",
            (
                "`no_threshold`: the reranker drops nothing. `no_reranker`: fusion order. "
                "`no_summaries`: documents stored without a summary. The last two columns "
                "count the negative queries. A variant shows only if it ran on every slice "
                "of the set. Rows marked archived come from 11 December 2026. All others "
                "use the commit shown above."
            ),
        ]
        for set_name in SLICE_SETS:
            sections += [f"### {set_name}", self._variants_table(set_name=set_name)]
        return sections

    def _variants_table(self, *, set_name: str) -> str:
        variant_outcomes = self.variant_outcomes[set_name]
        lines = [
            METRICS_HEADER.replace("| Group |", "| Variant |").replace(
                "| p50 ms | p95 ms |", "| Negative | Returned nothing |"
            ),
        ]
        for variant, outcomes in variant_outcomes.items():
            row = MetricsRow.of_positive(group=variant, outcomes=self._positive(outcomes=outcomes))
            negative = [outcome for outcome in outcomes if not outcome.query.relevant]
            clean = sum(not outcome.hits for outcome in negative)
            quality = _metrics_line(row=row).rsplit(" | ", 2)[0]
            lines.append(f"{quality} | {len(negative)} | {clean} |")
        return "\n".join(lines)

    def _failure_matrix(self) -> str:
        lines = [
            "| Type | " + " | ".join(ALL_SLICE_NAMES) + " |",
            "|---|" + "---:|" * len(ALL_SLICE_NAMES),
        ]
        present = {obs.query.metadata.type for obs in self._pooled(names=ALL_SLICE_NAMES)}
        for query_type in QUERY_TYPES:
            if query_type not in present:
                continue
            cells = [
                self._failed_share(
                    outcomes=self._of_type(outcomes=self.outcomes[name], query_type=query_type)
                )
                for name in ALL_SLICE_NAMES
            ]
            lines.append(f"| {query_type} | " + " | ".join(cells) + " |")
        totals = [self._failed_share(outcomes=self.outcomes[name]) for name in ALL_SLICE_NAMES]
        lines.append("| **all** | " + " | ".join(totals) + " |")
        return "\n".join(lines)

    def _failed_share(self, *, outcomes: list[QueryOutcome]) -> str:
        failed = sum(outcome.verdict() != "ok" for outcome in outcomes)
        return f"{failed}/{len(outcomes)}"

    def _failure_list(self) -> str:
        lines = [
            (
                "`miss`: no wanted record in the 10 hits. `low`: the first wanted record is "
                "below rank 3. `false_hits`: a negative query returned something. In `got`, `+` "
                "marks a wanted record (grade 2), `~` an acceptable one (grade 1), `-` noise."
            ),
            "",
            "| Query | Type | Verdict | Text | Wanted | Got (first 5) |",
            "|---|---|---|---|---|---|",
        ]
        lines += [
            self._failure_line(outcome=outcome)
            for outcome in self._pooled(names=ALL_SLICE_NAMES)
            if outcome.verdict() != "ok"
        ]
        return "\n".join(lines)

    def _failure_line(self, *, outcome: QueryOutcome) -> str:
        marks = {2: "+", 1: "~", 0: "-"}
        got = ", ".join(
            marks[outcome.query.relevant.get(hit, 0)] + hit
            for hit in outcome.hits[:FAILURE_HITS_SHOWN]
        )
        more = len(outcome.hits) - FAILURE_HITS_SHOWN
        wanted = ", ".join(sorted(outcome.wanted())) or "(nothing)"
        return (
            f"| {outcome.query.id} | {outcome.query.metadata.type} | {outcome.verdict()} | "
            f"`{outcome.query.text.replace('|', '/')}` | {wanted} | "
            f"{got or '(nothing)'}{f' (+{more} more)' if more > 0 else ''} |"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sha", help="Seven-character or full commit SHA of the measured run")
    parser.add_argument("--root", type=Path, default=RUNS / "synthetic_v1")
    parser.add_argument("--pipeline", choices=VARIANTS, default="default")
    args = parser.parse_args()
    report = BenchmarkReport.load(root=args.root, sha=args.sha, pipeline=args.pipeline)
    report.write(root=args.root)
