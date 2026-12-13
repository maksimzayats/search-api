"""Split advisor queries by household and family and export positive BEIR judgments."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from typing import Literal

from tests.evals.harness.dataset import TOP_GRADE, Dataset, Query

from tools.advisor_book.annotations import Labels, read_labels
from tools.advisor_book.records import BOOK

type Split = Literal["dev", "test"]
type Families = dict[str, list[Query]]


def _person_queries(*, book: Dataset, labels: Labels) -> dict[str, str]:
    """Find single-household queries using only grade 2 records."""
    homes = {client.id: client.metadata.household for client in book.clients.values()}
    homes.update({doc.id: homes[doc.metadata.client_id] for doc in book.documents.values()})
    people = {}
    for query in book.queries:
        grades = labels[query.id]
        wanted = {homes[record] for record, grade in grades.items() if grade == TOP_GRADE}
        if query.metadata.expect_empty and any(grades.values()):
            message = f"Negative query {query.id} has positive labels"
            raise ValueError(message)
        if not query.metadata.expect_empty and not wanted:
            message = f"No grade 2 for {query.id}"
            raise ValueError(message)
        if len(wanted) == 1:
            people[query.id] = wanted.pop()
    return people


def _household_groups(*, people: dict[str, str], families: Families) -> dict[str, str]:
    """Keep linked households together under the first person query of a family."""
    groups = {home: home for home in people.values()}
    for queries in families.values():
        linked = [groups[people[query.id]] for query in queries if query.id in people]
        if len(linked) > 1:
            groups = {
                home: linked[0] if group in linked else group for home, group in groups.items()
            }
    return {query_id: groups[home] for query_id, home in people.items()}


def _hash(*, key: str) -> bytes:
    return hashlib.sha256(key.encode()).digest()


def _balance_households(*, weights: Counter[str], pinned: set[str]) -> dict[str, Split]:
    """Hash-order a half split, then swap whole households to balance query counts."""
    ordered = sorted(weights, key=lambda home: _hash(key=home))
    movable = [home for home in ordered if home not in pinned]
    halfway = max(0, (len(ordered) + 1) // 2 - len(pinned))
    dev = pinned.union(movable[:halfway])
    gap = 2 * sum(weights[home] for home in dev) - weights.total()
    for left, right in product(movable[:halfway], movable[halfway:]):
        change = 2 * (weights[right] - weights[left])
        if left in dev and right not in dev and abs(gap + change) < abs(gap):
            dev.remove(left)
            dev.add(right)
            gap += change
    return {home: "dev" if home in dev else "test" for home in ordered}


def _kind_splits(*, families: Families, pinned: set[str]) -> dict[str, Split]:
    """Place pinned and shared families first, then fill each type in family hash order."""
    balance: Counter[str] = Counter()
    sides: dict[str, Split] = {}
    ordered = sorted(
        families,
        key=lambda family: (family not in pinned, -len(families[family]), _hash(key=family)),
    )
    for family in ordered:
        queries = families[family]
        gap = balance[queries[0].metadata.type]
        prefer_dev = gap < 0 or (gap == 0 and _hash(key=family)[0] % 2 == 0)
        sides[family] = "dev" if family in pinned or prefer_dev else "test"
        for query in queries:
            balance[query.metadata.type] += 1 if sides[family] == "dev" else -1
    return sides


def assign(*, book: Dataset, labels: Labels) -> dict[str, Split]:
    """Apply dev reservations to entire families and their household groups."""
    families: Families = defaultdict(list)
    for query in book.queries:
        families[query.metadata.family].append(query)
    pinned = {query.metadata.family for query in book.queries if query.metadata.dev_only}
    people = _person_queries(book=book, labels=labels)
    groups = _household_groups(people=people, families=families)
    by_family: dict[str, str] = {}
    for query in book.queries:
        if query.id in groups:
            by_family.setdefault(query.metadata.family, groups[query.id])
    homes = _balance_households(
        weights=Counter(groups.values()),
        pinned={by_family[family] for family in pinned if family in by_family},
    )
    kinds = {family: queries for family, queries in families.items() if family not in by_family}
    sides = _kind_splits(families=kinds, pinned=pinned)
    sides.update({family: homes[home] for family, home in by_family.items()})
    return {query.id: sides[query.metadata.family] for query in book.queries}


def write_split(*, labels_path: Path, output: Path, root: Path = BOOK) -> None:
    """Validate the entire input before changing the manifest or either qrels file."""
    book = Dataset.load_unjudged(root=root)
    labels = read_labels(path=labels_path, book=book)
    sides = assign(book=book, labels=labels)
    manifest = []
    header = "query-id\tcorpus-id\tscore\n"
    rows: dict[Split, list[str]] = {"dev": [header], "test": [header]}
    for line in (root / "queries.jsonl").read_text(encoding="utf-8").splitlines():
        query = json.loads(line)
        query_id = query["_id"]
        split = sides[query_id]
        query["metadata"]["split"] = split
        manifest.append(json.dumps(query, ensure_ascii=False) + "\n")
        rows[split].extend(
            f"{query_id}\t{record}\t{grade}\n"
            for record, grade in sorted(labels[query_id].items())
            if grade
        )
    (output / "qrels").mkdir(parents=True, exist_ok=True)
    (output / "queries.jsonl").write_text("".join(manifest), encoding="utf-8")
    for split, judgments in rows.items():
        (output / "qrels" / f"{split}.tsv").write_text("".join(judgments), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels", type=Path, help="Final query_id and labels JSONL")
    parser.add_argument("--output", type=Path, default=BOOK, help="Use a scratch path for trials")
    args = parser.parse_args()
    write_split(labels_path=args.labels, output=args.output)
