import datetime as dt
import json
import re

import pytest
from conftest import ROOT, one

from intake.anonymise import CodeBook
from intake.samples import PEOPLE

BOOK = {"plant": "T-1", "secret": "a-test-secret-of-enough-length", "terms": {"CUST": ["Customer A", "Customer AB"], "PER": ["Asha Demo"]},
        "patterns": [{"name": "documents", "regex": r"\b(NCR|8D)-\d{4}-\d{3}\b", "as": "code", "prefix": r"\1"},
                     {"name": "lots", "regex": r"\b(L)-(\d{4})\b", "as": "sequence", "prefix": r"\1"}]}


def coded(store, plant):
    return list(store.coded.find({"plant": plant}))


def test_names_get_the_same_code_every_time_and_another_secret_gives_other_codes():
    book, other = CodeBook(BOOK), CodeBook({**BOOK, "secret": "another-secret-of-enough-length"})
    first, counts, left = book.text("Told Customer A and customer a's buyer; not Customer AB. Signed Asha Demo.")
    code = re.search(r"CUST-[0-9a-f]{6}", first).group(0)
    assert first.count(code) == 2 and "Customer" not in first and "Asha" not in first and counts == {"names": 4} and left == []
    assert len(set(re.findall(r"CUST-[0-9a-f]{6}", first))) == 2                       # "Customer AB" is another customer, not "Customer A" with a B after it
    assert book.text("Told Customer A")[0] == f"Told {code}" and other.text("Told Customer A")[0] != f"Told {code}"


def test_lot_numbers_keep_their_order_and_document_numbers_lose_their_year():
    text, counts, left = CodeBook(BOOK).text("Lots L-0409 to L-0416 held. See NCR-2026-041 and 8D-2026-003.")
    first, last = (int(n) for n in re.findall(r"L-(\d+)", text))
    assert last - first == 7 and first != 409 and "2026" not in text and re.search(r"NCR-[0-9a-f]{6} and 8D-[0-9a-f]{6}", text)
    assert counts == {"numbers": 4} and left == []


def test_dates_move_by_a_whole_number_of_weeks_and_intervals_stay():
    book = CodeBook(BOOK)
    assert book.days % 7 == 0 and -366 < book.days <= -56
    moved = book.text("Opened 8 Jan 2026 10:20, closed 13.04.2026.")[0]
    a, b = re.search(r"Opened (\d+ \w+ \d+) 10:20, closed (\S+)\.", moved).groups()
    assert dt.datetime.strptime(b, "%d.%m.%Y") - dt.datetime.strptime(a, "%d %b %Y") == dt.timedelta(days=95)
    assert CodeBook({**BOOK, "day_offset": -14}).text("8 Jan 2026")[0] == "25 Dec 2025"


def test_contact_details_are_removed():
    text, counts, _ = CodeBook(BOOK).text("Write to quality@example.com or call +91 98765 43210, see www.example.com/q, GSTIN 22AAAAA0000A1Z5, vehicle MH12AB1234.")
    assert text == "Write to [email] or call [phone], see [web address], GSTIN [tax number], vehicle [vehicle number]." and counts == {"contact details": 5}


@pytest.mark.parametrize("text, kind", [("pulled on 6 Jan.", "day and month without a year"), ("Build week 3 of 2026", "year"), ("since PO-2025-17", "year"),
                                        ("signed by Mr. Sharma", "a title before a name"), ("account 123456789012", "a long number")])
def test_what_may_be_left_behind_is_reported(text, kind):
    assert kind in [item["kind"] for item in CodeBook(BOOK).text(text)[2]]


def test_the_allow_list_silences_a_false_alarm():
    assert CodeBook(BOOK).text("2000 pieces")[2] != [] and CodeBook({**BOOK, "allow": [r"^2000$"]}).text("2000 pieces")[2] == []


