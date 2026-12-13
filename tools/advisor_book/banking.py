"""Account ledgers in integer minor units. Carries and statement totals are derived."""

import calendar
import json
from dataclasses import dataclass
from pathlib import Path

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


def _monthly(*, month: int, john: bool, opening: int) -> Ledger:
    event = rows(filename="events.txt")[month - 1]
    memo, amount = event[:2] if john else event[2:]
    prefix = calendar.month_abbr[month]
    payday = [28, 28, 28, 28, 28, 27, 28, 28, 26, 28, 28, 24][month - 1]
    entries = [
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
        (4, "Card purchase · Greenbank Foods", -8623 - month * 11 % 71),
        (6, "Cash machine · Bath Abbey" if john else "Cash machine · Coppergate", -10000),
        (
            8,
            "Direct debit · Hearth Electricity" if john else "Riverstone Gas",
            -8420 if john else -6210,
        ),
        (10, "Card purchase · Station Coffee", -825 - month % 4 * 135),
        (12, "Standing order · pension contribution", -35000),
        (15, "Direct debit · Meadow Fibre", -3699),
        (17, "Contactless · Old Coach Inn", -4230 - month * 743 % 2900),
        (20, "Card purchase · Greenbank Foods", -6259 - month * 913 % 3817),
        (22, "Debit card · Forest Road Fuel", -5512 - month * 937 % 1023),
        (
            payday,
            "NevisWealth payroll" if john else "Beck & Toll salary",
            426018 if john else 358726,
        ),
        (28, memo, int(amount)),
        (calendar.monthrange(2025, month)[1], "Account package · monthly fee", -650),
    ]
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
    adapted = [
        _adapted(
            owner=clients[int(account[0])], account=account, original=Path(original["member"]).name
        )
        for account, original in zip(rows(filename="statements.txt"), originals, strict=False)
    ]
    return [
        *adapted,
        *_series(owner=clients[23], john=True),
        *_series(owner=clients[27], john=False),
    ]
