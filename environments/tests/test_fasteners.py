import json

import pytest
from sim import export, fasteners
from sim.core import at, clock

from assay_env import tasks, toolkit
from assay_env.plants import fasteners as plant
from assay_env.plants import fasteners_kit as tools
from assay_env.plants import unrelated
from conftest import text

RUNS = [(fault, level, seed) for fault in plant.FAULTS for level in (1, 2) for seed in (11, 12, 13, 14, 15, 16)]
# The value each fault pushes outside its limit, as the tools show it.
BROKEN = {"bake_delay": ("oven", "wait_h"), "temper_low": ("furnace", "tempering_c"), "furnace_dip": ("furnace", "hardening_c"),
          "thread_die_worn": ("rolling", "pitch_dia_mm"), "heading_die_worn": ("heading", "head_height_mm"), "bath_drift": ("plating", "bath_ph"),
          "bake_cold": ("oven", "bake_c"), "quench_crack": ("furnace", "quench_oil_c"), "plating_current_low": ("plating", "current_a")}
THIN = ("bath_drift", "plating_current_low")           # these two also leave the coating under its limit
FROM_THE_WIRE = {"wire_seam": plant.BAD_HEAT, "wrong_steel_grade": plant.WRONG_HEAT}      # these two break no limit on a lot: the heat they came in with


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

    found, aside = set(), (truth["unrelated"]["source"], truth["unrelated"]["value"])      # the one excursion that is not the fault's: tested below
    for station in plant.STATIONS:
        for row in everything(scn, station):
            for key, value in row.items():
                if key in plant.LIMITS and key != "die_life_pct" and (station, key) != aside and outside(value, plant.LIMITS[key]):
                    assert fault in BROKEN and (station, key) == BROKEN[fault] or (fault in THIN and key == "coating_um"), f"{row['lot']} {key}={value} is outside its limit"
                    found.add(row["lot"])
    if fault in FROM_THE_WIRE:
        assert not found, "a fault that comes in with the wire leaves every lot inside its limits"
        found = {l["lot"] for l in scn["world"]["lots"] if l["heat"] == FROM_THE_WIRE[fault]}
    assert found == affected, "the lots outside the limit are exactly the affected lots"
    assert set(FROM_THE_WIRE.values()) & {l["heat"] for l in scn["world"]["lots"]} <= {FROM_THE_WIRE.get(fault)}, "no other run has a heat that carries a fault"


@pytest.mark.parametrize("fault,level,seed", RUNS)
def test_every_run_has_one_excursion_that_has_nothing_to_do_with_the_fault(fault, level, seed):
    """A value a little over its limit on a run of lots, closed by quality before the complaint. The lot complained about is one of them, and so are sound lots."""
    scn = plant.build(seed, fault, level)
    truth, named, now = scn["truth"], scn["complaint"]["lot"], scn["world"]["now"]
    station, value, lots = (truth["unrelated"][k] for k in ("source", "value", "lots"))
    assert (station, value) in {("furnace", "soak_min"), ("plating", "coating_um")} and station not in plant.EVIDENCE[fault][0], "never at the station whose record shows the fault"
    high = plant.LIMITS[value][1]
    assert [r["lot"] for r in everything(scn, station) if r[value] > high] == lots and all(r[value] <= high * 1.2 for r in everything(scn, station))
    numbers = [plant.num(lot) for lot in lots]
    assert numbers == list(range(numbers[0], numbers[-1] + 1)) and named in lots, "a run of lots in a row, the lot complained about among them"
    sound = set(lots) - set(truth["affected"]) - set(truth["tolerated"])
    assert unrelated.LEAST <= len(sound) <= unrelated.LEAST + 2, "more sound lots than a solved investigation may hold for no reason"
    assert set(truth["affected"]) - set(lots), "the two runs cross: the fault has lots the excursion does not cover"
    # The log has the entry that closed it: after the last of its lots, before the complaint, with what quality found.
    (entry,) = [m for m in scn["world"]["maintenance"] if "Quality reviewed" in m["event"]]
    last = next(l for l in scn["world"]["lots"] if l["lot"] == lots[-1])
    assert entry["kind"] == "Planned" and entry["asset"] == {"furnace": "Furnace F-1", "plating": "Plating P-1"}[station] and last["t"][station] < entry["from"] < entry["to"] <= now
    assert f"on {len(lots)} lots" in entry["event"] and "no effect on the product" in entry["event"]
    assert all(plant.LIMITS["hardness_hrc"][0] <= r["hardness_hrc"] <= plant.LIMITS["hardness_hrc"][1] for r in everything(scn, "furnace") if r["lot"] in lots) or station != "furnace"
    assert scn["world"]["maintenance"] == sorted(scn["world"]["maintenance"], key=lambda m: m["from"])
    assert {l["soak_min"] for l in scn["world"]["lots"] if l["lot"] not in lots} == {plant.SOAK_MIN}


