import pytest
from conftest import new_store, one
from fastapi.testclient import TestClient

from intake.web import create_app

PAGE = {"HX-Request": "true"}


@pytest.fixture
def client(fresh):
    return TestClient(create_app(fresh, reviewer="tester"))


def test_every_page_opens(client, fresh):
    for path in ("/", "/records", "/records?plant=DEMO-2&status=needs_review", "/records?release=ready&kind=defect_log", "/files", "/files?plant=DEMO-1", "/cases"):
        assert client.get(path).status_code == 200, path
    for record in fresh.records.find():
        assert client.get(f"/records/{record['_id']}").status_code == 200
    for case in fresh.cases.find():
        assert client.get(f"/cases/{case['_id']}").status_code == 200
    assert client.get("/records/nothing").status_code == 404 and client.get("/cases/nothing").status_code == 404


def test_the_queue_lists_what_waits_and_what_was_not_read(client):
    page = client.get("/").text
    assert "3 records are waiting for a person" in page
    assert "Incoming inspection GRN/26/0032" in page and "Reject record lot B26/0401" in page and "Supplier corrective action request MRN/26/004" in page
    assert "production/NCR-26-006 signed scan.pdf" in page and "Needs OCR" in page and "No record type fits" in page


def test_an_empty_database_says_what_to_do(tmp_path):
    from conftest import new_store
    page = TestClient(create_app(new_store(tmp_path))).get("/").text
    assert "No files have been read yet" in page and "python -m intake demo --serve" in page


def test_the_record_page_shows_source_confidence_and_the_coded_copy(client, fresh):
    record = one(fresh, "DEMO-1", "nonconformance")
    page = client.get(f"/records/{record['_id']}").text
    assert "Report!C5" in page and "NCR-2026-041" in page and "0.95" in page
    assert '<mark class="left">6 Jan</mark>' in page and "Why the coded copy cannot leave yet" in page
    assert "Approve for release" not in page                                   # blocked: there is nothing to approve
    assert "Customer approval or concession no." in page                       # a label the record has no field for


def test_a_change_must_come_from_the_page(client, fresh):
    record = one(fresh, "DEMO-1", "supplier_car")
    for action in ("confirm", "approve"):
        assert client.post(f"/records/{record['_id']}/{action}").status_code == 403
    assert client.post(f"/records/{record['_id']}/correct", data={"path": "supplier", "value": "x"}).status_code == 403
    assert fresh.coded.find_one({"record_id": record["_id"]})["release"] == "ready" and fresh.reviews.count_documents({}) == 0


def test_correct_then_approve(client, fresh):
    record = one(fresh, "DEMO-2", "supplier_car")
    form = client.get(f"/records/{record['_id']}/edit", params={"path": "supplier"}).text
    assert 'name="value"' in form and "Wire mill S-02" in form
    bad = client.post(f"/records/{record['_id']}/correct", data={"path": "reply_due", "value": "soon"}, headers=PAGE).text
    assert "cannot be read as a date" in bad
    page = client.post(f"/records/{record['_id']}/correct", data={"path": "supplier", "value": "Wire mill S-02"}, headers=PAGE).text
    assert "Saved: supplier." in page and "typed by tester" in page and "Approve for release" in page and "Why it is on hold" not in page
    page = client.post(f"/records/{record['_id']}/approve", headers=PAGE).text
    assert "Approved for release by tester" in page
    assert fresh.coded.find_one({"record_id": record["_id"]})["release"] == "approved"
    assert [entry["action"] for entry in fresh.reviews.find({"record_id": record["_id"]})] == ["corrected", "approved for release"]


def test_confirm_from_the_page(client, fresh):
    record = one(fresh, "DEMO-2", "incoming_inspection", report_no="GRN/26/0032")
    page = client.post(f"/records/{record['_id']}/confirm", headers=PAGE).text
    assert "Confirmed as read." in page and one(fresh, "DEMO-2", "incoming_inspection", report_no="GRN/26/0032")["status"] == "reviewed"


def test_the_original_file_can_be_opened(client, fresh):
    record = one(fresh, "DEMO-2", "nonconformance")
    response = client.get(f"/files/{record['source']['sha']}/original")
    assert response.status_code == 200 and response.content.startswith(b"%PDF") and "NCR-26-007.pdf" in response.headers["content-disposition"]
    assert client.get("/files/" + "0" * 64 + "/original").status_code == 404


def test_text_from_a_file_cannot_inject_markup(client, fresh):
    record = one(fresh, "DEMO-2", "nonconformance")
    client.post(f"/records/{record['_id']}/correct", data={"path": "decision", "value": "<script>alert(1)</script> on 5 Jan"}, headers=PAGE)
    page = client.get(f"/records/{record['_id']}").text
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page and '<mark class="left">5 Jan</mark>' in page


def test_the_case_page_has_three_lanes(client, fresh):
    case = next(c for c in fresh.cases.find({"plant": "DEMO-2"}) if len(c["records"]) == 13)
    page = client.get(f"/cases/{case['_id']}").text
    assert page.count('class="lane"') == 3 and "Incoming inspection GRN/26/0031" in page and "8D report 8D/26/003" in page and "On hold" in page


def test_a_record_read_from_a_scan_says_which_model_read_it(inboxes, tmp_path):
    from test_ocr import engine, run
    store = new_store(tmp_path)
    run(store, inboxes, engine())
    client = TestClient(create_app(store, reviewer="tester"))
    record = one(store, "DEMO-2", "nonconformance", report_no="NCR/26/006")
    page = client.get(f"/records/{record['_id']}").text
    assert "an image, by the model stand-in at model.invalid" in page and "Read from an image by a model: compare it with the original" in page
    assert "page 1, line 4, cell 1" in page and "Confirm as read" in page and "QA CHECKED" in page
    assert "An image, read by the model stand-in at model.invalid." in client.get("/files?plant=DEMO-2").text
    assert "A picture, not a record" in client.get("/").text
    page = client.post(f"/records/{record['_id']}/confirm", headers=PAGE).text
    assert "Approve for release" in page
