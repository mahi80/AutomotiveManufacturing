"""Virtual plant 3: a tablet plant.

Metformin 500 mg film-coated tablets by wet granulation, three batches a day: dispensing,
granulation, drying, blending and lubrication, compression, film coating and packing, then
release testing by quality control, release by quality assurance and supply to depots.

The hidden fault the twin shows: the granulator's timer card fails and operators time the
kneading by hand, far beyond the validated time. Dense granules dissolve slowly. Nothing in
the plant stops a batch, in-process checks pass, and the first sign is a dissolution result
out of specification three days later. By then earlier batches have passed and gone out.

run() makes the batches of normal production. simulate() adds the story and stops the clock
when the result comes in; snapshot() turns the records into everything the twin shows. The
environment for AI agents (environments/) builds on run() and hides other faults in it.

The specification and the validated ranges are made up for this plant. They are not a
pharmacopoeial monograph and not any company's process.
"""
from __future__ import annotations

import random
from datetime import timedelta

from . import core
from .core import at, clock

PLANT, NAME, PRODUCT, QTY = "tablets", "Virtual tablet plant", "Metformin 500 mg film-coated tablets", 500_000
FIRST = 301                                  # number of the first batch
SHIFT = timedelta(hours=8)                   # a batch starts every shift
HOUR, MIN = timedelta(hours=1), timedelta(minutes=1)
# Hours after a batch starts when each step's record is complete.
DONE = {"dispensing": 1.5, "granulation": 3.0, "drying": 5.5, "blending": 8.0, "compression": 15.5, "coating": 22.0, "packing": 32.0, "qc": 70.0}
STEPS = ["dispensing", "granulation", "drying", "blending", "compression", "coating", "qc"]     # the steps that write process or test values
RESULTS = ("assay_pct", "cu_av", "dissolution_pct")                                                 # what release testing reports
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
REJECTS = {"compression": {"Weight out of limit": 0.0006, "Capping": 0.0002, "Sticking or picking": 0.0002, "Black spot": 0.0001},
           "coating": {"Coating defect": 0.0008, "Broken": 0.0001}, "packing": {"Broken tablet": 0.0002, "Empty pocket": 0.0003, "Seal defect": 0.0002}}


def num(lot: str) -> int:
    return int("".join(ch for ch in str(lot) if ch.isdigit()) or -1)


def name(n: int) -> str:
    return f"B-{n:04d}"


def outside(value, limits) -> bool:
    lo, hi = limits
    return (lo is not None and value < lo) or (hi is not None and value > hi)


def between(r, lo, hi, digits=1):
    return round(r.uniform(lo, hi), digits)


def run(seed: int, count: int) -> list[dict]:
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


def punches(batches, tag, late=None, extra=0):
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


def dispatch_day(released):
    """Depots are supplied on Monday, Wednesday and Friday at 10:00."""
    day = released.replace(hour=10, minute=0, second=0, microsecond=0)
    while day < released or day.weekday() not in (0, 2, 4):
        day += timedelta(days=1)
    return day


def standing(b: dict, now) -> tuple:
    """Where a batch stands at `now`: (status, the depot it went to, when it was sent)."""
    released = b["t"]["qc"] + 6 * HOUR
    if b["t"]["packing"] > now:
        return "In process", None, None
    if b["t"]["qc"] > now:
        return "Under test", None, None
    if any(outside(b[key], LIMITS[key]) for key in RESULTS):
        return "On hold: out of specification", None, None
    if released > now:
        return "Awaiting release", None, None
    if dispatch_day(released) > now:
        return "Released, in warehouse", None, None
    return "Distributed", DEPOTS[num(b["lot"]) % 3], dispatch_day(released)


def status(batches, now) -> None:
    """Write each batch's standing at `now` into the batch."""
    for b in batches:
        b["oos"] = [key for key in RESULTS if outside(b[key], LIMITS[key])]
        b["status"], b["shipped_to"], sent = standing(b, now)
        if sent:
            b["t"]["dispatch"] = sent


def event(asset, what, start, end, kind="Planned"):
    return {"asset": asset, "event": what, "kind": kind, "from": start, "to": end}


# ---- The story the twin shows: the granulator's timer card fails and kneading is timed by hand ----

STORY = {"first": 351, "found": 358, "last": 361}        # kneaded by hand from B-0351 to B-0361; B-0358 fails its test
STORY_FIXES = ["interlock_kneading_time", "lock_out_faulty_equipment", "block_batch_on_parameter_excursion"]
ESCAPE_COST = {"Recall from depots": 600, "Batches held, tested again or destroyed": 2900, "Investigation and extra testing": 180}   # rupees, thousand
EXAMPLE_RUN = {   # a scripted example of what an agent might do; scored by core.score_run
    "cause": "over_granulation",
    "cited": ["notification", "qc", "granulation", "equipment", "lab_dissolution"],
    "actions": ["interlock_kneading_time", "block_batch_on_parameter_excursion"],
    "pulls": 9, "tests": 1,
}

