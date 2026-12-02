import datetime as dt

import pytest

from intake import readers


def cells(part):
    return [[(c.where, c.value) for c in row] for row in part.rows if row]


def test_excel_a_merged_block_is_one_cell_and_hidden_sheets_are_not_read(tmp_path):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Form"
    ws["A1"], ws["C1"], ws["A2"], ws["F2"], ws["A3"] = "Report no.", "R-1", "Remarks", "Date", dt.datetime(2026, 1, 7)
    for block in ("A1:B1", "C1:E1", "A2:B2", "C2:E2", "F2:G2"):
        ws.merge_cells(block)
    wb.create_sheet("Lists").sheet_state = "hidden"
    wb["Lists"]["A1"] = "secret"
    wb.save(tmp_path / "form.xlsx")
    document = readers.read(tmp_path / "form.xlsx")
    assert [p.name for p in document.parts] == ["Form"] and "Lists" in document.notes[0]
    # the empty merged block C2:E2 keeps its place between "Remarks" and "Date", so "Date" is not taken for the remark
    assert cells(document.parts[0]) == [[("A1", "Report no."), ("C1", "R-1")], [("A2", "Remarks"), ("C2", None), ("F2", "Date")], [("A3", dt.date(2026, 1, 7))]]
    assert document.parts[0].place(document.parts[0].rows[0][1]) == "Form!C1"


def test_excel_a_workbook_that_was_never_calculated_is_reported(tmp_path):
    from openpyxl import Workbook
    wb = Workbook()
    wb.active["A1"], wb.active["B1"] = 2, "=A1*2"
    wb.save(tmp_path / "raw.xlsx")
    assert "None of the 1 formulas" in readers.read(tmp_path / "raw.xlsx").notes[0]


def test_word_headings_tables_and_the_page_header_come_in_reading_order(tmp_path):
    import docx
    d = docx.Document()
    d.sections[0].header.is_linked_to_previous = False
    d.sections[0].header.paragraphs[0].text = "Plant letterhead"
    d.add_heading("Findings", level=2)
    d.add_paragraph("First paragraph.")
    d.add_paragraph()
    d.add_paragraph("After a blank line.")
    table = d.add_table(rows=1, cols=3)
    table.rows[0].cells[0].merge(table.rows[0].cells[1]).text = "Wide"
    table.rows[0].cells[2].text = "Last"
    d.save(tmp_path / "note.docx")
    rows = readers.read(tmp_path / "note.docx").parts[0].rows
    assert [c.value for row in rows for c in row] == ["Plant letterhead", "Findings", "First paragraph.", "After a blank line.", "Wide", "Last"]
    assert rows[0][0].where == "page header, paragraph 1" and rows[1][0].head and not rows[2][0].head
    assert rows[3][0].gap and not rows[2][0].gap
    assert [c.where for c in rows[4]] == ["table 1, row 1, cell 1", "table 1, row 1, cell 3"]       # the merged cell is listed once


def test_pdf_a_line_is_split_at_wide_gaps_and_ruled_tables_are_read_as_tables(inboxes):
    rows = readers.read(inboxes["DEMO-2"] / "production" / "NCR-26-007.pdf").parts[0].rows
    values = [[c.value for c in row] for row in rows]
    assert ["NCR No: NCR/26/007", "Date: 08.01.2026"] in values and ["Lot No.", "B26/0412"] in values
    pair = next(row for row in rows if row[0].value.startswith("NCR No"))
    assert [c.where for c in pair] == ["page 1, line 4, part 1", "page 1, line 4, part 2"]
    heading = next(row[0] for row in rows if row[0].value == "Description of non-conformance")
    assert heading.head
    wrapped = [row[0] for row in rows if row[0].wrapped]
    assert wrapped and all(not c.head for c in wrapped)


def test_csv_is_read_with_its_own_delimiter(tmp_path):
    (tmp_path / "export.csv").write_text("Lot No;Insp Qty;Rej Qty\nB26/0412;5000;118\n", encoding="utf-8")
    rows = readers.read(tmp_path / "export.csv").parts[0].rows
    assert [c.value for c in rows[1]] == ["B26/0412", "5000", "118"] and rows[1][2].col == 3


@pytest.mark.parametrize("name, content, status", [
    ("photo.jpg", b"\xff\xd8\xff\xe0 not really a photo", "needs_ocr"),
    ("old.xls", b"\xd0\xcf\x11\xe0", "unsupported"),
    ("mail.msg", b"x", "unsupported"),
    ("broken.xlsx", b"this is not a zip file", "unreadable"),
    ("broken.docx", b"PK\x03\x04 cut short", "unreadable"),
    ("broken.pdf", b"not a pdf", "unreadable"),
])
def test_a_file_that_cannot_be_read_is_parked_with_a_reason(tmp_path, name, content, status):
    (tmp_path / name).write_bytes(content)
    with pytest.raises(readers.Parked) as parked:
        readers.read(tmp_path / name)
    assert parked.value.status == status and len(parked.value.reason) > 20


def test_a_scan_has_no_text_layer_and_is_parked_for_ocr(inboxes):
    with pytest.raises(readers.Parked) as parked:
        readers.read(inboxes["DEMO-2"] / "production" / "NCR-26-006 signed scan.pdf")
    assert parked.value.status == "needs_ocr"
