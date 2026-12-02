import json

import pytest
from conftest import PLANTS, ROOT, new_store, one

from intake import pipeline


def run(store, inboxes, plant):
    profile, codebook = PLANTS[plant]
    return pipeline.run(inboxes[plant], plant, ROOT / profile, ROOT / codebook, store)


def test_what_a_run_reports(fresh, inboxes):
    summary = fresh.plants.find_one({"_id": "DEMO-2"})["last_run"]
    assert (summary["files"], summary["read"], summary["the same content again"], summary["parked: needs ocr"], summary["parked: unclassified"]) == (9, 5, 1, 2, 1)
    assert (summary["records"], summary["ok"], summary["needs review"], summary["cases"]) == (32, 29, 3, 2)
    assert (summary["release blocked"], summary["release ready"], summary["release approved"]) == (3, 29, 0)


def test_running_again_changes_nothing(fresh, inboxes):
    before = {r["_id"]: (r["version"], r["content_hash"], r["extracted_at"]) for r in fresh.records.find()}
    cases = [c["_id"] for c in fresh.cases.find().sort("_id", 1)]
    for plant in PLANTS:
        summary = run(fresh, inboxes, plant)
        assert "records new" not in summary and "records changed" not in summary and summary["records same"] == summary["records"]
    assert {r["_id"]: (r["version"], r["content_hash"], r["extracted_at"]) for r in fresh.records.find()} == before
    assert fresh.versions.count_documents({}) == 0 and fresh.files.count_documents({}) == 14
    assert [c["_id"] for c in fresh.cases.find().sort("_id", 1)] == cases


def test_a_changed_file_gives_a_new_version_and_keeps_the_old_one(fresh, inboxes, tmp_path):
    from openpyxl import load_workbook
    source = inboxes["DEMO-1"] / "production" / "F-18-nonconformance-report.xlsx"
    (tmp_path / "in").mkdir()
    wb = load_workbook(source)
    wb["Report"]["G25"] = 60                                     # quantity scrapped: 58 becomes 60
    wb.save(tmp_path / "in" / source.name)
    profile, codebook = PLANTS["DEMO-1"]
    summary = pipeline.run(tmp_path / "in", "DEMO-1", ROOT / profile, ROOT / codebook, fresh)
    assert summary["records changed"] == 1
    record = one(fresh, "DEMO-1", "nonconformance")
    assert record["version"] == 2 and record["data"]["quantity_scrapped"] == 60
    assert fresh.versions.find_one({"record_id": record["_id"]})["data"]["quantity_scrapped"] == 58
    assert fresh.records.count_documents({"plant": "DEMO-1"}) == 10              # the same report, not a second one


def test_a_correction_by_a_person_survives_a_new_run(fresh, inboxes):
    record = one(fresh, "DEMO-2", "supplier_car")
    assert record["status"] == "needs_review"
    after = pipeline.correct(fresh, record["_id"], "supplier", "Wire mill S-02", "tester")
    assert after["status"] == "ok" and after["review_reasons"] == [] and after["version"] == 2 and after["edited"] is True
    note = next(n for n in after["fields"] if n["path"] == "supplier")
    assert (note["confidence"], note["where"], note["how"]) == (1.0, "typed by tester", "corrected by a person")
    assert fresh.coded.find_one({"record_id": record["_id"]})["release"] == "ready"
    summary = run(fresh, inboxes, "DEMO-2")
    assert summary["records kept"] == 1 and one(fresh, "DEMO-2", "supplier_car")["version"] == 2
    log = list(fresh.reviews.find({"record_id": record["_id"]}))
    assert [(entry["by"], entry["action"], entry["path"]) for entry in log] == [("tester", "corrected", "supplier")]


def test_a_correction_is_checked_like_any_other_value(fresh):
    record = one(fresh, "DEMO-2", "defect_log", lot="B26/0401")
    with pytest.raises(ValueError, match="cannot be read as a number"):
        pipeline.correct(fresh, record["_id"], "rejected", "about a hundred", "tester")
    with pytest.raises(ValueError, match="cannot be corrected"):
        pipeline.correct(fresh, record["_id"], "by_defect", "1", "tester")
    fixed = pipeline.correct(fresh, record["_id"], "rejected", "102", "tester")
    assert fixed["status"] == "ok" and all(c["ok"] for c in fixed["checks"])
    worse = pipeline.correct(fresh, record["_id"], "checked", "50", "tester")
    assert worse["status"] == "needs_review" and "102 rejected of 50 checked" in worse["review_reasons"][0]


def test_confirming_takes_a_record_as_it_stands(fresh):
    record = one(fresh, "DEMO-2", "incoming_inspection", report_no="GRN/26/0032")
    confirmed = pipeline.confirm(fresh, record["_id"], "tester")
    assert confirmed["status"] == "reviewed" and confirmed["reviewed_by"] == "tester" and len(confirmed["review_reasons"]) == 2
    assert fresh.coded.find_one({"record_id": record["_id"]})["release"] == "ready"


