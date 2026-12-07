"""The simulated tablet plant, with one fault hidden in it.

The plant itself is the twin's simulator (twin/sim/sim/tablets.py): metformin 500 mg
film-coated tablets by wet granulation, three batches a day, with release testing, release
and supply to depots. build() takes a run of normal production, hides one of eleven faults
in a run of batches, and stops the clock when the problem comes to light: an
out-of-specification result in the laboratory, or a complaint from the market. A record
exists only for a step that is finished by then.

Ten faults break one validated range or rule, and the records carry the value it limits: the
affected batches are exactly the batches outside the limit. The eleventh is a drug substance
lot released outside its own specification, and the affected batches are the batches made
from that lot. At level 2 the plant also holds one innocent lead that stays inside its limit.

Each kind of notification has three or four causes. Three of the eleven faults (ADDED) were
added after the first task set was fixed. They draw nothing from the streams the first eight
use, so every run built before them is the same as it was, value for value.

Every run also holds one deviation that has nothing to do with the fault (unrelated.py): a
small excursion over a validated range on some batches, the batch in the notification among
them, which quality reviewed and closed before the notification came.

The specification and the validated ranges are made up for this plant. They are not a
pharmacopoeial monograph and not any company's process.
"""
from __future__ import annotations

import random

from sim import tablets as base
from sim.core import clock

from . import unrelated

# The plant is the twin's. The kit and the tests read these names here.
PLANT, QTY, FIRST, STATIONS = base.PLANT, base.QTY, base.FIRST, base.STEPS
HOUR, MIN = base.HOUR, base.MIN
num, name, outside = base.num, base.name, base.outside
# The twin's validated ranges, and three things this environment adds to them: a range for the binder, one for the press speed,
# and the specification a drug substance lot is released against.
LIMITS = {**base.LIMITS, "binder_kg": (21.5, 22.5), "press_rpm": (25, 35)}
API_SPEC = {"assay_pct": (98.5, 101.0), "loss_on_drying_pct": (None, 0.5)}
PRESS_RPM = [29, 30, 30, 30, 31]             # the turret speed a batch is run at when nothing is wrong


def _page() -> list[dict]:
    """The twin's page of rules and ranges with those three things written in."""
    rows = {row["step"]: {**row, **({"limits": dict(row["limits"])} if "limits" in row else {})} for row in base.PROCESS_LIMITS}
    rows["granulation"].update(rule="Add the validated quantity of binder and knead for the validated time",
                               limits={"binder_kg": list(LIMITS["binder_kg"]), **rows["granulation"]["limits"]})
    rows["compression"].update(rule="Run the press at the validated speed. " + rows["compression"]["rule"],
                               limits={"press_rpm": list(LIMITS["press_rpm"]), **rows["compression"]["limits"]})
    receipt = {"step": "materials", "rule": "Release a drug substance lot only when the supplier's results meet its specification",
               "limits": {"assay_pct": list(API_SPEC["assay_pct"]), "loss_on_drying_pct_max": API_SPEC["loss_on_drying_pct"][1]}}
    return [receipt, *rows.values()]


PROCESS_LIMITS = _page()
_plant, _punches, _status, _event, _between = base.run, base.punches, base.status, base.event, base.between
PRODUCT = "metformin 500 mg film-coated tablets"

