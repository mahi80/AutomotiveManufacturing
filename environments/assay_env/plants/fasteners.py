"""The simulated fastener plant, with one fault hidden in it.

The twin's simulator (twin/sim/sim/fasteners.py) runs the plant for four days. build()
plants one of seven faults in a run, with its timing and size drawn from the seed, and
adds the logs a real plant keeps: maintenance, tooling, calibration, bath chemistry and
incoming inspection. Because the fault is planted, the true cause and every affected lot
are known, so an investigation can be scored exactly.

Every fault breaks one control-plan rule for a run of lots, and the records carry the
value that rule limits. The affected lots are exactly the lots outside the limit.
At level 2 the plant also holds one innocent lead: something that looks like a second
fault but stays inside its limit.

Every run also holds one deviation that has nothing to do with the fault (unrelated.py):
a small excursion over a limit on some lots, the lot complained about among them, which
quality reviewed and closed before the complaint came.
"""
from __future__ import annotations

import random
from datetime import timedelta

from sim import fasteners
from sim.core import at, clock

from . import unrelated

PLANT, PRODUCT = "fasteners", fasteners.PRODUCT
QTY = fasteners.LOT_QTY
MIN = timedelta(minutes=1)
BAD_HEAT, NEW_HEAT = "H-7744", "H-7738"

# What the control plan allows. The scorer and the reference solver both read these.
LIMITS = {
    "wait_h": (None, 4.0), "tempering_c": (415, 435), "hardening_c": (870, 890), "hardness_hrc": (32, 39),
    "pitch_dia_mm": (8.862, 8.994), "head_height_mm": (6.22, 6.58), "bath_ph": (5.0, 5.5), "coating_um": (8, 12),
    "tensile_mpa": (1040, None), "die_life_pct": (None, 90), "soak_min": (40, 50),
}
CONTROL_PLAN = [
    {"station": "wire", "rule": "Release a coil only with a checked mill certificate", "checks": "Certificate and a visual check of the surface"},
    {"station": "heading", "rule": "Change the die at 90% of rated life", "limits": {"head_height_mm": [6.22, 6.58]}},
    {"station": "rolling", "rule": "Change the die at 90% of rated life. Gauge the thread on every lot", "limits": {"pitch_dia_mm": [8.862, 8.994]}},
    {"station": "furnace", "rule": "Hold hardening at 880 °C and tempering at 425 °C, each within ±10 °C. Soak for 40 to 50 minutes at hardening",
     "limits": {"hardening_c": [870, 890], "soak_min": [40, 50], "tempering_c": [415, 435], "hardness_hrc": [32, 39]}},
    {"station": "plating", "rule": "Check bath chemistry every shift, at 06:00, 14:00 and 22:00", "limits": {"bath_ph": [5.0, 5.5], "coating_um": [8, 12]}},
    {"station": "oven", "rule": "Start baking within 4 hours of plating", "limits": {"wait_h": [0, 4.0]}},
    {"station": "inspection", "rule": "Use gauges only inside their calibration date", "limits": {"tensile_mpa_min": 1040, "hardness_hrc": [32, 39]}},
    {"station": "dispatch", "rule": "Scan every lot label at loading"},
]

CAUSES = {
    "bake_delay": "Baking started too late after plating (hydrogen embrittlement)",
    "temper_low": "Tempering temperature too low, so the bolts are too hard",
    "furnace_dip": "Hardening temperature too low, so the bolts are too soft",
    "thread_die_worn": "Thread-rolling die run past its life, so the threads are undersize",
    "heading_die_worn": "Heading die run past its life, so the heads have laps and cracks",
    "wire_seam": "Seams in the wire from the supplier",
    "bath_drift": "Plating bath out of control, so the zinc coating is too thin",
    "wrong_steel_grade": "Wrong steel grade in the wire",
    "lots_mixed_at_dispatch": "Lots mixed at packing or dispatch",
}
FAULTS = list(CAUSES)[:7]            # the last two causes are on the list but are never planted yet

