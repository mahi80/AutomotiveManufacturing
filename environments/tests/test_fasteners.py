import json

import pytest
from sim import export, fasteners
from sim.core import at, clock

from assay_env import toolkit
from assay_env.plants import fasteners as plant
from assay_env.plants import fasteners_kit as tools
from conftest import text

RUNS = [(fault, level, seed) for fault in plant.FAULTS for level in (1, 2) for seed in (11, 12, 13, 14, 15, 16)]
# The value each fault pushes outside its limit, as the tools show it.
BROKEN = {"bake_delay": ("oven", "wait_h"), "temper_low": ("furnace", "tempering_c"), "furnace_dip": ("furnace", "hardening_c"),
          "thread_die_worn": ("rolling", "pitch_dia_mm"), "heading_die_worn": ("heading", "head_height_mm"), "bath_drift": ("plating", "bath_ph")}


def everything(scn, station, tool=tools.station_records):
    """All of one station's records, pulled the way an agent would."""
    lots, rows = scn["world"]["lots"], []
    for i in range(0, len(lots), toolkit.MAX_LOTS):
        rows += tool(scn, station, lots[i]["lot"], lots[min(i + toolkit.MAX_LOTS, len(lots)) - 1]["lot"])[1]["rows"]
    return rows


def outside(value, limits):
    lo, hi = limits
    return (lo is not None and value < lo) or (hi is not None and value > hi)


@pytest.mark.parametrize("fault,level,seed", RUNS)
def test_the_fault_is_planted_and_nothing_else_is_out_of_limit(fault, level, seed):
    scn = plant.build(seed, fault, level)
    truth, complaint = scn["truth"], scn["complaint"]
    affected = set(truth["affected"])
    assert truth["cause"] == fault and affected
    assert complaint["lot"] in truth["at_customer"] and set(truth["at_customer"]) <= affected
    numbers = sorted(plant.num(l) for l in affected)
    assert numbers == list(range(numbers[0], numbers[-1] + 1)), "affected lots are a run of lots in a row"
    assert not affected & set(truth["tolerated"])
    assert set(truth["decisive"]) <= set(truth["supporting"]) <= set(plant.SOURCES) and set(truth["fixes"]) <= set(plant.ACTIONS)

    found = set()
    for station in plant.STATIONS:
        for row in everything(scn, station):
            for key, value in row.items():
                if key in plant.LIMITS and key != "die_life_pct" and outside(value, plant.LIMITS[key]):
                    assert fault in BROKEN and (station, key) == BROKEN[fault] or (fault == "bath_drift" and key == "coating_um"), f"{row['lot']} {key}={value} is outside its limit"
                    found.add(row["lot"])
    if fault == "wire_seam":
        found = {l["lot"] for l in scn["world"]["lots"] if l["heat"] == plant.BAD_HEAT}
    assert found == affected, "the lots outside the limit are exactly the affected lots"


@pytest.mark.parametrize("fault", plant.FAULTS)
def test_the_clock_stops_when_the_complaint_comes(fault):
    """A record exists only for a step that had been done when the complaint came. The newest lots are still on the line."""
    scn = plant.build(21, fault, 2)
    now, lots = scn["world"]["now"], scn["world"]["lots"]
    assert lots[-1]["t"]["heading"] <= now < lots[-1]["t"]["rolling"]
    for station in plant.STATIONS:
        done = {l["lot"] for l in lots if l["t"][tools.KEY.get(station, station)] <= now}
        assert {r["lot"] for r in everything(scn, station)} == {r["lot"] for r in everything(scn, station, tools.reject_counts)} == done
    assert len(everything(scn, "inspection")) < len(everything(scn, "plating")) < len(everything(scn, "heading")) == len(lots)
    assert len(everything(scn, "wire", tools.reject_counts)) == len(lots), "the wire is checked before heading"
    newest, nothing = lots[-1]["lot"], {"rows": [], "note": "None of these lots has reached that station yet."}
    assert tools.station_records(scn, "inspection", newest, newest)[1] == tools.reject_counts(scn, "inspection", newest, newest)[1] == nothing
    listed = {r["lot"]: r for r in everything(scn, None, lambda s, _, first, last: tools.lots(s, first, last))}
    for l in lots:
        row, sent = listed[l["lot"]], l["t"]["dispatch"]
        assert row["plated_at"] == (clock(l["t"]["plating"]) if l["t"]["plating"] <= now else None)
        assert (row["shipped_to"], row["shipped_at"]) == ((l["shipped_to"], clock(sent)) if sent else (None, None)) and (sent is None or sent <= now)
    assert listed[newest]["plated_at"] is None


@pytest.mark.parametrize("fault", plant.FAULTS)
def test_the_same_arguments_give_the_same_run_and_seeds_differ(fault):
    assert text(plant.build(21, fault, 2)) == text(plant.build(21, fault, 2))
    complaints = {plant.build(seed, fault)["complaint"]["lot"] for seed in range(40, 60)}
    sizes = {len(plant.build(seed, fault)["truth"]["affected"]) for seed in range(40, 60)}
    assert len(complaints) >= 10 and len(sizes) >= 3


