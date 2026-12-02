"""Test files in two house styles, so the pipeline can be run without a single real record.

    DEMO-1   a plant that keeps its records on the kit's formats: six workbooks copied from qms-kit/office/formats.
    DEMO-2   a plant with formats of its own: Excel, Word and PDF files written here, in other words and other layouts,
             from the records of the simulated fastener plant in twin/sim (seed 7).

DEMO-2 is fiction. The plant, its people and its document numbers are made up. Lots, coils, heats, times, reject counts,
the oven failure and the complaint come from the simulation, renumbered in the plant's style (L-0412 becomes B26/0412).
Not from the simulation, and written as examples: the readings of the incoming inspection, target dates, and who did what.

One report, NCR/26/006, exists only as a scan: its page is drawn, stamped, signed, skewed and saved as a picture with no
text in it. It is parked unless a run is given a vision model. scan_facts() is what the page says, as an answer key.

Three faults are planted on purpose, because real files have them and the review has to catch them:
    1. incoming inspection of coil WR-219: one reading is outside its limit, yet the row says OK and the coil is accepted
    2. reject register, lot B26/0401: the rejects by defect do not add up to the total
    3. material rejection note: the label "Supplier" is misspelt
"""
from __future__ import annotations

import datetime as dt
import random
import re
import shutil
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KIT = REPO / "qms-kit" / "office" / "formats"
KIT_FILES = {
    "supplier": ["F-47-incoming-inspection-report.xlsx", "F-48-supplier-corrective-action-request.xlsx"],
    "production": ["F-18-nonconformance-report.xlsx", "F-78-camera-reject-record-by-lot-and-cavity.xlsx"],
    "customer": ["F-52-warranty-and-field-return-register.xlsx", "F-21-8d-problem-solving-report.xlsx"],
}
STAMP = dt.datetime(2026, 1, 31)
PLANT = "EXAMPLE FASTENERS"
TAGLINE = "A fictional plant, for testing. quality@example.com"
PART = "Bolt M10x50 gr. 10.9 Zn"
PEOPLE = {"inspector": "Asha Demo", "approver": "Ravi Sample", "receiving": "Meena Placeholder", "quality": "Vikram Example"}
SCAN = "NCR-26-006 signed scan.pdf"


def lot(name: str) -> str:
    return "B26/" + name[2:]


def coil(name: str) -> str:
    return "WR-" + name[2:]


def heat(name: str) -> int:
    return int(name[2:])


def world() -> dict:
    sys.path.insert(0, str(REPO / "twin" / "sim"))
    from sim import fasteners
    return fasteners.simulate(seed=7)