ACTIONS = {
    "stop_plating_when_oven_down": "Stop plating automatically when the oven is down",
    "alarm_on_wait": "Alarm when a plated lot has waited 2 hours for the oven",
    "block_release_on_breach": "Block release of any lot that waited over 4 hours for baking",
    "interlock_tempering_temperature": "Stop the furnace belt when tempering leaves 425 ± 10 °C",
    "interlock_hardening_temperature": "Stop the furnace belt when hardening leaves 880 ± 10 °C",
    "quarantine_lots_on_furnace_deviation": "Hold every lot that was in the furnace during a temperature deviation",
    "hardness_check_five_per_lot": "Test hardness on five bolts a lot, not one",
    "lock_roller_at_die_life_limit": "Lock the thread roller when its die reaches 90% of rated life",
    "block_gauges_past_calibration": "Block any gauge past its calibration date from being used",
    "alarm_on_pitch_diameter_trend": "Alarm when pitch diameter trends toward a limit",
    "lock_header_at_die_life_limit": "Lock the header when its die reaches 90% of rated life",
    "alarm_on_head_height_trend": "Alarm when head height trends toward a limit",
    "crack_test_first_and_last_piece": "Crack-test the first and last bolt of every lot at heading",
    "supplier_corrective_action": "Raise a corrective action request on the wire mill",
    "seam_test_each_coil": "Test every coil for seams at receipt (eddy current or upset test)",
    "quarantine_suspect_heat": "Hold all wire and bolts from the suspect heat",
    "block_plating_without_bath_check": "Do not let plating start a shift without the bath check",
    "automatic_ph_dosing": "Fit automatic pH control on the plating bath",
    "block_release_on_thin_coating": "Block release of any lot with coating under 8 µm",
    "retrain_operators": "Retrain the operators",
    "add_second_final_inspection": "Add a second final inspection",
    "sort_all_stock": "Sort all finished stock by hand, every week",
    "change_wire_supplier": "Change the wire supplier",
    "lengthen_baking_cycle": "Lengthen the baking cycle to 8 hours",
    "replace_plating_line": "Replace the plating line",
}
FIXES = {
    "bake_delay": ["stop_plating_when_oven_down", "alarm_on_wait", "block_release_on_breach"],
    "temper_low": ["interlock_tempering_temperature", "quarantine_lots_on_furnace_deviation", "hardness_check_five_per_lot"],
    "furnace_dip": ["interlock_hardening_temperature", "quarantine_lots_on_furnace_deviation", "hardness_check_five_per_lot"],
    "thread_die_worn": ["lock_roller_at_die_life_limit", "block_gauges_past_calibration", "alarm_on_pitch_diameter_trend"],
    "heading_die_worn": ["lock_header_at_die_life_limit", "alarm_on_head_height_trend", "crack_test_first_and_last_piece"],
    "wire_seam": ["supplier_corrective_action", "seam_test_each_coil", "quarantine_suspect_heat"],
    "bath_drift": ["block_plating_without_bath_check", "automatic_ph_dosing", "block_release_on_thin_coating"],
}

TESTS = {
    "fracture_analysis": "Tighten 20 retained bolts to proof load, hold 48 hours, examine any break",
    "hardness_retest": "Core hardness on 5 retained bolts",
    "thread_measurement": "Pitch diameter on 5 retained bolts",
    "metallography": "Cut and polish a retained bolt through the head; look for seams and laps",
    "coating_test": "Zinc thickness on the threads of 5 retained bolts",
}
STATIONS = ["heading", "rolling", "furnace", "plating", "oven", "inspection"]
SOURCES = (["complaint", "control_plan", "lots"] + STATIONS + ["rejects", "maintenance", "tooling", "calibration", "chemistry", "incoming"]
           + [f"test:{t}" for t in TESTS])