def test_level_2_adds_a_lead_that_stays_inside_its_limit():
    stop = plant.build(31, "temper_low", 2)
    assert any(m["event"] == "Heater tripped and was reset" for m in stop["world"]["maintenance"])
    waits = [l["wait_h"] for l in stop["world"]["lots"]]
    assert 2.5 < max(waits) <= 4.0
    assert not any(m["asset"] == "Oven O-2" and m["kind"] == "Breakdown" for m in plant.build(31, "temper_low", 1)["world"]["maintenance"])

    sound = plant.build(31, "heading_die_worn", 2)
    assert any(c.get("heat") == plant.NEW_HEAT for c in sound["world"]["coils"]) and not any(l["heat"] == plant.BAD_HEAT for l in sound["world"]["lots"])
    drift = plant.build(31, "furnace_dip", 2)
    low = [l["pitch_dia_mm"] for l in drift["world"]["lots"] if l["pitch_dia_mm"] < 8.89]
    assert low and min(low) >= plant.LIMITS["pitch_dia_mm"][0]


def test_a_die_fault_is_a_die_change_made_late_and_a_gauge_out_of_date():
    scn = plant.build(33, "thread_die_worn")
    late = [c for c in scn["tooling"] if c["life_at_change_pct"] > 90]
    assert len(late) == 1 and late[0]["station"] == "rolling" and late[0]["life_at_change_pct"] >= 98
    last = max(scn["truth"]["affected"], key=plant.num)
    assert plant.num(late[0]["before_lot"]) == plant.num(last) + 1, "the die is changed straight after the last bad lot"
    assert [g["status"] for g in scn["calibration"] if g["gauge"] == "TG-2"][0].startswith("Overdue")
    assert all(g["status"] == "In date" for g in plant.build(33, "heading_die_worn")["calibration"])
    assert len(scn["truth"]["tolerated"]) in (2, 3)


def test_a_missed_bath_check_sits_inside_the_drift():
    scn = plant.build(34, "bath_drift")
    notes = [c["note"] for c in scn["chemistry"]]
    assert notes.count("Check not done") == 1
    assert notes[notes.index("Check not done") + 1].startswith("pH high")
    assert all(c["note"] == "In limits" for c in plant.build(34, "bake_delay")["chemistry"])


def test_the_laboratory_tells_affected_lots_from_sound_ones():
    for fault, test, key, bad in (("temper_low", "hardness_retest", "core_hardness_hrc", lambda v: v > 39), ("furnace_dip", "hardness_retest", "core_hardness_hrc", lambda v: v < 32),
                                  ("thread_die_worn", "thread_measurement", "pitch_dia_mm", lambda v: v < 8.862), ("bath_drift", "coating_test", "zinc_on_threads_um", lambda v: v < 8)):
        scn = plant.build(35, fault)
        hit, clean = scn["truth"]["affected"][0], scn["world"]["lots"][2]["lot"]
        assert all(bad(v) for v in plant.lab(scn, test, hit)[key]) and not any(bad(v) for v in plant.lab(scn, test, clean)[key])
        assert plant.lab(scn, test, hit) == plant.lab(scn, test, hit)
    seam, lap = plant.build(35, "wire_seam"), plant.build(35, "heading_die_worn")
    assert "Seam" in plant.lab(seam, "metallography", seam["complaint"]["lot"])["finding"]
    assert "lap" in plant.lab(lap, "metallography", lap["complaint"]["lot"])["finding"]
    # The break looks the same for both causes of a cracked head, so the cheaper test cannot tell them apart.
    words = lambda scn: plant.lab(scn, "fracture_analysis", scn["complaint"]["lot"])["finding"].split(" ", 1)[1]
    assert words(seam) == words(lap)


def test_build_refuses_what_it_cannot_plant():
    with pytest.raises(ValueError, match="Unknown fault"):
        plant.build(1, "wrong_steel_grade")
    with pytest.raises(ValueError, match="level"):
        plant.build(1, "bake_delay", 3)


def test_the_twin_still_shows_the_same_plant():
    """The simulator gained a way to move the oven failure. Left alone, it must give the run the twin displays."""
    world = fasteners.simulate()
    shown = json.loads((export.OUT / "fasteners.json").read_text(encoding="utf-8"))
    assert json.loads(json.dumps(fasteners.snapshot(world), ensure_ascii=False)) == shown
    assert world["truth"]["affected"] == [f"L-{n:04d}" for n in range(409, 417)]
    moved = fasteners.simulate(window=(at(0, 9, 0), at(0, 15, 30)))
    assert moved["truth"]["affected"] and moved["truth"]["affected"] != world["truth"]["affected"]
    assert moved["maintenance"][0]["from"] == at(0, 9, 0)
