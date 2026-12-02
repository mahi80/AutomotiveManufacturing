"""Reading scans with a vision model.

No model is called in these tests: none can be reached from where they run. Two stand-ins are used instead.

  - tests/data/ncr-26-006.transcript.json is a transcription of the demo scan, written by reading the page image and
    following the instructions the model is given. It stands for the answer of a model that reads the page correctly.
  - A small web server on this machine answers like the two kinds of model address, to check what is sent and how
    answers and failures are handled.
"""
import base64
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from conftest import PLANTS, ROOT, new_store, one

from intake import ocr, pipeline, readers, samples
from intake.cli import main

TRANSCRIPT = json.loads((Path(__file__).parent / "data" / "ncr-26-006.transcript.json").read_text(encoding="utf-8"))
PICTURE = {"kind": "picture", "rows": []}


def engine(answer=None, confirm="all", **settings) -> ocr.Engine:
    """An engine whose model is replaced by a function: a tall page gets the transcription, anything else is a picture."""
    made = ocr.Engine(ocr.Settings("openai-compatible", "http://model.invalid/v1/chat/completions", "stand-in", confirm=confirm, **settings), pause=0)
    made.calls = []

    def transcribe(image):
        made.calls.append(image.size)
        reply = answer(image) if callable(answer) else answer or (TRANSCRIPT if image.height > image.width else PICTURE)
        return {**ocr.parse(json.dumps(reply)), "usage": {"in": 1500, "out": 400}, "seconds": 0.1}

    made.transcribe = transcribe
    return made


def run(store, inboxes, model, plant="DEMO-2"):
    profile, codebook = PLANTS[plant]
    return pipeline.run(inboxes[plant], plant, ROOT / profile, ROOT / codebook, store, ocr=model)


# ---------------------------------------------------------------------------------------------- the model's answer
@pytest.mark.parametrize("text", ['{"kind": "document", "rows": [["a", "b"], []]}', '```json\n{"kind": "document", "rows": [["a", "b"], []]}\n```',
                                  'Here is the page:\n{"rows": [["a", "b"], []], "kind": "document"}\nLet me know if you need more.'])
def test_the_answer_is_taken_out_of_fences_and_sentences(text):
    assert ocr.parse(text) == {"kind": "document", "rows": [["a", "b"], []]}


@pytest.mark.parametrize("text", ["I cannot read this image.", '{"rows": "none"}', '{"kind": "document"}', '{"rows": [["a"]', ""])
def test_an_answer_that_is_not_a_transcription_is_refused(text):
    with pytest.raises(readers.OcrFailed, match="did not return the transcription"):
        ocr.parse(text)


def test_odd_cells_are_made_text_and_a_picture_with_text_is_a_document():
    assert ocr.parse('{"kind": "picture", "rows": [["Lot", 412, null], "one line"]}') == {"kind": "document", "rows": [["Lot", "412", ""], ["one line"]]}
    assert ocr.parse('{"kind": "picture", "rows": []}')["kind"] == "picture"


def test_a_transcription_becomes_rows_of_cells():
    rows = ocr.cells([["# Report"], ["NCR No: 7", "Date: 05.01.2026"], [], ["Lot", ""], ["B26/04O2 [?]", "5,000"], ["[illegible]"], ["", "[signature]"], ["[stamp: QA CHECKED 05.01.2026]"]], 3)
    assert [[c.value for c in row] for row in rows] == [["Report"], ["NCR No: 7", "Date: 05.01.2026"], ["Lot", None], ["B26/04O2", "5,000"], ["[illegible]"],
                                                         ["Signature", "present"], ["Stamp", "QA CHECKED 05.01.2026"]]
    assert rows[0][0].head and rows[0][0].gap and not rows[1][0].head and rows[2][0].gap and not rows[3][0].gap
    assert [c.where for c in rows[1]] == ["page 3, line 2, cell 1", "page 3, line 2, cell 2"] and rows[0][0].where == "page 3, line 1"
    assert rows[3][0].unsure and not rows[3][1].unsure and rows[4][0].unsure            # the mark is taken off the text and kept as a flag
    assert [c.col for c in rows[2]] == [1, 2]                                           # an empty box keeps its place