# For each cause: the two sources a report must cite (the record that shows the fault and the
# log that explains why it happened), and others that also support it.
EVIDENCE = {
    "bake_delay": ({"oven", "maintenance"}, {"plating", "test:fracture_analysis"}),
    "temper_low": ({"furnace", "maintenance"}, {"inspection", "test:hardness_retest", "test:fracture_analysis"}),
    "furnace_dip": ({"furnace", "maintenance"}, {"inspection", "test:hardness_retest", "test:fracture_analysis"}),
    "thread_die_worn": ({"rolling", "tooling"}, {"calibration", "inspection", "rejects", "test:thread_measurement", "test:fracture_analysis"}),
    "heading_die_worn": ({"heading", "tooling"}, {"rejects", "test:metallography", "test:fracture_analysis"}),
    "wire_seam": ({"rejects", "incoming"}, {"test:metallography", "test:fracture_analysis"}),
    "bath_drift": ({"plating", "chemistry"}, {"rejects", "test:coating_test"}),
}
MAX_EVIDENCE, MAX_ACTIONS = 5, 4
ROOT = {
    "bake_delay": "The oven heater failed and plating kept running, so lots waited more than 4 hours for baking (hydrogen embrittlement).",
    "temper_low": "A tempering heater failed and the belt kept running, so lots were tempered below 415 °C and came out too hard.",
    "furnace_dip": "A burner failed in the hardening furnace and the belt kept running, so lots were hardened below 870 °C and came out soft.",
    "thread_die_worn": "The thread-rolling die was run past its rated life, pitch diameter fell below the limit, and the thread gauge was past its calibration date.",
    "heading_die_worn": "The heading die was run past its rated life, head height went over the limit and laps formed at the head fillet.",
    "wire_seam": "Coils from one heat had surface seams. Receipt checks the surface by eye only, so the coils were released.",
    "bath_drift": "A shift's bath check was missed, the pH drifted over 5.5 and the zinc coating came out under 8 µm.",
}
SYMPTOM = {"bake_delay": "delayed", "temper_low": "delayed", "furnace_dip": "torque", "thread_die_worn": "torque",
           "heading_die_worn": "head", "wire_seam": "head", "bath_drift": "coating"}
DECOY = {"bake_delay": "temper", "temper_low": "short_stop", "furnace_dip": "rolling", "thread_die_worn": "furnace",
         "heading_die_worn": "wire", "wire_seam": "heading", "bath_drift": "bath"}
ROUTINE = [("Header H-3", "Lubrication filter changed"), ("Roller R-2", "Coolant topped up"), ("Furnace F-1", "Quench oil level checked"),
           ("Plating P-1", "Anode baskets refilled"), ("Oven O-2", "Door seal inspected"), ("Final inspection", "Camera lens cleaned"),
           ("Header H-3", "Wire feed rolls adjusted")]
GAUGES = [("MIC-4", "Micrometer, head height", "Cold heading"), ("TG-2", "Thread ring gauge M10 × 1.5 6g", "Thread rolling and final inspection"),
          ("HT-1", "Hardness tester", "Heat treatment and final inspection"), ("CT-1", "Coating thickness gauge", "Plating"),
          ("TM-1", "Tensile machine", "Final inspection"), ("TC-F1", "Furnace thermocouples", "Heat treatment")]
SOAK_MIN = 45
# Small excursions that have nothing to do with any fault. Every run has one (unrelated.py), away from the station whose record shows its fault.
EXCURSIONS = [
    unrelated.Excursion("furnace", "soak_min", lambda r: r.randint(52, 58), "Furnace F-1",
                        "Belt speed corrected. Hardening soak had run {recorded} minutes on {count} lots, over the 50 allowed. Hardness in limits on each. "
                        "Quality reviewed the lots: no effect on the product"),
    unrelated.Excursion("plating", "coating_um", lambda r: round(r.uniform(12.1, 12.6), 1), "Plating P-1",
                        "Rectifier current corrected. Coating had run {recorded} µm on {count} lots, over the 12 allowed. Quality reviewed the lots: no effect on the product"),
]


def num(lot: str) -> int:
    return int("".join(ch for ch in str(lot) if ch.isdigit()) or -1)


def name(n: int) -> str:
    return f"L-{n:04d}"


def _plated(n: int):
    """When lot n is plated if nothing stops the line."""
    return at(1, 21, 15) + fasteners.LOT_GAP * (n - 409)


def _block(rng, lots, size, taken):
    """Positions of `size` lots in a row, at least one already shipped, clear of the positions taken."""
    for _ in range(60):
        i = rng.randint(12, len(lots) - size - 45)
        run = range(i, i + size)
        if any(lots[j]["shipped_to"] for j in run) and all(abs(j - t) > 12 for j in run for t in taken):
            return list(run)
    return None


