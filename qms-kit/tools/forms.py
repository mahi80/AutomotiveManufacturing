"""Builds the Excel formats of the kit from the specifications in formats/formats.py, formats_2.py and formats_3.py.

Every workbook follows one layout so that a user who has seen one format can use them all:
a title band, a line saying which procedure the format belongs to, a legend, cream cells to
type in, grey italic example entries to overwrite, and light grey cells that hold formulas.
"""
import itertools
import math
from datetime import date, datetime

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as letter
from openpyxl.worksheet.datavalidation import DataValidation

FONT = "Arial"
NAVY, BAND, LABEL, INPUT, CALC, GREY, LINE = "1F3A5F", "D5DEE9", "E8EEF5", "FFF8E1", "F2F2F2", "6B7280", "9AA5B1"
DATE_FMT = "DD-MMM-YYYY"
NUMBER_FMT = {"date": DATE_FMT, "int": "0", "big": "#,##0", "num": "0.0", "num2": "0.00", "num3": "0.000", "pct": "0%", "pct1": "0.0%",
              "time": "hh:mm", "dur": "[h]:mm",          # a time of day, and a duration in hours and minutes
              "mark": "@"}                               # a short mark such as OK or initials: text, centred
SHADE = {"red": "F8CBAD", "amber": "FFE699", "green": "C6E0B4"}
RED = {"High", "Red", "Overdue", "Does not comply", "Not effective", "NG", "Not approved", "Major", "Expired", "Fail",
       "Renew now", "Bypassed with approval", "Under repair", "Lapsed", "Not passed", "On hold", "Removed", "Not accepted"}
AMBER = {"Medium", "Yellow", "Due within 30 days", "Conditional", "Minor", "Open", "Pending", "Partly", "In training",
         "Passed with open points", "Not yet due", "Planned"}
GREEN = {"Low", "Green", "OK", "Complies", "Effective", "Approved", "Closed", "Done", "Pass", "Qualified", "Passed", "In use", "Accepted"}
LEGEND = ("How to fill: type in the cream cells and in the white table rows. Grey italic text is an example from the simulated "
          "plants in this repository: overwrite or delete it. Light grey cells hold formulas: leave them as they are.")

_side = Side(style="thin", color=LINE)
BOX = Border(left=_side, right=_side, top=_side, bottom=_side)


def _fill(colour):
    return PatternFill("solid", start_color=colour, end_color=colour)


def _font(size=10, bold=False, italic=False, colour="000000"):
    return Font(name=FONT, size=size, bold=bold, italic=italic, color=colour)


def _shade_for(word):
    return SHADE["red"] if word in RED else SHADE["amber"] if word in AMBER else SHADE["green"] if word in GREEN else None


class _Lists:
    """Drop-down lists live on a hidden sheet so that items may contain commas and lists may be long."""

    def __init__(self, wb):
        self.wb, self.ws, self.refs = wb, None, {}

    def ref(self, items):
        key = tuple(str(i) for i in items)
        if key not in self.refs:
            if self.ws is None:
                self.ws = self.wb.create_sheet("Lists")
                self.ws.sheet_state = "hidden"
            col = len(self.refs) + 1
            for i, item in enumerate(items, 1):
                self.ws.cell(row=i, column=col, value=item).font = _font()
            self.refs[key] = f"=Lists!${letter(col)}$1:${letter(col)}${len(items)}"
        return self.refs[key]


