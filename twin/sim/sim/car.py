"""Virtual car assembly plant: compact cars, body in white to vehicle yard.

The flow follows the usual stages of a car plant: parts arrive from suppliers, the press shop
stamps panels, the body shop welds the floor, sides and roof together with about 4,000 spot welds,
robots add more than 500 welds and fit doors, hood and trunk lid, then paint, trim and final
assembly, final inspection and the vehicle yard. Everything is simulated; no company's data is used.

The hidden fault: at night the tip dresser on robot R-14 in the additional-welding cell jams. The
robot keeps welding with worn electrode tips, so rear-floor spot welds come out undersize. The
ultrasonic weld check samples one body per day shift, so the night's bodies pass.
"""
from __future__ import annotations

import random
from datetime import timedelta

from . import core
from .core import at, clock, span, tri

PLANT, NAME, PRODUCT = "car", "Virtual car assembly plant", "Compact cars, two body colours"
BATCH = 40                                  # bodies in a production batch
BATCH_GAP = timedelta(minutes=45)
DRESS_LIMIT = 250                           # control plan: dress electrode tips at least every 250 welds
UT_FROM, UT_TO = 6, 22                      # ultrasonic weld check is done on day shift only
ORDERS = ["Region North"] * 3 + ["Region West"] * 2 + ["Region South"]
FAULT_FROM, FAULT_TO = at(1, 22, 40), at(2, 3, 10)
MOMENTS = [(at(1, 10, 0), "Normal shift", False), (at(2, 2, 30), "Hidden fault", True), (at(5, 11, 0), "Customer rejection", False)]
ESCAPE_COST = {"Dealer inspection campaign": 900, "Weld repair at dealers": 1300, "Transport and courtesy cars": 420, "Warranty admin": 180}   # rupees, thousand