CAUSES = {
    "over_granulation": "Granules kneaded far longer than validated, so they are dense and the tablets dissolve slowly",
    "over_lubrication": "Blend lubricated far longer than validated, so the tablets dissolve slowly",
    "high_hardness": "Tablets compressed too hard, so they dissolve slowly",
    "balance_drift": "Dispensing balance reading high, so less drug went into the batch than recorded",
    "short_blending": "Blend mixed for less than the validated time, so the drug is unevenly spread",
    "lab_error": "The laboratory's result is wrong: the instrument was faulty and the batch itself is sound",
    "over_drying": "Granules dried below the validated moisture, so the tablets cap and break",
    "worn_punches": "Punch set used past its life, so the tablets cap and break",
    "excess_binder": "Too much binder added at granulation, so the granules are dense and the tablets dissolve slowly",
    "press_speed_high": "Press run faster than validated, so the tablets cap and break",
    "api_out_of_specification": "The drug substance lot was outside its specification",
    "cross_contamination": "Residue of another product was left by cleaning",
}
FAULTS = list(CAUSES)[:11]           # the last cause is on the list but is never planted yet
ADDED = FAULTS[8:]                   # added after the first task set was fixed. The task list keeps that set as it was (tasks.py)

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
    "interlock_binder_quantity": "Granulator stops adding binder at the validated quantity",
    "interlock_press_speed": "Press stops when its speed leaves the validated range",
    "block_release_of_material_outside_specification": "The materials system refuses to release a drug substance lot whose results are outside its specification",
    "test_drug_substance_on_receipt": "Test every drug substance lot in the plant's own laboratory before it is released",
    "raise_supplier_complaint": "Raise a complaint and a corrective action request on the drug substance supplier",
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
    "excess_binder": ["interlock_binder_quantity", "lock_out_faulty_equipment", "block_batch_on_parameter_excursion"],
    "press_speed_high": ["interlock_press_speed", "lock_out_faulty_equipment", "stop_press_on_ipc_failure"],
    "api_out_of_specification": ["block_release_of_material_outside_specification", "test_drug_substance_on_receipt", "raise_supplier_complaint"],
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
    "excess_binder": ({"granulation", "equipment"}, {"qc", "test:dissolution_profile", "test:tablet_physical"}),
    "press_speed_high": ({"compression", "equipment"}, {"rejects", "test:tablet_physical"}),
    "api_out_of_specification": ({"materials", "qc"}, {"dispensing", "test:assay_retest"}),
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
    "excess_binder": "The granulator's binder flow meter failed and binder was dosed by pump time, well over the validated 22.5 kg, so the granules are dense and the tablets dissolve slowly.",
    "press_speed_high": "The press's speed controller failed and the turret ran well above the validated 35 revolutions a minute, so the tablets capped.",
    "api_out_of_specification": "A drug substance lot was released although the supplier's results for it were outside its specification, so every batch made from it is low in assay.",
}
SYMPTOM = {"over_granulation": "dissolution", "over_lubrication": "dissolution", "high_hardness": "dissolution", "balance_drift": "assay",
           "short_blending": "assay", "lab_error": "assay", "over_drying": "capping", "worn_punches": "capping",
           "excess_binder": "dissolution", "press_speed_high": "capping", "api_out_of_specification": "assay"}
DECOY = {"over_granulation": "lubrication", "over_lubrication": "hardness", "high_hardness": "kneading", "balance_drift": "sst",
         "short_blending": "yield", "lab_error": "blend", "over_drying": "punch", "worn_punches": "lod",
         "excess_binder": "kneading", "press_speed_high": "lod", "api_out_of_specification": "sst"}
# The breakdown that explains each fault: (equipment, what the log says, the step it shows in).
BREAKDOWN = {
    "over_granulation": ("Granulator RMG-1", "Timer card fault. Kneading was timed by hand until the card was replaced", "granulation"),
    "over_lubrication": ("Blender BL-1", "Control panel replaced. Recipe reloaded from an old backup and corrected later", "blending"),
    "high_hardness": ("Tablet press TP-2", "Force control fault. Press run on a manual force setting until repaired", "compression"),
    "short_blending": ("Blender BL-1", "Control panel replaced. Recipe reloaded from an old backup and corrected later", "blending"),
    "lab_error": ("Chromatograph HPLC-03", "Pump seal leaking, flow unstable. Seal replaced", "qc"),
    "over_drying": ("Dryer FBD-1", "Product temperature probe reading low. Probe replaced", "drying"),
    "excess_binder": ("Granulator RMG-1", "Binder flow meter fault. Binder was dosed by pump time until the meter was replaced", "granulation"),
    "press_speed_high": ("Tablet press TP-2", "Speed controller fault. The turret ran fast until the drive was reset", "compression"),
}
ROUTINE = [("Granulator RMG-1", "Impeller seal inspected"), ("Dryer FBD-1", "Filter bags changed"), ("Blender BL-1", "Bin gasket replaced"),
           ("Tablet press TP-2", "Turret lubricated"), ("Coater AC-1", "Spray guns cleaned and checked"), ("Chromatograph HPLC-03", "Lamp hours checked"),
           ("Blister line BP-1", "Sealing roller cleaned")]
