"""Convert the frozen JSON fixtures from commit 88f8ec5. See the synthetic_v1 dataset card."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

DATASETS = Path(__file__).resolve().parents[2] / "tests/evals/datasets"
WANTED = 2
type Record = dict[str, Any]

# Each couple shares the household ID derived from the first partner.
SPOUSES = {
    "c-cian-fallow": "c-edie-fallow",
    "c-ines-carvalho": "c-henrik-lindqvist",
    "c-sabine-bottcher": "c-jurgen-bottcher",
    "c-oskars-svelme": "c-ruta-svelme",
    "c-maelle-le-goff-vasconcelos": "c-tiago-vasconcelos-de-almeida",
}
QUERY_LANGUAGES = {
    "astra-q27": "fr",
    "astra-q28": "pl",
    "astra-q30": "fr",
    "astra-q31": "fr",
    "fable-q29": "de",
    "fable-q32": "es",
    "neon-q28": "es",
    "neon-q29": "de",
    "holdout_astra-q28": "fr",
    "holdout_astra-q29": "nl",
    "holdout_astra-q30": "no",
    "holdout_astra-q31": "nl",
    "holdout_astra-q42": "fr",
    "holdout_fable-q06": "fr",
    "holdout_fable-q52": "de",
    "smoke-q10": "es",
}
SMOKE_TYPES = (
    "email_domain",
    "typo",
    "partial",
    "typo",
    "semantic",
    "semantic",
    "semantic",
    "semantic",
    "scoped",
    "multilingual",
    "ambiguous",
    "partial",
    "negative",
    "negative",
    "negative",
)


def _jsonl(*, path: Path, records: list[Record]) -> None:
    lines = [json.dumps(record, ensure_ascii=False) for record in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _clients(*, clients: dict[str, Record]) -> list[Record]:
    return [
        {
            "_id": label,
            **client,
            "metadata": {
                "household": "h-" + SPOUSES.get(label, label).removeprefix("c-"),
                "level": 1,
                "source": "own",
            },
        }
        for label, client in clients.items()
    ]


def _documents(*, documents: dict[str, Record]) -> list[Record]:
    kinds = json.loads(Path(__file__).with_name("kinds.json").read_bytes())
    return [
        {
            "_id": label,
            "title": doc["title"],
            "text": doc["content"],
            "metadata": {
                "client_id": doc["owner"],
                "level": 1,
                "lang": doc["language"],
                "kind": kinds[label],
                "source": "own",
                "license": "NOASSERTION",
                "parse": "clean",
            },
        }
        for label, doc in documents.items()
    ]


def _query(*, query: Record, split: str) -> Record:
    wanted = sorted(label for label, grade in query["relevant"].items() if grade == WANTED)
    metadata = {
        "type": query["type"],
        "level": 1,
        "lang": QUERY_LANGUAGES.get(query["id"], "en"),
        "split": split,
        "family": "f-" + ("+".join(wanted) or query["id"]),
        "expect_empty": not wanted,
        "note": query["note"],
        **query.get("checks", {}),
    }
    return {"_id": query["id"], "text": query["q"], "metadata": metadata}


def _write(
    *, root: Path, corpus: Record, queries: list[Record], recorded: Record, split: str
) -> None:
    for directory in ("corpus", "qrels", "summaries"):
        (root / directory).mkdir(parents=True, exist_ok=True)
    _jsonl(path=root / "clients.jsonl", records=_clients(clients=corpus["clients"]))
    documents = _documents(documents=corpus["documents"])
    _jsonl(path=root / "corpus/clean.jsonl", records=documents)
    _jsonl(
        path=root / "queries.jsonl", records=[_query(query=query, split=split) for query in queries]
    )
    rows = [
        f"{query['id']}\t{label}\t{grade}\n"
        for query in queries
        for label, grade in query["relevant"].items()
    ]
    (root / f"qrels/{split}.tsv").write_text(
        "query-id\tcorpus-id\tscore\n" + "".join(rows), encoding="utf-8"
    )
    summaries = {
        doc["_id"]: {
            "content_sha256": hashlib.sha256(doc["text"].encode()).hexdigest(),
            "summary": recorded["summaries"][doc["_id"]],
        }
        for doc in documents
    }
    (root / "summaries/clean.json").write_text(
        json.dumps({**recorded, "summaries": summaries}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _synthetic(*, source: Path) -> None:
    recorded = json.loads((source / "summaries.json").read_bytes())
    for path in sorted((source / "slices").glob("*.json")):
        corpus = json.loads(path.read_bytes())
        name = corpus["slice"]
        root = DATASETS / "synthetic_v1" / name
        _write(
            root=root,
            corpus=corpus,
            queries=corpus["queries"],
            recorded={**recorded, "summaries": recorded["summaries"][name]},
            split="test" if name.startswith("holdout_") else "dev",
        )
        (root / "annotations").mkdir(exist_ok=True)
        for review in (source / "labels").glob(f"{name}.*json"):
            shutil.copyfile(review, root / "annotations" / review.name)


def _smoke(*, source: Path) -> None:
    corpus = json.loads((source / "corpus.json").read_bytes())
    cases = json.loads((source / "queries.json").read_bytes())
    labels = {
        **{key: f"c-{key}" for key in corpus["clients"]},
        **{key: f"d-{key}" for key in corpus["documents"]},
    }
    queries = [
        {
            "id": f"smoke-q{index:02}",
            "q": case["q"],
            "type": kind,
            "note": case["case"],
            "relevant": dict.fromkeys([labels[key] for key in case["relevant"]], 2),
            "checks": {"status": case["status"], "require_hit": case.get("require_hit", False)},
        }
        for index, (case, kind) in enumerate(zip(cases, SMOKE_TYPES, strict=True), 1)
    ]
    documents = {
        labels[key]: {**doc, "language": "en", "owner": labels[doc["owner"]]}
        for key, doc in corpus["documents"].items()
    }
    clients = {labels[key]: client for key, client in corpus["clients"].items()}
    _write(
        root=DATASETS / "smoke",
        corpus={"clients": clients, "documents": documents},
        queries=queries,
        split="dev",
        recorded={
            "model": "handwritten",
            "recorded_on": "2026-12-11",
            "summaries": {key: doc["summary"] for key, doc in documents.items()},
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Old tests/integration/delivery/evals directory")
    source = parser.parse_args().source
    _synthetic(source=source / "benchmark")
    _smoke(source=source)