STATIONS = [
    dict(id="parts", name="Parts receiving", system="ERP · supplier parts", off=-30,
         facts=[("Suppliers", "About 300, parts in sequence"), ("Incoming check", "Sampling plan per part number"), ("Stock", "Two hours of parts at the line")],
         rule="Release a parts lot only after its incoming check",
         fmea=dict(mode="Wrong or bad supplier part", effect="Rework or recall", cause="Supplier escape", control="Incoming sampling", s=7, o=3, d=4),
         rate=0.004, scrap_share=0.1, value=120000, rework=4000, reasons={"Label mismatch": 46, "Damaged in transit": 34, "Short delivery": 20}),
    dict(id="press", name="Press shop", system="MES · press", off=-8,
         facts=[("Line", "Tandem press, 5 stages"), ("Panels", "Floor, sides, roof, doors, hood"), ("Die change", "Under 10 minutes")],
         rule="Check the first panel after every die change",
         fmea=dict(mode="Split or wrinkle in a panel", effect="Scrapped panel or visible defect", cause="Die wear or lubrication", control="First-panel check and light tunnel", s=5, o=3, d=3),
         rate=0.006, scrap_share=0.6, value=9000, rework=1500, reasons={"Split": 44, "Wrinkle": 36, "Dent": 20}),
    dict(id="body", name="Body welding", system="MES · body shop", off=-6,
         facts=[("Welds", "About 4,000 spot welds join floor, sides and roof"), ("Robots", "Main framing line"), ("Geometry check", "Laser gauge on every body")],
         rule="Laser-gauge every body after framing",
         fmea=dict(mode="Body geometry out of tolerance", effect="Door and panel gaps", cause="Jig wear", control="Laser gauge on every body", s=6, o=2, d=2),
         rate=0.005, scrap_share=0.05, value=250000, rework=6000, reasons={"Gap out of tolerance": 50, "Missing weld": 30, "Spatter": 20}),
    dict(id="respot", name="Additional welding", system="Ignition · weld controllers", off=-5,
         facts=[("Welds", "More than 500 extra welds by robots"), ("Closures", "Doors, hood and trunk lid fitted"), ("Electrode tips", f"Dressed at least every {DRESS_LIMIT} welds")],
         rule=f"Dress electrode tips at least every {DRESS_LIMIT} welds",
         fmea=dict(mode="Undersize spot welds", effect="Weld separation and body noise in the field", cause="Tip dresser jam while the robot keeps welding", control="Ultrasonic check on one body per day shift", s=9, o=2, d=7),
         rate=0.004, scrap_share=0.02, value=250000, rework=5000, reasons={"Spatter": 55, "Burn-through": 45}),
    dict(id="paint", name="Paint shop", system="MES · paint", off=-3,
         facts=[("Layers", "Pre-treatment, e-coat, sealer, base, clear"), ("Oven", "140 °C clear-coat cure"), ("Booth", "Robot bells")],
         rule="Measure film thickness on one body per hour",
         fmea=dict(mode="Paint defect", effect="Visible defect, repaint", cause="Dirt or film build", control="Light tunnel and film check", s=4, o=5, d=3),
         rate=0.03, scrap_share=0.0, value=0, rework=8000, reasons={"Dirt": 52, "Run": 28, "Thin film": 20}),
    dict(id="assembly", name="Trim and final assembly", system="MES · assembly", off=-1,
         facts=[("Parts", "Engine, seats, glass, wiring, wheels"), ("Torque tools", "Every safety bolt recorded"), ("Takt", "About 68 seconds")],
         rule="Record torque for every safety-critical bolt",
         fmea=dict(mode="Loose safety bolt", effect="Safety risk", cause="Tool error", control="Torque record on every bolt", s=9, o=1, d=2),
         rate=0.02, scrap_share=0.0, value=0, rework=3000, reasons={"Connector not seated": 44, "Trim clip missing": 36, "Torque redo": 20}),
    dict(id="inspect", name="Final inspection", system="QMS · inspection", off=0,
         facts=[("Checks", "Wheel alignment, brakes, water test, road test, lights"), ("Ultrasonic weld check", "One body per day shift"), ("Audit", "Two cars a day")],
         rule="Ultrasonic weld check on one body per day shift",
         fmea=dict(mode="Defect not detected", effect="Defect reaches the customer", cause="Sampling misses a fault window", control="Daily audit", s=7, o=2, d=6),
         rate=0.012, scrap_share=0.0, value=0, rework=4000, reasons={"Water leak": 40, "Wind noise": 32, "Alignment": 28}),
    dict(id="ship", name="Vehicle yard", system="ERP · shipments", off=None,
         facts=[("Shipping", "Car carriers by region, daily"), ("Yard", "Room for one day's output")],
         rule="Scan every VIN at loading",
         fmea=dict(mode="Car sent to the wrong region", effect="Delay", cause="Manual yard moves", control="VIN scan at loading", s=3, o=2, d=3),
         rate=0.0, scrap_share=0.0, value=0, rework=0, reasons={}),
]
SPEC = {s["id"]: s for s in STATIONS}


