"""The DEMO-2 files, in a house style of their own, compared with the simulation they were written from."""
from conftest import one

from intake.samples import PEOPLE, coil, heat, lot


def test_the_register_rows_equal_the_simulated_rejects(loaded, world):
    rows = {r["data"]["lot"]: r for r in loaded.records.find({"plant": "DEMO-2", "record_type": "defect_log"})}
    chosen = [l for l in world["lots"] if 395 <= int(l["lot"][2:]) <= 420]
    assert set(rows) == {lot(l["lot"]) for l in chosen} and len(rows) == 26
    for l in chosen:
        d = rows[lot(l["lot"])]["data"]
        planted = 1 if l["lot"] == "L-0401" else 0
        assert d["by_defect"] == l["rejects"]["inspect"]                    # the plant's column headings became the standard defect names
        assert d["rejected"] == sum(l["rejects"]["inspect"].values()) + planted and d["checked"] == 5000
        assert d["date"] == l["t"]["inspect"].date().isoformat()
        assert (d["station"], d["part"]) == ("Final inspection", "Bolt M10x50 gr. 10.9 Zn")
        extras = {e["label"]: e["value"] for e in rows[lot(l["lot"])]["extras"]}
        assert extras["Customer"] == l["order"] and extras["Coil"] == coil(l["coil"]) and extras["Time"] == l["t"]["inspect"].strftime("%H:%M")


def test_the_complaint_equals_the_simulated_complaint(loaded, world):
    c = world["complaints"][0]
    d = one(loaded, "DEMO-2", "warranty_return")["data"]
    assert (d["received_on"], d["customer"], d["lot"], d["quantity"], d["fault_reported"]) == (c["received"].date().isoformat(), c["customer"], lot(c["lot"]), c["cracked"], c["issue"])
    assert (d["claim_no"], d["safety_effect"], d["result"], d["eight_d_no"], d["reply_sent_on"]) == ("CC/26/002", True, "Fault confirmed", "8D/26/003", None)
    assert d["finding"] == world["truth"]["root_cause"]


def test_the_word_8d_is_read_from_headings_paragraphs_and_a_table(loaded, world):
    late = [l for l in world["lots"] if l["wait_h"] > 4]
    r = one(loaded, "DEMO-2", "eight_d")
    d = r["data"]
    assert (d["number"], d["opened_on"], d["customer"], d["team_leader"]) == ("8D/26/003", "2026-01-08", "Customer A", PEOPLE["quality"])
    assert d["problem"] == f"{world['complaints'][0]['issue']}. Lot {lot('L-0412')}."
    assert d["lots"] == f"{lot(late[0]['lot'])} to {lot(late[-1]['lot'])} (8 lots, 40,000 pcs)" and d["where_found"] == "Customer A assembly, 08.01.2026 10:20"
    assert d["containment_confirmed_on"] == "2026-01-09" and d["closed_on"] is None
    assert "failed at 22:10 on 05.01.2026 and was repaired at 05:40 on 06.01.2026" in d["root_cause"] and "4.4 to 8.5 hours" in d["root_cause"]
    assert d["escape_cause"].startswith("Hardness, tensile and thread checks")
    assert d["corrective_actions"].startswith("Three actions: stop plating")          # a colon inside a sentence does not end the paragraph
    assert [(a["owner"], a["due"], a["done"]) for a in d["actions"]] == [("Maintenance in-charge", "2026-01-30", None), (PEOPLE["approver"], "2026-01-30", None), (PEOPLE["quality"], "2026-01-23", None)]
    extras = {e["label"]: e["value"] for e in r["extras"]}
    assert set(extras) == {"Complaint Ref", "Traceability", "D1 Team", "D7 Prevention"}       # headings the record has no field for keep their text
    assert extras["D1 Team"].startswith(PEOPLE["quality"]) and extras["D7 Prevention"] == "Pending. PFMEA and control plan for baking to be revised."
    assert r["status"] == "ok"


def test_the_pdf_report_is_read_from_lines_a_ruled_table_and_paragraphs(loaded, world):
    r = one(loaded, "DEMO-2", "nonconformance")
    d = r["data"]
    assert (d["report_no"], d["date"], d["raised_by"], d["lot"], d["found_at"]) == ("NCR/26/007", "2026-01-08", PEOPLE["quality"], "B26/0412", "Customer")
    assert d["quantity_affected"] == "8 lots, 40,000 pcs (B26/0409 to B26/0416)"                    # wrapped inside its cell in the PDF
    assert d["defect"].startswith("Lots B26/0409 to B26/0416 waited 4.4 to 8.5 hours") and d["defect"].endswith("Plating was not stopped.") and "\n" not in d["defect"]
    assert d["requirement"] == "Control plan: start baking within 4 hours of plating."
    assert (d["shipped"], d["decision"], d["corrective_action_ref"]) == (True, "Scrap", "8D/26/003")
    assert d["customer_told"] == f"Customer B, 08.01.2026, by {PEOPLE['approver']}" and d["decided_by"] == f"{PEOPLE['quality']}, 08.01.2026"
    assert r["source"]["reader"] == "pdfplumber" and r["status"] == "ok"


