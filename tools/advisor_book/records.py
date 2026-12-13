"""Shared records for the offline renderer."""

import hashlib
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
BOOK = TOOLS.parents[1] / "tests/evals/datasets/advisor_book"
BUILD = TOOLS / "build"
INPUTS = TOOLS / "inputs"
type Row = list[str]
type Page = list[Row]


def rows(*, filename: str) -> list[Row]:
    """Read hand-edited, pipe-delimited source rows."""
    return [line.split("|") for line in (INPUTS / filename).read_text().splitlines() if line]


def digest(*, path: Path) -> str:
    """Fingerprint the actual bytes, including container metadata."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*, program: str, arguments: list[str]) -> str:
    """Invoke fixed local build programs without a shell."""
    executable = shutil.which(program)
    if not executable:
        raise FileNotFoundError(program)
    result = subprocess.run(  # noqa: S603
        [executable, *arguments], check=True, timeout=60, stdout=subprocess.PIPE
    )
    return result.stdout.decode()


@dataclass(frozen=True, kw_only=True)
class Person:
    """One household member. The private address and currency drive file rendering."""

    number: int
    first: str
    last: str
    email: str
    address: str
    currency: str
    description: str

    @property
    def name(self) -> str:
        """Full printed name."""
        return f"{self.first} {self.last}"

    @property
    def key(self) -> str:
        """Stable foreign key across variants."""
        return f"c-{self.number:03}"

    @property
    def household(self) -> str:
        """Couples stay together in downstream splits."""
        principal = {24: 23, 26: 25}.get(self.number, self.number)
        return f"h-{principal:03}"


def people() -> dict[int, Person]:
    """Read the same client register for every file family."""
    return {
        int(number): Person(
            number=int(number),
            first=first,
            last=last,
            email=email,
            address=address,
            currency=currency,
            description=description,
        )
        for number, first, last, email, address, currency, description in rows(
            filename="people.txt"
        )
    }


@dataclass(kw_only=True, frozen=True)
class File:
    """One record with a stable id independent of build order."""

    owner: Person
    kind: str
    title: str
    facts: str
    extension: str = "pdf"
    language: str = "en"
    original: str = ""
    suffix: str = ""

    @property
    def key(self) -> str:
        """Identify documents across parses."""
        return f"d-{self.owner.number:03}-{self.kind}{self.suffix}"

    @property
    def path(self) -> Path:
        """Path to the local binary."""
        return BUILD / f"{self.key}.{self.extension}"
