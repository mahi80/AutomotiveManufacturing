"""The six kit workbooks, read with the kit profile. Expected values are typed here from the workbooks themselves."""
from conftest import one


def paths(record, below=1.0):
    return {n["path"]: n for n in record["fields"]}


def test_every_kit_file_is_read_and_nothing_needs_review(loaded):
    files = list(loaded.files.find({"plant": "DEMO-1"}))
    assert len(files) == 6 and all(f["status"] == "read" for f in files)
    assert loaded.records.count_documents({"plant": "DEMO-1"}) == 10
    assert loaded.records.count_documents({"plant": "DEMO-1", "status": "needs_review"}) == 0


def test_incoming_inspection_f47(loaded):
    r = one(loaded, "DEMO-1", "incoming_inspection")
    d = r["data"]
    assert (d["report_no"], d["date"], d["supplier"], d["material"]) == ("IR-2026-0118", "2026-01-22", "[Supplier name], S-031", "Alloy steel wire rod, 9 mm")
    assert (d["supplier_lot"], d["quantity_received"], d["order_no"], d["our_lot"]) == ("Heat 55871", "12 coils, 14.6 tonnes", "PO-26-0071", "RM-0118")
    assert (d["certificate"], d["decision"], d["decided_by"]) == ("Yes, TC-88213", "Accepted", "Receiving inspector, 22 Jan 2026")
    rows = d["readings"]
    assert [x["characteristic"] for x in rows] == ["Wire diameter", "Tensile strength as received", "Chemical composition", "Surface: no seams, laps or rust"]
    assert (rows[0]["lower"], rows[0]["upper"], rows[0]["unit"], rows[0]["method"], rows[0]["values"]) == (8.95, 9.05, "mm", "MC-007", [9.01, 9.0, 8.99, 9.02, 9.0])
    assert (rows[1]["lower"], rows[1]["upper"], rows[1]["values"]) == (None, 600.0, [548.0, 552.0, 545.0])
    assert (rows[2]["special"], rows[2]["result"], rows[2]["values"]) == ("[SC]", "OK", [])          # an attribute check: the verdict comes from the other column
    assert [(e["label"], e["value"]) for e in r["extras"]] == [("Risk class", "A"), ("Stored at", "RM-02")]
    assert paths(r)["report_no"]["where"] == "Report!C5" and paths(r)["readings[0].values"]["where"] == "Report!H12 to L12"
    assert r["source"]["place"] == "Report" and r["kit_format"] == "F-47" and r["family"] == "supplier"


def test_supplier_request_f48(loaded):
    d = one(loaded, "DEMO-1", "supplier_car")["data"]
    assert (d["request_no"], d["date_issued"], d["supplier_lot"], d["quantity_affected"], d["found_at"]) == ("SCAR-2026-004", "2026-05-06", "Heat 56102", "3 coils of 12", "In process")
    assert (d["lot_decision"], d["reply_due"], d["accepted"], d["reviewed_by"], d["closed_on"]) == ("Return to supplier", "2026-05-20", True, "Quality head, 22 May 2026", "2026-07-02")
    assert d["problem"].startswith("Seams along the wire surface.") and d["root_cause"].startswith("Worn guide in rolling stand 7")
    assert d["effect"] == "Header stopped for 3 hours; lot L-1201 sorted 100 percent"


def test_nonconformance_f18(loaded):
    r = one(loaded, "DEMO-1", "nonconformance")
    d = r["data"]
    assert (d["report_no"], d["date"], d["shift"], d["raised_by"], d["found_at"], d["lot"]) == ("NCR-2026-041", "2026-01-07", "B", "Quality head", "Customer", "M-2228")
    assert (d["shipped"], d["decision"], d["quantity_accepted"], d["quantity_scrapped"], d["corrective_action_ref"]) == (True, "Sort", 7125, 58, "8D-2026-006")
    assert d["customer_told"] == "Customer B: 7 Jan 2026 15:40, customer representative"
    assert "M-2227 to M-2235" in d["containment"]
    assert paths(r)["date"]["raw"] == "7 Jan 2026, shift B" and paths(r)["date"]["confidence"] < 0.95       # the date was picked out of longer text
    assert {"Suspect or confirmed", "Customer approval or concession no."} <= {e["label"] for e in r["extras"]}


def test_eight_d_f21_takes_its_actions_from_the_second_sheet(loaded):
    r = one(loaded, "DEMO-1", "eight_d")
    d = r["data"]
    assert (d["number"], d["opened_on"], d["source"], d["team_leader"], d["lots"]) == ("8D-2026-003", "2026-01-08", "Customer complaint", "Quality head", "L-0412; 5,000 pieces")
    assert (d["containment_confirmed_on"], d["closed_on"]) == ("2026-01-09", "2026-04-13")
    assert [(a["step"], a["owner"], a["due"], a["done"]) for a in d["actions"]] == [
        ("D3", "Quality head", "2026-01-09", "2026-01-09"), ("D5", "Engineering head", "2026-01-30", "2026-01-28"),
        ("D5", "Engineering head", "2026-01-30", "2026-01-28"), ("D7", "Maintenance head", "2026-02-13", "2026-02-10")]
    assert paths(r)["actions[1].action"]["where"] == "Actions!C7"
    file = loaded.files.find_one({"_id": r["source"]["sha"]})
    assert [(p["part"], p["record_type"], p.get("rows_of")) for p in file["parts"]] == [("8D report", "eight_d", None), ("Actions", None, "eight_d")]


def test_reject_record_f78_is_one_record_a_lot(loaded):
    rows = {r["data"]["lot"]: r["data"] for r in loaded.records.find({"plant": "DEMO-1", "record_type": "defect_log"})}
    expected = {"M-2309": (892, 10, [3, 2, 3, 2], [7, 0, 3, 0]), "M-2310": (824, 11, [3, 3, 2, 3], [5, 0, 2, 4]), "M-2311": (780, 8, [2, 2, 2, 2], [7, 0, 1, 0]),
                "M-2312": (891, 9, [2, 3, 2, 2], [5, 0, 4, 0]), "M-2233": (900, 59, [5, 7, 33, 14], [17, 27, 12, 3])}
    assert set(rows) == set(expected)
    for lot, (checked, rejected, cavities, defects) in expected.items():
        d = rows[lot]
        assert (d["checked"], d["rejected"]) == (checked, rejected)
        assert d["by_position"] == dict(zip(["Cavity 1", "Cavity 2", "Cavity 3", "Cavity 4"], cavities))
        assert d["by_defect"] == dict(zip(["Short shot", "Burn mark", "Flash", "Other"], defects))
        assert (d["station"], d["part"], d["date"], d["shift"]) == ("IM-4, mould T-118", "FC-22", "2026-01-12", "B")
    assert rows["M-2310"]["remark"] == "Other: silver streaks at the resin lot change"


def test_warranty_return_f52(loaded):
    d = one(loaded, "DEMO-1", "warranty_return")["data"]
    assert (d["received_on"], d["customer"], d["claim_no"], d["part"], d["quantity"]) == ("2026-03-09", "Customer A", "W-551203", "B-1050-109", 2)
    assert (d["vehicle"], d["fault_reported"], d["lot"], d["safety_effect"]) == ("Build week 3 of 2026", "Bolt head sheared in service", "L-0410", True)
    assert (d["analysed_on"], d["result"], d["eight_d_no"], d["reply_sent_on"]) == ("2026-03-11", "Fault confirmed", "8D-2026-003", "2026-03-13")
