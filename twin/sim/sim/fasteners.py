"""Virtual fastener plant: M10 bolts, grade 10.9.

simulate() runs the plant for four days and can hide one fault in it: the baking
oven's heater fails at night while plating keeps running. snapshot() turns the
records into what the twin shows at three moments. Because the simulator planted
the fault, it knows the true cause and every affected lot, so a run can be scored.
"""
from __future__ import annotations

import random
from datetime import timedelta

from . import core
from .core import at, clock, span, tri

PLANT, NAME, PRODUCT = "fasteners", "Virtual fastener plant", "M10 bolts, grade 10.9"
LOT_QTY = 5000
LOT_GAP = timedelta(minutes=35)
BAKE_LIMIT_H = 4.0                       # control-plan rule: start baking within 4 hours of plating
QUEUE_CAPACITY = 8                       # lots that fit in front of the oven before plating has to stop
ORDERS = ["Customer A"] * 4 + ["Customer C"] * 3 + ["Customer B"]   # who each lot is made for, repeating from lot 409
FAULT_FROM, FAULT_TO = at(1, 22, 10), at(2, 5, 40)
MOMENTS = [(at(1, 8, 15), "Normal shift", False), (at(2, 5, 30), "Hidden fault", True), (at(4, 10, 20), "Customer rejection", False)]
ESCAPE_COST = {"Sorting at two customers": 50, "Return freight": 40, "Replacement lots": 208, "Line-stoppage claim": 340}   # rupees, thousand

STATIONS = [
    dict(id="wire", name="Wire store", system="ERP · materials",
         facts=[("Supplier", "Wire mill S-02"), ("Steel", "Alloy steel for grade 10.9"), ("Certificate", "Mill certificate checked on receipt")],
         rule="Release a coil only with a checked mill certificate",
         fmea=dict(mode="Wrong steel grade", effect="Strength below grade 10.9", cause="Coil mix-up at receipt", control="Certificate check and spark test", s=9, o=1, d=3),
         rate=0.002, scrap_share=0.5, value=2.6, rework=0.4, reasons={"Surface seam": 58, "Rust": 27, "Wrong diameter": 15}),
    dict(id="heading", name="Cold heading", system="MES · production",
         facts=[("Machine", "Header H-3"), ("Rate", "180 parts a minute"), ("Head height limits", "6.22 to 6.58 mm")],
         rule="Change the die at 90% of rated life",
         fmea=dict(mode="Crack at the head", effect="Bolt head breaks in service", cause="Worn die or poor wire surface", control="Visual check and die-life counter", s=8, o=3, d=4),
         rate=0.011, scrap_share=0.65, value=3.0, rework=0.6, reasons={"Head height out of limit": 46, "Burr": 31, "Crack at head": 23}),
    dict(id="rolling", name="Thread rolling", system="MES · production",
         facts=[("Machine", "Roller R-2"), ("Thread", "M10 × 1.5, class 6g"), ("Pitch diameter limits", "8.862 to 8.994 mm")],
         rule="Gauge the thread on every lot",
         fmea=dict(mode="Pitch diameter below limit", effect="Thread strips under load", cause="Rolling die wear", control="Thread gauge on every lot", s=7, o=3, d=4),
         rate=0.009, scrap_share=0.55, value=3.4, rework=0.6, reasons={"Pitch diameter low": 52, "Thread lap": 30, "Damaged thread": 18}),
    dict(id="furnace", name="Heat treatment", system="MES · production",
         facts=[("Furnace", "F-1, quench and temper"), ("Hardening", "880 °C, 45 min soak"), ("Hardness limits", "32 to 39 HRC")],
         rule="Hold furnace temperature within ±10 °C",
         fmea=dict(mode="Hardness above limit", effect="Brittle bolt, higher embrittlement risk", cause="Tempering temperature low", control="Hardness test on every lot", s=8, o=2, d=3),
         rate=0.006, scrap_share=0.5, value=4.0, rework=1.2, reasons={"Hardness high": 44, "Hardness low": 38, "Distortion": 18}),
    dict(id="plating", name="Plating", system="MES · production",
         facts=[("Line", "P-1, zinc electroplating"), ("Bath pH limits", "5.0 to 5.5"), ("Coating limits", "8 to 12 µm")],
         rule="Check bath chemistry every shift",
         fmea=dict(mode="Coating too thin", effect="Early corrosion", cause="Bath chemistry drift", control="Thickness check on every lot", s=5, o=4, d=4),
         rate=0.018, scrap_share=0.25, value=4.8, rework=1.5, reasons={"Thin coating": 49, "Blister": 33, "Bare patch": 18}),
    dict(id="oven", name="Baking oven", system="MES · production",
         facts=[("Oven", "O-2, hydrogen relief baking"), ("Cycle", "200 °C for 4 hours"), ("Waiting area", f"Room for {QUEUE_CAPACITY} lots")],
         rule="Start baking within 4 hours of plating",
         fmea=dict(mode="Baking delayed or missed after plating", effect="Hydrogen embrittlement: delayed cracking at the customer", cause="Oven breakdown while plating keeps running", control="Operator log only. No release test can detect it", s=9, o=2, d=8),
         rate=0.0008, scrap_share=1.0, value=5.0, rework=0.0, reasons={"Handling damage": 100}),
    dict(id="inspect", name="Final inspection", system="QMS · quality",
         facts=[("Checks", "Hardness, tensile, thread gauge, camera"), ("Tensile limit", "1,040 MPa minimum"), ("Gauge calibration", "In date")],
         rule="Use gauges only inside their calibration date",
         fmea=dict(mode="Defect not detected", effect="A defective lot ships", cause="Gauge out of calibration or camera miss", control="Calibration schedule and camera checks", s=7, o=2, d=5),
         rate=0.024, scrap_share=0.5, value=5.2, rework=0.8, reasons={"Thread gauge fail": 41, "Head crack (camera)": 34, "Coating defect (camera)": 25}),
    dict(id="dispatch", name="Dispatch", system="ERP · shipments",
         facts=[("Customers", "A and B daily, C on Tuesday and Friday"), ("Lot size", "5,000 bolts")],
         rule="Scan every lot label at loading",
         fmea=dict(mode="Lots mixed at packing", effect="Traceability lost", cause="Labels applied by hand", control="Scan check at loading", s=6, o=2, d=4),
         rate=0.0, scrap_share=0.0, value=5.2, rework=0.0, reasons={}),
]
SPEC = {s["id"]: s for s in STATIONS}
STEPS = ["heading", "rolling", "furnace", "plating", "oven", "inspect"]