def test_an_image_is_sent_no_larger_than_asked_and_as_jpeg():
    from PIL import Image
    data, media = ocr.prepare(Image.new("L", (3000, 4000), 240), 2400)
    again = Image.open(io.BytesIO(data))
    assert media == "image/jpeg" and again.format == "JPEG" and again.size == (1800, 2400)
    assert Image.open(io.BytesIO(ocr.prepare(Image.new("RGBA", (300, 200)), 2400)[0])).size == (300, 200)


# ---------------------------------------------------------------------------------------------- settings
def settings(tmp_path, text) -> Path:
    (tmp_path / "ocr.yaml").write_text(text, encoding="utf-8")
    return tmp_path / "ocr.yaml"


def test_settings_are_read_and_the_three_examples_are_valid(tmp_path):
    made = ocr.load(settings(tmp_path, "engine: anthropic\nmodel: some-model\nkey_env: MY_KEY\nconfirm: unsure\n"))
    assert (made.settings.url, made.settings.version, made.confirm, made.name) == ("https://api.anthropic.com/v1/messages", "2026-10-21", "unsure", "some-model at api.anthropic.com")
    for example in sorted((ROOT / "ocr-settings").glob("*.yaml")):
        assert ocr.load(example).settings.model
    assert len(list((ROOT / "ocr-settings").glob("*.yaml"))) == 3


@pytest.mark.parametrize("text, message", [
    ("engine: tesseract\nmodel: x\nurl: http://x\n", "engine must be one of"), ("engine: openai-compatible\nmodel: x\n", "'url' is missing"),
    ("engine: anthropic\n", "'model' is missing"), ("engine: anthropic\nmodel: x\napi_key: sk-123\n", "do not write a key in this file"),
    ("engine: anthropic\nmodel: x\nconfirm: never\n", "confirm must be"), ("engine: anthropic\nmodel: x\nresolution: 300\n", "unknown setting"),
])
def test_wrong_settings_are_refused_with_a_reason(tmp_path, text, message):
    with pytest.raises(ValueError, match=message):
        ocr.load(settings(tmp_path, text))


# ---------------------------------------------------------------------------------------------- the model's address
class Stub:
    """A web server on this machine that answers like a model address. It keeps what it was sent."""

    def __init__(self):
        self.seen, self.replies = [], []
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["content-length"])))
                stub.seen.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
                status, reply = stub.replies.pop(0) if stub.replies else (500, {"error": "nothing more to say"})
                data = reply if isinstance(reply, bytes) else json.dumps(reply).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def chat(self, answer, finish="stop"):
        return 200, {"choices": [{"message": {"role": "assistant", "content": answer if isinstance(answer, str) else json.dumps(answer)}, "finish_reason": finish}],
                     "usage": {"prompt_tokens": 1700, "completion_tokens": 420}}

    def message(self, answer, stop="end_turn"):
        return 200, {"type": "message", "role": "assistant", "content": [{"type": "text", "text": answer if isinstance(answer, str) else json.dumps(answer)}],
                     "stop_reason": stop, "usage": {"input_tokens": 1650, "output_tokens": 410}}


@pytest.fixture
def stub():
    server = Stub()
    yield server
    server.server.shutdown()


def page():
    from PIL import Image
    return Image.new("L", (1240, 1754), 250)


def test_what_is_sent_to_an_openai_compatible_address(stub, monkeypatch):
    from PIL import Image
    monkeypatch.setenv("OCR_TEST_KEY", "sk-test-0123456789")
    stub.replies = [stub.chat(TRANSCRIPT)]
    made = ocr.Engine(ocr.Settings("openai-compatible", stub.url + "/v1/chat/completions", "vision-1", key_env="OCR_TEST_KEY"), pause=0)
    result = made.transcribe(page())
    sent = stub.seen[0]
    assert sent["path"] == "/v1/chat/completions" and sent["headers"]["authorization"] == "Bearer sk-test-0123456789"
    assert (sent["body"]["model"], sent["body"]["temperature"], sent["body"]["max_tokens"]) == ("vision-1", 0, 8000)
    system, user = sent["body"]["messages"]
    assert system == {"role": "system", "content": ocr.PROMPT} and [part["type"] for part in user["content"]] == ["image_url", "text"]
    kind, data = user["content"][0]["image_url"]["url"].split(",", 1)
    assert kind == "data:image/jpeg;base64" and Image.open(io.BytesIO(base64.b64decode(data))).size == (1240, 1754)
    assert result["rows"] == TRANSCRIPT["rows"] and result["usage"] == {"in": 1700, "out": 420}


