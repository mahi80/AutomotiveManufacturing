"""The rules of the extractor, on small hand-made sheets."""
import datetime as dt

import pytest

from intake.extract import EXACT, NEAR, Extractor, FieldSpec, Profile, TypeSpec, coerce, match, norm
from intake.readers import Cell, Document, Part


def part(*rows) -> Part:
    return Part("Sheet", [[Cell(f"{'ABCDEFGH'[c]}{r}", value, c + 1) for c, value in enumerate(row) if value is not ...] for r, row in enumerate(rows, 1)])


def profile(**types) -> Profile:
    return Profile("test", True, types, {})


def form(fields: dict, columns: dict | None = None, ignore=()) -> TypeSpec:
    return TypeSpec("x", [], {k: FieldSpec(k, v if isinstance(v, list) else [v]) for k, v in fields.items()},
                    {k: FieldSpec(k, [v]) for k, v in (columns or {}).items()}, {norm(i) for i in ignore}, False)


NCR = {"report_no": "Report no.", "date": "Date", "shipped": "Shipped to a customer?", "customer_told": "Customer told on, by whom", "decision": "Decision"}


@pytest.mark.parametrize("value, kind, expected", [
    ("5,000", "int", (5000, 1.0)), ("5,000 pcs", "int", (5000, 0.95)), ("4 of 885 covers", "int", (4, 0.6)), ("12O", "int", (12, 0.6)),
    ("five", "int", (None, 0.0)), (892.0, "int", (892, 1.0)), (3.5, "int", (None, 0.0)), ("9.01 mm", "float", (9.01, 0.95)),
    ("Y", "bool", (True, 1.0)), ("No", "bool", (False, 1.0)), ("Yes, TC-88213", "bool", (True, 0.9)), ("maybe", "bool", (None, 0.0)),
    ("08.01.2026", "date", (dt.date(2026, 1, 8), 1.0)), ("7 Jan 2026, shift B", "date", (dt.date(2026, 1, 7), 0.9)), ("Open", "date", (None, 0.0)),
    (dt.datetime(2026, 1, 7, 15, 0), "date", (dt.date(2026, 1, 7), 1.0)), (46029, "date", (dt.date(2026, 1, 7), 0.7)),
    ("-", "int", (None, 1.0)), ("NA", "date", (None, 1.0)), ("NA", "text", ("NA", 1.0)), (7731, "text", ("7731", 1.0)), (dt.time(10, 10), "text", ("10:10", 1.0)),
])
def test_values_are_turned_into_the_type_the_field_needs(value, kind, expected):
    assert coerce(value, kind) == expected


def test_a_label_matches_exactly_nearly_or_not():
    assert match("Supplier:", ["Supplier"]) == EXACT and match("SUPPLIER", ["Supplier"]) == EXACT
    assert match("Suplier", ["Supplier"]) == NEAR and match("Supplier's name", ["Supplier name"]) == NEAR
    assert match("Date", ["Data"]) == 0.0                       # too short to guess at
    assert match("Customer", ["Supplier"]) == 0.0


def test_the_value_stands_to_the_right_of_its_label_or_in_the_same_cell():
    sheet = part(["Report no.", "NCR-7", "Date", dt.date(2026, 1, 7)], ["Decision: Scrap"], ["Shipped to a customer?", "No", "Customer told on, by whom", None])
    draft = Extractor(profile(nonconformance=form(NCR))).read(Document("test", [sheet]))[0][0]
    assert draft.data == {"report_no": "NCR-7", "date": dt.date(2026, 1, 7), "decision": "Scrap", "shipped": False}
    assert {n["path"]: n["where"] for n in draft.fields} == {"report_no": "Sheet!B1", "date": "Sheet!D1", "decision": "Sheet!A2", "shipped": "Sheet!B3"}


def test_labels_need_not_be_in_english():
    labels = {"report_no": ["Report no.", "\u0930\u093f\u092a\u094b\u0930\u094d\u091f \u0938\u0902."], "date": ["Date", "\u0926\u093f\u0928\u093e\u0902\u0915"],
              "decision": ["Decision", "\u0928\u093f\u0930\u094d\u0923\u092f"]}
    sheet = part(["\u0930\u093f\u092a\u094b\u0930\u094d\u091f \u0938\u0902.", "NCR-7"], ["\u0926\u093f\u0928\u093e\u0902\u0915:", "07.01.2026"], ["\u0928\u093f\u0930\u094d\u0923\u092f", "Scrap"])
    draft = Extractor(profile(nonconformance=form(labels))).read(Document("test", [sheet]))[0][0]
    assert draft.data == {"report_no": "NCR-7", "date": dt.date(2026, 1, 7), "decision": "Scrap"}
    assert match("\u0926\u093f\u0928\u093e\u0902\u0915", ["\u0928\u093f\u0930\u094d\u0923\u092f"]) == 0.0