def simulate(seed: int = 7, fault: str = "oven_breakdown", first_lot: int = 330, last_lot: int = 520, window: tuple | None = None) -> dict:
    """Run the plant. fault is "oven_breakdown" or "none".

    window is (from, to) for the heater failure. Left out, it is the night the twin shows.
    """
    rng = random.Random(seed)
    broken = fault == "oven_breakdown"
    fault_from, fault_to = window or (FAULT_FROM, FAULT_TO)
    now = MOMENTS[2][0]
    lots, coils, queue, resume = [], {}, 0, None
    for n in range(first_lot, last_lot + 1):
        plated = at(1, 21, 15) + LOT_GAP * (n - 409)
        if resume is not None and plated < resume:
            plated, resume = resume, resume + LOT_GAP                 # plating had stopped; it restarts lot by lot
        bake = plated + timedelta(hours=1)
        if broken and fault_from <= bake < fault_to:
            if queue < QUEUE_CAPACITY:
                queue += 1                                            # nobody stopped plating
                bake = fault_to + timedelta(minutes=5)
            else:
                resume = resume or fault_to + LOT_GAP                 # waiting area full: plating stops until the repair
                plated, resume = resume, resume + LOT_GAP
                bake = plated + timedelta(hours=1)
        t = {"heading": plated - timedelta(minutes=235), "rolling": plated - timedelta(minutes=200), "furnace": plated - timedelta(minutes=150),
             "plating": plated, "oven": bake, "inspect": bake + timedelta(hours=4, minutes=25), "dispatch": None}
        t["wire"] = t["heading"]
        k = n // 6
        if k not in coils:
            coils[k] = {"coil": f"C-{150 + k}", "heat": "H-7729" if k % 3 == 0 else "H-7731", "received": t["heading"] - timedelta(hours=9, minutes=20)}
        wait_h = core.hours_between(plated, bake)
        lot = {
            "lot": f"L-{n:04d}", "order": ORDERS[(n - 409) % len(ORDERS)], "coil": coils[k]["coil"], "heat": coils[k]["heat"], "t": t,
            "head_height_mm": round(rng.gauss(6.42, 0.012), 2), "pitch_dia_mm": round(rng.gauss(8.93, 0.012), 3),
            "furnace_c": round(rng.gauss(880, 1.2)), "hardness_hrc": min(39, max(34, round(rng.gauss(37, 0.8)))),
            "coating_um": round(rng.gauss(9.6, 0.25), 1), "bath_ph": round(rng.gauss(5.2, 0.04), 2),
            "wait_h": round(wait_h, 2), "tensile_mpa": round(rng.gauss(1100, 9)),
            "rejects": {}, "scrap": {}, "shipped_to": None,
            # bolts that will crack a day or two after tightening; no release test can see them
            "latent_cracks": rng.binomialvariate(LOT_QTY, 0.0002 * (wait_h - BAKE_LIMIT_H)) if wait_h > BAKE_LIMIT_H else 0,
        }
        for s in STATIONS:
            found = rng.binomialvariate(LOT_QTY, s["rate"]) if s["rate"] else 0
            lot["rejects"][s["id"]] = core.split(rng, found, s["reasons"])
            lot["scrap"][s["id"]] = rng.binomialvariate(found, s["scrap_share"]) if found else 0
        lots.append(lot)

    # Each lot ships on its customer's next truck after final inspection.
    trucks, day = [], at(-2, 0)
    while day <= now:
        trucks += [(day + timedelta(hours=14), "Customer A"), (day + timedelta(hours=17, minutes=30), "Customer B")]
        if day.weekday() in (1, 4):
            trucks.append((day + timedelta(hours=9), "Customer C"))
        day += timedelta(days=1)
    for when, customer in sorted(trucks):
        for lot in lots:
            if when <= now and lot["order"] == customer and lot["t"]["dispatch"] is None and lot["t"]["inspect"] <= when:
                lot["t"]["dispatch"], lot["shipped_to"] = when, customer

    affected = [l for l in lots if l["wait_h"] > BAKE_LIMIT_H]
    complaints = []
    # Customer A works through a delivery last pallet first, so the newest lot is tightened first.
    at_a = [l for l in affected if l["shipped_to"] == "Customer A" and l["latent_cracks"]]
    if at_a:
        lot = at_a[-1]
        complaints.append({"customer": "Customer A", "lot": lot["lot"], "received": now, "cracked": lot["latent_cracks"], "qty": LOT_QTY,
                           "issue": f"{lot['latent_cracks']} of {LOT_QTY:,} bolts cracked 24 to 48 hours after tightening"})
    return {
        "plant": PLANT, "seed": seed, "fault": fault, "now": now, "lots": lots, "coils": list(coils.values()),
        "maintenance": [{"asset": "Oven O-2", "event": "Heater failed", "from": fault_from, "to": fault_to}] if broken else [],
        "complaints": complaints,
        # Never sent to an agent under test. Used only for scoring.
        "truth": {
            "cause": "bake_delay" if affected else None,
            "root_cause": "Baking delayed after plating: the oven heater failed and plating kept running, so lots waited more than 4 hours (hydrogen embrittlement)." if affected else None,
            "affected": [l["lot"] for l in affected],
            "at_customer": [l["lot"] for l in affected if l["shipped_to"]],
            "fixes": ["stop_plating_when_oven_down", "alarm_on_wait", "block_release_on_breach"],
            "supporting": ["complaint", "plating", "oven", "maintenance", "lab_fracture"],
        },
    }