STATIONS = [
    dict(id="dispensing", name="Dispensing", system="ERP · materials", value=0.9,
         facts=[("Balance", "BAL-02, 600 kg platform"), ("Drug substance", "250 kg a batch, ±0.5%"), ("Supplier", "Drug substance supplier S-11")],
         rule="Verify the balance with check weights before each day's use",
         fmea=dict(mode="Wrong weight of drug substance", effect="Tablets under or over strength", cause="Balance out of calibration, or a weighing error", control="Daily balance check and a second check of each weight", s=9, o=2, d=3)),
    dict(id="granulation", name="Wet granulation", system="MES · batch record", value=0.9,
         facts=[("Granulator", "RMG-1"), ("Kneading time", "180 to 240 seconds, validated"), ("Binder", "22 kg of solution a batch")],
         rule="Knead for the validated time",
         fmea=dict(mode="Granules kneaded too long", effect="Dense granules: tablets dissolve slowly", cause="End point timed by hand, or a wrong recipe", control="Recipe timer. Nothing stops a batch that ran over", s=8, o=2, d=7)),
    dict(id="drying", name="Fluid bed drying", system="MES · batch record", value=0.9,
         facts=[("Dryer", "FBD-1"), ("Inlet air", "55 to 65 °C"), ("Loss on drying", "1.5 to 2.5%")],
         rule="Dry to the validated loss on drying",
         fmea=dict(mode="Granules too dry or too wet", effect="Capping when too dry, sticking when too wet", cause="Temperature probe fault, or end point missed", control="Loss on drying checked on every batch", s=6, o=2, d=3)),
    dict(id="blending", name="Blending and lubrication", tag="Blending", system="MES · batch record", value=0.9,
         facts=[("Blender", "BL-1, bin blender"), ("Blend", "15 to 20 minutes"), ("Lubrication", "3 to 5 minutes"), ("Yield", "98.0 to 101.0%")],
         rule="Blend and lubricate for the validated times, then reconcile the yield",
         fmea=dict(mode="Blended or lubricated for the wrong time", effect="Uneven drug content, or slow dissolution", cause="Wrong recipe after work on the control system", control="Recipe timer and yield reconciliation", s=8, o=2, d=5)),
    dict(id="compression", name="Compression", system="MES · batch record", value=0.9,
         facts=[("Press", "TP-2, rotary"), ("Tablet weight", "592 to 628 mg"), ("Hardness", "80 to 140 N"), ("Punch set life", "15 million tablets")],
         rule="Return a punch set at 15 million tablets. Check weight, hardness and friability through the run",
         fmea=dict(mode="Weight, hardness or appearance out of limits", effect="Dose variation, slow dissolution, capping", cause="Force control fault, worn punches or poor granules", control="In-process checks every 30 minutes", s=7, o=3, d=3)),
    dict(id="coating", name="Film coating", system="MES · batch record", value=1.0,
         facts=[("Coater", "AC-1"), ("Weight gain", "2.0 to 3.0%")],
         rule="Coat to the validated weight gain",
         fmea=dict(mode="Thin or uneven film coat", effect="Appearance defects, taste not masked", cause="Spray rate or pan speed off", control="Weight gain checked on every batch", s=4, o=3, d=3)),
    dict(id="packing", name="Blister packing", system="MES · batch record", value=1.2,
         facts=[("Line", "BP-1, blister and carton"), ("Pack", "10 tablets a blister")],
         rule="Clear the line of the last batch before the next one starts",
         fmea=dict(mode="Wrong print or a tablet of another batch", effect="Recall", cause="Line clearance not done", control="Line clearance check and a camera on the print", s=9, o=1, d=3)),
    dict(id="qc", name="Quality control laboratory", tag="QC laboratory", system="LIMS · laboratory", value=0.0,
         facts=[("Assay", "95.0 to 105.0% of label claim"), ("Dissolution", "Not less than 80% in 30 minutes"), ("Results", "About three days after a batch starts")],
         rule="Report results only from a run that met system suitability",
         fmea=dict(mode="A failing batch passes, or a sound batch fails", effect="Unsafe product released, or a good batch held", cause="Instrument fault, or results reported without system suitability", control="System suitability before every run, second-analyst review", s=9, o=2, d=4)),
    dict(id="warehouse", name="Release and warehouse", tag="Warehouse", system="ERP · warehouse", value=0.0,
         facts=[("Release", "By quality assurance, after every result is in"), ("Depots", "North, West and South"), ("Supply days", "Monday, Wednesday, Friday")],
         rule="Send out a batch only after quality assurance has released it",
         fmea=dict(mode="Batch sent out before release", effect="Unreleased product in the market", cause="Wrong status on the pallet or in the system", control="System blocks picking of any batch not released", s=9, o=1, d=2)),
]
SPEC = {s["id"]: s for s in STATIONS}
COUNTED = ["blending", "compression", "coating", "packing"]          # steps where the twin counts losses


