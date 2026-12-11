"""One slice of the search benchmark: clients, documents, and labelled queries.

The format and the rules are in `tests/integration/delivery/evals/benchmark/SPEC.md`.
"""

from collections import Counter
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict

from search_api.delivery.fastapi.schemas.clients_schema import CreateClientRequestSchema

BENCHMARK_ROOT = Path(__file__).resolve().parents[1] / "integration/delivery/evals/benchmark"
# The first benchmark. The search rules of 11 December 2026 were chosen on these slices.
SLICE_NAMES = ("fable", "astra", "neon")
# Written and frozen before those rules existed. No rule or threshold was chosen on them.
HOLDOUT_SLICE_NAMES = ("holdout_astra", "holdout_fable")
ALL_SLICE_NAMES = (*SLICE_NAMES, *HOLDOUT_SLICE_NAMES)

type QueryType = Literal[
    "exact_name",
    "partial",
    "typo",
    "semantic",
    "multilingual",
    "document_type",
    "scoped",
    "ambiguous",
    "negative",
]
# 2: the advisor wants this record. 1: related and acceptable to show. Not listed: noise.
type Grade = Literal[1, 2]

MINIMUM_QUERIES_PER_TYPE: dict[QueryType, int] = {
    "exact_name": 6,
    "partial": 5,
    "typo": 6,
    "semantic": 8,
    "multilingual": 5,
    "document_type": 6,
    "scoped": 5,
    "ambiguous": 4,
    "negative": 6,
}
LONG_DOCUMENT_CHARS = 2500
MINIMUM_LONG_DOCUMENTS = 6


class BenchmarkDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    owner: str
    language: str
    title: str
    content: str


class BenchmarkQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    type: QueryType
    q: str
    relevant: dict[str, Grade]
    note: str


class BenchmarkSlice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slice: str
    clients: dict[str, CreateClientRequestSchema]
    documents: dict[str, BenchmarkDocument]
    queries: list[BenchmarkQuery]

    @classmethod
    def load(cls, *, name: str) -> Self:
        path = BENCHMARK_ROOT / "slices" / f"{name}.json"
        return cls.model_validate_json(path.read_bytes())

    def labels(self) -> set[str]:
        return set(self.clients) | set(self.documents)

    def problems(self) -> list[str]:
        """Return every way the slice breaks the rules that the scoring relies on."""
        return [*self._label_problems(), *self._query_problems()]

    def _label_problems(self) -> list[str]:
        problems = [
            f"client label {label} must start with c-"
            for label in self.clients
            if not label.startswith("c-")
        ]
        problems += [
            f"document label {label} must start with d-"
            for label in self.documents
            if not label.startswith("d-")
        ]
        problems += [
            f"document {label} has unknown owner {document.owner}"
            for label, document in self.documents.items()
            if document.owner not in self.clients
        ]
        emails = Counter(client.email.lower() for client in self.clients.values())
        problems += [f"email {email} is used twice" for email, count in emails.items() if count > 1]
        return problems

    def _query_problems(self) -> list[str]:
        labels = self.labels()
        ids = Counter(query.id for query in self.queries)
        problems = [f"query id {query_id} is used twice" for query_id, n in ids.items() if n > 1]
        for query in self.queries:
            unknown = sorted(set(query.relevant) - labels)
            if unknown:
                problems.append(f"{query.id} lists unknown records {unknown}")
            if query.type == "negative" and query.relevant:
                problems.append(f"{query.id} is negative but lists relevant records")
            if query.type != "negative" and 2 not in query.relevant.values():  # noqa: PLR2004
                problems.append(f"{query.id} has no record of grade 2")
        return problems

    def coverage_gaps(self) -> list[str]:
        """Return where the slice has less than the spec asks for."""
        per_type = Counter(query.type for query in self.queries)
        problems = [
            f"only {per_type[query_type]} {query_type} queries, the spec asks for {minimum}"
            for query_type, minimum in MINIMUM_QUERIES_PER_TYPE.items()
            if per_type[query_type] < minimum
        ]
        long_documents = sum(
            len(document.content) > LONG_DOCUMENT_CHARS for document in self.documents.values()
        )
        if long_documents < MINIMUM_LONG_DOCUMENTS:
            problems.append(
                f"only {long_documents} documents over {LONG_DOCUMENT_CHARS} characters"
            )
        return problems
