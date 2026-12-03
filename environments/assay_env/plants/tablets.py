"""The simulated tablet plant, with one fault hidden in it.

The plant makes metformin 500 mg film-coated tablets by wet granulation, three batches a
day: dispensing, granulation, drying, blending and lubrication, compression, film coating
and packing, then testing by quality control and release by quality assurance. build() runs
the plant for some weeks, hides one of eight faults in a run of batches, and stops the clock
when the problem comes to light: an out-of-specification result in the laboratory, or a
complaint from the market. A record exists only for a step that is finished by then.

Every fault breaks one validated range or rule, and the records carry the value it limits.
The affected batches are exactly the batches outside the limit. At level 2 the plant also
holds one innocent lead that stays inside its limit.

The specification and the validated ranges are made up for this plant. They are not a
pharmacopoeial monograph and not any company's process.
"""
from __future__ import annotations

import random
from datetime import timedelta

from sim.core import at, clock

PLANT, PRODUCT, QTY = "tablets", "metformin 500 mg film-coated tablets", 500_000
FIRST = 301                                  # number of the first batch
SHIFT = timedelta(hours=8)                   # a batch starts every shift
HOUR, MIN = timedelta(hours=1), timedelta(minutes=1)
# Hours after a batch starts when each step's record is complete.
DONE = {"dispensing": 1.5, "granulation": 3.0, "drying": 5.5, "blending": 8.0, "compression": 15.5, "coating": 22.0, "packing": 32.0, "qc": 70.0}
STATIONS = ["dispensing", "granulation", "drying", "blending", "compression", "coating", "qc"]
DEPOTS = ["Depot North", "Depot West", "Depot South"]

# The validated ranges and the specification. The scorer's tests and the reference solver both read these.
LIMITS = {
    "api_kg": (248.75, 251.25), "kneading_s": (180, 240), "lod_pct": (1.5, 2.5), "inlet_c": (55, 65), "blend_min": (15, 20), "lubrication_min": (3, 5),
    "blend_yield_pct": (98.0, 101.0), "main_force_kn": (18, 26), "avg_weight_mg": (592, 628), "hardness_n": (80, 140), "friability_pct": (None, 1.0),
    "punch_set_tablets_m": (None, 15.0), "weight_gain_pct": (2.0, 3.0), "sst_rsd_pct": (None, 2.0), "assay_pct": (95.0, 105.0), "cu_av": (None, 15.0),
    "dissolution_pct": (80, None),
}
PROCESS_LIMITS = [
    {"step": "dispensing", "rule": "Verify the balance with check weights before each day's use", "limits": {"api_kg": [248.75, 251.25]}},
    {"step": "granulation", "rule": "Knead for the validated time", "limits": {"kneading_s": [180, 240]}},
    {"step": "drying", "rule": "Dry to the validated loss on drying", "limits": {"lod_pct": [1.5, 2.5], "inlet_c": [55, 65]}},
    {"step": "blending", "rule": "Blend and lubricate for the validated times, then reconcile the yield", "limits": {"blend_min": [15, 20], "lubrication_min": [3, 5], "blend_yield_pct": [98.0, 101.0]}},
    {"step": "compression", "rule": "Return a punch set at 15 million tablets. Check weight, hardness and friability through the run",
     "limits": {"main_force_kn": [18, 26], "avg_weight_mg": [592, 628], "hardness_n": [80, 140], "friability_pct_max": 1.0, "punch_set_tablets_m_max": 15.0}},
    {"step": "coating", "rule": "Coat to the validated weight gain", "limits": {"weight_gain_pct": [2.0, 3.0]}},
    {"step": "qc", "rule": "Report results only from a run that met system suitability",
     "limits": {"sst_rsd_pct_max": 2.0, "assay_pct": [95.0, 105.0], "cu_av_max": 15.0, "dissolution_pct_min": 80}},
    {"step": "release", "rule": "Quality assurance releases a batch only when every result is within specification. Depots are supplied on Monday, Wednesday and Friday"},
]