def test_the_shape_of_a_run_says_little_about_which_one_is_the_fault():
    """Over the whole task set the excursion lies on the earlier side about as often as on the later one, and is the longer run about as
    often as the shorter. One thing is not evened out: the lot complained about sits nearer the middle of the fault's run more often
    than of the other."""
    runs = [plant.build(t.seed, t.fault, t.level) for t in tasks.tasks()]
    share = lambda test: sum(test(s["truth"]["affected"], s["truth"]["unrelated"]["lots"], s["complaint"]["lot"]) for s in runs) / len(runs)
    off_centre = lambda lots, named: abs(plant.num(lots[0]) + plant.num(lots[-1]) - 2 * plant.num(named))
    assert 0.4 < share(lambda fault, other, _: plant.num(other[0]) < plant.num(fault[0])) < 0.6
    assert 0.4 < share(lambda fault, other, _: len(other) > len(fault)) < 0.5 and 0.4 < share(lambda fault, other, _: len(other) < len(fault)) < 0.5
    assert 0.5 < share(lambda fault, other, named: off_centre(fault, named) < off_centre(other, named)) < 0.65
    assert not any(set(s["truth"]["affected"]) <= set(s["truth"]["unrelated"]["lots"]) for s in runs), "the fault's run is never inside the other"
    kinds = {(t.fault, s["truth"]["unrelated"]["value"]) for t, s in zip(tasks.tasks(), runs)}
    assert {value for _, value in kinds} == {"soak_min", "coating_um"} and len({fault for fault, _ in kinds}) == 11
    assert ("quench_crack", "soak_min") not in kinds and ("plating_current_low", "coating_um") not in kinds, "never at the station whose record shows the fault"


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
    # The logs stop at the same moment. A die change before a lot that is headed and not yet rolled still lies ahead, and is not shown.
    assert all(m["from"] < m["to"] <= now for m in scn["world"]["maintenance"]) and len(tools.maintenance_log(scn)[1]["rows"]) == len(scn["world"]["maintenance"])
    assert [c["changed_at"] for c in tools.tooling_log(scn)[1]["rows"]] == [clock(c["changed_at"]) for c in scn["tooling"] if c["changed_at"] <= now]


def test_a_die_change_that_still_lies_ahead_is_not_in_the_log():
    scn = plant.build(1021, "bath_drift", 2)             # the last lot headed is the first on a new rolling die
    now, ahead = scn["world"]["now"], [c for c in scn["tooling"] if c["changed_at"] > scn["world"]["now"]]
    assert len(ahead) == 1 and ahead[0]["station"] == "rolling" and ahead[0]["before_lot"] == scn["world"]["lots"][-1]["lot"]
    shown = tools.tooling_log(scn)[1]["rows"]
    assert len(shown) == len(scn["tooling"]) - 1 and clock(ahead[0]["changed_at"]) not in {c["changed_at"] for c in shown}
    assert ahead[0]["changed_at"] - now < 3 * plant.fasteners.LOT_GAP and ahead[0]["life_at_change_pct"] <= 90, "a change made on time, minutes after the clock stopped"


@pytest.mark.parametrize("fault", plant.FAULTS)
def test_the_same_arguments_give_the_same_run_and_seeds_differ(fault):
    assert text(plant.build(21, fault, 2)) == text(plant.build(21, fault, 2))
    complaints = {plant.build(seed, fault)["complaint"]["lot"] for seed in range(40, 60)}
    sizes = {len(plant.build(seed, fault)["truth"]["affected"]) for seed in range(40, 60)}
    assert len(complaints) >= 10 and len(sizes) >= 3