class _Sheet:
    def __init__(self, ws, fmt, spec, company, lists, many):
        self.ws, self.fmt, self.spec, self.lists = ws, fmt, spec, lists
        table = spec.get("table") or []
        width = 11.5 if spec.get("portrait") else 14
        self.cols = table or [dict(key=f"c{i}", head="", w=width) for i in range(8)]
        self.n = len(self.cols)
        longest = lambda head: max((len(word) for word in str(head).replace("-", "- ").split()), default=0)
        self.w = [max(c["w"], round(longest(c["head"]) * 1.12 + 1.5, 1)) for c in self.cols]
        self.fn, run = 0, 0                        # fields and sections use the leading columns up to about 130 characters
        for w in self.w:
            if self.fn >= 4 and run + w > 130:
                break
            self.fn, run = self.fn + 1, run + w
        for i, w in enumerate(self.w, 1):
            ws.column_dimensions[letter(i)].width = w
        self.names = {c["key"]: letter(i) for i, c in enumerate(self.cols, 1)}
        self.addr = {}
        self.named, self.first, self.last = {}, 0, 0
        self.pending = []                          # formulas are filled in at the end, when every address is known
        self.zones = self._zones()
        self.r = 1
        self.header_row = None
        title = f"{fmt['no']}  {fmt['title']}" + (f"  ·  {spec['name']}" if many else "")
        self._cell(1, 1, self.n, title, font=_font(13, True, colour="FFFFFF"), fill=NAVY, align=Alignment(vertical="center", indent=1), border=False, height=26)
        meta = f"{company}  ·  Format {fmt['no']}  ·  Revision 00  ·  Procedure {fmt['parent']}  ·  Keep for: {fmt['keep']}"
        self._cell(2, 1, self.n, meta, font=_font(9, colour=GREY), border=False)
        self._cell(3, 1, self.n, LEGEND, font=_font(9, italic=True, colour=GREY), border=False)
        self.r = 5

    # ---- layout helpers ----------------------------------------------------------------
    def _zones(self):
        """Column edges for label, value, label, value across the grid; None when the grid is too irregular."""
        w = self.w[:self.fn]
        total, best = sum(w), None
        frac = lambda k: sum(w[:k]) / total
        for e1, e2, e3 in itertools.combinations(range(1, self.fn), 3):
            l1, v1, l2, v2 = sum(w[:e1]), sum(w[e1:e2]), sum(w[e2:e3]), sum(w[e3:])
            if min(l1, l2) < 10 or min(v1, v2) < 16:
                continue
            miss = (frac(e1) - 0.22) ** 2 + (frac(e2) - 0.5) ** 2 + (frac(e3) - 0.72) ** 2
            if best is None or miss < best[0]:
                best = (miss, e1, e2, e3)
        return best[1:] if best else None

    def _label_edge(self):
        if self.zones:
            return self.zones[0]
        total, run = sum(self.w[:self.fn]), 0
        for k, w in enumerate(self.w[:self.fn], 1):
            run += w
            if run / total >= 0.2 or k == self.fn - 1:
                return k
        return 1

    def _lines(self, text, c1, c2, size):
        per = max(4, int(sum(self.w[c1 - 1:c2]) * (1.2 if size <= 9 else 0.95)))
        return sum(max(1, math.ceil(len(part) / per)) for part in str(text).split("\n"))

    def _grow(self, r, lines, size=10, least=None):
        need = max(least or 0, lines * (12.5 if size <= 9 else 13.5) + 5)
        dim = self.ws.row_dimensions[r]
        dim.height = max(dim.height or 0, need)

    def _cell(self, r, c1, c2, value=None, *, font=None, fill=None, align=None, number=None, border=True, height=None):
        ws = self.ws
        for c in range(c1, c2 + 1):
            x = ws.cell(row=r, column=c)
            if border:
                x.border = BOX
            if fill:
                x.fill = _fill(fill)
        cell = ws.cell(row=r, column=c1)
        if isinstance(value, datetime):
            value = value.date()
        if value is not None:
            cell.value = value
        cell.font = font or _font()
        cell.alignment = align or Alignment(horizontal="left", vertical="top", wrap_text=True)
        if isinstance(value, date) and not number:
            number = DATE_FMT
        if number:
            cell.number_format = number
        if c2 > c1:
            ws.merge_cells(start_row=r, start_column=c1, end_row=r, end_column=c2)
        if isinstance(value, str) and not value.startswith("="):
            self._grow(r, self._lines(value, c1, c2, cell.font.size), cell.font.size, height)
        elif height:
            self._grow(r, 1, least=height)
        return cell

    def _validate(self, kind, ref):
        if isinstance(kind, tuple) and kind[0] == "list":
            dv = DataValidation(type="list", formula1=self.lists.ref(kind[1]), allow_blank=True)
            dv.error, dv.errorTitle = "Choose a value from the list.", "Not in the list"
            self.ws.add_data_validation(dv)
            dv.add(ref)

    def _input(self, r, c1, c2, example, kind="text", key=None, lines=1):
        number = NUMBER_FMT.get(kind) if isinstance(kind, str) else None
        if isinstance(example, str) and example.startswith("="):      # a calculated field
            cell = self._cell(r, c1, c2, "=0", font=_font(10, True), fill=CALC, number=number, height=13.5 * lines + 5)
            self.pending.append((cell, example, r, letter(c1)))
        else:
            cell = self._cell(r, c1, c2, example, font=_font(10, italic=True, colour=GREY), fill=INPUT, number=number, height=13.5 * lines + 5)
            self._validate(kind, f"{letter(c1)}{r}")
        if key:
            self.addr[key] = f"${letter(c1)}${r}"
        return cell

    # ---- blocks ------------------------------------------------------------------------
    def fields(self, items):
        """Short entries, two to a row where the grid allows. Each item: (label, example[, kind[, key]])."""
        if not items:
            return
        full = [tuple(i) + ("text", None)[len(i) - 2:] for i in items]
        if self.zones:
            e1, e2, e3 = self.zones
            for i in range(0, len(full), 2):
                pair = full[i:i + 2]
                for (label, ex, kind, key), (a, b, c, d) in zip(pair, [(1, e1, e1 + 1, e2), (e2 + 1, e3, e3 + 1, self.fn)]):
                    self._cell(self.r, a, b, label, font=_font(10, True), fill=LABEL)
                    self._input(self.r, c, d, ex, kind, key)
                self.r += 1
        else:
            for label, ex, kind, key in full:
                self.wide(label, ex, 1, kind, key)
        self.r += 1

    def wide(self, label, example, lines=2, kind="text", key=None):
        e = self._label_edge()
        self._cell(self.r, 1, e, label, font=_font(10, True), fill=LABEL)
        self._input(self.r, e + 1, self.fn, example, kind, key, lines)
        self.r += 1

    def sections(self, sections):
        for title, items in sections:
            self._cell(self.r, 1, self.fn, title, font=_font(10, True, colour=NAVY), fill=BAND)
            self.r += 1
            run = []
            for item in items:
                if item[0] == "pair":
                    run.extend(item[1])
                    continue
                if run:
                    self.fields(run)
                    self.r -= 1
                    run = []
                self.wide(*item[1:])
            if run:
                self.fields(run)
                self.r -= 1
            self.r += 1

    def table(self):
        spec, ws = self.spec, self.ws
        if not spec.get("table"):
            return
        if spec.get("chart"):                      # summary, data and chart each print on a page of their own
            from openpyxl.worksheet.pagebreak import Break
            ws.row_breaks.append(Break(id=self.r - 1))
        if spec.get("table_title"):
            self._cell(self.r, 1, self.n, spec["table_title"], font=_font(10, True, colour=NAVY), fill=BAND)
            self.r += 1
        if spec.get("groups"):
            c = 1
            for name, span in spec["groups"]:
                self._cell(self.r, c, c + span - 1, name, font=_font(9, True, colour="FFFFFF"), fill="34557F",
                           align=Alignment(horizontal="center", vertical="center", wrap_text=True))
                c += span
            self.r += 1
        self.header_row = hr = self.r
        for i, col in enumerate(self.cols, 1):
            self._cell(hr, i, i, col["head"], font=_font(9, True, colour="FFFFFF"), fill=NAVY,
                       align=Alignment(horizontal="center", vertical="center", wrap_text=True))
        self._grow(hr, 1, least=30)
        self.r += 1
        first = self.r
        examples, preset, blank = spec.get("ex", []), spec.get("preset", []), spec.get("rows", 15)
        last = first + len(examples) + len(preset) + blank - 1
        self.first, self.last = first, last
        for n in range(last - first + 1):
            r = first + n
            values = examples[n] if n < len(examples) else preset[n - len(examples)] if n < len(examples) + len(preset) else None
            is_example = n < len(examples)
            for i, col in enumerate(self.cols, 1):
                kind = col.get("kind", "text")
                number = NUMBER_FMT.get(kind) if isinstance(kind, str) else None
                narrow = kind in NUMBER_FMT if isinstance(kind, str) else max(len(str(x)) for x in kind[1]) <= 3
                align = Alignment(horizontal="center" if narrow else "left", vertical="top", wrap_text=True)
                value = values[i - 1] if values is not None and i - 1 < len(values) else None
                shown_as_example = is_example or hasattr(value, "example")
                value = getattr(value, "example", value)
                if col.get("f"):
                    self.pending.append((self._cell(r, i, i, "=0", font=_font(9, True), fill=CALC, number=number, align=align), col["f"], r, letter(i)))
                elif shown_as_example:
                    self._cell(r, i, i, value, font=_font(9, italic=True, colour=GREY), number=number, align=align)
                elif value is not None:
                    self._cell(r, i, i, value, font=_font(9), fill=LABEL, number=number, align=align)
                else:
                    self._cell(r, i, i, None, font=_font(9), number=number, align=align)
            self._grow(r, 1, 9, least=20)
        for i, col in enumerate(self.cols, 1):
            ref = f"{letter(i)}{first}:{letter(i)}{last}"
            self._validate(col.get("kind", "text"), ref)
            for word in col.get("hl") or []:
                shade = col["hl"][word] if isinstance(col["hl"], dict) else _shade_for(word)
                if shade:
                    ws.conditional_formatting.add(ref, CellIsRule(operator="equal", formula=[f'"{word}"'], fill=_fill(SHADE.get(shade, shade))))
        self.r = last + 1
        footer = spec.get("footer", [])
        self.named = {entry[2]: self.r + k for k, entry in enumerate(footer) if len(entry) > 2}   # footer rows other rows refer to
        for label, formulas, *_ in footer:
            for i, col in enumerate(self.cols, 1):
                kind = col.get("kind", "text")
                number = formulas.get(col["key"] + ":fmt") or (NUMBER_FMT.get(kind) if isinstance(kind, str) else None)
                if col["key"] in formulas:
                    f = formulas[col["key"]]
                    is_formula = isinstance(f, str) and f.startswith("=")
                    cell = self._cell(self.r, i, i, "=0" if is_formula else f,
                                      font=_font(9, True) if is_formula else _font(9, italic=True, colour=GREY),
                                      fill=CALC if is_formula else INPUT, number=number)
                    if is_formula:
                        self.pending.append((cell, f, self.r, letter(i)))
                else:
                    self._cell(self.r, i, i, label if i == 1 else None, font=_font(9, True), fill=LABEL)
            self._grow(self.r, 1, 9, least=20)
            self.r += 1
        self.r += 1
        if hr <= 14:
            ws.freeze_panes = f"A{hr + 1}"
        if not spec.get("after") and not spec.get("chart"):
            ws.print_title_rows = f"{hr}:{hr}"

    def finish(self):
        """Fills in every formula. {name} is a column letter, a field address or a footer row; {r}, {col}, {first}, {last} as documented."""
        keys = list(self.names) + list(self.addr) + list(self.named)
        clash = {k for k in keys if keys.count(k) > 1 or k in ("r", "col", "first", "last")}
        assert not clash, f"{self.fmt['no']} {self.spec['name']}: names used twice or reserved: {clash}"
        base = dict(self.names, **self.addr, **self.named, first=self.first, last=self.last)
        for cell, template, r, col in self.pending:
            cell.value = template.format_map(dict(base, r=r, col=col))

    def chart(self, spec):
        """A line chart of table columns on a page of its own, under what has been written so far.

        spec: title, cols (column keys), optional x and y axis titles, height, width, and "roles", one per column:
        "data" (the measured series: blue, with markers), "centre" (neutral reference line) or "limit" (red, dashed).
        The blue and the red pass the colour-blind separation check of the chart guidelines used in this repository;
        the dashes and the legend carry the difference as well, so nothing depends on colour alone.
        """
        if not spec:
            return
        from openpyxl.chart import LineChart, Reference
        from openpyxl.chart.axis import ChartLines
        from openpyxl.chart.data_source import NumFmt
        from openpyxl.chart.shapes import GraphicalProperties
        from openpyxl.drawing.line import LineProperties
        from openpyxl.worksheet.pagebreak import Break
        self.ws.row_breaks.append(Break(id=self.r - 1))          # the chart starts a new printed page
        chart = LineChart()
        chart.title, chart.height, chart.width = spec["title"], spec.get("height", 9), spec.get("width", 27)
        chart.y_axis.title, chart.x_axis.title = spec.get("y"), spec.get("x")
        for key in spec["cols"]:
            column = list(self.names).index(key) + 1
            chart.add_data(Reference(self.ws, min_col=column, min_row=self.header_row, max_row=self.last), titles_from_data=True)
        chart.set_categories(Reference(self.ws, min_col=1, min_row=self.first, max_row=self.last))
        chart.roundedCorners = False
        chart.legend.position, chart.legend.overlay = "b", False
        chart.x_axis.delete = chart.y_axis.delete = False
        chart.y_axis.numFmt = NumFmt(formatCode=spec.get("y_format", "0.0"), sourceLinked=False)
        chart.y_axis.majorGridlines = ChartLines(spPr=GraphicalProperties(ln=LineProperties(solidFill="D9D9D9", w=6350)))
        for title in (chart.title, chart.x_axis.title, chart.y_axis.title):
            if title is not None:
                title.overlay = False
        look = {"data": ("257DE0", 19050, None), "centre": ("3D3D3D", 9525, None), "limit": ("DC3C3D", 15875, "dash")}
        for series, role in zip(chart.series, spec.get("roles") or ["data"] * len(chart.series)):
            colour, width, dash = look[role]
            series.smooth = False
            line = series.graphicalProperties.line
            line.solidFill, line.width = colour, width
            if dash:
                line.dashStyle = dash
            series.marker.symbol = "circle" if role == "data" else "none"
            if role == "data":
                series.marker.size = 6
                series.marker.graphicalProperties = GraphicalProperties(solidFill=colour, ln=LineProperties(solidFill="FFFFFF", w=9525))
        self.ws.add_chart(chart, f"A{self.r + 1}")              # one row down, so that the frame stays clear of the page break
        self.r += int(chart.height * 2) + 3

    def notes(self, notes):
        if not notes:
            return
        self._cell(self.r, 1, self.n, "Notes", font=_font(10, True, colour=NAVY), fill=BAND)
        self.r += 1
        for note in notes:
            self._cell(self.r, 1, self.n, note, font=_font(9), border=False)
            self.r += 1
        self.r += 1

    def sign(self, roles):
        if not roles:
            return
        step = self.n / len(roles)
        edges = [round(step * k) for k in range(len(roles) + 1)]
        for k, role in enumerate(roles):
            a, b = edges[k] + 1, max(edges[k] + 1, edges[k + 1])
            self._cell(self.r, a, b, role, font=_font(9, True), fill=LABEL)
            self._cell(self.r + 1, a, b, None, fill=INPUT, height=30)
        self._cell(self.r + 2, 1, self.n, "Name, signature and date in each box.", font=_font(8, italic=True, colour=GREY), border=False)
        self.r += 4

    def page(self, company):
        ws, fmt = self.ws, self.fmt
        ws.page_setup.orientation = "portrait" if self.spec.get("portrait") else "landscape"
        ws.page_setup.paperSize = ws.PAPERSIZE_A3 if self.spec.get("a3") else ws.PAPERSIZE_A4
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, (1 if self.spec.get("one_page") else 0)     # one_page: a sheet that must stay on one page
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_margins.left = ws.page_margins.right = 0.4
        ws.page_margins.top, ws.page_margins.bottom, ws.page_margins.footer = 0.5, 0.75, 0.35
        ws.oddFooter.left.text = f"{fmt['no']} Rev 00"
        ws.oddFooter.center.text = company
        ws.oddFooter.right.text = "Page &P of &N"
        ws.sheet_view.showGridLines = False
        ws.sheet_view.zoomScale = 90