CAUSES = {
    "over_granulation": "Granules kneaded far longer than validated, so they are dense and the tablets dissolve slowly",
    "over_lubrication": "Blend lubricated far longer than validated, so the tablets dissolve slowly",
    "high_hardness": "Tablets compressed too hard, so they dissolve slowly",
    "balance_drift": "Dispensing balance reading high, so less drug went into the batch than recorded",
    "short_blending": "Blend mixed for less than the validated time, so the drug is unevenly spread",
    "lab_error": "The laboratory's result is wrong: the instrument was faulty and the batch itself is sound",
    "over_drying": "Granules dried below the validated moisture, so the tablets cap and break",
    "worn_punches": "Punch set used past its life, so the tablets cap and break",
    "api_out_of_specification": "The drug substance lot was outside its specification",
    "cross_contamination": "Residue of another product was left by cleaning",
}
FAULTS = list(CAUSES)[:8]            # the last two causes are on the list but are never planted yet

ACTIONS = {
    "interlock_kneading_time": "Granulator stops at the validated maximum kneading time",
    "lock_out_faulty_equipment": "Take equipment or an instrument with a known fault out of use until it is repaired and released",
    "block_batch_on_parameter_excursion": "The batch record blocks the next step when a process value is outside its validated range",
    "lock_recipes_under_change_control": "Lock equipment recipes so they change only through change control",
    "verify_recipe_after_maintenance": "Check every recipe value against the master record after work on a control system",
    "interlock_compression_force": "Press stops when compression force leaves the validated range",
    "stop_press_on_ipc_failure": "Stop the press whenever an in-process check fails or rejects rise",
    "block_balance_without_daily_check": "Dispensing system refuses a balance that has no verification that day",
    "cross_check_api_weight": "Check each drug substance weight on a second balance",
    "block_batch_on_yield_out_of_range": "The batch cannot go to compression when the blend yield is outside its range",
    "test_blend_uniformity_after_recipe_change": "Test blend uniformity on the first batches after any recipe change",
    "stop_sequence_on_system_suitability_failure": "Chromatography software stops a run when system suitability fails",
    "review_system_suitability_before_reporting": "A second analyst checks system suitability before any result is reported",
    "verify_dryer_probes_on_schedule": "Check the dryer's temperature probes against a reference every week",
    "lock_press_at_punch_life_limit": "Press refuses a punch set that has reached its tablet limit",
    "inspect_punches_before_each_issue": "Inspect every punch set before it is issued to the press",
    "retrain_operators": "Retrain the operators",
    "retest_until_it_passes": "Repeat the test until a passing result is obtained",
    "widen_the_specification": "Widen the specification",
    "add_second_release_test": "Test every batch twice before release",
    "change_api_supplier": "Change the drug substance supplier",
    "sort_tablets_by_hand": "Sort all tablets by hand before packing",
    "reduce_batch_size": "Halve the batch size",
    "increase_lubricant": "Add more lubricant to the formula",
}
FIXES = {
    "over_granulation": ["interlock_kneading_time", "lock_out_faulty_equipment", "block_batch_on_parameter_excursion"],
    "over_lubrication": ["lock_recipes_under_change_control", "verify_recipe_after_maintenance", "block_batch_on_parameter_excursion"],
    "high_hardness": ["interlock_compression_force", "lock_out_faulty_equipment", "stop_press_on_ipc_failure"],
    "balance_drift": ["block_balance_without_daily_check", "cross_check_api_weight", "block_batch_on_yield_out_of_range"],
    "short_blending": ["lock_recipes_under_change_control", "verify_recipe_after_maintenance", "test_blend_uniformity_after_recipe_change"],
    "lab_error": ["stop_sequence_on_system_suitability_failure", "review_system_suitability_before_reporting", "lock_out_faulty_equipment"],
    "over_drying": ["verify_dryer_probes_on_schedule", "lock_out_faulty_equipment", "block_batch_on_parameter_excursion"],
    "worn_punches": ["lock_press_at_punch_life_limit", "inspect_punches_before_each_issue", "stop_press_on_ipc_failure"],
}

