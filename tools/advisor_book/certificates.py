"""Read policy schedules and tax vouchers with shared issuer wording."""

from decimal import Decimal

from tools.advisor_book.pdf import render
from tools.advisor_book.records import INPUTS, File, Person, rows


def fields(*, family: str) -> list[dict[str, str]]:
    """Pair typed schedules with their named columns."""
    names, *entries = rows(filename=f"{family}.txt")
    return [dict(zip(names, entry, strict=True)) for entry in entries]


def fill(*, family: str, owner: Person, terms: dict[str, str]) -> str:
    """Insert the exact client record into the document body."""
    template = (INPUTS / f"{family}.template").read_text()
    return template.format(name=owner.name, address=owner.address, currency=owner.currency, **terms)


def _certificate(*, family: str, owner: Person, terms: dict[str, str]) -> File:
    if family == "income":
        terms["total"] = str(
            sum(Decimal(terms[key]) for key in ("first", "second", "third", "fourth"))
        )
        facts = f"{terms['fund']}, distributions {terms['total']}"
        title = "Consolidated income voucher · 2025"
        kind = "tax_voucher"
    elif family == "travel":
        facts = f"{terms['place']}, {terms['activity']}"
        title = f"Travel insurance · {terms['policy']}"
        kind = "travel_insurance"
    else:
        facts = f"{terms['piece']}, insured for {terms['insured']}"
        title = f"Home contents schedule · {terms['policy']}"
        kind = "contents_insurance"
    body = fill(family=family, owner=owner, terms=terms)
    document = File(owner=owner, kind=kind, title=title, facts=facts)
    return render(document=document, pages=[[line.split("|") for line in body.splitlines()]])


def certificates(*, clients: dict[int, Person]) -> list[File]:
    """Render the three series from their underwriting and distribution schedules."""
    return [
        _certificate(family=family, owner=clients[int(terms["number"])], terms=terms)
        for family in ("home", "travel", "income")
        for terms in fields(family=family)
    ]