def simulate(seed: int = 7, fault: str = "over_granulation") -> dict:
    """Run the plant up to the moment the laboratory reports a failing result. fault is "over_granulation" or "none"."""
    if fault not in ("over_granulation", "none"):
        raise ValueError('fault is "over_granulation" or "none"')
    batches = run(seed, 120)
    changes, _ = punches(batches, f"tablets/{seed}")
    r = random.Random(f"tablets/{seed}/story")
    found, hit, equipment = batches[STORY["found"] - FIRST], [], []
    if fault == "over_granulation":
        hit = batches[STORY["first"] - FIRST:STORY["last"] - FIRST + 1]
        for b in hit:
            b["kneading_s"], b["dissolution_pct"] = r.randint(330, 420), r.randint(80, 85)
        found["dissolution_pct"] = 74
        equipment.append(event("Granulator RMG-1", "Timer card fault. Kneading was timed by hand until the card was replaced",
                               hit[0]["t"]["granulation"] - 3 * HOUR, hit[-1]["t"]["granulation"] + 40 * MIN, "Breakdown"))
    now = found["t"]["qc"] + 2 * HOUR
    batches = [b for b in batches if b["start"] <= now]
    status(batches, now)
    complaints = [{"kind": "Out-of-specification result", "customer": "Quality control laboratory", "lot": found["lot"], "received": now,
                   "issue": f"Dissolution {found['dissolution_pct']}% at 30 minutes at release testing (limit: not less than 80%)"}] if hit else []
    return {
        "plant": PLANT, "seed": seed, "fault": fault, "now": now, "lots": batches, "maintenance": equipment, "complaints": complaints,
        "tooling": [c for c in changes if c["returned_at"] <= now],
        # What the fault really was. The twin and the scorer know this; an AI agent under test does not.
        "truth": {"cause": "over_granulation" if hit else None, "affected": [b["lot"] for b in hit], "at_customer": [b["lot"] for b in hit if b["shipped_to"]],
                  "fixes": STORY_FIXES, "supporting": ["notification", "qc", "granulation", "equipment", "lab_dissolution"]},
    }


def records(world: dict, include_truth: bool = False) -> dict:
    """The plant's records as an agent would get them from the API. A step that is not finished has no record yet."""
    now = world["now"]
    step = lambda b, key, row: row if b["t"][key] <= now else None
    out = {
        "plant": PLANT, "seed": world["seed"], "now": clock(now),
        "batches": [{
            "batch": b["lot"], "started": clock(b["start"]), "drug_substance_lot": b["api_lot"], "status": b["status"],
            "dispensing": step(b, "dispensing", {"at": clock(b["t"]["dispensing"]), "api_kg": b["api_kg"], "balance": "BAL-02", "balance_check": b["balance_check"]}),
            "granulation": step(b, "granulation", {"at": clock(b["t"]["granulation"]), "equipment": "RMG-1", "kneading_s": b["kneading_s"]}),
            "drying": step(b, "drying", {"at": clock(b["t"]["drying"]), "inlet_c": b["inlet_c"], "lod_pct": b["lod_pct"]}),
            "blending": step(b, "blending", {"at": clock(b["t"]["blending"]), "blend_min": b["blend_min"], "lubrication_min": b["lubrication_min"], "blend_yield_pct": b["blend_yield_pct"]}),
            "compression": step(b, "compression", {"at": clock(b["t"]["compression"]), "press": "TP-2", "punch_set": b["punch_set"], "avg_weight_mg": b["avg_weight_mg"],
                                                    "hardness_n": b["hardness_n"], "friability_pct": b["friability_pct"]}),
            "coating": step(b, "coating", {"at": clock(b["t"]["coating"]), "weight_gain_pct": b["weight_gain_pct"]}),
            "qc": step(b, "qc", {"at": clock(b["t"]["qc"]), "assay_pct": b["assay_pct"], "cu_av": b["cu_av"], "dissolution_pct": b["dissolution_pct"],
                                 "result": "Out of specification" if b["oos"] else "Pass"}),
            "sent": {"to": b["shipped_to"], "at": clock(b["t"]["dispatch"])} if b["shipped_to"] else None,
            "rejects": {key: counts for key, counts in b["rejects"].items() if b["t"][key] <= now},
        } for b in world["lots"]],
        "equipment_log": [{**e, "from": clock(e["from"]), "to": clock(e["to"])} for e in world["maintenance"]],
        "notifications": [{**c, "batch": c["lot"], "received": clock(c["received"])} for c in world["complaints"]],
    }
    if include_truth:
        out["truth"] = world["truth"]
    return out


