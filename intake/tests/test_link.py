import re

from conftest import ROOT, one

from intake.extract import load_profile
from intake.link import _expand, build_cases, found_in, tokens


def test_a_range_of_lots_is_spelt_out():
    assert _expand("L-0409", "L-0416") == {f"L-{n:04d}" for n in range(409, 417)}
    assert _expand("B26/0409", "B26/0412") == {"B26/0409", "B26/0410", "B26/0411", "B26/0412"}
    assert _expand("L-0409", "M-0416") == set() and _expand("L-0416", "L-0409") == set() and _expand("L-0001", "L-9999") == set()
    lots = [re.compile(r"\b[LM]-\d{4}\b")]
    assert found_in("lots M-2227 to M-2235 and L-0412", lots) == {f"M-{n}" for n in range(2227, 2236)} | {"L-0412"}
    assert found_in("L-0409 – L-0411", lots) == {"L-0409", "L-0410", "L-0411"}
    assert found_in("Heat 55871 and heats 56102", [re.compile(r"(?i)\bheats?\s+(\d{4,6})\b")]) == {"55871", "56102"}


def test_a_record_is_known_by_its_own_numbers_and_those_in_its_text(loaded):
    profile = load_profile(ROOT / "profiles" / "kit.yaml")
    ncr = one(loaded, "DEMO-1", "nonconformance")
    found = tokens(ncr, profile)
    assert ("document", "NCR-2026-041") in found and ("document", "8D-2026-006") in found and ("lot", "M-2233") in found
    assert not any(value.startswith("F-") or value.startswith("SI-") for _, value in found)       # format and instruction numbers are not links
    row = one(loaded, "DEMO-1", "defect_log", lot="M-2233")
    assert tokens(row, profile, own_only=True) == {("lot", "M-2233")}


def by_title(store, plant, start):
    return next(c for c in store.cases.find({"plant": plant}) if c["title"].startswith(start))


def members(case, role):
    return sorted((e["record_type"], e["label"]) for e in case["records"] if e["role"] == role)


def test_kit_cases(loaded):
    assert loaded.cases.count_documents({"plant": "DEMO-1"}) == 3
    bolts = by_title(loaded, "DEMO-1", "Bolts fractured")
    assert members(bolts, "problem") == [("eight_d", "8D-2026-003"), ("warranty_return", "W-551203")] and members(bolts, "evidence") == []
    assert "document 8D-2026-003" in bolts["records"][0]["by"] and "lot L-0410" in bolts["records"][0]["by"]
    covers = by_title(loaded, "DEMO-1", "Covers do not latch")
    assert members(covers, "problem") == [("nonconformance", "NCR-2026-041")] and members(covers, "evidence") == [("defect_log", "lot M-2233")]
    seams = by_title(loaded, "DEMO-1", "Seams along")
    assert members(seams, "problem") == [("supplier_car", "SCAR-2026-004")] and len(seams["records"]) == 1


def test_the_complaint_case_of_the_second_plant_runs_from_supplier_to_customer(loaded):
    assert loaded.cases.count_documents({"plant": "DEMO-2"}) == 2
    case = by_title(loaded, "DEMO-2", "4 of 5,000 bolts cracked")
    assert case["families"] == ["in_process", "supplier", "warranty"]
    assert members(case, "problem") == [("eight_d", "8D/26/003"), ("nonconformance", "NCR/26/007"), ("warranty_return", "CC/26/002")]
    assert members(case, "evidence") == [("defect_log", f"lot B26/04{n:02d}") for n in range(9, 17)] + [("incoming_inspection", "GRN/26/0031"), ("incoming_inspection", "GRN/26/0032")]
    assert (case["first_date"], case["last_date"]) == ("2026-01-05", "2026-01-09")


def test_a_shared_heat_attaches_an_inspection_but_does_not_merge_two_problems(loaded):
    """The rejection note and the 8D both name heat 7731. They are two problems and stay two cases."""
    seams = by_title(loaded, "DEMO-2", "Surface seams")
    assert members(seams, "problem") == [("supplier_car", "MRN/26/004")]
    assert members(seams, "evidence") == [("defect_log", f"lot B26/040{n}") for n in range(2, 8)] + [("incoming_inspection", "GRN/26/0031")]
    profile = load_profile(ROOT / "profiles" / "demo-2.yaml")
    assert ("supplier_lot", "7731") in tokens(one(loaded, "DEMO-2", "supplier_car"), profile) & tokens(one(loaded, "DEMO-2", "eight_d"), profile)


def test_cases_are_per_plant_and_rebuilding_gives_the_same_cases(loaded):
    profile = load_profile(ROOT / "profiles" / "demo-2.yaml")
    records = list(loaded.records.find({"plant": "DEMO-2"}))
    again = build_cases(records, profile, "DEMO-2")
    assert [c["_id"] for c in again] == [c["_id"] for c in loaded.cases.find({"plant": "DEMO-2"})]
    assert all(e["record_id"] in {r["_id"] for r in records} for c in again for e in c["records"])