def simulate(seed: int = 5, fault: str = "tip_dresser_jam", first: int = 600, last: int = 790, window: tuple | None = None) -> dict:
    """Run the plant. fault is "tip_dresser_jam" or "none"."""
    rng = random.Random(seed)
    broken = fault == "tip_dresser_jam"
    fault_from, fault_to = window or (FAULT_FROM, FAULT_TO)
    now = MOMENTS[2][0]
    batches = []
    for n in range(first, last + 1):
        t_end = at(1, 21, 0) + BATCH_GAP * (n - 640)              # batch leaves final inspection
        t = {sid: (t_end + timedelta(hours=SPEC[sid]["off"]) if SPEC[sid]["off"] is not None else None) for sid in SPEC}
        weld_t = t["respot"]
        jam = broken and fault_from <= weld_t < fault_to
        since = round(rng.gauss(190, 20)) if not jam else round(rng.gauss(1400, 300) + 600 * ((weld_t - fault_from).total_seconds() / 3600))
        ut = UT_FROM <= weld_t.hour < UT_TO
        nugget = round(rng.gauss(3.6, 0.25) if jam else rng.gauss(5.4, 0.2), 1)
        b = {
            "lot": f"B-{n:04d}", "vins": f"VIN …{n * BATCH:05d}–{n * BATCH + BATCH - 1:05d}", "order": ORDERS[(n - 640) % len(ORDERS)], "t": t,
            "gap_mm": round(rng.gauss(4.0, 0.12), 2), "film_um": round(rng.gauss(110, 3)), "since_dress": since, "jam": jam,
            "ut": ut, "nugget_mm": nugget if ut else None, "true_nugget": nugget,
            "rejects": {}, "scrap": {}, "shipped_to": None,
            "latent": rng.binomialvariate(BATCH, 0.12) if jam else 0,    # cars that will develop rear-floor noise
        }
        for s in STATIONS:
            found = rng.binomialvariate(BATCH, s["rate"]) if s["rate"] else 0
            b["rejects"][s["id"]] = core.split(rng, found, s["reasons"])
            b["scrap"][s["id"]] = rng.binomialvariate(found, s["scrap_share"]) if found else 0
        batches.append(b)

    trucks, day = [], at(-2, 0)
    while day <= now:
        trucks += [(day + timedelta(hours=9), "Region North"), (day + timedelta(hours=15), "Region West")]
        if day.weekday() in (2, 5):
            trucks.append((day + timedelta(hours=11), "Region South"))
        day += timedelta(days=1)
    for when, region in sorted(trucks):
        for b in batches:
            if when <= now and b["order"] == region and b["t"]["ship"] is None and b["t"]["inspect"] + timedelta(hours=6) <= when:
                b["t"]["ship"], b["shipped_to"] = when, region

    affected = [b for b in batches if b["jam"]]
    complaints = []
    north = [b for b in affected if b["shipped_to"] == "Region North" and b["latent"]]
    if north:
        b = north[0]
        complaints.append({"customer": "Region North dealers", "lot": b["lot"], "received": now, "cracked": b["latent"], "qty": BATCH,
                           "issue": f"{b['latent']} cars from batch {b['lot']} creak from the rear floor; a dealer found separated spot welds"})
    return {
        "plant": PLANT, "seed": seed, "fault": fault, "now": now, "lots": batches,
        "alarms": [{"asset": "Robot R-14 tip dresser", "event": "Dresser jammed, cutter not turning", "from": fault_from, "to": fault_to}] if broken else [],
        "complaints": complaints,
        "truth": {
            "cause": "worn_tips" if affected else None,
            "root_cause": "Undersize rear-floor welds: robot R-14's tip dresser jammed at night and the robot kept welding with worn tips; the ultrasonic check samples day shift only." if affected else None,
            "affected": [b["lot"] for b in affected],
            "at_customer": [b["lot"] for b in affected if b["shipped_to"]],
            "fixes": ["stop_robot_on_dress_fault", "check_night_bodies", "dress_count_alarm"],
            "supporting": ["complaint", "dress_count", "dresser_alarm", "ut_gap", "teardown"],
        },
    }


def records(world: dict, include_truth: bool = False) -> dict:
    out = {
        "plant": PLANT, "seed": world["seed"], "now": clock(world["now"]),
        "batches": [{
            "batch": b["lot"], "vins": b["vins"], "order": b["order"],
            "body": {"at": clock(b["t"]["body"]), "gap_mm": b["gap_mm"]},
            "respot": {"at": clock(b["t"]["respot"]), "welds_since_tip_dress_r14": b["since_dress"]},
            "paint": {"at": clock(b["t"]["paint"]), "film_um": b["film_um"]},
            "inspect": {"at": clock(b["t"]["inspect"]), "ultrasonic_nugget_mm": b["nugget_mm"], "ultrasonic": "sampled" if b["ut"] else "not sampled (night)"},
            "ship": {"to": b["shipped_to"], "at": clock(b["t"]["ship"])} if b["shipped_to"] else None,
            "rejects": b["rejects"],
        } for b in world["lots"] if b["t"]["parts"] <= world["now"]],
        "alarms": [{**a, "from": clock(a["from"]), "to": clock(a["to"])} for a in world["alarms"]],
        "complaints": [{"customer": c["customer"], "batch": c["lot"], "received": clock(c["received"]), "issue": c["issue"]} for c in world["complaints"]],
    }
    if include_truth:
        out["truth"] = world["truth"]
    return out


