"""Readers: turn a file into rows of cells, each with a note of where it stood. No meaning is attached here.

    .xlsx .xlsm   openpyxl      one part per visible sheet; a merged block is one cell
    .docx         python-docx   one part; page header, paragraphs and tables in reading order
    .pdf          pdfplumber    one part; ruled tables, and text lines split where the gap between words is wide
    .csv .txt     standard library
    scans, photos               only when the run is given a vision model (see ocr.py): the model transcribes each page

A file that cannot be read is not an error. It raises Parked with a reason, and the pipeline keeps and registers it.
"""
from __future__ import annotations

import csv
import datetime as dt
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Cell:
    where: str            # "C5", "table 2, row 3, cell 1", "paragraph 14", "page 1, line 9"
    value: Any            # text, number, date, time, True or False
    col: int = 0          # column in a sheet or a table; 0 for a line of text
    head: bool = False    # a heading
    gap: bool = False     # space above it: the start of a new block
    wrapped: bool = False  # a line of a PDF that only continues the line above
    unsure: bool = False  # read from an image by a model that marked the text as doubtful


@dataclass
class Part:
    name: str             # the sheet name, or "document"
    rows: list[list[Cell]]

    def place(self, cell: Cell) -> str:
        return cell.where if self.name == "document" else f"{self.name}!{cell.where}"


@dataclass
class Document:
    reader: str
    parts: list[Part]
    notes: list[str] = field(default_factory=list)
    scanned: int = 0      # how many of its pages were read from an image by a model


class Parked(Exception):
    """The file is kept and registered, but nothing is read from it."""

    def __init__(self, status: str, reason: str):
        super().__init__(reason)
        self.status, self.reason = status, reason


class OcrFailed(Exception):
    """The model could not be asked, or its answer could not be used. The message says what to do."""


NO_MODEL = "Run the folder with --ocr to have a vision model read it; the original is kept."


IMAGES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".heic", ".webp"}
OLD_OFFICE = {".xls", ".doc", ".ppt", ".rtf", ".odt", ".ods"}


def read(path: Path, ocr=None) -> Document:
    """ocr: a PageReader (see ocr.py), when the run may send scans and photos to a vision model."""
    ext = path.suffix.lower()
    try:
        if ext in (".xlsx", ".xlsm"):
            return _office(path, _xlsx)
        if ext == ".docx":
            return _office(path, _docx)
        if ext == ".pdf":
            return _pdf(path, ocr)
        if ext in (".csv", ".txt"):
            return _text(path, ext)
        if ext in IMAGES:
            return _image(path, ocr)
    except OcrFailed as failed:
        raise Parked("ocr_failed", str(failed))
    if ext in OLD_OFFICE:
        raise Parked("unsupported", f"An older office format ({ext}). Save it as .xlsx or .docx, or convert it with LibreOffice, and send it again.")
    raise Parked("unsupported", f"No reader for {ext or 'files without an extension'} in this slice. The original is kept.")


PICTURE = "The model found no document text on it: a picture of something, not a record. The original is kept."


def _image(path: Path, ocr) -> Document:
    if ocr is None:
        raise Parked("needs_ocr", f"A photo or scanned image. {NO_MODEL}")
    from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError
    try:
        picture = Image.open(path)
        frames = [ImageOps.exif_transpose(frame.copy()) for frame in ImageSequence.Iterator(picture)]     # a TIFF can hold many pages
    except (UnidentifiedImageError, OSError) as problem:
        raise Parked("unreadable", f"The image could not be opened: {type(problem).__name__}.")
    rows, notes = [], []
    for number, frame in enumerate(frames[:ocr.max_pages], 1):
        rows += ocr.page(frame, number)[1]
    if len(frames) > ocr.max_pages:
        notes.append(f"Only the first {ocr.max_pages} of {len(frames)} pages were read.")
    if not rows:
        raise Parked("picture", PICTURE)
    return Document("vision model", [Part("document", rows)], notes, scanned=min(len(frames), ocr.max_pages))


def _office(path: Path, reader) -> Document:
    if not zipfile.is_zipfile(path):
        raise Parked("unreadable", "Not a valid Office file. It may be password protected or damaged.")
    try:
        return reader(path)
    except Parked:
        raise
    except Exception as error:                      # a damaged file must not stop the folder
        raise Parked("unreadable", f"Could not be opened: {type(error).__name__}: {error}"[:300])


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        lines = [" ".join(line.replace("\xa0", " ").split()) for line in value.splitlines()]
        return "\n".join(line for line in lines if line) or None
    if isinstance(value, dt.datetime) and value.time() == dt.time(0):
        return value.date()
    return value