def test_level_2_adds_a_lead_that_stays_inside_its_limit():
    for fault in ("temper_low", "bake_cold"):
        stop = plant.build(31, fault, 2)
        assert any(m["event"] == "Heater tripped and was reset" for m in stop["world"]["maintenance"])
        waits = [l["wait_h"] for l in stop["world"]["lots"]]
        assert 2.5 < max(waits) <= 4.0
        assert not any(m["event"].startswith("Heater") for m in plant.build(31, fault, 1)["world"]["maintenance"])
    new_heat = plant.build(31, "quench_crack", 2)
    assert any(c.get("heat") == plant.NEW_HEAT for c in new_heat["world"]["coils"]) and all(c["certificate"] == "Checked" for c in tools.incoming_inspection(new_heat)[1]["rows"])
    burner = plant.build(31, "wrong_steel_grade", 2)
    assert any(m["event"] == "Burner 2 flame adjusted" for m in burner["world"]["maintenance"]) and min(l["furnace_c"] for l in burner["world"]["lots"]) >= plant.LIMITS["hardening_c"][0]
    bath = plant.build(31, "plating_current_low", 2)
    assert 5.4 < max(l["bath_ph"] for l in bath["world"]["lots"]) <= plant.LIMITS["bath_ph"][1] and all(c["note"] == "In limits" for c in bath["chemistry"])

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
                                  ("thread_die_worn", "thread_measurement", "pitch_dia_mm", lambda v: v < 8.862), ("bath_drift", "coating_test", "zinc_on_threads_um", lambda v: v < 8),
                                  ("plating_current_low", "coating_test", "zinc_on_threads_um", lambda v: v < 8), ("wrong_steel_grade", "hardness_retest", "core_hardness_hrc", lambda v: v < 32)):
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
    # The same holds within every kind of complaint that the new causes joined. The test that tells them apart is another one.
    quench, cold, late, grade, dip = (plant.build(35, fault) for fault in ("quench_crack", "bake_cold", "bake_delay", "wrong_steel_grade", "furnace_dip"))
    assert words(quench) == words(seam) and words(cold) == words(late) and words(grade) == words(dip)
    opened = plant.lab(quench, "metallography", quench["complaint"]["lot"])["finding"]
    assert "quenching" in opened and "Seam" not in opened and "quenching" not in plant.lab(quench, "metallography", quench["world"]["lots"][2]["lot"])["finding"]
    steel = lambda scn, lot: plant.lab(scn, "steel_analysis", lot)
    low, high = steel(grade, grade["complaint"]["lot"])["ordered_carbon_pct"]
    assert steel(grade, grade["complaint"]["lot"])["carbon_pct"] < low <= steel(grade, grade["world"]["lots"][2]["lot"])["carbon_pct"] <= high
    assert low <= steel(dip, dip["complaint"]["lot"])["carbon_pct"] <= high, "a furnace that ran cool is not the wrong steel"


def test_a_breakdown_while_the_line_kept_running_is_in_the_log_over_exactly_its_lots():
    """Five faults are a machine that failed and a line that kept running. The log has the breakdown, from just before the first affected lot to just after the last."""
    for fault, (station, asset, words, fewest, most) in plant.STOPPAGE.items():
        scn = plant.build(33, fault)
        lots, affected = {l["lot"]: l for l in scn["world"]["lots"]}, scn["truth"]["affected"]
        (entry,) = [m for m in scn["world"]["maintenance"] if m["kind"] == "Breakdown"]
        assert (entry["asset"], entry["event"]) == (asset, words) and fewest <= len(affected) <= most
        inside = [name for name, l in lots.items() if entry["from"] <= l["t"][station] <= entry["to"]]
        assert inside == affected and entry["to"] < scn["world"]["now"]
        assert set(scn["truth"]["decisive"]) == {station, "maintenance"}
    cracked = plant.build(33, "quench_crack")
    seen = lambda lot, station, reason: next(l for l in cracked["world"]["lots"] if l["lot"] == lot)["rejects"][station][reason]
    hit, clean = cracked["truth"]["affected"][0], cracked["world"]["lots"][2]["lot"]
    assert seen(hit, "inspect", "Head crack (camera)") > 60 > seen(clean, "inspect", "Head crack (camera)"), "the camera sees the cracked heads"
    assert seen(hit, "heading", "Crack at head") < 30, "and heading does not: the cracks opened later, at the quench"


def test_the_wrong_steel_grade_is_a_heat_released_without_its_certificate_check():
    scn = plant.build(36, "wrong_steel_grade")
    coils = tools.incoming_inspection(scn)[1]["rows"]
    unchecked = [c for c in coils if c["certificate"] != "Checked"]
    assert 1 <= len(unchecked) <= 3 and {c["heat"] for c in unchecked} == {plant.WRONG_HEAT} and all(c["result"] == "Released" and c["note"] for c in unchecked)
    assert not any(c["heat"] == plant.WRONG_HEAT for c in coils if c not in unchecked)
    made = [l for l in scn["world"]["lots"] if l["coil"] in {c["coil"] for c in unchecked}]
    assert [l["lot"] for l in made] == scn["truth"]["affected"] and len(made) == 6 * len(unchecked)
    assert all(l["hardness_hrc"] in (32, 33) and 1040 <= l["tensile_mpa"] < 1075 for l in made), "soft, and still a pass on the one bolt tested"
    assert all(c["certificate"] == "Checked" for c in tools.incoming_inspection(plant.build(36, "wire_seam"))[1]["rows"]), "seams come in on a certificate that was checked"


def test_build_refuses_what_it_cannot_plant():
    with pytest.raises(ValueError, match="Unknown fault"):
        plant.build(1, "lots_mixed_at_dispatch")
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