def rule_breaches(world: dict) -> list[dict]:
    """Check every batch against the validated kneading time, as the twin's deviation view does."""
    lo, hi = LIMITS["kneading_s"]
    return [{"batch": b["lot"], "granulated": clock(b["t"]["granulation"]), "kneading_s": b["kneading_s"]}
            for b in world["lots"] if b["t"]["granulation"] <= world["now"] and not lo <= b["kneading_s"] <= hi]


def snapshot(world: dict) -> dict:
    """Everything the twin shows, at three moments, worked out from the records."""
    lots, truth, now = world["lots"], world["truth"], world["now"]
    by_id = {b["lot"]: b for b in lots}
    affected = [by_id[i] for i in truth["affected"]]
    n_aff = len(affected)
    bad = by_id[world["complaints"][0]["lot"]]
    card = world["maintenance"][0]
    T = [at(15, 10), at(19, 2), now]
    sent = [b for b in affected if b["shipped_to"]]
    stored = [b for b in affected if b["status"] == "Released, in warehouse"]
    waiting = [b for b in affected if b["status"] in ("In process", "Under test", "Awaiting release")]
    missed = sent[-1:]                       # the example run overlooks the last batch that went out
    example = {**EXAMPLE_RUN, "held": [b["lot"] for b in affected if b not in missed]}
    score = core.score_run(truth, example)
    lo, hi = LIMITS["kneading_s"]
    knead = lambda group: f"{min(b['kneading_s'] for b in group)} to {max(b['kneading_s'] for b in group)}"

    def known(t):
        return [b for b in affected if b["t"]["granulation"] <= t]

    def latest(key, t, n=3):
        done = [b for b in lots if b["t"][key] <= t]
        return sorted(done, key=lambda b: b["t"][key])[-n:][::-1]

    def place(b):
        return {"Distributed": b["shipped_to"], "Released, in warehouse": "Our warehouse", "On hold: out of specification": "On hold, failed its test"}.get(b["status"], "Under test")

    def table(sid, m):
        t = T[m]
        if sid == "dispensing":
            return {"cols": ["Batch", "Time", "Drug substance, kg", "Balance check"], "rows": [[b["lot"], clock(b["t"][sid]), f"{b['api_kg']:.2f}", b["balance_check"]] for b in latest(sid, t)]}
        if sid == "granulation":
            cols = ["Batch", "Time", "Kneading, s", "Status"]
            if known(t):
                return {"cols": cols, "badCol": 2, "rows": [[b["lot"], clock(b["t"][sid]), str(b["kneading_s"]), "Over 240"] for b in known(t)]}
            return {"cols": cols, "rows": [[b["lot"], clock(b["t"][sid]), str(b["kneading_s"]), "OK"] for b in latest(sid, t)]}
        if sid == "drying":
            return {"cols": ["Batch", "Inlet air, °C", "Drying, min", "Loss on drying, %"], "rows": [[b["lot"], str(b["inlet_c"]), str(b["drying_min"]), f"{b['lod_pct']:.2f}"] for b in latest(sid, t)]}
        if sid == "blending":
            return {"cols": ["Batch", "Blend, min", "Lubrication, min", "Yield, %"], "rows": [[b["lot"], str(b["blend_min"]), str(b["lubrication_min"]), f"{b['blend_yield_pct']:.1f}"] for b in latest(sid, t)]}
        if sid == "compression":
            return {"cols": ["Batch", "Weight, mg", "Hardness, N", "Friability, %"], "rows": [[b["lot"], f"{b['avg_weight_mg']:.1f}", str(b["hardness_n"]), f"{b['friability_pct']:.2f}"] for b in latest(sid, t)]}
        if sid == "coating":
            return {"cols": ["Batch", "Time", "Weight gain, %", "Status"], "rows": [[b["lot"], clock(b["t"][sid]), f"{b['weight_gain_pct']:.2f}", "OK"] for b in latest(sid, t)]}
        if sid == "packing":
            return {"cols": ["Batch", "Packed", "Tablets rejected", "Status"], "rows": [[b["lot"], clock(b["t"][sid]), f"{sum(b['rejects']['packing'].values()):,}", "OK"] for b in latest(sid, t)]}
        if sid == "qc":
            rows = [[b["lot"], f"{b['assay_pct']:.1f}", str(b["dissolution_pct"]), "Out of specification" if b["dissolution_pct"] < 80 else "Pass"] for b in latest(sid, t, 4)]
            return {"cols": ["Batch", "Assay, %", "Dissolution, %", "Result"], "rows": rows, "bad": [[i, 2] for i, row in enumerate(rows) if row[3] != "Pass"]}
        cols = ["Batch", "Where", "Sent", "Tablets"]
        if m == 2:   # where the affected batches are
            rows = []
            for depot in DEPOTS:
                group = [b for b in sent if b["shipped_to"] == depot]
                if group:
                    rows.append([", ".join(core.runs([b["lot"] for b in group])), depot, clock(group[0]["t"]["dispatch"]), f"{QTY * len(group):,}"])
            for label, group in (("Our warehouse, released", stored), ("On hold, failed its test", [bad]), ("Under test", waiting)):
                if group:
                    rows.append([", ".join(core.runs([b["lot"] for b in group])), label, "Not sent", f"{QTY * len(group):,}"])
            return {"cols": cols, "rows": rows}
        gone = sorted((b for b in lots if b["t"]["qc"] + 6 * HOUR <= t), key=lambda b: b["t"]["qc"])[-3:][::-1]
        return {"cols": cols, "rows": [[b["lot"], standing(b, t)[1] or "Our warehouse", clock(standing(b, t)[2]) if standing(b, t)[2] else "Not sent", f"{QTY:,}"] for b in gone]}

    def trend(sid, m):
        t = T[m]
        series = {"dispensing": ("Drug substance weighed", "kg", "api_kg"), "drying": ("Loss on drying", "%", "lod_pct"), "blending": ("Blend yield", "%", "blend_yield_pct"),
                  "compression": ("Tablet hardness", "N", "hardness_n"), "coating": ("Coating weight gain", "%", "weight_gain_pct"), "qc": ("Dissolution at 30 minutes", "%", "dissolution_pct")}
        if sid == "granulation":
            if known(t):   # show the batches around the fault
                first = lots.index(affected[0])
                show = [b for b in lots[max(0, first - 4):lots.index(affected[-1]) + 4] if b["t"][sid] <= t]
            else:
                show = latest(sid, t, 14)[::-1]
            return core.trend("Kneading time", "seconds", [(b["lot"], b["kneading_s"], not lo <= b["kneading_s"] <= hi) for b in show], lo, hi)
        if sid not in series:
            return None
        title, unit, key = series[sid]
        return core.trend(title, unit, [(b["lot"], b[key], outside(b[key], LIMITS[key])) for b in latest(sid, t, 14)[::-1]], *LIMITS[key])

    def stats(sid, m):
        if sid not in COUNTED:
            return {"fpy": None, "scrap": None, "copq": 0, "pareto": []}
        units = []
        for b in lots:
            lost = {"Process loss": round(QTY * max(0.0, 100 - b["blend_yield_pct"]) / 100)} if sid == "blending" else b["rejects"][sid]
            units.append({"t": b["t"][sid], "qty": QTY, "rejects": lost, "scrap": sum(lost.values()), "value": SPEC[sid]["value"], "rework": 0})
        return core.window_stats(units, T[m])

    alert = {"tone": "bad", "text": f"Rule broken on {n_aff} batches: knead for the validated time, 180 to 240 seconds. The timer card failed on {clock(card['from'])} and kneading was timed by hand."}
    failed = {"tone": "bad", "text": f"Batch {bad['lot']} failed dissolution: {bad['dissolution_pct']}% at 30 minutes against a limit of not less than 80%. Assay passed."}
    stations = []
    for s in STATIONS:
        sid = s["id"]
        st = [stats(sid, m) for m in range(3)]
        hit = [sid == "granulation" and bool(known(T[m])) for m in range(3)]
        facts = [list(map(list, s["facts"])) for _ in range(3)]
        if sid == "granulation":
            facts[1].append(["Equipment log", f"Timer card failed {clock(card['from'])}. Not yet repaired"])
            facts[2].append(["Equipment log", f"Timer card failed {clock(card['from'])}, replaced {clock(card['to'])}"])
        stations.append({
            "id": sid, "name": s["name"], **({"tag": s["tag"]} if "tag" in s else {}), "system": s["system"], "facts": facts,   # tag: a short name for the label in the 3D scene
            "records": core.tri(lambda m: table(sid, m)),
            "alert": core.tri(lambda m: {**alert, "text": alert["text"].replace(f"on {n_aff} batches", f"on {len(known(T[m]))} batches")} if hit[m]
                              else failed if sid == "qc" and m == 2 else None),
            "fpy": [x["fpy"] for x in st], "scrap": [x["scrap"] for x in st], "copq": [x["copq"] for x in st],
            "paretos": [[{"title": "Where tablets were lost", "items": x["pareto"]}] for x in st],
            "trend": core.tri(lambda m: trend(sid, m)),
            "fmea": {**{k: v for k, v in s["fmea"].items() if k != "o"}, "o": [6 if h else s["fmea"]["o"] for h in hit]},
            "rule": s["rule"],
            "ruleState": core.tri(lambda m: {"level": ["ok", "warn", "bad"][m], "text": f"Rule broken on {len(known(T[m]))} batches"} if hit[m] else {"level": "ok", "text": "No batches outside the rule"}),
            "live": [None, {"level": "bad", "text": "Timer card failed"} if sid == "granulation" else None,
                     {"level": "bad", "text": "Failed result"} if sid == "qc" else None],
        })

    gran = next(s for s in stations if s["id"] == "granulation")
    rpn = [gran["fmea"]["s"] * o * gran["fmea"]["d"] for o in gran["fmea"]["o"]]
    copq_day = [sum(s["copq"][m] for s in stations) for m in range(3)]
    escape = sum(ESCAPE_COST.values())
    early = known(T[1])
    trace = [
        {"station": "dispensing", "when": clock(bad["t"]["dispensing"]), "note": f"Drug substance lot {bad['api_lot']}, {bad['api_kg']:.2f} kg, balance checked that day"},
        {"station": "granulation", "when": clock(bad["t"]["granulation"]), "note": f"Kneaded for {bad['kneading_s']} seconds. The validated range is 180 to 240", "flag": "bad"},
        {"station": "drying", "when": clock(bad["t"]["drying"]), "note": f"Loss on drying {bad['lod_pct']:.2f}%"},
        {"station": "blending", "when": clock(bad["t"]["blending"]), "note": f"Blend {bad['blend_min']} min, lubrication {bad['lubrication_min']} min, yield {bad['blend_yield_pct']:.1f}%"},
        {"station": "compression", "when": clock(bad["t"]["compression"]), "note": f"Hardness {bad['hardness_n']} N, in limits. No in-process check sees slow dissolution", "flag": "warn"},
        {"station": "coating", "when": clock(bad["t"]["coating"]), "note": f"Weight gain {bad['weight_gain_pct']:.2f}%"},
        {"station": "packing", "when": clock(bad["t"]["packing"]), "note": "Packed and put under quarantine until release"},
        {"station": "qc", "when": clock(bad["t"]["qc"]), "note": f"Dissolution {bad['dissolution_pct']}% at 30 minutes. The limit is not less than 80%"},
        {"station": "warehouse", "when": clock(now), "note": "On hold. Not released"},
    ]
    archive = {   # an older complaint kept as a second example; not part of this run
        "id": "MC-0931", "lot": "B-0127", "title": "Capped tablets in blisters",
        "detail": "From the archive. Depot West, four months ago: broken and capped tablets in blister packs.",
        "cause": "The dryer's temperature probe read low, so the granules were dried to 0.7% loss on drying. The validated range is 1.5 to 2.5%.",
        "stops": [
            {"station": "dispensing", "when": "4 months ago", "note": "Drug substance lot API-0438, balance checked that day"},
            {"station": "granulation", "when": "09:00", "note": "Kneaded for 212 seconds"},
            {"station": "drying", "when": "11:30", "note": "Loss on drying 0.7%. The validated range is 1.5 to 2.5%", "flag": "bad"},
            {"station": "blending", "when": "14:00", "note": "Blend 18 min, lubrication 4 min"},
            {"station": "compression", "when": "21:30", "note": "Friability 0.8%, inside the 1.0% limit, so the press kept running", "flag": "warn"},
            {"station": "coating", "when": "Next day 04:00", "note": "Weight gain 2.4%"},
            {"station": "packing", "when": "Next day 14:00", "note": "Packed. Broken tablets rejected at three times the usual rate"},
            {"station": "qc", "when": "3 days later", "note": "Assay and dissolution passed. Capping is not a release test"},
            {"station": "warehouse", "when": "5 days later", "note": "Released and sent to Depot West"},
        ],
    }
    held_text = f"Held {len(example['held'])}. " + (f"Batch {missed[0]['lot']}, at {missed[0]['shipped_to']}, was missed." if missed else "None missed.")
    steps = [
        {"station": "qc", "system": "Notification", "verdict": "clue", "chip": "Clue", "text": f"Batch {bad['lot']}: dissolution {bad['dissolution_pct']}% at 30 minutes. The limit is not less than 80%."},
        {"station": "qc", "system": "LIMS", "verdict": "clear", "chip": "Ruled out", "text": "System suitability passed and the analyst's work checks out. The laboratory is not the cause."},
        {"station": "dispensing", "system": "ERP", "verdict": "clear", "chip": "Ruled out", "text": f"Drug substance lot {bad['api_lot']} also went into batches that passed."},
        {"station": "compression", "system": "MES", "verdict": "clear", "chip": "Ruled out", "text": f"Hardness {bad['hardness_n']} N. The limits are 80 to 140."},
        {"station": "blending", "system": "MES", "verdict": "clear", "chip": "Ruled out", "text": f"Lubrication {bad['lubrication_min']} minutes. The validated range is 3 to 5."},
        {"station": "granulation", "system": "MES", "verdict": "found", "chip": "Found", "text": f"Kneaded for {bad['kneading_s']} seconds. The validated range is 180 to 240."},
        {"station": "granulation", "system": "Equipment log", "verdict": "confirm", "chip": "Confirmed", "text": f"Timer card failed {clock(card['from'])} and was replaced {clock(card['to'])}. Kneading was timed by hand in between."},
        {"station": "qc", "system": "Lab test ordered", "verdict": "confirm", "chip": "Confirmed", "text": "The dissolution profile is slow at every time point, as dense granules give. Cost ₹12,000, 1 day.", "keepTag": True},
        {"station": "warehouse", "system": "ERP", "verdict": "held", "chip": "Contained", "text": f"{n_aff} batches were kneaded by hand. {held_text}", "keepTag": True},
    ]
    return {
        "plant": PLANT, "name": NAME, "product": PRODUCT, "seed": world["seed"],
        "moments": [{"clock": clock(t).replace(" ", " · ", 2).replace("Day · ", "Day "), "name": name, "night": night}
                    for t, name, night in zip(T, ("A normal day", "Hidden fault", "Result out of specification"), (False, True, False))],
        "stations": stations,
        "yieldBands": [99, 98],
        "yieldWindow": "the last 24 hours",
        "live": [
            {"title": "A normal day", "tone": None, "text": "Three batches of tablets a day move from dispensing to the warehouse. Every step writes a record as it works. Tap a machine to read them, and drag to look around."},
            {"title": "A fault nobody sees", "tone": "bad", "text": f"The granulator's timer card failed on {clock(card['from'])}. Operators are timing the kneading by hand: {len(early)} batches so far, kneaded for {knead(early)} seconds against a validated 180 to 240. The batch record shows it, but nothing stops a batch. Dense granules dissolve slowly, and that shows only in the laboratory, three days later."},
            {"title": "The laboratory finds it", "tone": "bad", "text": f"Batch {bad['lot']} has failed dissolution: {bad['dissolution_pct']}% at 30 minutes against a limit of not less than 80%. It is one of {n_aff} batches kneaded by hand. {len(sent)} are already at depots, {len(stored)} are released and in the warehouse, and {len(waiting)} are still under test."},
        ],
        "yieldView": [
            {"notes": []},
            {"notes": [{"tone": "warn", "text": "Kneading too long rejects no tablets, so the fault does not appear in these numbers."}]},
            {"notes": [{"tone": "warn", "text": "Kneading too long rejected no tablets, so the fault never appeared in these numbers."},
                       {"tone": "bad", "text": f"External failure from this one escape: about ₹{escape / 100:.0f} lakh for the recall from depots, the batches held and the investigation (assumed costs). That is about {round(escape / max(1, copq_day[2]))} days of all the tablets lost in the plant."}]},
        ],
        "fmeaView": [
            {"notes": [{"tone": "warn", "text": f"Kneading too long already ranks first at {rpn[0]}. Nothing detects it before the laboratory does, three days later."}]},
            {"notes": [{"tone": "bad", "text": f"Kneading too long jumped from {rpn[0]} to {rpn[1]}. The batch records show the validated time exceeded on {len(early)} batches, so occurrence moved from {gran['fmea']['o'][0]} to {gran['fmea']['o'][1]}."}]},
            {"notes": [{"tone": "bad", "text": f"Kneading too long stays at {rpn[2]} until the corrective action is proven. Occurrence moved from {gran['fmea']['o'][0]} to {gran['fmea']['o'][2]} when the validated time was exceeded on {n_aff} batches."}]},
        ],
        "capaView": [
            {"title": "No broken rules, no open deviations", "notes": [], "table": None, "open": None},
            {"title": "Rule broken at granulation", "open": "granulation",
             "notes": [{"tone": "warn", "text": f"“Knead for the validated time” is broken on {len(early)} batches. Nobody has raised a deviation. The twin found it from the batch records."}],
             "table": {"title": "Batches kneaded by hand", "cols": ["Batch", "Granulated", "Kneading, s"], "rows": [[b["lot"], clock(b["t"]["granulation"]), str(b["kneading_s"])] for b in early], "badCol": 2}},
            {"title": "", "notes": [], "table": None, "open": None},
        ],
        "capa": {
            "id": "DEV-2026-044", "station": "granulation", "title": f"Kneading beyond the validated time on {n_aff} batches",
            "complaint": f"Quality control: batch {bad['lot']} failed dissolution, {bad['dissolution_pct']}% at 30 minutes against a limit of not less than 80%.",
            "steps": [
                {"name": "Containment", "status": "In progress", "text": f"{n_aff - len(missed)} of {n_aff} affected batches are held. " + (f"Batch {missed[0]['lot']} is at {missed[0]['shipped_to']}." if missed else "")},
                {"name": "Root cause", "status": "Done", "text": f"The granulator's timer card failed {clock(card['from'])} and was replaced {clock(card['to'])}. Kneading was timed by hand, for up to {max(b['kneading_s'] for b in affected)} seconds."},
                {"name": "Corrective action", "status": "Proposed", "text": "Granulator stops at the validated maximum kneading time. Equipment with a known fault is taken out of use until it is repaired. The batch record blocks the next step when a value is outside its range."},
                {"name": "Effectiveness check", "status": "Pending", "text": "Review kneading time and dissolution on the next 30 batches."},
                {"name": "Sign-off", "status": "Pending", "text": "Head of quality assurance."},
            ],
            "containment": {"cols": ["Batch", "Kneading", "Where", "Status"], "rows": [[b["lot"], f"{b['kneading_s']} s", place(b), "Not held" if b in missed else "Held"] for b in affected]},
        },
        "claims": [
            {"id": "OOS-2026-017", "lot": bad["lot"], "title": "Dissolution out of specification",
             "detail": f"Release testing. {bad['dissolution_pct']}% dissolved at 30 minutes. The limit is not less than 80%.",
             "cause": f"The granules were kneaded for {bad['kneading_s']} seconds. The validated range is 180 to 240.", "stops": trace},
            archive,
        ],
        "agent": {
            "intro": f"It chooses which records to pull and which test to order. The simulator knows the true cause and all {n_aff} affected batches, so it can score the run exactly.",
            "note": "This is a scripted example run. Real runs come from an AI agent calling the simulator.",
            "steps": steps,
            "score": [
                {"what": "Root cause", "note": "Granules kneaded beyond the validated time", "got": score["root"], "of": 40},
                {"what": "Evidence", "note": "Every cited record exists and supports the cause", "got": score["evidence"], "of": 15},
                {"what": "Containment", "note": f"Held {len(example['held'])} of {n_aff} affected batches. Missed {', '.join(score['missed'])} at a depot", "got": score["containment"], "of": 20},
                {"what": "Corrective action", "note": "Added a stop on kneading time and a block in the batch record, but left faulty equipment in use", "got": score["action"], "of": 15},
                {"what": "Efficiency", "note": f"{example['pulls']} record pulls, {example['tests']} lab test (₹12,000, 1 day)", "got": score["efficiency"], "of": 10},
            ],
        },
        "vision": None,
        "marks": [None, {"text": f"{len(early)} batches kneaded by hand", "held": None, "count": len(early)},
                  {"text": f"{len(stored)} suspect batches", "held": f"{len(stored)} batches held", "count": len(stored)}],   # they stand in the warehouse's hold area
    }


if __name__ == "__main__":
    w = simulate()
    snap = snapshot(w)
    print("Breaches:", [(b["batch"], b["kneading_s"]) for b in rule_breaches(w)])
    print("Notification:", w["complaints"][0]["lot"], w["complaints"][0]["issue"])
    print("Where:", {b["lot"]: b["status"] for b in w["lots"] if b["lot"] in w["truth"]["affected"]})
    print("Score:", [(r["what"], r["got"]) for r in snap["agent"]["score"]], sum(r["got"] for r in snap["agent"]["score"]))
    for s in snap["stations"]:
        print(f"{s['id']:12} fpy {s['fpy']} scrap {s['scrap']} copq {s['copq']} | {s['records'][1]['rows'][0]}")
    print(snap["live"][1]["text"])
    print(snap["live"][2]["text"])