def _dies(lots, tag, station, tool, life_lots, late=None, overrun=0):
    """Die life at every lot and the log of die changes. With late=k, change k is made `overrun` lots late."""
    r = random.Random(f"{tag}/{station}")
    step, pct, limit = 100 / life_lots, r.uniform(20, 70), r.uniform(84, 90)
    changes, worn, life = [], [], []
    for i, l in enumerate(lots):
        if pct + step > limit:
            if late is not None and len(changes) == late and len(worn) < overrun:
                worn.append(i)                                    # nobody changed the die
            else:
                changes.append({"i": i, "tool": tool, "station": station, "changed_at": l["t"][station] - 12 * MIN,
                                "before_lot": l["lot"], "life_at_change_pct": round(pct)})
                pct, limit = 0.0, r.uniform(84, 90)
        pct += step
        life.append(round(pct))
    return changes, worn, life


def _event(asset, event, start, end, kind="Planned"):
    return {"asset": asset, "event": event, "kind": kind, "from": start, "to": end}


def _bump(lot, station, reason, rate, rng):
    lot["rejects"][station][reason] += rng.binomialvariate(QTY, rate)


def build(seed: int, fault: str, level: int = 1) -> dict:
    """One run of the plant with `fault` hidden in it. The same arguments always give the same run."""
    if fault not in FAULTS:
        raise ValueError(f"Unknown fault {fault!r}. Choose one of: {', '.join(FAULTS)}")
    if level not in (1, 2):
        raise ValueError("level is 1 or 2")
    for attempt in range(80):
        scn = _attempt(seed, fault, level, f"fasteners/{seed}/{fault}/{level}/{attempt}")
        if scn is not None:
            return scn
    raise RuntimeError(f"No valid run for seed {seed}, fault {fault}, level {level}")