def test_what_is_sent_to_the_messages_api(stub, monkeypatch):
    monkeypatch.setenv("OCR_TEST_KEY", "sk-test-0123456789")
    stub.replies = [stub.message(TRANSCRIPT)]
    made = ocr.Engine(ocr.Settings("anthropic", stub.url + "/v1/messages", "claude-test", key_env="OCR_TEST_KEY"), pause=0)
    result = made.transcribe(page())
    sent = stub.seen[0]
    assert sent["path"] == "/v1/messages" and sent["headers"]["x-api-key"] == "sk-test-0123456789" and sent["headers"]["anthropic-version"] == "2026-10-21"
    assert "authorization" not in sent["headers"]
    assert (sent["body"]["model"], sent["body"]["max_tokens"], sent["body"]["system"]) == ("claude-test", 8000, ocr.PROMPT)
    assert set(sent["body"]) == {"model", "max_tokens", "system", "messages"}          # nothing the address may not know, such as a temperature
    image, text = sent["body"]["messages"][0]["content"]                              # the image comes before the text
    assert image["type"] == "image" and image["source"]["type"] == "base64" and image["source"]["media_type"] == "image/jpeg" and len(image["source"]["data"]) > 1000
    assert text == {"type": "text", "text": "Transcribe this page."}
    assert result["rows"] == TRANSCRIPT["rows"] and result["usage"] == {"in": 1650, "out": 410}


def test_a_local_model_needs_no_key_and_other_headers_and_fields_can_be_set(stub, monkeypatch):
    stub.replies = [stub.chat(TRANSCRIPT), stub.chat(TRANSCRIPT)]
    ocr.Engine(ocr.Settings("openai-compatible", stub.url, "local"), pause=0).transcribe(page())
    assert "authorization" not in stub.seen[0]["headers"]
    monkeypatch.setenv("AZ_KEY", "azure-key-123")
    azure = ocr.Settings("openai-compatible", stub.url, "deployment", key_env="AZ_KEY", key_header="api-key", temperature=None, request={"max_completion_tokens": 6000})
    ocr.Engine(azure, pause=0).transcribe(page())
    sent = stub.seen[1]
    assert sent["headers"]["api-key"] == "azure-key-123" and "authorization" not in sent["headers"]
    assert sent["body"]["max_completion_tokens"] == 6000 and "max_tokens" not in sent["body"] and "temperature" not in sent["body"]


def test_a_busy_address_is_asked_again_and_a_wrong_key_is_not(stub, monkeypatch):
    monkeypatch.setenv("OCR_TEST_KEY", "sk-test-0123456789")
    made = ocr.Engine(ocr.Settings("openai-compatible", stub.url, "vision-1", key_env="OCR_TEST_KEY"), pause=0)
    stub.replies = [(503, {"error": "overloaded"}), (429, {"error": "slow down"}), stub.chat(TRANSCRIPT)]
    assert made.transcribe(page())["rows"] == TRANSCRIPT["rows"] and len(stub.seen) == 3
    stub.replies = [(401, {"error": {"message": "invalid key"}}), stub.chat(TRANSCRIPT)]
    with pytest.raises(readers.OcrFailed) as failed:
        made.transcribe(page())
    assert "answered 401" in str(failed.value) and "invalid key" in str(failed.value) and "sk-test" not in str(failed.value) and len(stub.seen) == 4


def test_a_slip_is_asked_again_once_and_a_cut_off_page_is_explained(stub):
    made = ocr.Engine(ocr.Settings("openai-compatible", stub.url, "vision-1", retries=1), pause=0)
    stub.replies = [stub.chat("Sorry, here it is: {rows: oops"), stub.chat(TRANSCRIPT)]
    assert made.transcribe(page())["kind"] == "document"
    stub.replies = [stub.chat("not json"), stub.chat("still not json")]
    with pytest.raises(readers.OcrFailed, match="did not return the transcription"):
        made.transcribe(page())
    stub.replies = [stub.chat('{"kind": "document", "rows": [["cut', finish="length")]
    with pytest.raises(readers.OcrFailed, match="Raise max_tokens"):
        made.transcribe(page())
    claude = ocr.Engine(ocr.Settings("anthropic", stub.url, "claude-test"), pause=0)
    stub.replies = [stub.message("", stop="refusal")]
    with pytest.raises(readers.OcrFailed, match="declined"):
        claude.transcribe(page())
    stub.replies = [stub.message('{"rows": [["cut', stop="max_tokens")]
    with pytest.raises(readers.OcrFailed, match="Raise max_tokens"):
        claude.transcribe(page())