# Small excursions that have nothing to do with any fault. Every run has one (unrelated.py), away from the step whose record shows its fault.
EXCURSIONS = [
    unrelated.Excursion("drying", "inlet_c", lambda r: r.randint(66, 68), "Dryer FBD-1",
                        "Steam valve serviced. Inlet air had run {recorded} °C on {count} batches, over the 65 validated. Loss on drying in range on each. "
                        "Quality reviewed the batches: no impact on the product"),
    unrelated.Excursion("coating", "weight_gain_pct", lambda r: round(r.uniform(3.1, 3.4), 2), "Coater AC-1",
                        "Spray rate reset. Coating weight gain had run {recorded}% on {count} batches, over the 3.0 validated. Quality reviewed the batches: no impact on the product"),
]
SLOW = ("over_granulation", "over_lubrication", "high_hardness", "excess_binder")       # the causes that make a tablet dissolve slowly
INSTRUMENTS = [("BAL-02", "Platform balance, 600 kg", "Dispensing"), ("BAL-07", "Balance for in-process checks", "Compression"),
               ("HT-2", "Hardness tester", "Compression"), ("LOD-1", "Moisture analyser", "Drying"), ("HPLC-03", "Chromatograph", "Quality control"),
               ("DIS-2", "Dissolution apparatus", "Quality control")]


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
    speeds = random.Random(f"{tag}/press_rpm")                  # a stream of its own: the press speed was added after the first eight faults
    for b in batches:
        b["press_rpm"] = speeds.choice(PRESS_RPM)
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
        elif fault == "api_out_of_specification":                         # every batch made from the drug substance lot that batch was made from
            block = [i for i, b in enumerate(batches) if b["api_lot"] == batches[found]["api_lot"]]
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
        elif fault == "excess_binder":
            b["binder_kg"] = _between(rng, 24.4, 25.8, 2)
        elif fault == "press_speed_high":
            b["press_rpm"] = rng.randint(42, 48)
        elif fault == "api_out_of_specification":
            b["assay_true"] = b["assay_pct"]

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
    # The excursion that has nothing to do with the fault. It draws from its own random stream, so nothing else in the run moves.
    aside, entry = unrelated.place(random.Random(f"{tag}/unrelated"), batches, [e for e in EXCURSIONS if e.station not in EVIDENCE[fault][0]],
                                   block[0], block[-1], batches.index(named), now)
    equipment = sorted(equipment + [_event(*entry)], key=lambda e: e["from"])
    tooling = [{"tool": c["tool"], "press": c["press"], "returned_at": c["returned_at"], "before_lot": c["before_lot"], "tablets_m": c["tablets_m"],
                "inspection": "Tip wear beyond limit on several punches" if c["tablets_m"] > 15 else "Within limits"}
               for c in changes if c["returned_at"] <= now]
    lots = sorted({b["api_lot"] for b in batches})
    materials = [{"lot": lot, "material": "Metformin hydrochloride", "supplier": "Drug substance supplier S-11", "assay_pct": _between(rng, 99.2, 100.4),
                  "loss_on_drying_pct": _between(rng, 0.1, 0.3, 2), "result": "Released"} for lot in lots]
    if fault == "api_out_of_specification":                      # the supplier's own results were outside the specification, and the lot was released all the same
        next(m for m in materials if m["lot"] == named["api_lot"]).update(assay_pct=_between(rng, 96.6, 97.4), loss_on_drying_pct=_between(rng, 1.2, 1.6, 2))

    decisive, more = EVIDENCE[fault]
    return {
        "plant": PLANT, "seed": seed, "level": level, "symptom": kind, "tooling": tooling, "calibration": calibration, "materials": materials,
        "world": {"now": now, "lots": batches, "maintenance": equipment},
        "complaint": {"kind": sort, "customer": sender, "lot": named["lot"], "received": clock(now), "issue": issue},
        # Never shown to an agent under test. Used only for scoring.
        "truth": {"cause": fault, "root_cause": ROOT[fault], "affected": [b["lot"] for b in hit], "at_customer": [b["lot"] for b in hit if b["shipped_to"]],
                  "tolerated": [], "fixes": FIXES[fault], "decisive": sorted(decisive), "supporting": sorted(decisive | more),
                  "unrelated": aside},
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
        slow = cause in SLOW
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
        if cause in ("over_drying", "worn_punches", "press_speed_high"):
            return {**out, "hardness_n": hard, "friability_pct": _between(r, 1.1, 1.8, 2), "note": f"{r.randint(2, 5)} of 20 tablets capped in the friability drum",
                    "disintegration_min": r.randint(6, 9)}
        return {**out, "hardness_n": hard, "friability_pct": b["friability_pct"], "note": "No capping", "disintegration_min": r.randint(17, 25) if cause in SLOW else r.randint(6, 9)}
    if test == "punch_inspection":
        worn = cause == "worn_punches"
        return {**out, "punch_set": b["punch_set"], "finding": f"Tip wear and hooked edges on {r.randint(8, 14)} of 45 upper punches. The set is beyond its limit."
                if worn else "All 45 punch pairs within limits."}
    raise ValueError(f"Unknown test {test!r}")
