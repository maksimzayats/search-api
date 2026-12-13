"""Read one set of judgments against the complete advisor book."""

from pathlib import Path

from pydantic import BaseModel
from tests.evals.harness.dataset import Dataset
from tests.evals.harness.labels import JudgedGrade

type Labels = dict[str, dict[str, JudgedGrade]]


class Judgment(BaseModel):
    """A generator or final row, ignoring the author's free-text notes."""

    query_id: str
    labels: dict[str, JudgedGrade]


def read_labels(*, path: Path, book: Dataset) -> Labels:
    """Require one row per query, and only client or document IDs from this book."""
    records = book.clients.keys() | book.documents.keys()
    labels: Labels = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        row = Judgment.model_validate_json(line)
        if row.query_id in labels:
            message = f"Duplicate judgment for {row.query_id}"
            raise ValueError(message)
        if unknown := row.labels.keys() - records:
            message = f"Unknown records for {row.query_id}: {sorted(unknown)}"
            raise ValueError(message)
        labels[row.query_id] = row.labels
    if mismatch := labels.keys() ^ {query.id for query in book.queries}:
        message = f"Query IDs differ between {path} and manifest: {sorted(mismatch)}"
        raise ValueError(message)
    return labels