def test_an_address_that_does_not_answer_and_a_missing_key_are_explained(monkeypatch):
    nowhere = ocr.Engine(ocr.Settings("openai-compatible", "http://127.0.0.1:9/v1/chat/completions", "x", retries=0, timeout=2), pause=0)
    with pytest.raises(readers.OcrFailed, match="could not be reached"):
        nowhere.transcribe(page())
    monkeypatch.delenv("NO_SUCH_KEY", raising=False)
    with pytest.raises(readers.OcrFailed, match="NO_SUCH_KEY is not set"):
        ocr.Engine(ocr.Settings("anthropic", "http://127.0.0.1:9", "x", key_env="NO_SUCH_KEY"), pause=0).transcribe(page())


# ---------------------------------------------------------------------------------------------- a run with a model
def test_without_a_model_a_scan_is_parked_and_says_how_to_have_it_read(loaded):
    scan = loaded.files.find_one({"names": "production/" + samples.SCAN})
    assert scan["status"] == "needs_ocr" and "--ocr" in scan["reason"] and scan["model"] is None
    assert loaded.transcripts.count_documents({}) == 0


def test_the_scan_becomes_a_record_that_equals_what_the_page_says(inboxes, world, tmp_path):
    store, model = new_store(tmp_path), engine()
    summary = run(store, inboxes, model)
    assert (summary["records"], summary["pages read by the model"], summary["parked: needs ocr"] if "parked: needs ocr" in summary else 0) == (33, 2, 0)
    assert summary["model"] == "stand-in at model.invalid" and summary["tokens sent to the model"] == 3000 and summary["parked: picture"] == 1
    record = one(store, "DEMO-2", "nonconformance", report_no="NCR/26/006")
    assert {name: record["data"][name] for name in samples.scan_facts(world)} == samples.scan_facts(world)
    assert record["source"] == {"sha": record["source"]["sha"], "name": "production/" + samples.SCAN, "scan": "all", "model": "stand-in at model.invalid",
                                "reader": "vision model", "place": "document"}
    notes = {n["path"]: n for n in record["fields"]}
    assert notes["report_no"]["where"] == "page 1, line 4, cell 1" and notes["lot"]["where"] == "page 1, line 7, cell 2" and notes["defect"]["how"] == "on the lines below the label"
    extras = {e["label"]: e["value"] for e in record["extras"]}
    assert extras["Stamp"] == "QA CHECKED 05.01.2026" and extras["Signature"] == "present" and extras["Dept"] == "Quality"
    file = store.files.find_one({"_id": record["source"]["sha"]})
    assert (file["status"], file["reader"], file["model"], file["records"]) == ("read", "vision model", "stand-in at model.invalid", 1)
    photo = store.files.find_one({"names": "customer/fracture-photo.jpg"})
    assert photo["status"] == "picture" and "not a record" in photo["reason"]


def test_a_record_read_from_a_scan_waits_until_a_person_confirms_it(inboxes, tmp_path):
    store = new_store(tmp_path)
    run(store, inboxes, engine())
    record = one(store, "DEMO-2", "nonconformance", report_no="NCR/26/006")
    assert record["status"] == "needs_review" and record["review_reasons"] == ["Read from an image by a model: compare it with the original before it is used"]
    assert store.coded.find_one({"record_id": record["_id"]})["release"] == "blocked"
    corrected = pipeline.correct(store, record["_id"], "decision", "Scrap all", "tester")          # a correction alone does not lift the hold
    assert corrected["status"] == "needs_review" and corrected["review_reasons"][0].startswith("Read from an image")
    confirmed = pipeline.confirm(store, record["_id"], "tester")
    assert confirmed["status"] == "reviewed" and store.coded.find_one({"record_id": record["_id"]})["release"] == "ready"
    coded = store.coded.find_one({"record_id": record["_id"]})
    assert "Vikram" not in json.dumps(coded["data"]) and "2026" not in json.dumps([coded["data"], coded["extras"]])   # the stamp's date moved too


