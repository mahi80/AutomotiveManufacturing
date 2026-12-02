"""Building blocks for the format specifications in formats.py and formats_2.py.

c() describes a table column, sheet() a worksheet, fmt() a workbook. P() and W() are fields inside a section.
A formula is written as a template: {name} is a column key, a field key or a named footer row; {r} is the row;
{first} and {last} are the first and last rows of the table; {col} is the column the formula sits in.
"""
from datetime import date as D


def c(key, head, w, kind="text", f=None, hl=None):
    """One table column. kind: text, int, num, pct, date or a list made with L(). f: formula template. hl: words to shade."""
    return dict(key=key, head=head, w=w, kind=kind, f=f, hl=hl)


def L(*items):
    return ("list", list(items))


class Ex:
    """An example entry inside a pre-filled row: shown in grey italics like any other example."""

    def __init__(self, example):
        self.example = example


def sheet(name, **parts):
    return dict(name=name, **parts)


def fmt(no, title, parent, keep, purpose, *sheets):
    return dict(no=no, title=title, parent=parent, keep=keep, purpose=purpose, sheets=list(sheets))


def P(*pairs):
    """Short fields placed two to a row: P(("Label", "example"), ("Label", "example", kind))."""
    return ("pair", [tuple(p) for p in pairs])


def W(label, example, lines=2, kind="text", key=None):
    """One field across the full width, with room for `lines` lines of text."""
    return ("wide", label, example, lines, kind, key)


YN = L("Yes", "No")
R5 = L(1, 2, 3, 4, 5)
R10 = L(1, 2, 3, 4, 5, 6, 7, 8, 9, 10)
AP = L("H", "M", "L")
OPEN = L("Open", "Closed")
PROCESSES = ["M1 Business planning and management review", "M2 Risk, opportunity and compliance", "M3 Internal audit",
             "M4 Corrective action and improvement", "C1 Customer requirements and order review",
             "C2 New product and process development", "C3 Production planning", "C4 Manufacturing", "C5 Inspection and release",
             "C6 Storage, packing and dispatch", "C7 Customer feedback, complaints and warranty",
             "S1 Purchasing and supplier management", "S2 People: competence, training, motivation", "S3 Maintenance and tooling",
             "S4 Calibration and laboratory", "S5 Documents, records and engineering specifications",
             "S6 Environmental management", "S7 Change management"]

MR_EXAMPLES = {
    4: ["One complaint in six months against a target of none. On-time delivery 99.2 percent against 100",
        "The complaint came from late baking after an oven failure (8D-2026-003). Deliveries were late in January while eight lots were replaced",
        "MR-26-02: contingency plans for all key equipment by June"],
    13: ["Breakdown hours 2.6 percent against a target of 2. Mould T-118 ran 11,740 shots past its service interval",
         "Service intervals are tracked by hand, and nothing stops a press when a service is due", "MR-26-01"],
}

# Formula templates. {name} is a column key, {r} the row, {first}/{last} the first and last table row, {col} the column itself.
STATUS = '=IF({due}{r}="","",IF({done}{r}<>"","Done",IF({due}{r}<TODAY(),"Overdue","Open")))'
SCORE = '=IF(OR({a}{r}="",{b}{r}=""),"",{a}{r}*{b}{r})'
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