def test_an_empty_box_is_empty_even_when_another_label_follows():
    sheet = part(["Report no.", "Date", dt.date(2026, 1, 7)], ["Decision", "Shipped to a customer?", "Yes"], ["Customer told on, by whom", "told"])
    draft = Extractor(profile(nonconformance=form(NCR))).read(Document("test", [sheet]))[0][0]
    assert "report_no" not in draft.data and "decision" not in draft.data and draft.data["shipped"] is True


def test_the_answer_no_is_a_value_although_a_column_called_no_is_ignored():
    """'No.' heads a counter column that profiles ignore. The answer 'No' must not be taken for that heading."""
    sheet = part(["Report no.", "R-1", "Date", "7 Jan 2026"], ["Shipped to a customer?", "No"], ["Decision", "Sort"])
    draft = Extractor(profile(nonconformance=form(NCR, ignore=["No."]))).read(Document("test", [sheet]))[0][0]
    assert draft.data["shipped"] is False


def test_a_misspelt_label_is_read_with_low_confidence():
    sheet = part(["Report no", "R-1"], ["Date", "7 Jan 2026"], ["Decission", "Sort"], ["Shipped to a customer", "Yes"])
    draft = Extractor(profile(nonconformance=form(NCR))).read(Document("test", [sheet]))[0][0]
    note = next(n for n in draft.fields if n["path"] == "decision")
    assert draft.data["decision"] == "Sort" and note["confidence"] == 0.7 and "close to the label" in note["doubt"]


def test_a_value_of_the_wrong_type_is_kept_out_and_flagged():
    sheet = part(["Report no.", "R-1"], ["Date", "next week"], ["Decision", "Sort"])
    draft = Extractor(profile(nonconformance=form(NCR))).read(Document("test", [sheet]))[0][0]
    note = next(n for n in draft.fields if n["path"] == "date")
    assert draft.data["date"] is None and note["confidence"] == 0.4 and note["raw"] == "next week"


def test_what_no_field_takes_is_kept_as_an_extra():
    sheet = part(["Report no.", "R-1", "Risk class", "A"], ["Date", "7 Jan 2026"], ["Decision", "Sort"], ["If rejected: note numbers", None, "Stored at", "Bay 2"])
    draft = Extractor(profile(nonconformance=form(NCR))).read(Document("test", [sheet]))[0][0]
    assert [(e["label"], e["value"], e["where"]) for e in draft.extras] == [("Risk class", "A", "Sheet!D1"), ("Stored at", "Bay 2", "Sheet!D4")]


def test_text_under_a_heading_runs_to_the_next_heading_or_known_label():
    rows = [[Cell("p1", "Report no: R-1")], [Cell("p2", "Date: 07.01.2026")], [Cell("p3", "Defect", head=True)], [Cell("p4", "First paragraph.")], [Cell("p5", "Second paragraph.")],
            [Cell("p6", "Decision: Sort")], [Cell("p7", "Cause:")], [Cell("p8", "Signed: someone", gap=True)]]
    spec = form({"report_no": "Report no", "date": "Date", "defect": "Defect", "decision": "Decision", "cause": "Cause"})
    draft = Extractor(profile(nonconformance=spec)).read(Document("test", [Part("document", rows)]))[0][0]
    assert draft.data["defect"] == "First paragraph.\nSecond paragraph." and draft.data["decision"] == "Sort"
    assert "cause" not in draft.data                              # "Cause:" and then a blank line: the box is empty
    assert draft.extras == [{"label": "Signed", "value": "someone", "where": "p8"}]


def test_text_under_a_heading_without_a_field_is_kept_as_an_extra():
    rows = [[Cell("p1", "Report no: R-1")], [Cell("p2", "Date: 07.01.2026")], [Cell("p3", "Decision: Sort")], [Cell("p4", "Team", head=True)], [Cell("p5", "Quality and production.")],
            [Cell("p6", "Both shifts.")], [Cell("p7", "Report title", head=True)], [Cell("p8", "Defect", head=True)], [Cell("p9", "Short shot.")]]
    spec = form({"report_no": "Report no", "date": "Date", "decision": "Decision", "defect": "Defect"})
    draft = Extractor(profile(nonconformance=spec)).read(Document("test", [Part("document", rows)]))[0][0]
    assert draft.data["defect"] == "Short shot."
    assert draft.extras == [{"label": "Team", "value": "Quality and production.\nBoth shifts.", "where": "p5"}]      # a heading with nothing under it adds nothing