def test_the_plant_can_choose_that_only_doubtful_readings_wait(inboxes, tmp_path):
    store = new_store(tmp_path)
    run(store, inboxes, engine(confirm="unsure"))
    record = one(store, "DEMO-2", "nonconformance", report_no="NCR/26/006")
    assert record["status"] == "ok" and record["source"]["scan"] == "unsure"

    doubtful = json.loads(json.dumps(TRANSCRIPT).replace('"B26/0402"]', '"B26/0402 [?]"]'))
    other = new_store(tmp_path / "other")
    run(other, inboxes, engine(answer=lambda image: doubtful if image.height > image.width else PICTURE, confirm="unsure"))
    record = one(other, "DEMO-2", "nonconformance", report_no="NCR/26/006")
    note = next(n for n in record["fields"] if n["path"] == "lot")
    assert record["data"]["lot"] == "B26/0402" and note["confidence"] == 0.57 and record["status"] == "needs_review"
    assert record["review_reasons"] == ["Lot is unsure (0.57): the model that read the image marked this text as unsure"]


def test_a_scanned_register_row_with_a_cell_missing_is_doubted(tmp_path):
    """A model that drops an empty cell shifts every value after it one column to the left. The row is not trusted."""
    from PIL import Image
    Image.new("L", (800, 1100), 255).save(tmp_path / "register.png")
    register = {"kind": "document", "rows": [["# Final Inspection Rejection Register"], ["Stage:", "Final inspection", "Part:", "Bolt"], [],
                                             ["Date", "Lot No", "Insp Qty", "Rej Qty", "Thread NG", "Head crack", "Plating NG", "Remarks"],
                                             ["05-01-2026", "B26/0500", "5000", "10", "4", "3", "3", ""], ["05-01-2026", "B26/0501", "5000", "7", "4", "3"]]}
    store, model = new_store(tmp_path), engine(answer=register, confirm="unsure")
    pipeline.run(tmp_path, "DEMO-2", ROOT / "profiles" / "demo-2.yaml", ROOT / "codebooks" / "demo-2.yaml", store, ocr=model)
    whole, short = one(store, "DEMO-2", "defect_log", lot="B26/0500"), one(store, "DEMO-2", "defect_log", lot="B26/0501")
    assert whole["status"] == "ok" and whole["data"]["by_defect"] == {"Thread gauge fail": 4, "Head crack (camera)": 3, "Coating defect (camera)": 3}
    assert short["status"] == "needs_review" and all(n["confidence"] == 0.57 for n in short["fields"] if n["path"] in ("lot", "rejected", "by_defect"))
    assert any("another number of cells" in reason for reason in short["review_reasons"])


def test_the_scanned_report_joins_the_case_it_belongs_to(inboxes, tmp_path):
    store = new_store(tmp_path)
    run(store, inboxes, engine())
    case = next(c for c in store.cases.find({"plant": "DEMO-2"}) if c["title"].startswith("Surface seams"))
    assert sorted((e["record_type"], e["label"]) for e in case["records"] if e["role"] == "problem") == [("nonconformance", "NCR/26/006"), ("supplier_car", "MRN/26/004")]
    assert store.cases.count_documents({"plant": "DEMO-2"}) == 2


def test_a_page_is_sent_to_the_model_once(inboxes, tmp_path):
    store, model = new_store(tmp_path), engine()
    run(store, inboxes, model)
    assert len(model.calls) == 2 and store.transcripts.count_documents({}) == 2
    again = run(store, inboxes, model)
    assert len(model.calls) == 2 and again["pages taken from an earlier reading"] == 2 and "pages read by the model" not in again and again["records same"] == 33
    another = engine(max_side=1600)                                                     # another image size is another reading
    run(store, inboxes, another)
    assert len(another.calls) == 2 and store.transcripts.count_documents({}) == 4


def test_a_model_that_fails_parks_the_file_and_the_run_goes_on(inboxes, tmp_path):
    store, model = new_store(tmp_path), engine()

    def broken(image):
        raise readers.OcrFailed("The model's address answered 503: overloaded")

    model.transcribe = broken
    summary = run(store, inboxes, model)
    assert summary["parked: ocr failed"] == 2 and summary["records"] == 32 and summary["read"] == 5
    assert store.files.find_one({"names": "production/" + samples.SCAN})["reason"] == "The model's address answered 503: overloaded"
    mended = run(store, inboxes, engine())                                              # the next run reads what failed
    assert mended["records new"] == 1 and mended["records"] == 33