TESTS = {
    "dissolution_profile": "Percent dissolved at 10, 20, 30 and 45 minutes on retained tablets",
    "assay_retest": "Assay of three fresh preparations on a second instrument",
    "content_uniformity": "Drug content of 10 single tablets",
    "tablet_physical": "Hardness, friability and disintegration time of retained tablets",
    "punch_inspection": "Inspection of the punch set that compressed the batch",
}
SOURCES = (["notification", "process_limits", "batches"] + STATIONS + ["rejects", "equipment", "tooling", "calibration", "materials"]
           + [f"test:{t}" for t in TESTS])
MAX_EVIDENCE, MAX_ACTIONS = 5, 4

# For each cause: the two sources a report must cite (the record that shows the fault and the
# log that explains why it happened), and others that also support it.
EVIDENCE = {
    "over_granulation": ({"granulation", "equipment"}, {"qc", "test:dissolution_profile", "test:tablet_physical"}),
    "over_lubrication": ({"blending", "equipment"}, {"compression", "qc", "test:dissolution_profile", "test:tablet_physical"}),
    "high_hardness": ({"compression", "equipment"}, {"qc", "test:dissolution_profile", "test:tablet_physical"}),
    "balance_drift": ({"dispensing", "calibration"}, {"blending", "qc", "test:assay_retest"}),
    "short_blending": ({"blending", "equipment"}, {"qc", "test:content_uniformity", "test:assay_retest"}),
    "lab_error": ({"qc", "equipment"}, {"test:assay_retest"}),
    "over_drying": ({"drying", "equipment"}, {"compression", "rejects", "test:tablet_physical"}),
    "worn_punches": ({"compression", "tooling"}, {"rejects", "test:tablet_physical", "test:punch_inspection"}),
}
ROOT = {
    "over_granulation": "The granulator's timer card failed and kneading was timed by hand, far beyond the validated 240 seconds.",
    "over_lubrication": "After the blender's control panel was replaced, an old recipe was loaded and the lubrication step ran far beyond the validated 5 minutes.",
    "high_hardness": "The press's force control failed and it was run on a manual setting above the validated force, giving tablets harder than 140 N.",
    "balance_drift": "The dispensing balance read high and its daily verification was not done, so each batch received less drug substance than recorded.",
    "short_blending": "After the blender's control panel was replaced, an old recipe was loaded and blending ran for less than the validated 15 minutes.",
    "lab_error": "The chromatograph's pump seal was leaking. System suitability failed, and results were reported all the same.",
    "over_drying": "The dryer's product temperature probe read low, so granules were dried below the validated 1.5% loss on drying.",
    "worn_punches": "A punch set stayed on the press beyond its limit of 15 million tablets.",
}
SYMPTOM = {"over_granulation": "dissolution", "over_lubrication": "dissolution", "high_hardness": "dissolution", "balance_drift": "assay",
           "short_blending": "assay", "lab_error": "assay", "over_drying": "capping", "worn_punches": "capping"}
DECOY = {"over_granulation": "lubrication", "over_lubrication": "hardness", "high_hardness": "kneading", "balance_drift": "sst",
         "short_blending": "yield", "lab_error": "blend", "over_drying": "punch", "worn_punches": "lod"}
