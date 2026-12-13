"""Render reflowable body paragraphs and tables with explicit page boundaries."""

from importlib.resources import files

from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import registerFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from tools.advisor_book.records import File, Page, Row, run

WIDTHS = {
    1: (518,),
    2: (156, 362),
    3: (140, 220, 158),
    4: (94, 278, 73, 73),
    5: (110, 102, 102, 102, 102),
    6: (90, 100, 78, 88, 78, 84),
}
BOTTOM = 49


def _draw_row(*, canvas: Canvas, row: Row, top: float) -> float:
    heading = row[0].startswith("#")
    size = 12 if heading else 10
    canvas.setFont("Body", size)
    canvas.setFillColorRGB(0.05, 0.22, 0.31) if heading else canvas.setFillColorRGB(0, 0, 0)
    left = 38
    height = 0
    for width, cell in zip(WIDTHS[len(row)], row, strict=True):
        lines = simpleSplit(cell.removeprefix("#"), "Body", size, width - 6)
        for offset, line in enumerate(lines):
            canvas.drawString(left, top - offset * (size + 3), line)
        height = max(height, len(lines) * (size + 3))
        left += width
    return top - height - (8 if len(row) == 1 else 4)


def render(*, document: File, pages: list[Page]) -> File:
    """Write an invariant PDF, refusing to clip dense schedules."""
    font = files("font_roboto").joinpath("files/Roboto-Regular.ttf")
    registerFont(TTFont("Body", str(font)))
    canvas = Canvas(str(document.path), pagesize=(595, 842), invariant=1)
    canvas.setTitle(document.title)
    for number, page in enumerate(pages, start=1):
        canvas.setFont("Body", 14)
        canvas.drawString(38, 800, document.title)
        canvas.drawRightString(557, 800, f"{number} / {len(pages)}")
        canvas.line(38, 788, 557, 788)
        top = 764.0
        for row in page:
            top = _draw_row(canvas=canvas, row=row, top=top)
        _check_page(document=document, top=top)
        canvas.showPage()
    canvas.save()
    return document


def _check_page(*, document: File, top: float) -> None:
    if top < BOTTOM:
        message = f"Page overflow in {document.key} at {top}"
        raise ValueError(message)


def extract(*, document: File) -> str:
    """Keep Poppler's column alignment and internal form feeds."""
    return run(program="pdftotext", arguments=["-layout", str(document.path), "-"]).strip()
