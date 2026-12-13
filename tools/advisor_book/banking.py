"""Account ledgers in integer minor units. Carries and statement totals are derived."""

import calendar
import json
from dataclasses import dataclass
from datetime import date
from operator import itemgetter
from pathlib import Path
from random import Random

from tools.advisor_book.pdf import render
from tools.advisor_book.records import INPUTS, File, Page, Person, Row, rows


def _amount(*, cents: int, german: bool) -> str:
    printed = f"{cents / 100:,.2f}"
    return printed.translate(str.maketrans(",.", ".,")) if german else printed


@dataclass(frozen=True, kw_only=True)
class Ledger:
    """Reconciled postings for one month."""

    issuer: str
    ending: str
    opening: int
    entries: list[tuple[str, str, int]]
    german: bool = False

    @property
    def closing(self) -> int:
        """Closing balance in minor units."""
        return self.opening + sum(amount for _, _, amount in self.entries)

    def _money(self, *, cents: int) -> str:
        return _amount(cents=cents, german=self.german)

    def _header(self, *, owner: Person) -> Page:
        inflows = sum(amount for _, _, amount in self.entries if amount > 0)
        debits = self.opening + inflows - self.closing
        labels = (
            ["Anfangssaldo", "Gutschriften", "Belastungen", "Endsaldo"]
            if self.german
            else ["Opening balance", "Paid in", "Paid out", "Closing balance"]
        )
        account = "Girokonto" if self.german else "Current account"
        return [
            [f"#{self.issuer}   /   {account}   •••• {self.ending}   /   {owner.currency}"],
            [f"{owner.name}    ·    {owner.address}"],
            labels,
            [self._money(cents=amount) for amount in (self.opening, inflows, debits, self.closing)],
        ]

    def pages(self, *, owner: Person, split: bool) -> list[Page]:
        """Repeat the table headings and carry across page boundaries."""
        headings = (
            ["Buchungstag", "Verwendungszweck", "Betrag", "Saldo"]
            if self.german
            else ["Posted", "Transaction details", "Amount", "Balance"]
        )
        pages = [[*self._header(owner=owner), headings]]
        balance = self.opening
        for index, (posted, memo, amount) in enumerate(self.entries):
            if split and index == len(self.entries) // 2:
                carry = "Übertrag" if self.german else "Balance brought forward"
                pages.append(
                    [
                        [owner.name, self.issuer],
                        headings,
                        ["", carry, "", self._money(cents=balance)],
                    ]
                )
            balance += amount
            pages[-1].append([posted, memo, self._money(cents=amount), self._money(cents=balance)])
        pages[-1].append(
            [
                "Bitte prüfen Sie die Buchungen und melden Sie uns Abweichungen."
                if self.german
                else "Please check all entries and report unfamiliar payments to your branch."
            ]
        )
        return pages


def _adapted(*, owner: Person, account: Row, original: str) -> File:
    _, language, issuer, month, ending, opening, closing, facts = account
    ledger = Ledger(
        issuer=issuer,
        ending=ending,
        opening=int(opening),
        german=language == "de",
        entries=[
            (day, memo, int(amount))
            for number, day, memo, amount in rows(filename="postings.txt")
            if int(number) == owner.number
        ],
    )
    if ledger.closing != int(closing):
        raise ValueError(original)
    document = File(
        owner=owner,
        kind="bank_statement",
        title=f"{'Kontoauszug' if ledger.german else 'Account statement'} · {month}",
        language=language,
        facts=facts,
        original=original,
    )
    return render(document=document, pages=ledger.pages(owner=owner, split=True))


def _working_day(*, month: int, day: int) -> int:
    # Only scheduled collections on the 1st, 2nd, 3rd, 8th, 12th and 15th.
    weekend = 5
    while date(2025, month, day).weekday() >= weekend or (month, day) in {(1, 1), (5, 5)}:
        day += 1
    return day