# The breakdown that explains each fault: (equipment, what the log says, the step it shows in).
BREAKDOWN = {
    "over_granulation": ("Granulator RMG-1", "Timer card fault. Kneading was timed by hand until the card was replaced", "granulation"),
    "over_lubrication": ("Blender BL-1", "Control panel replaced. Recipe reloaded from an old backup and corrected later", "blending"),
    "high_hardness": ("Tablet press TP-2", "Force control fault. Press run on a manual force setting until repaired", "compression"),
    "short_blending": ("Blender BL-1", "Control panel replaced. Recipe reloaded from an old backup and corrected later", "blending"),
    "lab_error": ("Chromatograph HPLC-03", "Pump seal leaking, flow unstable. Seal replaced", "qc"),
    "over_drying": ("Dryer FBD-1", "Product temperature probe reading low. Probe replaced", "drying"),
}
ROUTINE = [("Granulator RMG-1", "Impeller seal inspected"), ("Dryer FBD-1", "Filter bags changed"), ("Blender BL-1", "Bin gasket replaced"),
           ("Tablet press TP-2", "Turret lubricated"), ("Coater AC-1", "Spray guns cleaned and checked"), ("Chromatograph HPLC-03", "Lamp hours checked"),
           ("Blister line BP-1", "Sealing roller cleaned")]
INSTRUMENTS = [("BAL-02", "Platform balance, 600 kg", "Dispensing"), ("BAL-07", "Balance for in-process checks", "Compression"),
               ("HT-2", "Hardness tester", "Compression"), ("LOD-1", "Moisture analyser", "Drying"), ("HPLC-03", "Chromatograph", "Quality control"),
               ("DIS-2", "Dissolution apparatus", "Quality control")]
REJECTS = {"compression": {"Weight out of limit": 0.0006, "Capping": 0.0002, "Sticking or picking": 0.0002, "Black spot": 0.0001},
           "coating": {"Coating defect": 0.0008, "Broken": 0.0001}, "packing": {"Broken tablet": 0.0002, "Empty pocket": 0.0003, "Seal defect": 0.0002}}


def num(lot: str) -> int:
    return int("".join(ch for ch in str(lot) if ch.isdigit()) or -1)


def name(n: int) -> str:
    return f"B-{n:04d}"


def outside(value, limits) -> bool:
    lo, hi = limits
    return (lo is not None and value < lo) or (hi is not None and value > hi)


def _between(r, lo, hi, digits=1):
    return round(r.uniform(lo, hi), digits)


def _plant(seed: int, count: int) -> list[dict]:
    """Normal production: one batch a shift, every value inside its range."""
    r = random.Random(f"tablets/{seed}")
    batches, api, left = [], 461, r.randint(3, 9)
    for k in range(count):
        if left == 0:
            api, left = api + 1, r.randint(8, 10)
        left -= 1
        start = at(1, 6) + SHIFT * k
        b = {
            "lot": name(FIRST + k), "start": start, "t": {step: start + HOUR * hours for step, hours in DONE.items()},
            "api_lot": f"API-{api:04d}", "api_kg": round(r.gauss(250.0, 0.12), 2), "balance_check": "Done",
            "kneading_s": min(228, max(186, round(r.gauss(208, 7)))), "binder_kg": round(r.gauss(22.0, 0.08), 2),
            "inlet_c": min(64, max(56, round(r.gauss(60, 1.2)))), "drying_min": round(r.gauss(45, 3)), "lod_pct": min(2.35, max(1.68, round(r.gauss(2.0, 0.12), 2))),
            "blend_min": r.choice([17, 18, 18, 18, 19]), "lubrication_min": r.choice([4, 4, 4, 4, 3]), "blend_yield_pct": min(100.6, max(98.6, round(r.gauss(99.4, 0.3), 1))),
            "main_force_kn": min(24.0, max(19.5, round(r.gauss(22, 0.8), 1))), "avg_weight_mg": round(r.gauss(610, 2.5), 1), "hardness_n": min(126, max(94, round(r.gauss(110, 6)))),
            "friability_pct": min(0.38, max(0.08, round(r.gauss(0.22, 0.05), 2))), "weight_gain_pct": min(2.9, max(2.1, round(r.gauss(2.5, 0.1), 2))),
            "sst_rsd_pct": min(1.4, max(0.3, round(r.gauss(0.7, 0.2), 2))), "assay_pct": min(102.5, max(98.0, round(r.gauss(100.1, 0.8), 1))),
            "cu_av": min(7.5, max(2.5, round(r.gauss(4.5, 0.9), 1))), "dissolution_pct": min(99, max(87, round(r.gauss(93, 2.2)))),
            "rejects": {step: {reason: r.binomialvariate(QTY, rate) for reason, rate in reasons.items()} for step, reasons in REJECTS.items()},
        }
        b["t"]["qc"] += r.randrange(0, 181, 15) * MIN
        b["assay_true"] = b["assay_pct"]
        batches.append(b)
    return batches