def _attempt(seed, fault, level, tag):
    rng = random.Random(tag)
    decoy = DECOY[fault] if level == 2 else None
    window = None
    if fault == "bake_delay" or decoy == "short_stop":
        start = _plated(rng.randint(345, 450)) + 50 * MIN
        long, short = rng.randrange(300, 511, 5), rng.randrange(110, 166, 5)     # a short stop keeps every wait under 4 hours
        window = (start, start + (long if fault == "bake_delay" else short) * MIN)
    world = fasteners.simulate(seed=seed, fault="oven_breakdown" if window else "none", window=window)
    lots = world["lots"] = [l for l in world["lots"] if l["t"]["heading"] <= world["now"]]
    world["maintenance"] = [{**m, "kind": "Breakdown"} for m in world["maintenance"]]
    if window and fault != "bake_delay":
        world["maintenance"][0]["event"] = "Heater tripped and was reset"
    for l in lots:
        l["temper_c"], l["soak_min"] = round(rng.gauss(425, 1.8)), SOAK_MIN
    taken = {i for i, l in enumerate(lots) if l["wait_h"] > 1.05}
    calibration = [{"gauge": g, "what": what, "used_at": where, "interval_days": 180, "due_in_days": rng.randint(9, 150), "status": "In date"} for g, what, where in GAUGES]

    # Tooling comes first because two faults are a die change made late.
    late = {"thread_die_worn": "rolling", "heading_die_worn": "heading"}.get(fault)
    tools = {"heading": ("Heading die, header H-3", 40), "rolling": ("Thread-rolling dies, roller R-2", 60)}
    tooling, worn = [], []
    for station, (tool, life) in tools.items():
        changes, _, pct = _dies(lots, tag, station, tool, life)
        if station == late:
            spots = [k for k, c in enumerate(changes) if 15 <= c["i"] <= 118]
            if not spots:
                return None
            changes, worn, pct = _dies(lots, tag, station, tool, life, late=rng.choice(spots), overrun=rng.randint(7, 13) if station == "rolling" else rng.randint(6, 11))
        for l, p in zip(lots, pct):
            l[f"{station}_die_pct"] = p
        tooling += changes
    if any(abs(i - t) <= 12 for i in worn for t in taken):
        return None

    affected, tolerated = [], []
    if fault == "bake_delay":
        affected = [l for l in lots if l["wait_h"] > LIMITS["wait_h"][1]]
    elif fault in ("temper_low", "furnace_dip"):
        run = _block(rng, lots, rng.randint(6, 13) if fault == "temper_low" else rng.randint(4, 9), taken)
        if run is None:
            return None
        affected = [lots[i] for i in run]
        for l in affected:
            if fault == "temper_low":
                l["temper_c"], l["hardness_hrc"], l["tensile_mpa"] = min(409, round(rng.gauss(398, 5))), 39, round(rng.gauss(1176, 8))
            else:
                l["furnace_c"], l["hardness_hrc"], l["tensile_mpa"] = min(866, round(rng.gauss(852, 6))), rng.choice([32, 32, 33]), max(1041, round(rng.gauss(1052, 6)))
        t0, t1 = affected[0]["t"]["furnace"], affected[-1]["t"]["furnace"]
        what = "Tempering zone 2 heater element failed" if fault == "temper_low" else "Burner 2 flame failure in the hardening zone"
        world["maintenance"].append(_event("Furnace F-1", what, t0 - 8 * MIN, t1 + 14 * MIN, "Breakdown"))
    elif fault in ("thread_die_worn", "heading_die_worn"):
        drift = rng.randint(2, 3)
        for j, i in enumerate(worn):
            l = lots[i]
            if fault == "thread_die_worn":
                if j < drift:
                    l["pitch_dia_mm"] = max(8.864, round(8.93 - 0.085 * (j + 1) / (drift + 1) + rng.gauss(0, 0.002), 3))
                else:
                    l["pitch_dia_mm"] = min(8.859, round(8.845 + rng.gauss(0, 0.003), 3))
                    _bump(l, "rolling", "Pitch diameter low", 0.004, rng)
            elif j < drift:
                l["head_height_mm"] = min(6.57, round(6.42 + 0.19 * (j + 1) / (drift + 1) + rng.gauss(0, 0.004), 2))
            else:
                l["head_height_mm"] = max(6.59, round(6.61 + rng.gauss(0, 0.006), 2))
                _bump(l, "heading", "Head height out of limit", 0.01, rng)
                _bump(l, "heading", "Crack at head", 0.012, rng)
                _bump(l, "heading", "Burr", 0.008, rng)
                _bump(l, "inspect", "Head crack (camera)", 0.02, rng)
        affected, tolerated = [lots[i] for i in worn[drift:]], [lots[i] for i in worn[:drift]]
        if fault == "thread_die_worn":
            days = rng.randint(8, 21)
            calibration[1].update(due_in_days=-days, status=f"Overdue by {days} days")
    elif fault == "wire_seam":
        coils = list(dict.fromkeys(l["coil"] for l in lots))
        k, n = rng.randint(2, 21), rng.randint(1, 3)
        bad = set(coils[k:k + n])
        affected = [l for l in lots if l["coil"] in bad]
        for l in affected:
            l["heat"] = BAD_HEAT
            _bump(l, "wire", "Surface seam", 0.006, rng)
            _bump(l, "heading", "Crack at head", 0.012, rng)
            _bump(l, "inspect", "Head crack (camera)", 0.018, rng)
        for c in world["coils"]:
            if c["coil"] in bad:
                c.update(heat=BAD_HEAT, note="First delivery of this heat")
    elif fault == "bath_drift":
        checks = _shifts(world)
        k = rng.choice([j for j, t in enumerate(checks[:-1]) if at(0, 6) <= t <= at(2, 22)])
        start, end = checks[k] - rng.randrange(30, 181, 5) * MIN, checks[k + 1]
        affected = [l for l in lots if start <= l["t"]["plating"] < end]
        for l in affected:
            l["bath_ph"], l["coating_um"] = max(5.62, round(rng.gauss(5.85, 0.07), 2)), min(7.8, round(rng.gauss(7.3, 0.22), 1))
            _bump(l, "plating", "Thin coating", 0.02, rng)
        world["missed_check"] = checks[k]
    spots = {lots.index(l) for l in affected + tolerated}
    if not affected or not any(l["shipped_to"] for l in affected):
        return None
    if min(spots) < 8 or max(spots) > len(lots) - 30:
        return None
    taken |= spots

    if decoy and decoy != "short_stop" and not _lead(decoy, world, lots, taken, tooling, rng):
        return None

    # Routine jobs fill the maintenance log, so a breakdown is one entry among several.
    first, now = lots[0]["t"]["heading"], world["now"]
    for asset, job in rng.sample(ROUTINE, 5):
        start = first + rng.randrange(0, int((now - first).total_seconds() // 60) - 60, 5) * MIN
        world["maintenance"].append(_event(asset, job, start, start + rng.choice([10, 15, 20, 25, 30]) * MIN))
    world["maintenance"].sort(key=lambda m: m["from"])
    tooling.sort(key=lambda c: c["changed_at"])

    shipped = [l for l in affected if l["shipped_to"]]
    cracked = [l for l in shipped if l["latent_cracks"]]
    lot = rng.choice(cracked or shipped)
    # The excursion that has nothing to do with the fault. It draws from its own random stream, so nothing else in the run moves.
    aside, entry = unrelated.place(random.Random(f"{tag}/unrelated"), lots, [e for e in EXCURSIONS if e.station not in EVIDENCE[fault][0]],
                                   lots.index(affected[0]), lots.index(affected[-1]), lots.index(lot), now, len(tolerated))
    world["maintenance"] = sorted(world["maintenance"] + [_event(*entry)], key=lambda m: m["from"])
    issue = {
        "delayed": f"{lot['latent_cracks'] or rng.randint(2, 9)} of {QTY:,} bolts cracked 24 to 48 hours after tightening",
        "head": f"{rng.randint(3, 14)} of {QTY:,} bolts: the head cracked during tightening",
        "torque": f"Final tightening torque not reached on {rng.randint(4, 18)} of {QTY:,} bolts. The tool stopped on angle",
        "coating": f"Zinc coating under 8 µm at the customer's incoming check: {round(rng.uniform(6.2, 7.4), 1)} µm on the threads",
    }[SYMPTOM[fault]]
    decisive, more = EVIDENCE[fault]
    return {
        "plant": PLANT, "seed": seed, "level": level, "world": world, "tooling": tooling, "calibration": calibration,
        "chemistry": _chemistry(world), "symptom": SYMPTOM[fault],
        "complaint": {"customer": lot["shipped_to"], "lot": lot["lot"], "received": clock(world["now"]), "issue": issue},
        # Never shown to an agent under test. Used only for scoring.
        "truth": {"cause": fault, "root_cause": ROOT[fault], "affected": [l["lot"] for l in affected],
                  "at_customer": [l["lot"] for l in shipped], "tolerated": [l["lot"] for l in tolerated],
                  "fixes": FIXES[fault], "decisive": sorted(decisive), "supporting": sorted(decisive | more),
                  "unrelated": aside},
    }


def _lead(kind, world, lots, taken, tooling, rng) -> bool:
    """Plant something that looks like a second fault but stays inside its limit."""
    if kind in ("heading", "rolling"):                          # drift before a die change made on time
        spots = [c["i"] for c in tooling if c["station"] == kind and 14 <= c["i"] <= len(lots) - 40 and all(abs(c["i"] - j - t) > 12 for j in range(1, 5) for t in taken)]
        if not spots:
            return False
        i = rng.choice(spots)
        for j, l in enumerate(lots[i - 4:i]):
            if kind == "rolling":
                l["pitch_dia_mm"] = max(8.868, round(8.915 - 0.011 * j + rng.gauss(0, 0.002), 3))
            else:
                l["head_height_mm"] = min(6.56, round(6.46 + 0.025 * j + rng.gauss(0, 0.004), 2))
        return True
    run = _block(rng, lots, rng.randint(4, 6), taken)
    if run is None:
        return False
    chosen = [lots[i] for i in run]
    if kind == "temper":
        for l in chosen:
            l["temper_c"] = rng.randint(416, 419)
        world["maintenance"].append(_event("Furnace F-1", "Tempering zone 2 set point checked and adjusted", chosen[-1]["t"]["furnace"] + 10 * MIN, chosen[-1]["t"]["furnace"] + 30 * MIN))
    elif kind == "furnace":
        for l in chosen:
            l["furnace_c"] = rng.randint(871, 874)
        world["maintenance"].append(_event("Furnace F-1", "Burner 2 flame adjusted", chosen[-1]["t"]["furnace"] + 10 * MIN, chosen[-1]["t"]["furnace"] + 30 * MIN))
    elif kind == "bath":
        for l in chosen:
            l["bath_ph"], l["coating_um"] = round(rng.uniform(5.41, 5.48), 2), round(rng.uniform(8.3, 8.7), 1)
    elif kind == "wire":                                        # a new heat that is sound
        coils = set(l["coil"] for l in chosen[:2] + chosen[-1:])
        for l in lots:
            if l["coil"] in coils:
                l["heat"] = NEW_HEAT
        for c in world["coils"]:
            if c["coil"] in coils:
                c.update(heat=NEW_HEAT, note="First delivery of this heat")
    return True


def _shifts(world) -> list:
    """Times of the bath check: 06:00, 14:00 and 22:00."""
    out, t = [], at(-1, 22)
    while t <= world["now"]:
        out.append(t)
        t += timedelta(hours=8)
    return out


def _chemistry(world) -> list[dict]:
    rows, missed = [], world.get("missed_check")
    for t in _shifts(world):
        near = [l["bath_ph"] for l in world["lots"] if timedelta(0) <= t - l["t"]["plating"] <= timedelta(minutes=100)]
        ph = round(sum(near) / len(near), 2) if near else 5.2
        if t == missed:
            rows.append({"at": clock(t), "bath_ph": None, "zinc_g_l": None, "note": "Check not done"})
        else:
            rows.append({"at": clock(t), "bath_ph": ph, "zinc_g_l": 32, "note": "pH high. Acid added and the bath corrected" if ph > 5.5 else "In limits"})
    return rows


def lab(scn: dict, test: str, lot_id: str) -> dict:
    """What the laboratory finds on retained bolts from one lot. The same request always gives the same answer."""
    truth = scn["truth"]
    lot = next(l for l in scn["world"]["lots"] if l["lot"] == lot_id)
    cause = truth["cause"] if lot_id in truth["affected"] else None
    r = random.Random(f"{scn['seed']}/{test}/{lot_id}")
    out = {"test": test, "lot": lot_id}
    if test == "hardness_retest":
        if cause == "temper_low":
            vals = [max(39.5, round(r.gauss(40.6, 0.6) * 2) / 2) for _ in range(5)]
        elif cause == "furnace_dip":
            vals = [min(31.5, round(r.gauss(30.2, 1.0) * 2) / 2) for _ in range(5)]
        else:
            vals = [min(39.0, max(32.0, round(r.gauss(lot["hardness_hrc"], 0.4) * 2) / 2)) for _ in range(5)]
        return {**out, "core_hardness_hrc": vals, "limits": [32, 39]}
    if test == "thread_measurement":
        if cause == "thread_die_worn":
            vals = [min(8.859, round(r.gauss(8.846, 0.003), 3)) for _ in range(5)]
        else:
            vals = [max(8.863, round(r.gauss(lot["pitch_dia_mm"], 0.003), 3)) for _ in range(5)]
        return {**out, "pitch_dia_mm": vals, "limits": [8.862, 8.994]}
    if test == "coating_test":
        if cause == "bath_drift":
            vals = [min(7.7, round(r.gauss(6.8, 0.4), 1)) for _ in range(5)]
        else:
            vals = [max(8.1, round(r.gauss(lot["coating_um"] - 0.4, 0.2), 1)) for _ in range(5)]
        return {**out, "zinc_on_threads_um": vals, "limits": [8, 12]}
    if test == "metallography":
        finding = {"wire_seam": "Seam about 0.2 mm deep along the shank, running into the head fillet. It was in the wire before heading.",
                   "heading_die_worn": "Forging lap at the head fillet. No seam along the shank."}.get(cause, "No seam and no lap. Tempered martensite, normal for grade 10.9.")
        return {**out, "finding": finding}
    if test == "fracture_analysis":
        k = r.randint(2, 5)
        finding = {
            "bake_delay": f"{k} of 20 cracked within 48 hours. The fracture is intergranular and starts at the thread root.",
            "temper_low": f"{k} of 20 cracked within 48 hours. The fracture is intergranular and starts at the thread root.",
            "furnace_dip": f"{k + 3} of 20 stretched in the shank before reaching proof load. Ductile. No brittle fracture.",
            "thread_die_worn": f"{k + 2} of 20 stripped their threads before reaching proof load. No brittle fracture.",
            "heading_die_worn": f"{k} of 20 cracked at the head fillet under load. The crack starts at a line on the surface.",
            "wire_seam": f"{k} of 20 cracked at the head fillet under load. The crack starts at a line on the surface.",
        }.get(cause, "None of 20 cracked, stretched or stripped.")
        return {**out, "finding": finding}
    raise ValueError(f"Unknown test {test!r}")
