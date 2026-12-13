"""Read one complete book and join split-specific judgments to the query manifest."""

import csv
import hashlib
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, Field

from search_api.delivery.fastapi.schemas.clients_schema import CreateClientRequestSchema

DATASETS = Path(__file__).resolve().parents[1] / "datasets"
SYNTHETIC = DATASETS / "synthetic_v1"
SLICE_NAMES = ("fable", "astra", "neon")
HOLDOUT_SLICE_NAMES = ("holdout_astra", "holdout_fable")
ALL_SLICE_NAMES = (*SLICE_NAMES, *HOLDOUT_SLICE_NAMES)
type Grade = Literal[1, 2]
TOP_GRADE = 2


class Record(BaseModel):
    id: str = Field(alias="_id", min_length=1)


class ClientMetadata(BaseModel):
    household: str
    level: int
    source: str


class Client(CreateClientRequestSchema):
    id: str = Field(alias="_id", min_length=1)
    metadata: ClientMetadata


class DocumentMetadata(BaseModel):
    client_id: str
    level: int
    lang: str
    kind: str
    source: str
    license: str
    parse: str


class Document(Record):
    title: str
    text: str
    metadata: DocumentMetadata

    def content_sha256(self) -> str:
        return hashlib.sha256(self.text.encode()).hexdigest()


type QueryType = Literal[
    "exact_name",
    "partial",
    "typo",
    "email_domain",
    "description",
    "semantic",
    "multilingual",
    "document_type",
    "scoped",
    "ambiguous",
    "identifier",
    "near_duplicate",
    "long",
    "table",
    "noisy",
    "negative",
]


class QueryMetadata(BaseModel):
    type: QueryType
    level: int
    lang: str
    split: Literal["dev", "test", "unassigned"]
    dev_only: bool = False
    family: str
    expect_empty: bool
    note: str
    status: int = 200
    require_hit: bool = False


class Query(Record):
    text: str
    metadata: QueryMetadata
    relevant: dict[str, Grade] = Field(default_factory=dict)


def _records[Row: (Client, Document, Query)](*, path: Path, schema: type[Row]) -> dict[str, Row]:
    records: dict[str, Row] = {}
    with path.open(encoding="utf-8") as lines:
        for line in lines:
            record = schema.model_validate_json(line)
            assert record.id not in records, (path, record.id)
            records[record.id] = record
    return records


class Dataset(BaseModel):
    root: Path
    variant: str
    clients: dict[str, Client]
    documents: dict[str, Document]
    queries: list[Query]

    @classmethod
    def load_unjudged(cls, *, root: Path, variant: str = "clean") -> Self:
        """Read the corpus and query manifest for pooling or splitting, without qrels."""
        clients = _records(path=root / "clients.jsonl", schema=Client)
        documents = _records(path=root / "corpus" / f"{variant}.jsonl", schema=Document)
        queries = _records(path=root / "queries.jsonl", schema=Query)
        if variant != "clean":
            _check_variant(root=root, documents=documents)
        assert clients.keys().isdisjoint(documents)
        assert all(doc.metadata.client_id in clients for doc in documents.values())
        return cls(
            root=root,
            variant=variant,
            clients=clients,
            documents=documents,
            queries=list(queries.values()),
        )

    @classmethod
    def load(cls, *, root: Path, variant: str = "clean") -> Self:
        book = cls.load_unjudged(root=root, variant=variant)
        queries = {query.id: query for query in book.queries}
        labels = book.clients.keys() | book.documents.keys()
        for query in book.queries:
            assert query.metadata.split != "unassigned", query.id
            assert not query.metadata.dev_only or query.metadata.split == "dev", query.id
        for split in {query.metadata.split for query in queries.values()}:
            _read_qrels(root=root, split=split, queries=queries)
        for query in queries.values():
            assert query.relevant.keys() <= labels, query.id
            if query.metadata.expect_empty:
                assert not query.relevant, query.id
                assert not query.metadata.require_hit, query.id
            else:
                assert TOP_GRADE in query.relevant.values(), query.id
        return book

    def name(self) -> str:
        return (
            self.root.relative_to(DATASETS).as_posix()
            if self.root.is_relative_to(DATASETS)
            else self.root.name
        )

    def summaries_path(self) -> Path:
        return self.root / "summaries" / f"{self.variant}.json"


def _check_variant(*, root: Path, documents: dict[str, Document]) -> None:
    """Each OCR book must contain every document and preserve ownership."""
    clean = _records(path=root / "corpus/clean.jsonl", schema=Document)
    assert documents.keys() == clean.keys(), "Incomplete corpus variant"
    for label, doc in documents.items():
        assert doc.metadata.client_id == clean[label].metadata.client_id, label


def _read_qrels(*, root: Path, split: str, queries: dict[str, Query]) -> None:
    with (root / "qrels" / f"{split}.tsv").open(encoding="utf-8", newline="") as lines:
        rows = csv.reader(lines, delimiter="\t")
        assert next(rows) == ["query-id", "corpus-id", "score"]
        for query_id, label, score in rows:
            query = queries[query_id]
            assert query.metadata.split == split, query_id
            assert label not in query.relevant, (query_id, label)
            assert score in {"1", "2"}, (query_id, score)
            query.relevant[label] = 1 if score == "1" else 2


class Summary(BaseModel):
    content_sha256: str
    summary: str | None


class RecordedSummaries(BaseModel):
    model: str
    recorded_on: str
    summaries: dict[str, Summary]

    @classmethod
    def load(cls, *, dataset: Dataset) -> Self:
        recorded = cls.model_validate_json(dataset.summaries_path().read_bytes())
        assert recorded.summaries.keys() == dataset.documents.keys(), dataset.summaries_path()
        for label, document in dataset.documents.items():
            assert recorded.summaries[label].content_sha256 == document.content_sha256(), label
        return recorded

    def save(self, *, dataset: Dataset) -> None:
        path = dataset.summaries_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json(indent=2) + "\n", encoding="utf-8")