def _punches(batches, tag, late=None, extra=0):
    """Which punch set made each batch and how many tablets it had made. With late=k, change k is made `extra` batches late."""
    r = random.Random(f"{tag}/punches")
    used, swap_at, number = r.uniform(2, 9), r.uniform(13.6, 14.9), r.randint(3, 9)
    changes, overrun = [], []
    for i, b in enumerate(batches):
        if used + 0.5 > swap_at:
            if late is not None and len(changes) == late and len(overrun) < extra:
                overrun.append(i)                                 # nobody returned the set
            else:
                changes.append({"i": i, "tool": f"Punch set PS-{number:02d}", "press": "TP-2", "returned_at": b["t"]["compression"] - 7 * HOUR,
                                "before_lot": b["lot"], "tablets_m": round(used, 1)})
                used, swap_at, number = 0.0, r.uniform(13.6, 14.9), number + 1
        used += 0.5
        b["punch_set"], b["punch_set_tablets_m"] = f"PS-{number:02d}", round(used, 1)
    return changes, overrun


def _dispatch(released):
    """Depots are supplied on Monday, Wednesday and Friday at 10:00."""
    day = released.replace(hour=10, minute=0, second=0, microsecond=0)
    while day < released or day.weekday() not in (0, 2, 4):
        day += timedelta(days=1)
    return day


def _status(batches, now) -> None:
    """Where each batch stands at `now`: in process, under test, on hold, released or distributed."""
    for b in batches:
        b["oos"] = [key for key in ("assay_pct", "cu_av", "dissolution_pct") if outside(b[key], LIMITS[key])]
        b["shipped_to"], released = None, b["t"]["qc"] + 6 * HOUR
        if b["t"]["packing"] > now:
            b["status"] = "In process"
        elif b["t"]["qc"] > now:
            b["status"] = "Under test"
        elif b["oos"]:
            b["status"] = "On hold: out of specification"
        elif released > now:
            b["status"] = "Awaiting release"
        elif _dispatch(released) > now:
            b["status"] = "Released, in warehouse"
        else:
            b["status"], b["shipped_to"], b["t"]["dispatch"] = "Distributed", DEPOTS[num(b["lot"]) % 3], _dispatch(released)


def _event(asset, event, start, end, kind="Planned"):
    return {"asset": asset, "event": event, "kind": kind, "from": start, "to": end}


def build(seed: int, fault: str, level: int = 1) -> dict:
    """One run of the plant with `fault` hidden in it. The same arguments always give the same run."""
    if fault not in FAULTS:
        raise ValueError(f"Unknown fault {fault!r}. Choose one of: {', '.join(FAULTS)}")
    if level not in (1, 2):
        raise ValueError("level is 1 or 2")
    for attempt in range(80):
        scn = _attempt(seed, fault, level, f"tablets/{seed}/{fault}/{level}/{attempt}")
        if scn is not None:
            return scn
    raise RuntimeError(f"No valid run for seed {seed}, fault {fault}, level {level}")