# ---------------------------------------------------------------------------------------------- Excel
def _xlsx(path: Path) -> Document:
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter

    values, formulas = load_workbook(path, data_only=True), load_workbook(path)
    parts, notes, hidden, formula_cells, without_result = [], [], [], 0, 0
    for sheet in values.worksheets:
        if sheet.sheet_state != "visible":
            hidden.append(sheet.title)
            continue
        inside = {}                                  # every cell of a merged block -> the block's first cell
        for block in sheet.merged_cells.ranges:
            for row in range(block.min_row, block.max_row + 1):
                for col in range(block.min_col, block.max_col + 1):
                    inside[(row, col)] = (block.min_row, block.min_col)
        typed = formulas[sheet.title]
        rows = []
        for row in sheet.iter_rows():
            cells = []
            for cell in row:
                at = (cell.row, cell.column)
                if inside.get(at, at) != at:
                    continue                         # covered by a merged block
                value = _clean(cell.value)
                if typed.cell(*at).data_type == "f":
                    formula_cells += 1
                    without_result += value is None
                if value is not None or at in inside:  # an empty merged block is an empty box on a form: keep its place
                    cells.append(Cell(f"{get_column_letter(cell.column)}{cell.row}", value, cell.column))
            rows.append(cells)
        while rows and not any(c.value is not None for c in rows[-1]):
            rows.pop()
        parts.append(Part(sheet.title, rows))
    if hidden:
        notes.append(f"Hidden sheets not read: {', '.join(hidden)}.")
    if formula_cells and without_result == formula_cells:
        # A formula that gives an empty text also reads as empty, so only a workbook with no result at all is reported.
        notes.append(f"None of the {formula_cells} formulas in this workbook has a stored result, so those cells read as empty. "
                     "Open the file in Excel, save it and send it again.")
    return Document("openpyxl", parts, notes)


# ---------------------------------------------------------------------------------------------- Word
def _docx(path: Path) -> Document:
    import docx
    from docx.table import Table

    document = docx.Document(str(path))
    rows: list[list[Cell]] = []
    counts = {"paragraph": 0, "table": 0}

    def add(items, prefix=""):
        blank = False
        for item in items:
            if isinstance(item, Table):
                counts["table"] += 1
                for r, row in enumerate(item.rows, 1):
                    cells, seen = [], set()
                    for c, cell in enumerate(row.cells, 1):
                        if id(cell._tc) in seen:
                            continue                 # a merged cell is listed once for every column it covers
                        seen.add(id(cell._tc))
                        cells.append(Cell(f"{prefix}table {counts['table']}, row {r}, cell {c}", _clean(cell.text), c))
                    rows.append(cells)
                blank = False
                continue
            text = _clean(item.text)
            if text is None:
                blank = True
                continue
            counts["paragraph"] += 1
            style = (item.style.name or "") if item.style is not None else ""
            runs = [run for run in item.runs if run.text.strip()]
            bold = bool(runs) and all(run.bold for run in runs) and len(text) <= 80
            rows.append([Cell(f"{prefix}paragraph {counts['paragraph']}", text, 0, head=style.startswith(("Heading", "Title")) or bold, gap=blank)])
            blank = False

    header = document.sections[0].header if document.sections else None
    if header is not None and not header.is_linked_to_previous:
        add(header.iter_inner_content(), "page header, ")
        counts.update(paragraph=0, table=0)
    add(document.iter_inner_content())
    return Document("python-docx", [Part("document", rows)])


