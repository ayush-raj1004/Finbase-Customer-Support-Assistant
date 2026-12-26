"""Read every PDF into an ordered list of paragraphs and tables with page numbers."""
import logging
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from app.services.preprocessing import clean_text

logger = logging.getLogger(__name__)


@dataclass
class Element:
    kind: str                     # "text" or "table"
    page: int                     # physical PDF page, starting at 1
    text: str = ""
    rows: list[list[str]] = field(default_factory=list)


# The PDFs have no rupee glyph in their text font, so it was drawn from ZapfDingbats.
# It renders as a black square and extracts as the letter "I" (or the square itself,
# depending on the tool). Matching on the FONT means a real letter I is never touched.
SYMBOL_FONT = "ZapfDingbats"


def _span_text(span: dict) -> str:
    text = span["text"]
    return "\u25a0" * len(text) if span["font"] == SYMBOL_FONT else text


def _block_text(block: dict) -> str:
    return " ".join("".join(_span_text(s) for s in line["spans"]) for line in block.get("lines", []))


def _cell_text(blocks: list[dict], box) -> str:
    """Join the spans whose centre lies inside the cell."""
    if box is None:
        return ""
    cell = pymupdf.Rect(box)
    inside = []
    for block in blocks:
        for line in block.get("lines", []):
            spans = [_span_text(s) for s in line["spans"]
                     if pymupdf.Point((s["bbox"][0] + s["bbox"][2]) / 2, (s["bbox"][1] + s["bbox"][3]) / 2) in cell]
            if spans:
                inside.append("".join(spans))
    return clean_text(" ".join(inside))


def _page_elements(page: pymupdf.Page, number: int) -> list[Element]:
    blocks = page.get_text("dict", sort=True)["blocks"]
    tables = page.find_tables().tables
    boxes = [pymupdf.Rect(t.bbox) for t in tables]
    found: list[tuple[float, Element]] = []
    for table, box in zip(tables, boxes):
        rows = [[_cell_text(blocks, cell) for cell in row.cells] for row in table.rows]
        found.append((box.y0, Element("table", number, rows=rows)))
    for block in blocks:
        x0, y0, x1, y1 = block["bbox"]
        if any(pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2) in box for box in boxes):
            continue
        text = clean_text(_block_text(block))
        if text:
            found.append((y0, Element("text", number, text=text)))
    return [element for _, element in sorted(found, key=lambda item: item[0])]


def _merge_split_tables(elements: list[Element]) -> list[Element]:
    """Join a table that continues at the top of the next page."""
    merged: list[Element] = []
    for element in elements:
        previous = merged[-1] if merged else None
        if (previous and element.kind == previous.kind == "table" and element.page != previous.page
                and len(element.rows[0]) == len(previous.rows[0])):
            rows = element.rows[1:] if element.rows[0] == previous.rows[0] else element.rows
            previous.rows.extend(rows)
        else:
            merged.append(element)
    return merged


def load_pdf(path: Path) -> list[Element]:
    elements: list[Element] = []
    with pymupdf.open(path) as document:
        for number, page in enumerate(document, start=1):
            page_elements = _page_elements(page, number)
            if not page_elements:
                logger.warning("%s page %d has no extractable text", path.name, number)
            elements.extend(page_elements)
    return _merge_split_tables(elements)


def list_pdfs(data_dir: Path) -> list[Path]:
    pdfs = sorted(data_dir.glob("*.pdf"))
    if not pdfs:
        raise FileNotFoundError(f"No PDF files found in {data_dir}")
    return pdfs