def records(world: dict, include_truth: bool = False) -> dict:
    """The plant's records as an agent would get them from the API."""
    out = {
        "plant": PLANT, "seed": world["seed"], "now": clock(world["now"]),
        "lots": [{
            "lot": l["lot"], "order": l["order"], "coil": l["coil"], "heat": l["heat"],
            "heading": {"at": clock(l["t"]["heading"]), "machine": "H-3", "head_height_mm": l["head_height_mm"]},
            "rolling": {"at": clock(l["t"]["rolling"]), "machine": "R-2", "pitch_dia_mm": l["pitch_dia_mm"]},
            "furnace": {"at": clock(l["t"]["furnace"]), "temp_c": l["furnace_c"], "soak_min": 45, "hardness_hrc": l["hardness_hrc"]},
            "plating": {"at": clock(l["t"]["plating"]), "coating_um": l["coating_um"], "bath_ph": l["bath_ph"]},
            "oven": {"bake_start": clock(l["t"]["oven"]), "temp_c": 200, "hours": 4},
            "inspect": {"at": clock(l["t"]["inspect"]), "tensile_mpa": l["tensile_mpa"], "thread_gauge": "go", "result": "Pass"},
            "dispatch": {"to": l["shipped_to"], "at": clock(l["t"]["dispatch"])} if l["shipped_to"] else None,
            "rejects": l["rejects"],
        } for l in world["lots"] if l["t"]["heading"] <= world["now"]],
        "coils": [{**c, "received": clock(c["received"])} for c in world["coils"]],
        "maintenance": [{**m, "from": clock(m["from"]), "to": clock(m["to"])} for m in world["maintenance"]],
        "complaints": [{"customer": c["customer"], "lot": c["lot"], "received": clock(c["received"]), "issue": c["issue"]} for c in world["complaints"]],
    }
    if include_truth:
        out["truth"] = world["truth"]
    return out