def test_a_code_book_needs_a_real_secret():
    with pytest.raises(ValueError):
        CodeBook({"plant": "T-1", "secret": "short"})


def test_nothing_named_in_the_code_book_survives_in_a_coded_copy(loaded):
    names = {"DEMO-1": ["Customer A", "Customer B", "[Supplier name]", "S-031", "B-1050-109", "FC-22", "L-0412", "M-2228", "RM-0118", "W-551203"],
             "DEMO-2": ["Customer A", "Customer B", "Wire mill S-02", "Example Fasteners", *PEOPLE.values()]}
    pieces = {"DEMO-1": ["NCR-2026", "8D-2026", "IR-2026", "SCAR-2026"], "DEMO-2": ["example.com", "B26/", "/26/", "WR-21", "Wire mill"]}
    for plant in names:
        for copy in coded(loaded, plant):
            text = json.dumps({k: copy[k] for k in ("data", "extras", "checks")}, ensure_ascii=False)
            for name in names[plant]:                          # a whole name: "Customer A", but not the label "Customer approval"
                assert not re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.I), f"{name} is still in the coded {copy['record_type']}"
            for piece in pieces[plant]:
                assert piece.lower() not in text.lower(), f"{piece} is still in the coded {copy['record_type']}"


def test_no_real_date_is_left_in_the_second_plant(loaded):
    """Every date of DEMO-2 lies in January 2026 and the code book moves dates back by months: no '2026' may remain."""
    book = CodeBook.load(ROOT / "codebooks" / "demo-2.yaml")
    assert book.days < -60
    for copy in coded(loaded, "DEMO-2"):
        assert "2026" not in json.dumps({k: copy[k] for k in ("data", "extras")}), copy["record_type"]
        assert copy["left_behind"] == []


def test_typed_dates_move_with_the_text_and_intervals_stay(loaded):
    book = CodeBook.load(ROOT / "codebooks" / "demo-1.yaml")
    record = one(loaded, "DEMO-1", "eight_d")
    copy = loaded.coded.find_one({"record_id": record["_id"]})
    for name in ("opened_on", "containment_confirmed_on", "closed_on"):
        assert dt.date.fromisoformat(copy["data"][name]) - dt.date.fromisoformat(record["data"][name]) == dt.timedelta(days=book.days)
    assert dt.date.fromisoformat(copy["data"]["actions"][1]["due"]) - dt.date.fromisoformat(record["data"]["actions"][1]["due"]) == dt.timedelta(days=book.days)
    first, last = (int(n) for n in re.findall(r"L-(\d{4})", copy["data"]["containment"])[:2])
    assert last - first == 7                                                    # "L-0409 to L-0416" is still a range of eight lots


def test_the_coded_copy_has_an_id_of_its_own(loaded):
    for copy in coded(loaded, "DEMO-1"):
        assert copy["_id"] != copy["record_id"] and len(copy["_id"]) == 16


def test_leftovers_block_the_release_and_a_clean_copy_is_ready(loaded):
    record = one(loaded, "DEMO-1", "eight_d")
    copy = loaded.coded.find_one({"record_id": record["_id"]})
    assert copy["release"] == "blocked" and sorted(i["text"] for i in copy["left_behind"]) == ["5 Jan", "6 Jan"]
    warranty = loaded.coded.find_one({"record_id": one(loaded, "DEMO-1", "warranty_return")["_id"]})
    assert warranty["release"] == "blocked" and {i["kind"] for i in warranty["left_behind"]} == {"year", "week number"}
    clean = loaded.coded.find_one({"record_id": one(loaded, "DEMO-1", "supplier_car")["_id"]})
    assert clean["release"] == "ready" and clean["left_behind"] == []
    on_hold = loaded.coded.find_one({"record_id": one(loaded, "DEMO-2", "supplier_car")["_id"]})
    assert on_hold["release"] == "blocked" and on_hold["left_behind"] == []         # blocked because the record itself is on hold