def test_the_incoming_inspection_workbook_gives_one_record_a_sheet(loaded, world):
    coils = {c["coil"]: c for c in world["coils"]}
    for name, number in (("C-218", "GRN/26/0031"), ("C-219", "GRN/26/0032")):
        d = one(loaded, "DEMO-2", "incoming_inspection", report_no=number)["data"]
        assert (d["date"], d["supplier_lot"], d["our_lot"]) == (coils[name]["received"].date().isoformat(), str(heat(coils[name]["heat"])), coil(name))
        assert (d["supplier"], d["decision"], d["decided_by"]) == ("Wire mill S-02", "Accepted", PEOPLE["inspector"])
        assert [x["characteristic"] for x in d["readings"]] == ["Wire diameter", "Tensile strength", "Surface: seams, laps, rust", "Mill test certificate"]
        assert len(d["readings"][0]["values"]) == 3 and (d["readings"][0]["lower"], d["readings"][0]["upper"]) == (8.95, 9.05)


def test_the_rejection_note_counts_the_simulated_seams(loaded, world):
    lots = [l for l in world["lots"] if l["coil"] == "C-217"]
    seams = sum(l["rejects"]["wire"]["Surface seam"] for l in lots)
    r = one(loaded, "DEMO-2", "supplier_car")
    d = r["data"]
    assert (d["request_no"], d["date_issued"], d["supplier"], d["supplier_lot"], d["reply_due"]) == ("MRN/26/004", "2026-01-06", "Wire mill S-02", "7731", "2026-01-20")
    assert d["quantity_affected"] == f"{seams} pcs of 30,000" and f"lots {lot(lots[0]['lot'])} to {lot(lots[-1]['lot'])}" in d["problem"]
    assert (d["containment"], d["root_cause"], d["corrective_action"], d["closed_on"]) == (None, None, None, None)      # the supplier has not answered
    assert {e["label"]: e["value"] for e in r["extras"]}["Reply to"] == "quality@example.com"


def test_exactly_the_three_planted_faults_are_sent_to_a_person(loaded):
    waiting = {(r["record_type"], r["source"]["place"]): r["review_reasons"] for r in loaded.records.find({"plant": "DEMO-2", "status": "needs_review"})}
    assert set(waiting) == {("incoming_inspection", "WR-219"), ("defect_log", "FI rejections!C11"), ("supplier_car", "document")}
    assert any("9.06 outside 8.95 to 9.05" in reason for reason in waiting[("incoming_inspection", "WR-219")]) and len(waiting[("incoming_inspection", "WR-219")]) == 2
    assert waiting[("defect_log", "FI rejections!C11")] == ["The record does not agree with itself: 102 in the breakdown, 103 in total (check: rejects by defect add up)"]
    assert waiting[("supplier_car", "document")] == ["Supplier is unsure (0.70): the label on the file, 'Suplier', is close to the label in the profile but not the same"]


def test_files_that_cannot_become_records_are_kept_and_explained(loaded):
    files = {f["names"][0]: f for f in loaded.files.find({"plant": "DEMO-2"})}
    assert len(files) == 8
    assert files["production/NCR-26-006 signed scan.pdf"]["status"] == "needs_ocr" and files["customer/fracture-photo.jpg"]["status"] == "needs_ocr"
    assert files["production/Shift-handover-06-Jan.docx"]["status"] == "unclassified" and "fewer than 3" in files["production/Shift-handover-06-Jan.docx"]["reason"]
    twice = files["incoming/Incoming-inspection-Jan-2026.xlsx"]
    assert twice["names"] == ["incoming/Incoming-inspection-Jan-2026.xlsx", "incoming/sent again/Incoming-inspection-Jan-2026.xlsx"] and twice["records"] == 2
    assert [p["record_type"] for p in files["production/Quality-registers-Jan-2026.xlsx"]["parts"]] == ["defect_log", "warranty_return"]
    for file in files.values():
        assert loaded.original(file["_id"], file["ext"]).exists()


def test_the_sample_files_are_the_same_bytes_every_time(inboxes, tmp_path):
    from intake import samples
    import hashlib
    again = samples.write(tmp_path)
    for plant, folder in inboxes.items():
        for path in sorted(p for p in folder.rglob("*") if p.is_file()):
            other = again[plant] / path.relative_to(folder)
            assert hashlib.sha256(path.read_bytes()).hexdigest() == hashlib.sha256(other.read_bytes()).hexdigest(), path.name