def _fix(path: Path) -> None:
    """Rewrite an Office file with fixed times inside, so that the same data always gives the same bytes."""
    when = STAMP.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
    parts = []
    with zipfile.ZipFile(path) as source:
        for name in source.namelist():
            data = source.read(name)
            if name == "docProps/core.xml":
                data = re.sub(rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*(</dcterms:)", lambda m: m.group(1) + when + m.group(2), data)
            if name == "word/settings.xml":                           # python-docx's template leaves out an attribute the schema requires
                data = data.replace(b'<w:zoom w:val="bestFit"/>', b'<w:zoom w:val="bestFit" w:percent="100"/>')
            parts.append((name, data))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as target:
        for name, data in parts:
            info = zipfile.ZipInfo(name, date_time=STAMP.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(info, data)


# ---------------------------------------------------------------------------------------------- DEMO-1
def kit_inbox(out: Path) -> Path:
    inbox = Path(out) / "DEMO-1"
    for folder, names in KIT_FILES.items():
        (inbox / folder).mkdir(parents=True, exist_ok=True)
        for name in names:
            shutil.copyfile(KIT / name, inbox / folder / name)
    return inbox


# ---------------------------------------------------------------------------------------------- DEMO-2: Excel
def _sheet_style(ws, widths: list[float]):
    from openpyxl.utils import get_column_letter
    for n, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(n)].width = width
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True                  # prints one page wide


def _incoming(w: dict, path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    bold, plain = Font(name="Arial", size=10, bold=True), Font(name="Arial", size=10)
    line = Side(style="thin", color="808080")
    box = Border(left=line, right=line, top=line, bottom=line)
    rng = random.Random(218)
    wb = Workbook()
    wb.remove(wb.active)
    coils = {c["coil"]: c for c in w["coils"]}
    for n, name in enumerate(("C-218", "C-219")):
        c, ws = coils[name], wb.create_sheet(coil(name))
        _sheet_style(ws, [16, 34, 10, 14, 16, 16, 9, 9, 9, 10, 24])
        ws["A1"], ws["A2"], ws["H2"] = PLANT, "Goods Receipt Inspection Report", "QA/FM/07 Rev 3"
        ws["A1"].font = Font(name="Arial", size=14, bold=True)
        ws["A2"].font = Font(name="Arial", size=11, bold=True)
        pairs = [("GRN No.", f"GRN/26/{31 + n:04d}", "Receipt Date", c["received"].date()),
                 ("Vendor", "Wire mill S-02", "PO No.", "PO/25/1187"),
                 ("Item", "Wire rod 9.0 mm, alloy steel for grade 10.9", "Mill TC No.", f"TC {4471 + 31 * n}"),
                 ("Heat No.", heat(c["heat"]), "Coil No.", coil(name)),
                 ("Qty recd.", "1 coil", "Time", c["received"].time())]
        for r, (a, b, d, e) in enumerate(pairs, 4):
            ws.cell(r, 1, a).font, ws.cell(r, 4, d).font = bold, bold
            ws.cell(r, 2, b).font, ws.cell(r, 5, e).font = plain, plain
            ws.cell(r, 2).alignment = ws.cell(r, 5).alignment = Alignment(horizontal="left")
        ws["E4"].number_format, ws["E8"].number_format = "dd-mm-yyyy", "hh:mm"
        heads = ["Sr", "Parameter", "Spec Min", "Spec Max", "UOM", "Instrument", "Obs 1", "Obs 2", "Obs 3", "Result", "Remarks"]
        for col, text in enumerate(heads, 1):
            cell = ws.cell(10, col, text)
            cell.font, cell.border, cell.fill = bold, box, PatternFill("solid", start_color="D9D9D9")
        diameters = [round(rng.gauss(9.0, 0.012), 2) for _ in range(3)]
        if name == "C-219":
            diameters[1] = 9.06                                       # planted fault 1: outside 8.95 to 9.05, and still marked OK
        rows = [(1, "Wire diameter", 8.95, 9.05, "mm", "Micrometer MC-07", *diameters, "OK", None),
                (2, "Tensile strength", None, 600, "MPa", "UTM", *[round(rng.gauss(550, 4)) for _ in range(3)], "OK", None),
                (3, "Surface: seams, laps, rust", None, None, None, "Visual", None, None, None, "OK", "Checked over 3 turns of the coil"),
                (4, "Mill test certificate", None, None, None, "Document check", None, None, None, "OK", "Grade and heat agree with the tag")]
        for r, row in enumerate(rows, 11):
            for col, value in enumerate(row, 1):
                cell = ws.cell(r, col, value)
                cell.font, cell.border = plain, box
        for r, (a, b, d, e) in enumerate([("Disposition", "Accepted", "Inspected by", PEOPLE["inspector"]), ("Stores location", "RM bay 2", "Approved by", PEOPLE["approver"])], 16):
            ws.cell(r, 1, a).font, ws.cell(r, 4, d).font = bold, bold
            ws.cell(r, 2, b).font, ws.cell(r, 5, e).font = plain, plain
    wb.properties.creator, wb.properties.created, wb.properties.modified = PLANT, STAMP, STAMP
    wb.save(path)
    _fix(path)


def _registers(w: dict, path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Border, Font, PatternFill, Side

    bold, plain = Font(name="Arial", size=10, bold=True), Font(name="Arial", size=10)
    line = Side(style="thin", color="808080")
    box, grey = Border(left=line, right=line, top=line, bottom=line), PatternFill("solid", start_color="D9D9D9")
    wb = Workbook()

    ws = wb.active
    ws.title = "FI rejections"
    _sheet_style(ws, [12, 8, 12, 13, 9, 9, 9, 11, 11, 11, 20, 26])
    ws["A1"] = f"{PLANT}: Final Inspection Rejection Register"
    ws["A1"].font = Font(name="Arial", size=12, bold=True)
    for col, (label, value) in zip((1, 4), (("Stage:", "Final inspection"), ("Part:", PART))):
        ws.cell(2, col, label).font, ws.cell(2, col + 1, value).font = bold, plain
    heads = ["Date", "Time", "Lot No", "Customer", "Coil", "Insp Qty", "Rej Qty", "Thread NG", "Head crack", "Plating NG", "Insp by", "Remarks"]
    for col, text in enumerate(heads, 1):
        cell = ws.cell(4, col, text)
        cell.font, cell.border, cell.fill = bold, box, grey
    chosen = [l for l in w["lots"] if 395 <= int(l["lot"][2:]) <= 420]
    for r, l in enumerate(sorted(chosen, key=lambda l: (l["t"]["inspect"], l["lot"])), 5):
        found, t = l["rejects"]["inspect"], l["t"]["inspect"]
        total = sum(found.values()) + (1 if l["lot"] == "L-0401" else 0)      # planted fault 2: one more than the columns add up to
        by = PEOPLE["inspector"] if 6 <= t.hour < 14 else PEOPLE["receiving"] if 14 <= t.hour < 22 else PEOPLE["approver"]
        row = [t.date(), t.time(), lot(l["lot"]), l["order"], coil(l["coil"]), 5000, total,
               found["Thread gauge fail"], found["Head crack (camera)"], found["Coating defect (camera)"], by, None]
        for col, value in enumerate(row, 1):
            cell = ws.cell(r, col, value)
            cell.font, cell.border = plain, box
        ws.cell(r, 1).number_format, ws.cell(r, 2).number_format = "dd-mm-yyyy", "hh:mm"

    ws = wb.create_sheet("Customer complaints")
    _sheet_style(ws, [5, 12, 13, 13, 24, 6, 44, 11, 8, 12, 16, 50, 11, 12, 9])
    ws["A1"] = f"{PLANT}: Customer Complaint Register"
    ws["A1"].font = Font(name="Arial", size=12, bold=True)
    heads = ["Sl", "Date Recd", "Customer", "Complaint No", "Part", "Qty", "Complaint", "Lot/Batch", "Safety (Y/N)", "Analysis Date", "Conclusion", "Root Cause", "8D Ref", "Reply Date", "Status"]
    for col, text in enumerate(heads, 1):
        cell = ws.cell(3, col, text)
        cell.font, cell.border, cell.fill = bold, box, grey
    for r, c in enumerate(w["complaints"], 4):
        row = [r - 3, c["received"].date(), c["customer"], f"CC/26/{r - 2:03d}", PART, c["cracked"], c["issue"], lot(c["lot"]), "Y",
               c["received"].date() + dt.timedelta(days=1), "Fault confirmed", w["truth"]["root_cause"], "8D/26/003", None, "Open"]
        for col, value in enumerate(row, 1):
            cell = ws.cell(r, col, value)
            cell.font, cell.border = plain, box
        for col in (2, 10):
            ws.cell(r, col).number_format = "dd-mm-yyyy"
    wb.properties.creator, wb.properties.created, wb.properties.modified = PLANT, STAMP, STAMP
    wb.save(path)
    _fix(path)


# ---------------------------------------------------------------------------------------------- DEMO-2: Word
def _new_docx():
    import docx
    document = docx.Document()
    document.core_properties.author = document.core_properties.last_modified_by = PLANT
    document.core_properties.created = document.core_properties.modified = STAMP
    header = document.sections[0].header
    header.is_linked_to_previous = False
    header.paragraphs[0].text = f"{PLANT}. {TAGLINE}"
    return document


def _pairs_table(document, rows: list[tuple]):
    table = document.add_table(rows=0, cols=len(rows[0]))
    table.style = "Table Grid"
    for row in rows:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            cell.text = str(text)
    return table


def _rejection_note(w: dict, path: Path) -> None:
    lots = [l for l in w["lots"] if l["coil"] == "C-217"]
    seams = sum(l["rejects"]["wire"]["Surface seam"] for l in lots)
    received = next(c for c in w["coils"] if c["coil"] == "C-217")["received"]
    d = _new_docx()
    d.add_heading("MATERIAL REJECTION NOTE", level=1)
    _pairs_table(d, [("MRN No.", "MRN/26/004"), ("Date", "06.01.2026"),
                     ("Suplier", "Wire mill S-02"),                    # planted fault 3: the label is misspelt
                     ("Material", "Wire rod 9.0 mm, alloy steel for grade 10.9"), ("Heat No.", heat(lots[0]["heat"])), ("Coil No.", coil("C-217")),
                     ("Received on", received.strftime("%d.%m.%Y")), ("Qty rejected", f"{seams} pcs of {len(lots) * 5000:,}"), ("Detected at", "Cold heading, header H-3")])
    d.add_paragraph()
    d.add_heading("Nature of defect", level=2)
    d.add_paragraph(f"Surface seams along the wire. {seams} headed blanks were rejected for seams in lots {lot(lots[0]['lot'])} to {lot(lots[-1]['lot'])}, "
                    f"all made from coil {coil('C-217')}.")
    d.add_heading("Requirement", level=2)
    d.add_paragraph("Purchase specification for wire rod: surface free of seams, laps and rust.")
    d.add_heading("Action on material", level=2)
    d.add_paragraph("The coil is used up. Rejected pieces scrapped. The cost of the rejected pieces will be debited.")
    d.add_paragraph("Reply required by: 20.01.2026")
    d.add_paragraph("Reply to: quality@example.com")
    d.add_heading("Supplier's reply", level=2)
    d.add_paragraph("Containment at supplier: ")
    d.add_paragraph("Root cause: ")
    d.add_paragraph("Corrective action: ")
    d.add_paragraph()
    d.add_paragraph(f"Raised by: {PEOPLE['receiving']}, Receiving Inspection")
    d.save(path)
    _fix(path)


def _eight_d(w: dict, path: Path) -> None:
    from docx.shared import Inches

    late = [l for l in w["lots"] if l["wait_h"] > 4]
    c, m = w["complaints"][0], w["maintenance"][0]
    at_a = [l for l in late if l["shipped_to"] == "Customer A"]
    at_b = [l for l in late if l["shipped_to"] == "Customer B"]
    held = [l for l in late if not l["shipped_to"]]
    d = _new_docx()
    d.add_heading("8D REPORT", level=1)
    _pairs_table(d, [("8D No", "8D/26/003", "Date Opened", c["received"].strftime("%d.%m.%Y")),
                     ("Customer", c["customer"], "Complaint Ref", "CC/26/002"),
                     ("Part", PART, "Champion", PEOPLE["quality"])])
    d.add_heading("D1 Team", level=2)
    d.add_paragraph(f"{PEOPLE['quality']} (Quality), {PEOPLE['approver']} (Plating), {PEOPLE['inspector']} (Final inspection), Maintenance in-charge.")
    d.add_heading("D2 Problem Description", level=2)
    d.add_paragraph(f"{c['issue']}. Lot {lot(c['lot'])}.")
    d.add_paragraph(f"Lots affected: {lot(late[0]['lot'])} to {lot(late[-1]['lot'])} ({len(late)} lots, {len(late) * 5000:,} pcs)")
    d.add_paragraph(f"Found at: {c['customer']} assembly, {c['received']:%d.%m.%Y %H:%M}")
    by_coil: dict[tuple, list] = {}
    for l in late:
        by_coil.setdefault((l["coil"], l["heat"]), []).append(l)
    d.add_paragraph("Traceability: " + "; ".join(f"lots {lot(ls[0]['lot'])} to {lot(ls[-1]['lot'])} from coil {coil(k[0])}, heat {heat(k[1])}" for k, ls in by_coil.items()) + ".")
    d.add_heading("D3 Containment Action", level=2)
    d.add_paragraph(f"Oven and plating records checked for every lot plated from {m['from']:%d.%m.%Y}. Lots {lot(at_a[0]['lot'])} to {lot(at_a[-1]['lot'])} at Customer A and "
                    f"lot {lot(at_b[0]['lot'])} at Customer B blocked for return. Lots {', '.join(lot(l['lot']) for l in held)} held in the plant.")
    d.add_paragraph(f"Containment verified on: {(c['received'] + dt.timedelta(days=1)):%d.%m.%Y}")
    d.add_heading("D4 Root Cause", level=2)
    d.add_paragraph(f"Why it happened: The heater of oven O-2 failed at {m['from']:%H:%M} on {m['from']:%d.%m.%Y} and was repaired at {m['to']:%H:%M} on {m['to']:%d.%m.%Y}. "
                    f"Plating kept running, so {len(late)} lots waited {min(l['wait_h'] for l in late):.1f} to {max(l['wait_h'] for l in late):.1f} hours before baking, "
                    "against a limit of 4 hours. Hydrogen stayed in the steel (hydrogen embrittlement).")
    d.add_paragraph("Why it was not detected: Hardness, tensile and thread checks at final inspection cannot find hydrogen embrittlement. "
                    "The waiting time was written in the operator log only; nothing stopped a late lot from being released.")
    d.add_heading("D5 Corrective Action", level=2)
    d.add_paragraph("Three actions: stop plating when the oven is down, raise an alarm on the waiting time, and block the release of a lot that waited too long.")
    actions = [("Stop loading the plating line when oven O-2 is not ready", "Maintenance in-charge", "30.01.2026"),
               ("Alarm when a lot has waited too long between plating and baking", PEOPLE["approver"], "30.01.2026"),
               ("Block the release of any lot that waited more than 4 hours; add the check to final inspection", PEOPLE["quality"], "23.01.2026")]
    table = _pairs_table(d, [("Sl", "Action", "Resp.", "Target Date", "Completion Date", "Evidence")] + [(n, a, who, due, "", "") for n, (a, who, due) in enumerate(actions, 1)])
    for cell in table.rows[0].cells:
        for run in cell.paragraphs[0].runs:
            run.bold = True
    table.autofit = False
    widths = (0.35, 2.2, 1.1, 0.8, 1.05, 0.5)
    for column, inches in zip(table.columns, widths):                 # Word reads the cell widths, LibreOffice the column widths
        column.width = Inches(inches)
    for row in table.rows:
        for cell, inches in zip(row.cells, widths):
            cell.width = Inches(inches)
    d.add_heading("D6 Verification", level=2)
    d.add_paragraph("Pending. To be verified over the lots made after the actions are in place.")
    d.add_heading("D7 Prevention", level=2)
    d.add_paragraph("Pending. PFMEA and control plan for baking to be revised.")
    d.add_heading("D8 Closure", level=2)
    d.add_paragraph("Closed on: ")
    d.save(path)
    _fix(path)


def _handover(w: dict, path: Path) -> None:
    m = w["maintenance"][0]
    late = [l for l in w["lots"] if l["wait_h"] > 4]
    d = _new_docx()
    d.add_heading("SHIFT HANDOVER NOTE", level=1)
    d.add_paragraph(f"Night shift, {m['from']:%d.%m.%Y} to {m['to']:%d.%m.%Y}. Plating and baking.")
    d.add_paragraph(f"Oven O-2: heater failed at {m['from']:%H:%M}. Maintenance called. Repaired at {m['to']:%H:%M}.")
    d.add_paragraph("Plating line P-1: ran through the night.")
    d.add_paragraph(f"Lots waiting in front of the oven at {m['to']:%H:%M}: {len(late)}. All loaded after the repair.")
    d.add_paragraph("Nothing else to report.")
    d.save(path)
    _fix(path)


# ---------------------------------------------------------------------------------------------- DEMO-2: PDF and pictures
def _ncr_pdf(target, f: dict) -> None:
    """A non-conformance report as the plant prints it. target: a path or an open file."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    body = ParagraphStyle("body", fontName="Helvetica", fontSize=10, leading=13)
    head = ParagraphStyle("head", fontName="Helvetica-Bold", fontSize=10, leading=13, spaceBefore=9, spaceAfter=2)
    title = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=14, leading=18)
    small = ParagraphStyle("small", fontName="Helvetica", fontSize=8, leading=10)

    def pairs(rows):
        table = Table(rows, colWidths=[85 * mm, 85 * mm])
        table.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 10), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 2), ("TOPPADDING", (0, 0), (-1, -1), 2)]))
        return table

    details = Table([["Part", f["part"]], ["Lot No.", f["lot"]], ["Stage", f["station"]], ["Qty affected", f["quantity_affected"]], ["Detected at", f["found_at"]]],
                    colWidths=[40 * mm, 130 * mm])
    details.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 10), ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 10), ("GRID", (0, 0), (-1, -1), 0.6, colors.black)]))
    closing = [[f"Despatched to customer: {f['shipped']}", f"Customer informed: {f['customer_told']}" if f.get("customer_told") else ""],
               [f"Disposition: {f['decision']}", f"Decided by: {f['decided_by']}"]] + ([[f"8D ref: {f['ref']}", ""]] if f.get("ref") else [])
    story = [
        Paragraph(PLANT, title), Paragraph(TAGLINE, small), Spacer(1, 6), Paragraph("NON-CONFORMANCE REPORT", title), Spacer(1, 6),
        pairs([[f"NCR No: {f['report_no']}", f"Date: {f['date']}"], [f"Raised by: {f['raised_by']}", "Dept: Quality"]]), Spacer(1, 6), details,
        Paragraph("Description of non-conformance", head), Paragraph(f["defect"], body),
        Paragraph("Requirement", head), Paragraph(f["requirement"], body),
        Paragraph("How detected", head), Paragraph(f["how_found"], body),
        Paragraph("Immediate action", head), Paragraph(f["containment"], body),
        Spacer(1, 8), pairs(closing),
    ]
    SimpleDocTemplate(target, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
                      title=f["report_no"], author=PLANT, invariant=1).build(story)


def _ncr(w: dict, path: Path) -> None:
    late = [l for l in w["lots"] if l["wait_h"] > 4]
    c, m = w["complaints"][0], w["maintenance"][0]
    at_a = [l for l in late if l["shipped_to"] == "Customer A"]
    at_b = [l for l in late if l["shipped_to"] == "Customer B"]
    held = [l for l in late if not l["shipped_to"]]
    day = c["received"].strftime("%d.%m.%Y")
    _ncr_pdf(str(path), {
        "report_no": "NCR/26/007", "date": day, "raised_by": PEOPLE["quality"], "part": PART, "lot": lot(c["lot"]), "station": "Baking after plating, oven O-2",
        "quantity_affected": f"{len(late)} lots, {len(late) * 5000:,} pcs ({lot(late[0]['lot'])} to {lot(late[-1]['lot'])})", "found_at": "Customer",
        "defect": f"Lots {lot(late[0]['lot'])} to {lot(late[-1]['lot'])} waited {min(l['wait_h'] for l in late):.1f} to {max(l['wait_h'] for l in late):.1f} hours between plating and baking. "
                  f"The heater of oven O-2 failed at {m['from']:%H:%M} on {m['from']:%d.%m.%Y} and was repaired at {m['to']:%H:%M} on {m['to']:%d.%m.%Y}. Plating was not stopped.",
        "requirement": "Control plan: start baking within 4 hours of plating.",
        "how_found": f"Complaint from {c['customer']} on {day} at {c['received']:%H:%M}: {c['issue']}, lot {lot(c['lot'])}.",
        "containment": f"Lots {', '.join(lot(l['lot']) for l in held)} held in the plant. Lots {lot(at_a[0]['lot'])} to {lot(at_a[-1]['lot'])} at Customer A and lot {lot(at_b[0]['lot'])} at Customer B "
                       "blocked for return.",
        "shipped": "Yes", "customer_told": f"Customer B, {day}, by {PEOPLE['approver']}", "decision": "Scrap", "decided_by": f"{PEOPLE['quality']}, {day}", "ref": "8D/26/003"})


def scan_facts(w: dict) -> dict:
    """What stands on the scanned report NCR/26/006, as the record read from it should hold it. The answer key for an OCR check."""
    lots = [l for l in w["lots"] if l["coil"] == "C-217"]
    seams = sum(l["rejects"]["wire"]["Surface seam"] for l in lots)
    day, first, last = lots[0]["t"]["heading"], lot(lots[0]["lot"]), lot(lots[-1]["lot"])
    return {
        "report_no": "NCR/26/006", "date": day.date().isoformat(), "raised_by": PEOPLE["inspector"], "found_at": "In process", "part": PART, "lot": first,
        "station": "Cold heading, header H-3", "quantity_affected": f"{seams} pcs in {len(lots)} lots ({first} to {last})",
        "requirement": "Purchase specification for wire rod: surface free of seams, laps and rust.",
        "defect": f"Surface seams along the wire. {seams} headed blanks rejected for seams in lots {first} to {last}, all made from coil {coil('C-217')}, heat {heat(lots[0]['heat'])}.",
        "how_found": "Visual check at cold heading.", "containment": "Rejected blanks scrapped. Supplier to be informed.",
        "shipped": False, "decision": "Scrap", "decided_by": f"{PEOPLE['quality']}, {day:%d.%m.%Y}",
    }


def scan_image(w: dict):
    """The report NCR/26/006 as a scanner would hand it over: the printed page, stamped and signed, a little skewed and noisy."""
    import io

    import pdfplumber
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    f = scan_facts(w)
    printed = io.BytesIO()
    _ncr_pdf(printed, {**f, "date": dt.date.fromisoformat(f["date"]).strftime("%d.%m.%Y"), "shipped": "No"})
    with pdfplumber.open(printed) as pdf:
        page = pdf.pages[0].to_image(resolution=200).original.convert("L")
    draw = ImageDraw.Draw(page)
    rng, x, y = random.Random(26006), 1010, 1090                     # a signature under "Decided by"
    for _ in range(14):
        nx, ny = x + rng.randint(14, 34), y + rng.randint(-26, 26)
        draw.line((x, y, nx, ny), fill=40, width=3)
        x, y = nx, ny
    stamp = Image.new("L", (420, 150), 255)
    ink = ImageDraw.Draw(stamp)
    ink.rounded_rectangle((4, 4, 415, 145), radius=14, outline=70, width=5)
    ink.text((36, 26), "QA CHECKED", fill=70, font=ImageFont.load_default(size=44))
    ink.text((36, 88), f"{dt.date.fromisoformat(f['date']):%d.%m.%Y}", fill=70, font=ImageFont.load_default(size=34))
    stamp = stamp.rotate(-7, expand=True, fillcolor=255)
    page.paste(stamp, (980, 1260), stamp.point(lambda v: 255 if v < 200 else 0))
    page = page.rotate(0.7, resample=Image.BICUBIC, fillcolor=255).filter(ImageFilter.GaussianBlur(0.7))
    grain = Image.frombytes("L", page.size, random.Random(7).randbytes(page.width * page.height))
    return Image.blend(page, grain, 0.07)


def write_scan(w: dict, path: Path) -> None:
    """A PDF that holds only the picture of a page, with no text in it: what a signed and scanned report is to the pipeline."""
    import io

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    jpeg = io.BytesIO()
    scan_image(w).save(jpeg, "JPEG", quality=70)
    jpeg.seek(0)
    sheet = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    sheet.drawImage(ImageReader(jpeg), 0, 0, width=A4[0], height=A4[1])
    sheet.save()


def _photo(path: Path) -> None:
    """A drawn stand-in for a photo of a fracture face. Not a photograph."""
    from PIL import Image, ImageDraw

    picture = Image.new("RGB", (640, 480))
    draw = ImageDraw.Draw(picture)
    for y in range(480):
        shade = 70 + y // 4
        draw.line((0, y, 640, y), fill=(shade, shade, shade + 6))
    draw.ellipse((170, 90, 470, 390), fill=(150, 150, 156), outline=(60, 60, 60), width=4)
    rng, x, y = random.Random(412), 190, 240
    while x < 450:
        nx, ny = x + rng.randint(8, 22), y + rng.randint(-16, 16)
        draw.line((x, y, nx, ny), fill=(35, 30, 30), width=3)
        x, y = nx, ny
    picture.save(path, "JPEG", quality=85)


def partner_inbox(out: Path) -> Path:
    w = world()
    inbox = Path(out) / "DEMO-2"
    for folder in ("incoming", "production", "customer"):
        (inbox / folder).mkdir(parents=True, exist_ok=True)
    _incoming(w, inbox / "incoming" / "Incoming-inspection-Jan-2026.xlsx")
    (inbox / "incoming" / "sent again").mkdir(exist_ok=True)           # the same file, received a second time
    shutil.copyfile(inbox / "incoming" / "Incoming-inspection-Jan-2026.xlsx", inbox / "incoming" / "sent again" / "Incoming-inspection-Jan-2026.xlsx")
    _rejection_note(w, inbox / "incoming" / "MRN-26-004 seams coil WR-217.docx")
    _registers(w, inbox / "production" / "Quality-registers-Jan-2026.xlsx")
    _ncr(w, inbox / "production" / "NCR-26-007.pdf")
    _handover(w, inbox / "production" / "Shift-handover-06-Jan.docx")
    _eight_d(w, inbox / "customer" / "8D-26-003.docx")
    write_scan(w, inbox / "production" / SCAN)
    _photo(inbox / "customer" / "fracture-photo.jpg")
    return inbox


def write(out: Path) -> dict[str, Path]:
    return {"DEMO-1": kit_inbox(out), "DEMO-2": partner_inbox(out)}
