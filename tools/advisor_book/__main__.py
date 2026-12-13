"""Rebuild the full book from reviewed text inputs and frozen Vision text."""

import argparse
import json
from dataclasses import asdict, dataclass
from hashlib import sha256

from tools.advisor_book import office, pdf
from tools.advisor_book.banking import statements
from tools.advisor_book.certificates import certificates
from tools.advisor_book.plans import plans
from tools.advisor_book.records import (
    BOOK,
    BUILD,
    INPUTS,
    TOOLS,
    File,
    Person,
    digest,
    people,
    rows,
)
from tools.advisor_book.scan import LANGUAGES, SETTINGS, recognize

MANIFEST = BOOK / "sources/manifest.json"
VARIANTS = ("clean", "ocr_mild", "ocr_bad")
PDF = "pdf"
NOTE = "txt"
LAST_AUTHORED = 30
type Scans = dict[str, dict[str, str]]


def _line(*, record: object) -> str:
    return json.dumps(record, ensure_ascii=False) + "\n"


def _hash(*, text: str) -> str:
    return sha256(text.encode()).hexdigest()


def _person(*, owner: Person) -> str:
    source = "own"
    if owner.number > LAST_AUTHORED:
        source = "elasticsearch"
    return _line(
        record={
            "_id": owner.key,
            "first_name": owner.first,
            "last_name": owner.last,
            "email": owner.email,
            "description": owner.description,
            "metadata": {"household": owner.household, "level": 1, "source": source},
        }
    )


@dataclass(kw_only=True, frozen=True)
class Record:
    """One document, kept together through all exports."""

    document: File
    clean: str
    mild: str
    bad: str

    def line(self, *, variant: str) -> str:
        """Leave notes and mild Office rows byte-identical to the clean parse."""
        doc = self.document
        parse = variant
        if doc.extension == NOTE or (doc.extension != PDF and variant == "ocr_mild"):
            parse = "clean"
        level = 1 if doc.extension == NOTE else 2
        if parse != "clean":
            level = 3
        content = {"clean": self.clean, "ocr_mild": self.mild, "ocr_bad": self.bad}
        return _line(
            record={
                "_id": doc.key,
                "title": doc.title,
                "text": content[parse],
                "metadata": {
                    "client_id": doc.owner.key,
                    "level": level,
                    "lang": doc.language,
                    "kind": doc.kind,
                    "source": "sinabis" if doc.original else "own",
                    "license": "CC-BY-4.0" if doc.original else "LicenseRef-Project",
                    "parse": parse,
                },
            }
        )

    def provenance(self) -> dict[str, object]:
        """Link each released parse to the binary that was read."""
        doc = self.document
        entry: dict[str, object] = {
            "_id": doc.key,
            "file": doc.path.name,
            "sha256": digest(path=doc.path),
            "bytes": doc.path.stat().st_size,
            "clean_sha256": _hash(text=self.clean),
        }
        if doc.original:
            entry["original"] = doc.original
        if doc.extension == PDF:
            entry.update(
                pages=self.clean.count("\f") + 1,
                vision_language=LANGUAGES[doc.language],
                ocr_mild_sha256=_hash(text=self.mild),
                ocr_bad_sha256=_hash(text=self.bad),
            )
        return entry

    def inventory(self) -> str:
        """List the facts in the clean record once for all twins."""
        doc = self.document
        level = {"txt": "1", "pdf": "2 → 3/3", "docx": "2 → 2/3", "xlsx": "2 → 2/3"}[doc.extension]
        return (
            f"| {doc.key} | {doc.kind} | {doc.language} | {level} | {doc.extension} | "
            f"{doc.title} | {doc.facts} |"
        )


def _notes(*, clients: dict[int, Person]) -> list[Record]:
    result = []
    for number, language, kind, title, facts, text in rows(filename="notes.txt"):
        document = File(
            owner=clients[int(number)],
            kind=kind,
            language=language,
            title=title,
            facts=facts,
            extension=NOTE,
            suffix="-note" if not kind.endswith("_note") else "",
        )
        result.append(Record(document=document, clean=text, mild=text, bad=text))
    return result