def test_a_pdf_with_typed_and_scanned_pages(inboxes, world, tmp_path):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    sheet = canvas.Canvas(str(tmp_path / "mixed.pdf"), pagesize=A4)
    sheet.drawString(72, 760, "Covering note: one report follows, scanned.")
    sheet.showPage()
    sheet.drawImage(ImageReader(samples.scan_image(world)), 0, 0, width=A4[0], height=A4[1])
    sheet.save()
    plain = readers.read(tmp_path / "mixed.pdf")
    assert plain.reader == "pdfplumber" and plain.scanned == 0 and plain.notes == ["Page 2 has no text layer and was not read. Run the folder with --ocr to have a vision model read it; the original is kept."]
    model = engine()
    both = readers.read(tmp_path / "mixed.pdf", ocr.PageReader(model, None, "sha"))
    values = [c.value for row in both.parts[0].rows for c in row]
    assert both.reader == "pdfplumber and vision model" and both.scanned == 1 and both.notes == []
    assert values[0] == "Covering note: one report follows, scanned." and "NCR No: NCR/26/006" in values and len(model.calls) == 1
    assert next(c for row in both.parts[0].rows for c in row if c.value == "NCR No: NCR/26/006").where == "page 2, line 4, cell 1"


def test_only_so_many_pages_of_a_file_are_sent(world, tmp_path):
    from PIL import Image
    pages = [Image.new("L", (600, 800), 255) for _ in range(4)]
    pages[0].save(tmp_path / "many.tif", save_all=True, append_images=pages[1:])
    model = engine(answer={"kind": "document", "rows": [["Lot No: 1"]]}, max_pages=3)
    document = readers.read(tmp_path / "many.tif", ocr.PageReader(model, None, "sha"))
    assert len(model.calls) == 3 and document.scanned == 3 and document.notes == ["Only the first 3 of 4 pages were read."]
    assert [row[0].where for row in document.parts[0].rows] == ["page 1, line 1", "page 2, line 1", "page 3, line 1"]


def test_the_key_is_not_kept_anywhere(inboxes, tmp_path, stub, monkeypatch):
    monkeypatch.setenv("OCR_TEST_KEY", "sk-test-0123456789")
    stub.replies = [stub.chat(PICTURE), stub.chat(TRANSCRIPT)]                           # the photo is read first, then the scan
    model = ocr.Engine(ocr.Settings("openai-compatible", stub.url + "/v1/chat/completions", "vision-1", key_env="OCR_TEST_KEY"), pause=0)
    store = new_store(tmp_path)
    run(store, inboxes, model)
    assert one(store, "DEMO-2", "nonconformance", report_no="NCR/26/006")["source"]["model"].startswith("vision-1 at 127.0.0.1")
    everything = json.dumps([list(getattr(store, name).find({}, {"_id": 0})) for name in ("files", "records", "coded", "cases", "plants", "transcripts", "reviews")], default=str)
    assert "sk-test" not in everything and "OCR_TEST_KEY" not in everything and len(stub.seen) == 2


# ---------------------------------------------------------------------------------------------- the check a plant runs first
def test_the_ocr_check_compares_a_reading_with_what_the_page_says(tmp_path, stub, capsys):
    path = settings(tmp_path, f"engine: openai-compatible\nurl: {stub.url}/v1/chat/completions\nmodel: vision-1\n")
    stub.replies = [stub.chat(TRANSCRIPT)]
    assert main(["ocr-check", "--ocr", str(path), "--out", str(tmp_path / "check")]) == 0
    printed = capsys.readouterr().out
    assert "15 of 15 fields the same or close" in printed and "vision-1 at 127.0.0.1" in printed and "1700 in, 420 out" in printed
    assert (tmp_path / "check" / samples.SCAN).exists()

    misread = json.loads(json.dumps(TRANSCRIPT).replace('"B26/0402"]', '"B26/0420 [?]"]').replace("44 headed blanks", "44 headed blancs"))
    stub.replies = [stub.chat(misread)]
    assert main(["ocr-check", "--ocr", str(path), "--out", str(tmp_path / "check")]) == 1
    printed = capsys.readouterr().out
    assert "14 of 15 fields the same or close" in printed and "DIFFERS  (marked unsure by the model)" in printed and "close (0.99)" in printed

    stub.replies = [(401, {"error": "bad key"})]
    with pytest.raises(SystemExit, match="answered 401"):
        main(["ocr-check", "--ocr", str(path), "--out", str(tmp_path / "check")])