def _attempt(seed, fault, level, tag):
    rng = random.Random(tag)
    kind = SYMPTOM[fault]
    batches = _plant(seed, 120)
    changes, overrun = _punches(batches, tag)
    if fault == "worn_punches":
        spots = [k for k, c in enumerate(changes) if 8 <= c["i"] <= 60]
        if not spots:
            return None
        changes, overrun = _punches(batches, tag, late=rng.choice(spots), extra=rng.randint(5, 9))

    # Which batches the fault touches, and the batch that brings it to light.
    if fault == "worn_punches":
        block = [i for i in overrun if batches[i]["punch_set_tablets_m"] > LIMITS["punch_set_tablets_m"][1]]
        if len(block) < 3:
            return None
    elif kind == "capping":
        first = rng.randint(8, 60)
        block = list(range(first, first + rng.randint(3, 7)))
    else:
        found = rng.randint(20, 80)                               # the batch whose result is out of specification
        if fault == "lab_error":
            block = list(range(found - rng.randint(2, 6), found + 1))      # every batch tested while the instrument was faulty
        else:
            block = list(range(found - rng.randint(2, 7), found + rng.randint(1, 3) + 1))    # some were passed and sent out before one failed
    hit = [batches[i] for i in block]

    for b in hit:
        if kind == "dissolution":
            b["dissolution_pct"] = rng.randint(80, 85)
        elif kind == "assay":
            b["assay_pct"] = _between(rng, 95.1, 96.6)
        else:
            b["friability_pct"] = _between(rng, 0.55, 0.95, 2)
            b["rejects"]["compression"]["Capping"] += rng.binomialvariate(QTY, 0.004)
            b["rejects"]["packing"]["Broken tablet"] += rng.binomialvariate(QTY, 0.003)
        if fault == "over_granulation":
            b["kneading_s"] = rng.randint(330, 420)
        elif fault == "over_lubrication":
            b["lubrication_min"], b["hardness_n"] = rng.randint(11, 16), rng.randint(82, 95)
        elif fault == "high_hardness":
            b["hardness_n"], b["main_force_kn"] = rng.randint(152, 185), _between(rng, 29, 33)
        elif fault == "balance_drift":
            b["balance_check"], b["blend_yield_pct"], b["assay_true"] = "Not done", _between(rng, 96.4, 97.3), b["assay_pct"]
        elif fault == "short_blending":
            b["blend_min"], b["cu_av"], b["assay_pct"] = rng.randint(6, 9), _between(rng, 10.5, 14.8), _between(rng, 96.0, 104.0)
            b["assay_true"] = b["assay_pct"]
        elif fault == "lab_error":
            b["sst_rsd_pct"] = _between(rng, 2.4, 3.6, 2)             # assay_true keeps the sound value
        elif fault == "over_drying":
            b["lod_pct"], b["drying_min"] = _between(rng, 0.5, 0.9, 2), rng.randint(70, 95)
        elif fault == "worn_punches":
            b["rejects"]["compression"]["Sticking or picking"] += rng.binomialvariate(QTY, 0.002)

    equipment = []
    if fault in BREAKDOWN:
        asset, event, step = BREAKDOWN[fault]
        equipment.append(_event(asset, event, hit[0]["t"][step] - 3 * HOUR, hit[-1]["t"][step] + 40 * MIN, "Breakdown"))
    if level == 2:
        _lead(DECOY[fault], batches, block, changes, equipment, rng)

    # The clock stops when the problem comes to light.
    if kind == "capping":
        _status(batches, batches[-1]["start"])
        sent = [b for b in hit if b["shipped_to"]]
        if not sent:
            return None
        named = rng.choice(sent)
        now = named["t"]["dispatch"] + rng.randrange(72, 200, 4) * HOUR
        issue = f"Broken and capped tablets in blister packs: {rng.randint(9, 31)} of 200 packs checked"
        sender, sort = named["shipped_to"], "Market complaint"
    else:
        named = batches[found]
        now = named["t"]["qc"] + 2 * HOUR
        if kind == "dissolution":
            named["dissolution_pct"] = rng.randint(70, 78)
            issue = f"Dissolution {named['dissolution_pct']}% at 30 minutes at release testing (limit: not less than 80%)"
        else:
            named["assay_pct"] = _between(rng, 92.8, 94.8)
            if fault != "lab_error":
                named["assay_true"] = named["assay_pct"]
            issue = f"Assay {named['assay_pct']}% of label claim at release testing (limit: 95.0 to 105.0%)"
        sender, sort = "Quality control laboratory", "Out-of-specification result"
        if fault == "lab_error":
            equipment[0]["to"] = now - 20 * MIN
    batches = [b for b in batches if b["start"] <= now]
    _status(batches, now)
    if any(e["to"] > now for e in equipment) or hit[-1] not in batches:
        return None

    first_day = batches[0]["start"]
    for asset, job in rng.sample(ROUTINE, 5):
        start = first_day + rng.randrange(0, int((now - first_day).total_seconds() // 60) - 60, 5) * MIN
        equipment.append(_event(asset, job, start, start + rng.choice([15, 20, 30, 45]) * MIN))
    equipment.sort(key=lambda e: e["from"])

    calibration = [{"instrument": tag_, "what": what, "used_at": where, "calibrated_days_ago": 180 - due, "as_found": "Within tolerance", "due_in_days": due,
                    "status": "In date"} for tag_, what, where in INSTRUMENTS for due in [rng.randint(9, 150)]]
    if fault == "balance_drift":                                 # calibrated as soon as the last short batch had been dispensed
        ago = (now - hit[-1]["t"]["dispensing"]).days
        calibration[0].update(calibrated_days_ago=ago, as_found="Read 3.8% high at 250 kg. Out of tolerance. Adjusted", due_in_days=180 - ago)
    tooling = [{"tool": c["tool"], "press": c["press"], "returned_at": c["returned_at"], "before_lot": c["before_lot"], "tablets_m": c["tablets_m"],
                "inspection": "Tip wear beyond limit on several punches" if c["tablets_m"] > 15 else "Within limits"}
               for c in changes if c["returned_at"] <= now]
    lots = sorted({b["api_lot"] for b in batches})
    materials = [{"lot": lot, "material": "Metformin hydrochloride", "supplier": "Drug substance supplier S-11", "assay_pct": _between(rng, 99.2, 100.4),
                  "loss_on_drying_pct": _between(rng, 0.1, 0.3, 2), "result": "Released"} for lot in lots]

    decisive, more = EVIDENCE[fault]
    return {
        "plant": PLANT, "seed": seed, "level": level, "symptom": kind, "tooling": tooling, "calibration": calibration, "materials": materials,
        "world": {"now": now, "lots": batches, "maintenance": equipment},
        "complaint": {"kind": sort, "customer": sender, "lot": named["lot"], "received": clock(now), "issue": issue},
        # Never shown to an agent under test. Used only for scoring.
        "truth": {"cause": fault, "root_cause": ROOT[fault], "affected": [b["lot"] for b in hit], "at_customer": [b["lot"] for b in hit if b["shipped_to"]],
                  "tolerated": [], "fixes": FIXES[fault], "decisive": sorted(decisive), "supporting": sorted(decisive | more)},
    }


def _lead(kind, batches, block, changes, equipment, rng) -> None:
    """Plant something that looks like a second fault but stays inside its limit, on three batches made before the fault."""
    near = [batches[i] for i in range(block[0] - 8, block[0] - 5)]
    if kind == "punch":                                         # the batches a punch set made just before it was returned on time
        swaps = [c["i"] for c in changes if 3 <= c["i"] <= block[0] - 4]
        for b in batches[swaps[-1] - 3:swaps[-1]] if swaps else []:
            b["rejects"]["compression"]["Capping"] += rng.binomialvariate(QTY, 0.0006)
        return
    planned = None
    for b in near:
        if kind == "lubrication":
            b["lubrication_min"], planned = 5, ("Blender BL-1", "Timer checked and adjusted", "blending")
        elif kind == "hardness":
            b["hardness_n"], b["main_force_kn"], planned = rng.randint(133, 139), _between(rng, 24.8, 25.8), ("Tablet press TP-2", "Force control recalibrated", "compression")
        elif kind == "kneading":
            b["kneading_s"], planned = rng.randint(233, 240), ("Granulator RMG-1", "Timer card replaced", "granulation")
        elif kind == "sst":
            b["sst_rsd_pct"], planned = _between(rng, 1.6, 1.95, 2), ("Chromatograph HPLC-03", "Pump seal replaced", "qc")
        elif kind == "yield":
            b["blend_yield_pct"], planned = _between(rng, 98.0, 98.3), ("Dispensing booth", "Balance BAL-02 levelled and cleaned", "dispensing")
        elif kind == "blend":
            b["blend_min"] = 15
        elif kind == "lod":
            b["lod_pct"], planned = _between(rng, 1.5, 1.6, 2), ("Dryer FBD-1", "Product temperature probe replaced", "drying")
    if kind == "blend":                                         # a breakdown that broke no limit
        equipment.append(_event("Blender BL-1", "Drive overload tripped and was reset", near[0]["t"]["blending"] - 2 * HOUR, near[0]["t"]["blending"] - 90 * MIN, "Breakdown"))
    elif planned:
        asset, job, step = planned
        equipment.append(_event(asset, job, near[-1]["t"][step] + 20 * MIN, near[-1]["t"][step] + 50 * MIN))


def lab(scn: dict, test: str, lot_id: str) -> dict:
    """What the laboratory finds on retained samples of one batch. The same request always gives the same answer."""
    truth = scn["truth"]
    b = next(l for l in scn["world"]["lots"] if l["lot"] == lot_id)
    cause = truth["cause"] if lot_id in truth["affected"] else None
    r = random.Random(f"{scn['seed']}/{test}/{lot_id}")
    out = {"test": test, "batch": lot_id}
    if test == "dissolution_profile":
        slow = cause in ("over_granulation", "over_lubrication", "high_hardness")
        at30 = b["dissolution_pct"]
        curve = [round(at30 * 0.38), round(at30 * 0.71), at30, min(99, at30 + 12)] if slow else [round(at30 * 0.6), round(at30 * 0.89), at30, min(100, at30 + 5)]
        return {**out, "minutes": [10, 20, 30, 45], "dissolved_pct": curve, "limit": "not less than 80% at 30 minutes"}
    if test == "assay_retest":
        spread = 2.2 if cause == "short_blending" else 0.25
        return {**out, "instrument": "HPLC-01", "assay_pct": [round(r.gauss(b["assay_true"], spread), 1) for _ in range(3)], "limits": [95.0, 105.0]}
    if test == "content_uniformity":
        spread = r.uniform(5.2, 6.4) if cause == "short_blending" else r.uniform(1.2, 1.9)
        units = [round(r.gauss(b["assay_true"], spread), 1) for _ in range(10)]
        mean = sum(units) / 10
        sd = (sum((u - mean) ** 2 for u in units) / 9) ** 0.5
        return {**out, "units_pct": units, "acceptance_value": round(abs(min(101.5, max(98.5, mean)) - mean) + 2.4 * sd, 1), "limit": 15.0}
    if test == "tablet_physical":
        hard = [b["hardness_n"] + r.randint(-5, 5) for _ in range(5)]
        if cause in ("over_drying", "worn_punches"):
            return {**out, "hardness_n": hard, "friability_pct": _between(r, 1.1, 1.8, 2), "note": f"{r.randint(2, 5)} of 20 tablets capped in the friability drum",
                    "disintegration_min": r.randint(6, 9)}
        slow = cause in ("over_granulation", "over_lubrication", "high_hardness")
        return {**out, "hardness_n": hard, "friability_pct": b["friability_pct"], "note": "No capping", "disintegration_min": r.randint(17, 25) if slow else r.randint(6, 9)}
    if test == "punch_inspection":
        worn = cause == "worn_punches"
        return {**out, "punch_set": b["punch_set"], "finding": f"Tip wear and hooked edges on {r.randint(8, 14)} of 45 upper punches. The set is beyond its limit."
                if worn else "All 45 punch pairs within limits."}
    raise ValueError(f"Unknown test {test!r}")
