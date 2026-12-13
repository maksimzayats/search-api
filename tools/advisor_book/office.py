"""Write and reopen actual Word and Excel packages."""

import re
from datetime import UTC, date, datetime
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from docx import Document
from docx.document import Document as WordDocument
from docx.table import Table
from docx.text.paragraph import Paragraph
from openpyxl import Workbook, load_workbook

from tools.advisor_book.certificates import fields, fill
from tools.advisor_book.records import INPUTS, File, Page, Person

type Terms = dict[str, str]
type Sheet = list[list[str | Decimal | date | int]]
FUNDS = (
    ("Rowan World Equity A", "47.23"),
    ("Marches Infrastructure", "21.49"),
    ("Blue Mountain Emerging Markets", "36.64"),
    ("Amber Coast Investment Grade", "88.79"),
    ("Fairground Smaller Companies", "16.20"),
    ("Black Ash Index Opportunities", "72.25"),
    ("Pine Ridge Property Income", "19.03"),
    ("True North Healthcare", "61.44"),
    ("Porthaven Short Bonds", "104.25"),
    ("Salt Mill Water Fund", "45.35"),
)


def _part(*, source: ZipFile, name: str) -> bytes:
    part = source.read(name)
    if name == "docProps/core.xml":
        return re.sub(rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", b"2026-12-01T00:00:00Z", part)
    return part


def _freeze(*, path: Path) -> None:
    """Remove OOXML wall-clock dates and ZIP member timestamps."""
    with ZipFile(BytesIO(path.read_bytes())) as source, ZipFile(path, "w") as target:
        for name in sorted(source.namelist()):
            part = _part(source=source, name=name)
            target.writestr(ZipInfo(name), part, compress_type=ZIP_DEFLATED)


def _add_row(*, package: WordDocument, line: str, table: Table | None) -> Table:
    columns = line.split("|")
    if table is None or len(table.columns) != len(columns):
        table = package.add_table(rows=0, cols=len(columns), style="Table Grid")
    for cell, text in zip(table.add_row().cells, columns, strict=True):
        cell.text = text
    return table


def _word_rows(*, table: Table, bad: bool) -> Page:
    return [[_cell(content=cell.text, bad=bad) for cell in row.cells] for row in table.rows]


def _word(*, document: File, body: str) -> File:
    package = Document()
    package.add_heading(document.title, 0)
    table = None
    for line in body.splitlines():
        if "|" not in line:
            package.add_paragraph(
                line.removeprefix("#"), style="Heading 2" if line.startswith("#") else "Normal"
            )
            table = None
        else:
            table = _add_row(package=package, line=line, table=table)
    package.save(str(document.path))
    _freeze(path=document.path)
    return document


def _adaptation(*, owner: Person, terms: Terms) -> File:
    document = File(
        owner=owner,
        kind=terms["kind"],
        title=terms["title"],
        language=terms["language"],
        facts=terms["facts"],
        extension="docx",
        original=terms["original"],
    )
    return _word(
        document=document, body=(INPUTS / "office" / f"{terms['extract']}.txt").read_text()
    )


def _details(*, owner: Person, family: str, terms: Terms) -> File:
    if family == "interest":
        terms["total"] = str(int(terms["spring"]) + int(terms["autumn"]))
        title = terms["title"]
        facts = f"{terms['account']}, gross interest {terms['total']} {owner.currency}"
    elif family == "sale":
        title = "Sale agreement · February 2025"
        facts = f"{terms['asset']}, balance {terms['remainder']} due {terms['date']}"
    elif family == "tenancy":
        title = "Tenancy · signed copy"
        facts = f"{terms['landlord']}, {terms['room']}"
    else:
        title = terms["scheme"]
        facts = f"Balance {terms['pot']}. {terms['option']}"
    kinds = {
        "interest": "tax_certificate",
        "sale": "sale_contract",
        "tenancy": "tenancy_agreement",
        "pension": "pension_statement",
    }
    return File(
        owner=owner,
        kind=kinds[family],
        title=title,
        language=terms.get("language", "en"),
        facts=facts,
        extension="docx",
    )


def _positions(*, terms: Terms, owner: Person) -> list[tuple[str, Decimal, int]]:
    holdings = [(terms["instrument"], Decimal(terms["price"]), int(terms["units"]))]
    for code in terms["indices"]:
        fund, price = FUNDS[int(code)]
        units = 100 + (owner.number * 381 + int(code) * 199) % 850
        holdings.append((f"{fund} {owner.currency}", Decimal(price), units))
    return holdings


def _portfolio(*, owner: Person, terms: Terms) -> File:
    holdings = _positions(terms=terms, owner=owner)
    securities = sum(price * units for _, price, units in holdings)
    total = securities + Decimal(terms["cash"])
    document = File(
        owner=owner,
        kind="portfolio_export",
        extension="xlsx",
        title=f"Custody export · {terms['account']}",
        facts=f"{terms['units']} units of {terms['instrument']}, "
        f"total {owner.currency} {total:,.2f}",
    )
    workbook = Workbook()
    workbook.remove(workbook.worksheets[0])
    positions: Sheet = [
        ["Valuation date", "Instrument", "Units", "Price", "Currency", "Market value"]
    ]
    for name, price, units in holdings:
        positions.append([date(2025, 12, 31), name, units, price, owner.currency, price * units])
    _write_sheet(workbook=workbook, title="Settled positions", records=positions)
    _write_sheet(
        workbook=workbook,
        title="Reconciliation",
        records=[
            ["Account", "Holder", "As of", "Currency", "Securities", "Cash", "Total"],
            [
                terms["account"],
                owner.name,
                date(2025, 12, 31),
                owner.currency,
                securities,
                Decimal(terms["cash"]),
                total,
            ],
        ],
    )
    workbook.save(str(document.path))
    _freeze(path=document.path)
    return document


def _write_sheet(*, workbook: Workbook, title: str, records: Sheet) -> None:
    sheet = workbook.create_sheet(title)
    for row in records:
        sheet.append(row)
    for column in "ABCDEFG":
        sheet.column_dimensions[column].width = 40 if column == "B" else 18
    sheet.freeze_panes = "B2"


def office_files(*, clients: dict[int, Person]) -> list[File]:
    """Issue the private contracts, records and holdings workbooks."""
    result = [
        _adaptation(owner=clients[int(terms["number"])], terms=terms)
        for terms in fields(family="office")
    ]
    for family in ("interest", "sale", "tenancy", "pension"):
        for terms in fields(family=family):
            owner = clients[int(terms["number"])]
            document = _details(owner=owner, family=family, terms=terms)
            body = fill(family=terms.get("language", family), owner=owner, terms=terms)
            result.append(_word(document=document, body=body))
    return [
        *result,
        *[
            _portfolio(owner=clients[int(terms["number"])], terms=terms)
            for terms in fields(family="portfolios")
        ],
    ]


def _serial(*, text: str) -> str:
    for pattern in ("%Y-%m-%d", "%m/%d/%Y", "%d.%m.%Y", "%d.%m.%y", "%d %B %Y"):
        try:
            parsed = datetime.strptime(text, pattern).replace(tzinfo=UTC)
        except ValueError:
            continue
        return str((parsed.date() - date(1899, 12, 30)).days)
    return text


def _cell(*, content: object, bad: bool) -> str:
    if isinstance(content, datetime):
        content = content.date()
    if isinstance(content, date):
        return str((content - date(1899, 12, 30)).days) if bad else content.isoformat()
    if bad and isinstance(content, str) and content[:1].isdigit():
        return _serial(text=content)
    return str(content)


def _table(*, records: Page, bad: bool) -> list[str]:
    if bad:
        return [" ".join([column[0], *column]) for column in zip(*records, strict=True)]
    return [" | ".join(row) for row in records]


def _read_word(*, document: File, bad: bool) -> str:
    lines = []
    for block in Document(str(document.path)).iter_inner_content():
        if isinstance(block, Paragraph):
            lines.append(block.text)
        else:
            lines.extend(_table(records=_word_rows(table=block, bad=bad), bad=bad))
    return "\n".join(lines)


def extract(*, document: File, bad: bool) -> str:
    """Parse in document order or simulate column-wise table extraction."""
    if document.extension == "docx":
        return _read_word(document=document, bad=bad)
    workbook = load_workbook(document.path, read_only=True)
    lines = []
    for sheet in workbook.worksheets:
        lines.append(sheet.title)
        records = [[_cell(content=cell, bad=bad) for cell in row] for row in sheet.values]
        lines.extend(_table(records=records, bad=bad))
    workbook.close()
    return "\n".join(lines)