def test_only_what_a_person_approved_is_written_out(fresh, tmp_path):
    assert pipeline.export(fresh, tmp_path / "out0")["records written"] == 0
    blocked = one(fresh, "DEMO-1", "eight_d")
    with pytest.raises(ValueError, match="still blocked"):
        pipeline.approve(fresh, blocked["_id"], "tester")
    chosen = [one(fresh, "DEMO-2", kind) for kind in ("eight_d", "nonconformance", "warranty_return")]
    for record in chosen:
        pipeline.approve(fresh, record["_id"], "tester")
    with pytest.raises(ValueError, match="Already approved"):
        pipeline.approve(fresh, chosen[0]["_id"], "tester")
    result = pipeline.export(fresh, tmp_path / "out")
    assert (result["records written"], result["cases written"], result["records held back"]) == (3, 1, 39)
    lines = [json.loads(line) for line in (tmp_path / "out" / "records.jsonl").read_text().splitlines()]
    assert sorted(line["record_type"] for line in lines) == ["eight_d", "nonconformance", "warranty_return"]
    assert all(set(line) == {"id", "plant", "record_type", "family", "kit_format", "data", "extras", "checks"} for line in lines)
    text = (tmp_path / "out" / "records.jsonl").read_text() + (tmp_path / "out" / "cases.jsonl").read_text()
    for secret in [r["_id"] for r in chosen] + ["Customer A", "Vikram Example", "B26/0412", "8D/26/003", "2026"]:
        assert secret not in text
    case = json.loads((tmp_path / "out" / "cases.jsonl").read_text())
    assert sorted(m["id"] for m in case["records"]) == sorted(line["id"] for line in lines)


def test_an_approval_lapses_when_the_coded_content_changes(fresh):
    record = one(fresh, "DEMO-2", "nonconformance")
    pipeline.approve(fresh, record["_id"], "tester")
    pipeline.correct(fresh, record["_id"], "decision", "Scrap all eight lots", "tester")
    assert fresh.coded.find_one({"record_id": record["_id"]})["release"] == "ready"


def test_the_code_book_must_belong_to_the_plant(inboxes, tmp_path):
    with pytest.raises(ValueError, match="code book is for plant DEMO-1"):
        pipeline.run(inboxes["DEMO-2"], "DEMO-2", ROOT / "profiles" / "demo-2.yaml", ROOT / "codebooks" / "demo-1.yaml", new_store(tmp_path))


def test_a_profile_that_names_an_unknown_field_is_refused(tmp_path):
    from intake.extract import load_profile
    (tmp_path / "bad.yaml").write_text("records:\n  nonconformance:\n    fields:\n      colour: Colour\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no field 'colour'"):
        load_profile(tmp_path / "bad.yaml")


def test_two_rows_with_the_same_key_are_both_kept_and_one_asks_for_a_person(tmp_path):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    rows = [["Final Inspection Rejection Register"], ["Stage:", "Final inspection", None, "Part:", "Bolt"], [],
            ["Date", "Lot No", "Insp Qty", "Rej Qty", "Thread NG", "Head crack", "Plating NG"],
            ["05-01-2026", "B26/0500", 5000, 10, 4, 3, 3], ["05-01-2026", "B26/0500", 5000, 12, 6, 3, 3]]
    for row in rows:
        ws.append(row)
    (tmp_path / "in").mkdir()
    wb.save(tmp_path / "in" / "register.xlsx")
    store = new_store(tmp_path)
    summary = pipeline.run(tmp_path / "in", "DEMO-2", ROOT / "profiles" / "demo-2.yaml", ROOT / "codebooks" / "demo-2.yaml", store)
    found = sorted(store.records.find({}), key=lambda r: r["data"]["rejected"])
    assert summary["records new"] == 2 and [r["data"]["rejected"] for r in found] == [10, 12]
    assert found[0]["status"] == "ok" and found[1]["status"] == "needs_review" and "same number or key" in found[1]["review_reasons"][0]
    again = pipeline.run(tmp_path / "in", "DEMO-2", ROOT / "profiles" / "demo-2.yaml", ROOT / "codebooks" / "demo-2.yaml", store)
    assert again["records same"] == 2 and store.records.count_documents({}) == 2


def test_a_file_the_code_cannot_work_through_does_not_stop_the_folder(tmp_path, monkeypatch):
    from intake import readers
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "a.csv").write_text("x;y\n1;2\n", encoding="utf-8")
    (tmp_path / "in" / "b.txt").write_text("Shift note\n", encoding="utf-8")
    real = readers.read
    monkeypatch.setattr(readers, "read", lambda path, ocr=None: (_ for _ in ()).throw(RuntimeError("boom")) if path.suffix == ".csv" else real(path, ocr))
    store = new_store(tmp_path)
    summary = pipeline.run(tmp_path / "in", "DEMO-2", ROOT / "profiles" / "demo-2.yaml", ROOT / "codebooks" / "demo-2.yaml", store)
    assert summary["files"] == 2 and summary["parked: failed"] == 1 and summary["parked: unclassified"] == 1
    assert "RuntimeError: boom" in store.files.find_one({"status": "failed"})["reason"]


def test_a_folder_that_does_not_exist_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="No such folder"):
        pipeline.run(tmp_path / "nowhere", "DEMO-2", ROOT / "profiles" / "demo-2.yaml", ROOT / "codebooks" / "demo-2.yaml", new_store(tmp_path))