def rule_breaches(world: dict) -> list[dict]:
    """Check every lot against the control-plan rule, as the twin's deviation view does."""
    return [{"lot": l["lot"], "plated": clock(l["t"]["plating"]), "bake_start": clock(l["t"]["oven"]), "wait_h": l["wait_h"]}
            for l in world["lots"] if l["wait_h"] > BAKE_LIMIT_H]


EXAMPLE_RUN = {   # a scripted example of what an agent might do; scored by core.score_run
    "cause": "bake_delay",
    "cited": ["complaint", "plating", "oven", "maintenance", "lab_fracture"],
    "actions": ["alarm_on_wait", "block_release_on_breach"],
    "pulls": 9, "tests": 1,
}


def snapshot(world: dict) -> dict:
    """Everything the twin shows, at three moments, worked out from the records."""
    lots, truth = world["lots"], world["truth"]
    by_id = {l["lot"]: l for l in lots}
    affected = [by_id[i] for i in truth["affected"]]
    n_aff = len(affected)
    complaint = world["complaints"][0]
    bad = by_id[complaint["lot"]]
    T = [m[0] for m in MOMENTS]
    in_store = [l["lot"] for l in affected if not l["shipped_to"]]
    missed = [l["lot"] for l in affected if l["shipped_to"] == "Customer B"]
    run = {**EXAMPLE_RUN, "held": [l["lot"] for l in affected if l["lot"] not in missed]}
    score = core.score_run(truth, run)
    fail_at, fixed_at = FAULT_FROM.strftime("%H:%M"), FAULT_TO.strftime("%H:%M")

    def waited(lot, t):
        """Hours between plating and baking, or so far if the lot is still waiting at t."""
        return core.hours_between(lot["t"]["plating"], min(lot["t"]["oven"], t))

    def known(t):
        return [l for l in affected if l["t"]["plating"] <= t and waited(l, t) > BAKE_LIMIT_H]

    def latest(key, t, n=3):
        done = [l for l in lots if l["t"][key] is not None and l["t"][key] <= t]
        return sorted(done, key=lambda l: l["t"][key])[-n:][::-1]

    def where(lot):
        if lot["lot"] == bad["lot"]:
            return "Customer A line (rejected)"
        return {"Customer A": "Customer A store", "Customer B": "Customer B", None: "Our store"}[lot["shipped_to"]]

    def table(sid, m):
        t = T[m]
        if sid == "wire":
            coils = sorted((c for c in world["coils"] if c["received"] <= t), key=lambda c: c["received"])[-3:][::-1]
            return {"cols": ["Coil", "Received", "Heat no.", "Status"], "rows": [[c["coil"], clock(c["received"]), c["heat"], "Released"] for c in coils]}
        if sid == "heading":
            return {"cols": ["Lot", "Time", "Head height, mm", "Status"], "rows": [[l["lot"], clock(l["t"]["heading"]), f"{l['head_height_mm']:.2f}", "OK"] for l in latest("heading", t)]}
        if sid == "rolling":
            return {"cols": ["Lot", "Time", "Pitch dia., mm", "Status"], "rows": [[l["lot"], clock(l["t"]["rolling"]), f"{l['pitch_dia_mm']:.3f}", "OK"] for l in latest("rolling", t)]}
        if sid == "furnace":
            return {"cols": ["Lot", "Furnace, °C", "Soak, min", "Hardness, HRC"], "rows": [[l["lot"], str(l["furnace_c"]), "45", str(l["hardness_hrc"])] for l in latest("furnace", t)]}
        if sid == "plating":
            return {"cols": ["Lot", "Plated at", "Coating, µm", "Status"], "rows": [[l["lot"], clock(l["t"]["plating"]), f"{l['coating_um']:.1f}", "OK"] for l in latest("plating", t)]}
        if sid == "oven":
            cols = ["Lot", "Plated", "Baking started", "Wait"]
            if known(t):
                return {"cols": cols, "badCol": 3, "rows": [[l["lot"], clock(l["t"]["plating"]), clock(l["t"]["oven"]) if l["t"]["oven"] <= t else "Waiting", span(waited(l, t))] for l in known(t)]}
            return {"cols": cols, "rows": [[l["lot"], clock(l["t"]["plating"]), clock(l["t"]["oven"]), span(l["wait_h"])] for l in latest("oven", t)]}
        if sid == "inspect":
            return {"cols": ["Lot", "Hardness, HRC", "Tensile, MPa", "Result"], "rows": [[l["lot"], str(l["hardness_hrc"]), f"{l['tensile_mpa']:,}", "Pass"] for l in latest("inspect", t)]}
        cols = ["Lot", "Sent to", "Shipped", "Qty"]
        if m == 2:   # where the affected lots went
            rows = []
            for customer in ("Customer A", "Customer B"):
                group = [l for l in affected if l["shipped_to"] == customer]
                if group:
                    rows.append([", ".join(core.runs([l["lot"] for l in group])), customer, clock(group[0]["t"]["dispatch"]), f"{LOT_QTY * len(group):,}"])
            if in_store:
                rows.append([", ".join(core.runs(in_store)), "In our store", "Not shipped", f"{LOT_QTY * len(in_store):,}"])
            return {"cols": cols, "rows": rows}
        return {"cols": cols, "rows": [[l["lot"], l["shipped_to"], clock(l["t"]["dispatch"]), f"{LOT_QTY:,}"] for l in latest("dispatch", t)]}

    def trend(sid, m):
        t = T[m]
        series = {"heading": ("Head height", "mm", "head_height_mm", 6.22, 6.58), "rolling": ("Pitch diameter", "mm", "pitch_dia_mm", 8.862, 8.994),
                  "furnace": ("Hardness", "HRC", "hardness_hrc", 32, 39), "plating": ("Coating thickness", "µm", "coating_um", 8, 12),
                  "inspect": ("Tensile strength", "MPa", "tensile_mpa", 1040, None)}
        if sid in series:
            title, unit, key, lo, hi = series[sid]
            pts = [(l["lot"], l[key], (lo is not None and l[key] < lo) or (hi is not None and l[key] > hi)) for l in latest(sid, t, 14)[::-1]]
            return core.trend(title, unit, pts, lo, hi)
        if sid != "oven":
            return None
        if known(t):   # show the lots around the fault
            first, last = lots.index(affected[0]), lots.index(affected[-1])
            show = [l for l in lots[max(0, first - 4):last + 4] if l["t"]["plating"] <= t]
        else:
            show = latest("oven", t, 14)[::-1]
        return core.trend("Wait between plating and baking", "hours", [(l["lot"], waited(l, t), waited(l, t) > BAKE_LIMIT_H) for l in show], None, BAKE_LIMIT_H)

    def stats(sid, m):
        units = [{"t": l["t"][sid], "qty": LOT_QTY, "rejects": l["rejects"][sid], "scrap": l["scrap"][sid], "value": SPEC[sid]["value"], "rework": SPEC[sid]["rework"]}
                 for l in lots if l["t"][sid] is not None]
        return core.window_stats(units, T[m])

    oven_alert = {"tone": "bad", "text": f"Rule broken on {n_aff} lots: start baking within 4 hours of plating. The heater failed at {fail_at} and plating kept running."}
    stations = []
    for s in STATIONS:
        sid = s["id"]
        st = [stats(sid, m) for m in range(3)]
        hit = [sid == "oven" and bool(known(T[m])) for m in range(3)]
        facts = [list(map(list, s["facts"])) for _ in range(3)]
        if sid == "oven":
            facts[1].append(["Maintenance log", f"Heater failed {clock(FAULT_FROM)}. Not yet repaired"])
            facts[2].append(["Maintenance log", f"Heater failed {clock(FAULT_FROM)}, repaired {clock(FAULT_TO)}"])
        stations.append({
            "id": sid, "name": s["name"], "system": s["system"], "facts": facts,
            "records": tri(lambda m: table(sid, m)),
            "alert": tri(lambda m: oven_alert if hit[m] else None),
            "fpy": [x["fpy"] for x in st], "scrap": [x["scrap"] for x in st], "copq": [x["copq"] for x in st],
            "paretos": [[{"title": "Top defects", "items": x["pareto"]}] for x in st],
            "trend": tri(lambda m: trend(sid, m)),
            "fmea": {**{k: v for k, v in s["fmea"].items() if k != "o"}, "o": [5 if h else s["fmea"]["o"] for h in hit]},
            "rule": s["rule"],
            "ruleState": tri(lambda m: {"level": ["ok", "warn", "bad"][m], "text": f"Rule broken on {n_aff} lots"} if hit[m] else {"level": "ok", "text": "No lots outside the rule"}),
            "live": [None, {"level": "bad", "text": "Heater failed"} if sid == "oven" else None, None],
        })

    oven = next(s for s in stations if s["id"] == "oven")
    rpn = [oven["fmea"]["s"] * o * oven["fmea"]["d"] for o in oven["fmea"]["o"]]
    copq_day = [sum(s["copq"][m] for s in stations) for m in range(3)]
    escape = sum(ESCAPE_COST.values())
    oldest, newest = affected[0], affected[-1]
    plating_ran = core.hours_between(FAULT_FROM, newest["t"]["plating"])
    lot_rows = [[l["lot"], clock(l["t"]["plating"]), span(waited(l, T[1]))] for l in affected]
    trace = [
        {"station": "wire", "when": clock(bad["t"]["heading"] - timedelta(minutes=25)), "note": f"Coil {bad['coil']}, heat {bad['heat']}, certificate checked"},
        {"station": "heading", "when": clock(bad["t"]["heading"]), "note": f"Header H-3, head height {bad['head_height_mm']:.2f} mm"},
        {"station": "rolling", "when": clock(bad["t"]["rolling"]), "note": f"Pitch diameter {bad['pitch_dia_mm']:.3f} mm"},
        {"station": "furnace", "when": clock(bad["t"]["furnace"]), "note": f"{bad['furnace_c']} °C, 45 min, hardness {bad['hardness_hrc']} HRC"},
        {"station": "plating", "when": clock(bad["t"]["plating"]), "note": f"Zinc {bad['coating_um']:.1f} µm, bath normal"},
        {"station": "oven", "when": clock(bad["t"]["oven"]), "note": f"Baking started {span(bad['wait_h'])} after plating. The limit is 4 hours", "flag": "bad"},
        {"station": "inspect", "when": clock(bad["t"]["inspect"]), "note": "Passed. No release test detects embrittlement", "flag": "warn"},
        {"station": "dispatch", "when": clock(bad["t"]["dispatch"]), "note": "Shipped to Customer A"},
    ]
    archive = {   # an older claim kept as a second example; not part of this run
        "id": "WC-1127", "lot": "L-0287", "title": "Thread stripped in the field",
        "detail": "From the archive. Customer B's end user: thread stripped during service at 310 machine hours, 7 months after build.",
        "cause": "The rolling die was at 96% of its life and the thread gauge was 12 days past calibration.",
        "stops": [
            {"station": "wire", "when": "7 months ago", "note": "Coil C-164, certificate checked"},
            {"station": "heading", "when": "08:20", "note": "Header H-3, head height 6.40 mm"},
            {"station": "rolling", "when": "08:55", "note": "Die at 96% of life. Pitch diameter 8.866 mm, limit 8.862", "flag": "bad"},
            {"station": "furnace", "when": "09:50", "note": "879 °C, 45 min, hardness 36 HRC"},
            {"station": "plating", "when": "11:30", "note": "Zinc 9.9 µm"},
            {"station": "oven", "when": "12:30", "note": "Baking started 1 hour after plating"},
            {"station": "inspect", "when": "16:55", "note": "Passed, but the thread gauge was 12 days past calibration", "flag": "bad"},
            {"station": "dispatch", "when": "Next day 17:30", "note": "Shipped to Customer B"},
        ],
    }
    held_text = f"Held {len(run['held'])}. " + (f"Lot {missed[0]}, sent to Customer B, was missed." if missed else "None missed.")
    steps = [
        {"station": "dispatch", "system": "Complaint", "verdict": "clue", "chip": "Clue", "text": f"Customer A: cracks appeared 24 to 48 hours after tightening. Delayed cracking."},
        {"station": "inspect", "system": "QMS", "verdict": "clear", "chip": "Ruled out", "text": f"Hardness {bad['hardness_hrc']} HRC, tensile {bad['tensile_mpa']:,} MPa. The lot passed at release."},
        {"station": "wire", "system": "ERP", "verdict": "clear", "chip": "Ruled out", "text": "Same supplier and heat number as lots with no complaints."},
        {"station": "furnace", "system": "MES", "verdict": "clear", "chip": "Ruled out", "text": f"{bad['furnace_c']} °C, 45 min soak. Normal."},
        {"station": "plating", "system": "MES", "verdict": "clue", "chip": "Clue", "text": f"Bath chemistry normal. Plating finished at {bad['t']['plating']:%H:%M}."},
        {"station": "oven", "system": "MES", "verdict": "found", "chip": "Found", "text": f"Baking started at {bad['t']['oven']:%H:%M}, {span(bad['wait_h'])} after plating. The limit is 4 hours."},
        {"station": "oven", "system": "Maintenance log", "verdict": "confirm", "chip": "Confirmed", "text": f"Heater failed at {fail_at} and was repaired at {fixed_at}."},
        {"station": "inspect", "system": "Lab test ordered", "verdict": "confirm", "chip": "Confirmed", "text": "Fracture is intergranular: hydrogen embrittlement. Cost ₹18,000, 1 day.", "keepTag": True},
        {"station": "dispatch", "system": "ERP", "verdict": "held", "chip": "Contained", "text": f"{n_aff} lots waited over 4 hours. {held_text}", "keepTag": True},
    ]
    return {
        "plant": PLANT, "name": NAME, "product": PRODUCT, "seed": world["seed"],
        "moments": [{"clock": clock(t).replace(" ", " · ", 2).replace("Day · ", "Day "), "name": name, "night": night} for t, name, night in MOMENTS],
        "stations": stations,
        "yieldBands": [99, 98],
        "yieldWindow": "the last 24 hours",
        "live": [
            {"title": "A normal shift", "tone": None, "text": "M10 bolts move from wire to dispatch. Every machine writes records as it works. Tap a machine to read them, and drag to look around."},
            {"title": "A fault nobody sees", "tone": "bad", "text": f"The baking oven's heater failed at {fail_at}. Plating ran for another {span(plating_ran)}, until the waiting area was full. {n_aff} plated lots are waiting, the oldest for {span(waited(oldest, T[1]))}. The limit is 4 hours. Every release test will still pass, so the lots will ship."},
            {"title": "The customer finds it", "tone": "bad", "text": f"Customer A has rejected lot {bad['lot']}: {complaint['cracked']} of {LOT_QTY:,} bolts cracked a day or two after tightening. They want containment within 24 hours."},
        ],
        "yieldView": [
            {"notes": []},
            {"notes": [{"tone": "warn", "text": f"The baking oven shows {oven['fpy'][1]}%. Delayed baking leaves nothing to see, so the fault does not appear in these numbers."}]},
            {"notes": [{"tone": "warn", "text": f"The baking oven shows {oven['fpy'][2]}%. Delayed baking leaves nothing to see, so the fault never appeared in these numbers."},
                       {"tone": "bad", "text": f"External failure from this one escape: about ₹{escape / 100:.1f} lakh for sorting, returns, replacement lots and a line-stoppage claim (assumed costs). That is about {round(escape / copq_day[2])} days of all internal scrap and rework."}]},
        ],
        "fmeaView": [
            {"notes": [{"tone": "warn", "text": f"Delayed baking already ranks first at {rpn[0]}. Its severity is high and no release test can detect it."}]},
            {"notes": [{"tone": "bad", "text": f"Delayed baking jumped from {rpn[0]} to {rpn[1]}. The records show the 4-hour rule broken on {n_aff} lots, so occurrence moved from {oven['fmea']['o'][0]} to {oven['fmea']['o'][1]}."}]},
            {"notes": [{"tone": "bad", "text": f"Delayed baking stays at {rpn[2]} until the corrective action is proven. Occurrence moved from {oven['fmea']['o'][0]} to {oven['fmea']['o'][2]} when the rule was broken on {n_aff} lots."}]},
        ],
        "capaView": [
            {"title": "No broken rules, no open actions", "notes": [], "table": None, "open": None},
            {"title": "Rule broken at the baking oven", "open": "oven",
             "notes": [{"tone": "warn", "text": f"“Start baking within 4 hours of plating” is broken on {n_aff} lots. Nobody has raised a deviation. The twin found it from the plating and oven records."}],
             "table": {"title": "Lots waiting for the oven", "cols": ["Lot", "Plated", "Waited so far"], "rows": lot_rows, "badCol": 2}},
            {"title": "", "notes": [], "table": None, "open": None},
        ],
        "capa": {
            "id": "CAPA-2026-031", "station": "oven", "title": f"Baking delayed after plating on {n_aff} lots",
            "complaint": f"Customer A rejected lot {bad['lot']}: {complaint['cracked']} of {LOT_QTY:,} bolts cracked a day or two after tightening.",
            "steps": [
                {"name": "Containment", "status": "In progress", "text": f"{n_aff - len(missed)} of {n_aff} affected lots are held. " + (f"Lot {missed[0]} is at Customer B." if missed else "")},
                {"name": "Root cause", "status": "Done", "text": f"Oven heater failed from {fail_at} to {fixed_at}. Plating kept running, so lots waited up to {span(oldest['wait_h'])}."},
                {"name": "Corrective action", "status": "Proposed", "text": "Stop plating automatically when the oven is down. Alarm when any lot has waited 2 hours. Block release of any lot that waited over 4 hours."},
                {"name": "Effectiveness check", "status": "Pending", "text": "Review every bake wait for 30 days."},
                {"name": "Sign-off", "status": "Pending", "text": "Quality head."},
            ],
            "containment": {"cols": ["Lot", "Wait", "Where", "Status"], "rows": [[l["lot"], span(l["wait_h"]), where(l), "Not held" if l["lot"] in missed else "Held"] for l in affected]},
        },
        "claims": [
            {"id": "WC-1182", "lot": bad["lot"], "title": "Cracked after tightening",
             "detail": f"Customer A line. {complaint['cracked']} of {LOT_QTY:,} bolts cracked 24 to 48 hours after tightening.",
             "cause": f"The lot waited {span(bad['wait_h'])} between plating and baking. The limit is 4 hours.", "stops": trace},
            archive,
        ],
        "agent": {
            "intro": f"It chooses which records to pull and which test to order. The simulator knows the true cause and all {n_aff} affected lots, so it can score the run exactly.",
            "note": "This is a scripted example run. Real runs come from an AI agent calling the simulator.",
            "steps": steps,
            "score": [
                {"what": "Root cause", "note": "Baking delayed after plating", "got": score["root"], "of": 40},
                {"what": "Evidence", "note": "Every cited record exists and supports the cause", "got": score["evidence"], "of": 15},
                {"what": "Containment", "note": f"Held {len(run['held'])} of {n_aff} affected lots. Missed {', '.join(score['missed'])} at Customer B", "got": score["containment"], "of": 20},
                {"what": "Corrective action", "note": "Added an alarm and a release block, but no stop on plating when the oven is down", "got": score["action"], "of": 15},
                {"what": "Efficiency", "note": f"{run['pulls']} record pulls, {run['tests']} lab test (₹18,000, 1 day)", "got": score["efficiency"], "of": 10},
            ],
        },
        "vision": {"station": "inspect", "part": "bolt", "samples": [
            {"lot": bad["lot"], "defect": "Thread damage", "conf": 0.93, "zone": "thread"}, {"lot": bad["lot"], "defect": "No defect", "conf": 0.98, "zone": "none"},
            {"lot": newest["lot"], "defect": "Head crack", "conf": 0.88, "zone": "head"}, {"lot": newest["lot"], "defect": "No defect", "conf": 0.97, "zone": "none"},
            {"lot": oldest["lot"], "defect": "Bare patch", "conf": 0.81, "zone": "shank"}, {"lot": oldest["lot"], "defect": "No defect", "conf": 0.99, "zone": "none"},
        ]},
        "marks": [None, {"text": f"{n_aff} lots waiting for the oven", "held": None, "count": n_aff},
                  {"text": f"{len(in_store)} suspect lots in our store", "held": f"{len(in_store)} lots held in our store", "count": len(in_store)}],
    }


if __name__ == "__main__":
    w = simulate()
    snap = snapshot(w)
    print("Breaches:", [(b["lot"], b["wait_h"]) for b in rule_breaches(w)])
    print("Complaint:", w["complaints"][0]["lot"], w["complaints"][0]["issue"])
    print("Went to:", {l["lot"]: l["shipped_to"] or "store" for l in w["lots"] if l["lot"] in w["truth"]["affected"]})
    print("Score:", [(r["what"], r["got"]) for r in snap["agent"]["score"]], sum(r["got"] for r in snap["agent"]["score"]))
    for s in snap["stations"]:
        print(f"{s['id']:9} fpy {s['fpy']} scrap {s['scrap']} copq {s['copq']} | {s['records'][1]['rows'][0]}")
    print(snap["live"][1]["text"])
    print(snap["yieldView"][2]["notes"][1]["text"])