def rule_breaches(world: dict) -> list[dict]:
    return [{"batch": b["lot"], "welded": clock(b["t"]["respot"]), "since_dress": b["since_dress"]} for b in world["lots"] if b["since_dress"] > DRESS_LIMIT]


EXAMPLE_RUN = {"cause": "worn_tips", "cited": ["complaint", "dress_count", "dresser_alarm", "ut_gap", "teardown"],
               "actions": ["stop_robot_on_dress_fault", "check_night_bodies"], "pulls": 9, "tests": 1}


def snapshot(world: dict) -> dict:
    batches, truth = world["lots"], world["truth"]
    by_id = {b["lot"]: b for b in batches}
    affected = [by_id[i] for i in truth["affected"]]
    n_aff = len(affected)
    complaint = world["complaints"][0]
    bad = by_id[complaint["lot"]]
    T = [m[0] for m in MOMENTS]
    in_yard = [b["lot"] for b in affected if not b["shipped_to"]]
    missed = [b["lot"] for b in affected if b["shipped_to"] == "Region South"]
    run = {**EXAMPLE_RUN, "held": [b["lot"] for b in affected if b["lot"] not in missed]}
    score = core.score_run(truth, run)
    fail_at, fixed_at = FAULT_FROM.strftime("%H:%M"), FAULT_TO.strftime("%H:%M")
    worst = max(affected, key=lambda b: b["since_dress"])

    def known(t):
        return [b for b in affected if b["t"]["respot"] <= t]

    def latest(key, t, n=3):
        done = [b for b in batches if b["t"][key] is not None and b["t"][key] <= t]
        return sorted(done, key=lambda b: b["t"][key])[-n:][::-1]

    def where(b):
        if b["lot"] == bad["lot"]:
            return "Region North dealers (complaint)"
        return {None: "Our vehicle yard"}.get(b["shipped_to"], f"{b['shipped_to']} dealers")

    def table(sid, m):
        t = T[m]
        if sid == "parts":
            return {"cols": ["Batch", "Parts in", "Suppliers", "Status"], "rows": [[b["lot"], clock(b["t"]["parts"]), "In sequence", "Released"] for b in latest("parts", t)]}
        if sid == "press":
            return {"cols": ["Batch", "Stamped", "First panel", "Status"], "rows": [[b["lot"], clock(b["t"]["press"]), "Checked", "OK"] for b in latest("press", t)]}
        if sid == "body":
            return {"cols": ["Batch", "Framed", "Door gap, mm", "Status"], "rows": [[b["lot"], clock(b["t"]["body"]), f"{b['gap_mm']:.2f}", "OK"] for b in latest("body", t)]}
        if sid == "respot":
            cols = ["Batch", "Welded", "Welds since tip dress (R-14)", "Status"]
            if known(t):
                return {"cols": cols, "badCol": 2, "rows": [[b["lot"], clock(b["t"]["respot"]), f"{b['since_dress']:,}", "Over limit"] for b in known(t)[::-1]]}
            return {"cols": cols, "rows": [[b["lot"], clock(b["t"]["respot"]), str(b["since_dress"]), "OK"] for b in latest("respot", t)]}
        if sid == "paint":
            return {"cols": ["Batch", "Painted", "Film, µm", "Status"], "rows": [[b["lot"], clock(b["t"]["paint"]), str(b["film_um"]), "OK"] for b in latest("paint", t)]}
        if sid == "assembly":
            return {"cols": ["Batch", "Assembled", "Torque records", "Status"], "rows": [[b["lot"], clock(b["t"]["assembly"]), "Complete", "OK"] for b in latest("assembly", t)]}
        if sid == "inspect":
            return {"cols": ["Batch", "Inspected", "Ultrasonic weld check", "Result"],
                    "rows": [[b["lot"], clock(b["t"]["inspect"]), f"Nugget {b['nugget_mm']} mm" if b["ut"] else "Not sampled (night)", "Pass"] for b in latest("inspect", t)]}
        cols = ["Batch", "Sent to", "Shipped", "Cars"]
        if m == 2:
            rows = []
            for region in ("Region North", "Region West", "Region South"):
                group = [b for b in affected if b["shipped_to"] == region]
                if group:
                    rows.append([", ".join(core.runs([b["lot"] for b in group])), region, clock(group[0]["t"]["ship"]), str(BATCH * len(group))])
            if in_yard:
                rows.append([", ".join(core.runs(in_yard)), "In our yard", "Not shipped", str(BATCH * len(in_yard))])
            return {"cols": cols, "rows": rows}
        return {"cols": cols, "rows": [[b["lot"], b["shipped_to"], clock(b["t"]["ship"]), str(BATCH)] for b in latest("ship", t)]}

    def trend(sid, m):
        t = T[m]
        if sid == "body":
            pts = [(b["lot"], b["gap_mm"], not 3.5 <= b["gap_mm"] <= 4.5) for b in latest("body", t, 14)[::-1]]
            return core.trend("Door gap", "mm", pts, 3.5, 4.5)
        if sid == "paint":
            pts = [(b["lot"], b["film_um"], b["film_um"] < 95) for b in latest("paint", t, 14)[::-1]]
            return core.trend("Film thickness", "µm", pts, 95, None)
        if sid == "respot":
            if known(t):
                i0, i1 = batches.index(affected[0]), batches.index(affected[-1])
                show = [b for b in batches[max(0, i0 - 4):i1 + 4] if b["t"]["respot"] <= t]
            else:
                show = latest("respot", t, 14)[::-1]
            return core.trend("Welds since tip dressing, robot R-14", "welds", [(b["lot"], b["since_dress"], b["since_dress"] > DRESS_LIMIT) for b in show], None, DRESS_LIMIT)
        if sid == "inspect":
            done = [b for b in latest("inspect", t, 14)[::-1] if b["ut"]]
            return core.trend("Ultrasonic nugget size, sampled bodies", "mm", [(b["lot"], b["nugget_mm"], b["nugget_mm"] < 4.5) for b in done], 4.5, None)
        return None

    def stats(sid, m):
        units = [{"t": b["t"][sid], "qty": BATCH, "rejects": b["rejects"][sid], "scrap": b["scrap"][sid], "value": SPEC[sid]["value"], "rework": SPEC[sid]["rework"]}
                 for b in batches if b["t"][sid] is not None]
        return core.window_stats(units, T[m])

    alert = {"tone": "bad", "text": f"Tips not dressed on {n_aff} batches: robot R-14 kept welding after its tip dresser jammed at {fail_at}."}
    stations = []
    for s in STATIONS:
        sid = s["id"]
        st = [stats(sid, m) for m in range(3)]
        hit = [sid == "respot" and bool(known(T[m])) for m in range(3)]
        facts = [list(map(list, s["facts"])) for _ in range(3)]
        if sid == "respot":
            facts[1].append(["Robot R-14 alarm", f"Tip dresser jammed {clock(FAULT_FROM)}. Robot still welding"])
            facts[2].append(["Robot R-14 alarm", f"Tip dresser jammed {clock(FAULT_FROM)}, cleared {clock(FAULT_TO)}"])
        stations.append({
            "id": sid, "name": s["name"], "system": s["system"], "facts": facts,
            "records": tri(lambda m: table(sid, m)),
            "alert": tri(lambda m: alert if hit[m] else None),
            "fpy": [x["fpy"] for x in st], "scrap": [x["scrap"] for x in st], "copq": [x["copq"] for x in st],
            "paretos": [[{"title": "Top defects", "items": x["pareto"]}] for x in st],
            "trend": tri(lambda m: trend(sid, m)),
            "fmea": {**{k: v for k, v in s["fmea"].items() if k != "o"}, "o": [5 if h else s["fmea"]["o"] for h in hit]},
            "rule": s["rule"],
            "ruleState": tri(lambda m: {"level": ["ok", "warn", "bad"][m], "text": f"Rule broken on {n_aff} batches"} if hit[m] else {"level": "ok", "text": "No batches outside the rule"}),
            "live": [None, {"level": "bad", "text": "Tip dresser jammed"} if sid == "respot" else None, None],
        })

    rs = next(s for s in stations if s["id"] == "respot")
    rpn = [rs["fmea"]["s"] * o * rs["fmea"]["d"] for o in rs["fmea"]["o"]]
    copq_day = [sum(s["copq"][m] for s in stations) for m in range(3)]
    escape = sum(ESCAPE_COST.values())
    lot_rows = [[b["lot"], clock(b["t"]["respot"]), f"{b['since_dress']:,}"] for b in affected]
    trace = [
        {"station": "parts", "when": clock(bad["t"]["parts"]), "note": "Supplier parts in sequence, incoming checks passed"},
        {"station": "press", "when": clock(bad["t"]["press"]), "note": "Floor and side panels stamped, first panel checked"},
        {"station": "body", "when": clock(bad["t"]["body"]), "note": f"Framed, about 4,000 welds, door gap {bad['gap_mm']:.2f} mm"},
        {"station": "respot", "when": clock(bad["t"]["respot"]), "note": f"Robot R-14 at {bad['since_dress']:,} welds since tip dressing. The limit is {DRESS_LIMIT}", "flag": "bad"},
        {"station": "paint", "when": clock(bad["t"]["paint"]), "note": f"Film {bad['film_um']} µm"},
        {"station": "assembly", "when": clock(bad["t"]["assembly"]), "note": "Torque records complete"},
        {"station": "inspect", "when": clock(bad["t"]["inspect"]), "note": "Passed. Night bodies are not ultrasonically checked", "flag": "warn"},
        {"station": "ship", "when": clock(bad["t"]["ship"]), "note": "Shipped to Region North dealers"},
    ]
    archive = {
        "id": "WC-2210", "lot": "B-0412", "title": "Water leak at the windscreen",
        "detail": "From the archive. Region West dealers: water on the front carpet after rain, 2 months after delivery.",
        "cause": "The sealer robot's nozzle was partly blocked; the water test booth's spray bar had two blocked jets that week.",
        "stops": [
            {"station": "parts", "when": "3 months ago", "note": "Windscreen lot checked"},
            {"station": "press", "when": "+1 day", "note": "Panels in tolerance"},
            {"station": "body", "when": "+1 day", "note": "Framed, geometry OK"},
            {"station": "respot", "when": "+1 day", "note": "Tips dressed on time"},
            {"station": "paint", "when": "+1 day", "note": "Sealer bead thin on the cowl", "flag": "bad"},
            {"station": "assembly", "when": "+2 days", "note": "Windscreen fitted"},
            {"station": "inspect", "when": "+2 days", "note": "Water test passed with two blocked jets", "flag": "bad"},
            {"station": "ship", "when": "+3 days", "note": "Shipped to Region West"},
        ],
    }
    held_text = f"Held {len(run['held'])}. " + (f"{', '.join(missed)} in Region South {'was' if len(missed) == 1 else 'were'} missed." if missed else "None missed.")
    steps = [
        {"station": "ship", "system": "Complaint", "verdict": "clue", "chip": "Clue", "text": "Region North dealers: rear-floor creak; one dealer found separated spot welds."},
        {"station": "parts", "system": "ERP", "verdict": "clear", "chip": "Ruled out", "text": "Floor panel steel from the usual supplier lot. No incoming issues."},
        {"station": "body", "system": "MES", "verdict": "clear", "chip": "Ruled out", "text": f"Framing geometry normal, door gap {bad['gap_mm']:.2f} mm."},
        {"station": "inspect", "system": "QMS", "verdict": "clue", "chip": "Clue", "text": f"Batch {bad['lot']} was welded at {bad['t']['respot']:%H:%M}: no ultrasonic check at night."},
        {"station": "respot", "system": "Ignition tag history", "verdict": "found", "chip": "Found", "text": f"Robot R-14 at {bad['since_dress']:,} welds since tip dressing. The limit is {DRESS_LIMIT}."},
        {"station": "respot", "system": "Robot alarm log", "verdict": "confirm", "chip": "Confirmed", "text": f"Tip dresser jammed at {fail_at}, cleared at {fixed_at}. The robot never stopped."},
        {"station": "inspect", "system": "Teardown ordered", "verdict": "confirm", "chip": "Confirmed", "text": f"Chisel test of one car: nuggets {bad['true_nugget']} mm against 4.5 mm minimum. ₹60,000, 1 day.", "keepTag": True},
        {"station": "ship", "system": "ERP", "verdict": "held", "chip": "Contained", "text": f"{n_aff} batches welded with worn tips. {held_text}", "keepTag": True},
    ]
    return {
        "plant": PLANT, "name": NAME, "product": PRODUCT, "seed": world["seed"],
        "moments": [{"clock": clock(t).replace(" ", " · ", 2).replace("Day · ", "Day "), "name": name, "night": night} for t, name, night in MOMENTS],
        "stations": stations,
        "yieldBands": [97, 94],
        "yieldWindow": "the last 24 hours",
        "live": [
            {"title": "A normal shift", "tone": None, "text": "Supplier parts and stamped panels become a welded body, a painted body and a finished car, end to end. Tap a stage to read its records, and drag to look around."},
            {"title": "A fault nobody sees", "tone": "bad", "text": f"Robot R-14's tip dresser jammed at {fail_at}. The robot kept welding, now {worst['since_dress']:,} welds past its last dressing against a limit of {DRESS_LIMIT}. Rear-floor welds are coming out undersize, and night bodies get no ultrasonic check."},
            {"title": "The customer finds it", "tone": "bad", "text": f"Region North dealers report rear-floor creak on {complaint['cracked']} cars from batch {bad['lot']}; one dealer found separated spot welds."},
        ],
        "yieldView": [
            {"notes": []},
            {"notes": [{"tone": "warn", "text": f"Additional welding shows {rs['fpy'][1]}%. Undersize welds look normal from outside, so the fault does not show here."}]},
            {"notes": [{"tone": "warn", "text": f"Additional welding shows {rs['fpy'][2]}%. The fault never appeared in these numbers."},
                       {"tone": "bad", "text": f"External failure from this one escape: about ₹{escape / 100:.0f} lakh for a dealer campaign, weld repairs, transport and admin (assumed costs). That is about {round(escape / max(1, copq_day[2]))} days of all internal rework."}]},
        ],
        "fmeaView": [
            {"notes": [{"tone": "warn", "text": f"Undersize welds already rank first at {rpn[0]}: severe, and only one body per day shift is checked."}]},
            {"notes": [{"tone": "bad", "text": f"Undersize welds jumped from {rpn[0]} to {rpn[1]}. The weld controller shows tips not dressed on {n_aff} batches."}]},
            {"notes": [{"tone": "bad", "text": f"Undersize welds stay at {rpn[2]} until the corrective action is proven."}]},
        ],
        "capaView": [
            {"title": "No broken rules, no open actions", "notes": [], "table": None, "open": None},
            {"title": "Rule broken at additional welding", "open": "respot",
             "notes": [{"tone": "warn", "text": f"“Dress tips at least every {DRESS_LIMIT} welds” is broken on {n_aff} batches. Nobody has raised a deviation. The twin found it from the weld controller tags."}],
             "table": {"title": "Batches welded with worn tips", "cols": ["Batch", "Welded", "Welds since dress"], "rows": lot_rows, "badCol": 2}},
            {"title": "", "notes": [], "table": None, "open": None},
        ],
        "capa": {
            "id": "CAPA-2026-052", "station": "respot", "title": f"Undersize rear-floor welds on {n_aff} batches",
            "complaint": f"Region North dealers: rear-floor creak on {complaint['cracked']} cars from batch {bad['lot']}.",
            "steps": [
                {"name": "Containment", "status": "In progress", "text": f"{n_aff - len(missed)} of {n_aff} affected batches held or recalled to dealers. " + (f"{', '.join(missed)} in Region South." if missed else "")},
                {"name": "Root cause", "status": "Done", "text": f"Tip dresser on R-14 jammed from {fail_at} to {fixed_at}; the robot kept welding with worn tips; night bodies are not ultrasonically checked."},
                {"name": "Corrective action", "status": "Proposed", "text": "Stop the robot when a dress cycle fails. Ultrasonic-check one night body per hour. Alarm on dress count."},
                {"name": "Effectiveness check", "status": "Pending", "text": "Review dress counts for every batch for 30 days."},
                {"name": "Sign-off", "status": "Pending", "text": "Quality head."},
            ],
            "containment": {"cols": ["Batch", "Welds since dress", "Where", "Status"], "rows": [[b["lot"], f"{b['since_dress']:,}", where(b), "Not held" if b["lot"] in missed else "Held"] for b in affected]},
        },
        "claims": [
            {"id": "WC-3107", "lot": bad["lot"], "title": "Rear-floor creak, separated welds",
             "detail": f"Region North dealers. {complaint['cracked']} cars from batch {bad['lot']} creak from the rear floor.",
             "cause": f"Robot R-14 welded batch {bad['lot']} at {bad['since_dress']:,} welds since tip dressing. The limit is {DRESS_LIMIT}.", "stops": trace},
            archive,
        ],
        "agent": {
            "intro": f"It chooses which records to pull and which test to order. The simulator knows the true cause and all {n_aff} affected batches, so it can score the run exactly.",
            "note": "This is a scripted example run. Real runs come from an AI agent calling the simulator.",
            "steps": steps,
            "score": [
                {"what": "Root cause", "note": "Worn electrode tips after a dresser jam", "got": score["root"], "of": 40},
                {"what": "Evidence", "note": "Every cited record exists and supports the cause", "got": score["evidence"], "of": 15},
                {"what": "Containment", "note": f"Held {len(run['held'])} of {n_aff} affected batches" + (f". Missed {', '.join(score['missed'])}" if score["missed"] else ""), "got": score["containment"], "of": 20},
                {"what": "Corrective action", "note": "Added the robot stop and night checks, but not the dress-count alarm", "got": score["action"], "of": 15},
                {"what": "Efficiency", "note": f"{run['pulls']} record pulls, {run['tests']} teardown (₹60,000, 1 day)", "got": score["efficiency"], "of": 10},
            ],
        },
        "vision": None,
        "marks": [None, {"text": f"{len(known(T[1]))} batches welded with worn tips", "held": None, "count": len(known(T[1]))},
                  {"text": f"{len(in_yard)} suspect batches in our yard", "held": f"{len(in_yard)} batches held in our yard", "count": len(in_yard)}],
    }


if __name__ == "__main__":
    w = simulate()
    snap = snapshot(w)
    print("Affected:", w["truth"]["affected"])
    print("Complaint:", w["complaints"][0]["lot"], w["complaints"][0]["issue"])
    print("Went to:", {b["lot"]: b["shipped_to"] or "yard" for b in w["lots"] if b["lot"] in w["truth"]["affected"]})
    print("Score:", [(r["what"], r["got"]) for r in snap["agent"]["score"]], sum(r["got"] for r in snap["agent"]["score"]))
    for s in snap["stations"]:
        print(f"{s['id']:9} fpy {s['fpy']} scrap {s['scrap']} copq {s['copq']} | {s['records'][1]['rows'][:1]}")
    print(snap["live"][1]["text"])