def _frozen(*, documents: list[File]) -> Scans:
    previous = json.loads(MANIFEST.read_text())
    sources = {entry["_id"]: entry for entry in previous["rendered"]}
    frozen: Scans = {}
    for setting in SETTINGS:
        path = BOOK / f"corpus/{setting.variant}.jsonl"
        frozen[setting.variant] = {
            record["_id"]: record["text"]
            for record in map(json.loads, path.read_text().splitlines())
        }
    for doc in documents:
        if doc.extension == PDF:
            _verify(document=doc, entry=sources[doc.key], frozen=frozen)
    return frozen


def _verify(*, document: File, entry: dict[str, str], frozen: Scans) -> None:
    if digest(path=document.path) != entry["sha256"]:
        message = f"{document.key} PDF changed. Check the environment or regenerate with --ocr."
        raise ValueError(message)
    for variant, scan in frozen.items():
        if _hash(text=scan[document.key]) != entry[f"{variant}_sha256"]:
            raise ValueError(document.key)


def _extract(*, document: File, frozen: Scans) -> Record:
    if document.extension == PDF:
        clean = pdf.extract(document=document)
        mild, bad = [
            frozen[setting.variant][document.key] if frozen else setting.scan(document=document)
            for setting in SETTINGS
        ]
        if clean.count("\f") != bad.count("\f") or clean.count("\f") != mild.count("\f"):
            raise ValueError(document.key)
    else:
        clean = office.extract(document=document, bad=False)
        mild = clean
        bad = office.extract(document=document, bad=True)
    if document.owner.name not in clean or clean == bad:
        raise ValueError(document.key)
    return Record(document=document, clean=clean, mild=mild, bad=bad)


def _inventory(*, clients: dict[int, Person], records: list[Record]) -> str:
    lines = [
        "# Advisor book inventory",
        "",
        "Levels run from clean to mild/bad. Each row has one id across all parses.",
        "Use the clean text for facts. Check that evidence survives in each noisy parse.",
        "Keep households together. The Doe household belongs in dev (TASK.md).",
    ]
    for owner in clients.values():
        lines.extend(
            [
                "",
                f"## {owner.key} · {owner.name} · {owner.household}",
                "",
                f"{owner.email} · {owner.description}",
                "",
                "| Document | Kind | Language | Level | File | Title | Searchable facts |",
                "|---|---|---|---|---|---|---|",
            ]
        )
        lines.extend(record.inventory() for record in records if record.document.owner == owner)
    return "\n".join(lines) + "\n"


def _export(*, clients: dict[int, Person], records: list[Record]) -> None:
    if len({record.document.key for record in records}) != len(records):
        message = "Duplicate document id"
        raise ValueError(message)
    manifest = {
        "rebuild": "uv run --locked --group dataset python -m tools.advisor_book",
        "binary_directory": "tools/advisor_book/build",
        "ocr": "Add --ocr on macOS to use Vision. Remove cached scans there for a fresh run.",
        "damage": [asdict(setting) for setting in SETTINGS],
        "originals": json.loads((INPUTS / "originals.json").read_text()),
        "rendered": [
            record.provenance() for record in records if record.document.extension != NOTE
        ],
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    (TOOLS / "INVENTORY.md").write_text(_inventory(clients=clients, records=records))
    (BOOK / "clients.jsonl").write_text("".join(_person(owner=owner) for owner in clients.values()))
    for variant in VARIANTS:
        corpus = "".join(record.line(variant=variant) for record in records)
        (BOOK / f"corpus/{variant}.jsonl").write_text(corpus)


def main() -> None:
    """Build all files offline. Only a fresh scan requires Apple Vision."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ocr", action="store_true", help="Run Vision for uncached PDF scans")
    options = parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    (BOOK / "corpus").mkdir(parents=True, exist_ok=True)
    (BOOK / "sources").mkdir(exist_ok=True)
    clients = people()
    documents = [
        *statements(clients=clients),
        *plans(clients=clients),
        *certificates(clients=clients),
        *office.office_files(clients=clients),
    ]
    if options.ocr:
        recognize(documents=documents)
    frozen = {} if options.ocr else _frozen(documents=documents)
    records = _notes(clients=clients)
    records.extend(_extract(document=document, frozen=frozen) for document in documents)
    _export(clients=clients, records=records)


if __name__ == "__main__":
    main()