def test_a_table_cell_that_reads_like_a_label_does_not_end_the_table():
    """An action whose owner is 'Customer' is a row of the table, although 'Customer' is also a label of the form."""
    sheet = part(["8D No", "8D-1", "Customer", "Customer A"], ["Date Opened", "08.01.2026"], ["Action", "Resp.", "Target Date"],
                 ["Approve the sorting plan", "Customer", "20.01.2026"], ["Fit the interlock", "Maintenance", "30.01.2026"])
    spec = TypeSpec("eight_d", [], {k: FieldSpec(k, [v]) for k, v in {"number": "8D No", "customer": "Customer", "opened_on": "Date Opened"}.items()},
                    {"action": FieldSpec("action", ["Action"]), "owner": FieldSpec("owner", ["Resp."]), "due": FieldSpec("due", ["Target Date"])}, set(), False)
    draft = Extractor(profile(eight_d=spec)).read(Document("test", [sheet]))[0][0]
    assert [a["owner"] for a in draft.data["actions"]] == ["Customer", "Maintenance"] and draft.data["customer"] == "Customer A"


def test_a_table_inside_a_form_ends_where_the_form_goes_on():
    sheet = part(["Report no.", "IR-1", "Date", "7 Jan 2026"], ["Supplier", "S", "Lot", "H1"], ["Parameter", "Min", "Max", "Obs 1", "Obs 2", "Result"],
                 ["Diameter", 8.95, 9.05, 9.0, 9.01, "OK"], ["Surface", ..., ..., ..., ..., "OK"], [], ["Decision", "Accepted", "By", "someone"])
    spec = TypeSpec("incoming_inspection", [], {k: FieldSpec(k, [v]) for k, v in {"report_no": "Report no.", "date": "Date", "supplier": "Supplier", "decision": "Decision"}.items()},
                    {"characteristic": FieldSpec("characteristic", ["Parameter"]), "lower": FieldSpec("lower", ["Min"]), "upper": FieldSpec("upper", ["Max"]),
                     "values": FieldSpec("values", header=__import__("re").compile(r"^Obs \d$")), "result": FieldSpec("result", ["Result"])}, set(), False)
    draft = Extractor(profile(incoming_inspection=spec)).read(Document("test", [sheet]))[0][0]
    assert draft.data["decision"] == "Accepted"
    assert draft.data["readings"] == [{"characteristic": "Diameter", "lower": 8.95, "upper": 9.05, "values": [9.0, 9.01], "result": "OK"}, {"characteristic": "Surface", "result": "OK"}]


def test_a_register_gives_one_record_a_row_and_skips_totals_and_notes():
    sheet = part(["Final inspection register"], ["Stage:", "Final inspection"], ["Date", "Lot No", "Insp Qty", "Rej Qty", "Thread NG", "Plating NG", "By"],
                 [dt.date(2026, 1, 5), "L-1", 5000, 12, 7, 5, "A"], [dt.date(2026, 1, 5), "L-2", "5,000 nos", 9, 4, 5, "B"], [..., "Total", 10000, 21], [],
                 ["Notes"], ["Write the counts at every lot change."])
    spec = TypeSpec("defect_log", [], {"station": FieldSpec("station", ["Stage"])},
                    {"date": FieldSpec("date", ["Date"]), "lot": FieldSpec("lot", ["Lot No"]), "checked": FieldSpec("checked", ["Insp Qty"]), "rejected": FieldSpec("rejected", ["Rej Qty"]),
                     "by_defect": FieldSpec("by_defect", named={"Thread": ["Thread NG"], "Coating": ["Plating NG"]})}, set(), True)
    drafts, parts = Extractor(profile(defect_log=spec)).read(Document("test", [sheet]))
    assert parts[0]["records"] == 2 and [d.place for d in drafts] == ["Sheet!B4", "Sheet!B5"]
    assert drafts[1].data == {"station": "Final inspection", "date": dt.date(2026, 1, 5), "lot": "L-2", "checked": 5000, "rejected": 9, "by_defect": {"Thread": 4, "Coating": 5}}
    assert {"label": "By", "value": "B", "where": "Sheet!G5"} in drafts[1].extras


def test_a_sheet_with_too_few_known_labels_is_no_record():
    sheet = part(["Shift handover"], ["Date", "7 Jan 2026"], ["Oven O-2 failed at 22:10"])
    drafts, parts = Extractor(profile(nonconformance=form(NCR))).read(Document("test", [sheet]))
    assert drafts == [] and parts[0]["record_type"] is None and "fewer than 3" in parts[0]["why"]