# ---------------------------------------------------------------------------------------------- PDF
def _pdf(path: Path, ocr=None) -> Document:
    import pdfplumber

    with open(path, "rb") as handle:
        if not handle.read(5).startswith(b"%PDF"):
            raise Parked("unreadable", "Not a valid PDF file.")
    try:
        pdf = pdfplumber.open(str(path))
    except Exception as error:
        raise Parked("unreadable", f"Could not be opened; it may be password protected. {type(error).__name__}"[:300])
    rows: list[list[Cell]] = []
    scanned, left = [], []
    with pdf:
        total = len(pdf.pages)
        images = [number for number, page in enumerate(pdf.pages, 1) if len(page.chars) < 10]     # a page with no text layer: a scan
        if len(images) == len(pdf.pages) and ocr is None:
            pages = f"{len(pdf.pages)} page{'s' if len(pdf.pages) != 1 else ''}"
            raise Parked("needs_ocr", f"A scan: {pages} with no text layer. {NO_MODEL}")
        for number, page in enumerate(pdf.pages, 1):
            if number in images:
                if ocr is None or len(scanned) >= ocr.max_pages:
                    left.append(number)
                    continue
                rows += ocr.page(page.to_image(resolution=ocr.dpi).original, number)[1]
                scanned.append(number)
                continue
            tables = page.find_tables()
            boxes = [t.bbox for t in tables]

            def outside(obj, boxes=boxes):
                x, y = (obj["x0"] + obj["x1"]) / 2, (obj["top"] + obj["bottom"]) / 2
                return not any(x0 <= x <= x1 and top <= y <= bottom for x0, top, x1, bottom in boxes)

            pieces = []                                              # (top, rows)
            for t, table in enumerate(tables, 1):
                # a line break inside a cell of a PDF table is layout, not content
                cells = [[Cell(f"page {number}, table {t}, row {r}, cell {c}", _clean(text.replace("\n", " ") if text else text), c) for c, text in enumerate(line, 1)]
                         for r, line in enumerate(table.extract(), 1)]
                pieces.append((table.bbox[1], cells))
            words = (page.filter(outside) if boxes else page).extract_words(extra_attrs=["size", "fontname"])
            lines: list[list[dict]] = []
            for word in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
                if lines and abs(lines[-1][0]["top"] - word["top"]) <= 3:
                    lines[-1].append(word)
                else:
                    lines.append([word])
            last_bottom, flowing = None, False
            for n, line in enumerate(lines, 1):
                line.sort(key=lambda w: w["x0"])
                segments = [[line[0]]]
                for word in line[1:]:
                    if word["x0"] - segments[-1][-1]["x1"] > 1.6 * word["size"]:
                        segments.append([word])                      # a wide gap: the next column of a form
                    else:
                        segments[-1].append(word)
                height = line[0]["bottom"] - line[0]["top"]
                gap = last_bottom is not None and line[0]["top"] - last_bottom > 0.9 * height
                bold = all("bold" in w["fontname"].lower() for w in line) and sum(len(w["text"]) for w in line) <= 80
                cells = [Cell(f"page {number}, line {n}" + (f", part {i + 1}" if len(segments) > 1 else ""), " ".join(w["text"] for w in seg), i)
                         for i, seg in enumerate(segments)]
                cells[0].gap, cells[0].head = gap, bold and len(segments) == 1
                cells[0].wrapped = flowing and not gap and len(segments) == 1 and not cells[0].head
                flowing = len(segments) == 1 and not cells[0].head
                pieces.append((line[0]["top"], [cells]))
                last_bottom = max(w["bottom"] for w in line)
            for _, block in sorted(pieces, key=lambda p: p[0]):
                rows.extend(block)
    if not rows:
        raise Parked("picture", PICTURE)
    notes = []
    if left:
        why = NO_MODEL if ocr is None else f"Only {ocr.max_pages} pages of a file are sent to the model."
        notes.append(f"Page{'s' if len(left) != 1 else ''} {', '.join(map(str, left))} {'have' if len(left) != 1 else 'has'} no text layer and {'were' if len(left) != 1 else 'was'} not read. {why}")
    reader = "pdfplumber" if not scanned else "vision model" if len(images) == total else "pdfplumber and vision model"
    return Document(reader, [Part("document", rows)], notes, scanned=len(scanned))


# ---------------------------------------------------------------------------------------------- plain text
def _text(path: Path, ext: str) -> Document:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise Parked("unreadable", "The text could not be decoded.")
    lines = text.splitlines()
    if ext == ".csv":
        try:
            dialect = csv.Sniffer().sniff("\n".join(lines[:20]), delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        rows = [[Cell(f"line {r}, field {c}", _clean(v), c) for c, v in enumerate(fields, 1) if _clean(v) is not None]
                for r, fields in enumerate(csv.reader(lines, dialect), 1)]
        return Document("csv", [Part("document", rows)])
    rows, blank = [], False
    for r, line in enumerate(lines, 1):
        if not line.strip():
            blank = True
            continue
        rows.append([Cell(f"line {r}", _clean(line), 0, gap=blank)])
        blank = False
    return Document("text", [Part("document", rows)])