def build_workbook(fmt, path, company="[Company]", stamp=datetime(2026, 12, 2)):
    wb = Workbook()
    wb.remove(wb.active)
    wb.properties.title, wb.properties.creator = f"{fmt['no']} {fmt['title']}", "Assay QMS kit"
    wb.properties.created = wb.properties.modified = stamp
    lists = _Lists(wb)
    for spec in fmt["sheets"]:
        ws = wb.create_sheet(spec["name"][:31])
        sheet = _Sheet(ws, fmt, spec, company, lists, len(fmt["sheets"]) > 1)
        sheet.fields(spec.get("fields", []))
        sheet.sections(spec.get("sections", []))
        sheet.table()
        sheet.sections(spec.get("after", []))
        sheet.chart(spec.get("chart"))
        sheet.sign(spec.get("sign", []))
        sheet.notes(spec.get("notes", []))
        sheet.finish()
        sheet.page(company)
    if lists.ws is not None:                       # keep the hidden lists sheet last
        wb.move_sheet(lists.ws, offset=len(wb.sheetnames))
    wb.active = 0
    wb.save(path)


def file_name(fmt):
    slug = "".join(ch if ch.isalnum() else "-" for ch in fmt["title"].lower())
    while "--" in slug:
        slug = slug.replace("--", "-")
    return f"{fmt['no']}-{slug.strip('-')}.xlsx"


def index_markdown(formats):
    out = ["# Formats and registers", "",
           "Each format is an Excel workbook in `office/formats/`, built from the specifications in `formats.py` (F-01 to F-29), `formats_2.py` (F-30 to F-61) "
           "and `formats_3.py` (F-62 to F-83, the check sheets of the operating procedures). "
           "Cream cells are for typing, grey italic entries are examples from the simulated plants, and light grey cells hold formulas.", "",
           "| No. | Format | Procedure | What it records | Sheets | Kept for |", "|---|---|---|-----|---|---|"]
    for f in formats:
        sheets = ", ".join(s["name"] for s in f["sheets"])
        out.append(f"| {f['no']} | {f['title']} | {f['parent']} | {f['purpose']} | {sheets} | {f['keep']} |")
    return "\n".join(out) + "\n"