def _spending(*, month: int, john: bool) -> list[tuple[int, str, int]]:
    # Fixed private streams let corrections to one month leave the other draws untouched.
    draw = Random((2300 if john else 2700) + month)  # noqa: S311
    grocer = "Greenbank Foods" if john else "Haxby Market"
    return [
        (draw.randint(3, 6), f"Card purchase · {grocer}", -draw.randint(4271, 11980)),
        (
            draw.randint(6, 10),
            "Cash machine · Bath Abbey" if john else "Cash machine · Coppergate",
            -draw.choice([4000, 5000, 8000, 10000, 12000]),
        ),
        (
            draw.randint(9, 13),
            "Station Coffee" if john else "Fossgate Bakery",
            -draw.randint(395, 1570),
        ),
        (
            draw.randint(14, 18),
            "Old Coach Inn" if john else "Stone Yard Grill",
            -draw.randint(2150, 7850),
        ),
        (draw.randint(19, 23), f"Card purchase · {grocer}", -draw.randint(2750, 11520)),
        (
            draw.randint(20, 26),
            "Forest Road Fuel" if john else "Card · York Music Shop",
            -draw.randint(2995, 7300),
        ),
    ]


def _regular(*, month: int, john: bool) -> list[tuple[int, str, int]]:
    schedule = [
        (
            1,
            "Mill Lane mortgage · West Orchard" if john else "Mill Close · rent to Vale Lettings",
            -152000 if john else -103500,
        ),
        (2, "Standing order · regular saver", -50000 if john else -35000),
        (
            3,
            "Orchard Mutual · life cover" if john else "Rail pass · York to Leeds",
            -4890 if john else -18260,
        ),
        (
            8,
            "Direct debit · Hearth Electricity" if john else "Riverstone Gas",
            -8420 if john else -6210,
        ),
        (12, "Standing order · pension contribution", -35000 if john else -23500),
        (
            15,
            "Direct debit · Meadow Fibre" if john else "Minster Broadband",
            -3699 if john else -2995,
        ),
    ]
    return [(_working_day(month=month, day=day), memo, amount) for day, memo, amount in schedule]


def _monthly(*, month: int, john: bool, opening: int) -> Ledger:
    event = rows(filename="events.txt")[month - 1]
    memo, amount = event[:2] if john else event[2:]
    prefix = calendar.month_abbr[month]
    payday = [28, 28, 28, 28, 28, 27, 28, 28, 26, 28, 28, 24][month - 1]
    entries = [
        *_regular(month=month, john=john),
        *_spending(month=month, john=john),
        (
            payday,
            "NevisWealth payroll" if john else "Beck & Toll salary",
            426018 if john else 358726,
        ),
        (28, memo, int(amount)),
        (
            calendar.monthrange(2025, month)[1],
            "Account package · monthly fee",
            -650 if john else -400,
        ),
    ]
    entries.sort(key=itemgetter(0))
    return Ledger(
        issuer="West Orchard Bank" if john else "Ouse Valley Building Society",
        ending="0728" if john else "6317",
        opening=opening,
        entries=[(f"{day:02} {prefix}", detail, cents) for day, detail, cents in entries],
    )


def _series(*, owner: Person, john: bool) -> list[File]:
    result = []
    opening = 512783 if john else 361902
    for month in range(1, 13):
        ledger = _monthly(month=month, john=john, opening=opening)
        opening = ledger.closing
        document = File(
            owner=owner,
            kind="bank_statement",
            suffix=f"-2025-{month:02}",
            title=f"Current account · {calendar.month_name[month]} 2025",
            facts=f"{ledger.entries[-2][1]}, closing GBP {opening / 100:,.2f}",
        )
        result.append(render(document=document, pages=ledger.pages(owner=owner, split=False)))
    return result


def statements(*, clients: dict[int, Person]) -> list[File]:
    """Build the 18 reviewed accounts and two complete calendar years."""
    originals = json.loads((INPUTS / "originals.json").read_text())
    members = {row["client_id"]: Path(row["member"]).name for row in originals if "member" in row}
    adapted = [
        _adapted(
            owner=clients[int(account[0])],
            account=account,
            original=members[clients[int(account[0])].key],
        )
        for account in rows(filename="statements.txt")
    ]
    return [
        *adapted,
        *_series(owner=clients[23], john=True),
        *_series(owner=clients[27], john=False),
    ]
