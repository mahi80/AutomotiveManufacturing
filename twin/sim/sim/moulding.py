"""Virtual moulding plant: fuse-box covers in talc-filled polypropylene, four at a time.

The hidden fault: mould T-118 is run past its service interval. Deposit slowly
blocks the vents on cavities 3 and 4. Trapped gas causes short shots and burn
marks that the camera sees, and incomplete clip towers on the underside that it
does not. The night operator raises speed and hold pressure to fill the part,
which adds flash. simulate() makes every shot; snapshot() turns the records into
what the twin shows at three moments.
"""
from __future__ import annotations

import random
from datetime import timedelta

from . import core
from .core import at, clock, tri

PLANT, NAME, PRODUCT = "moulding", "Virtual moulding plant", "Fuse-box covers, 4-cavity mould"
CYCLE_S, CAVITIES, LOT_SHOTS = 32, 4, 225            # 450 covers an hour; a lot is 2 hours
PER_HOUR = 3600 / CYCLE_S
SERVICE_EVERY = 50_000
SHOTS_DAY1 = 58_290                                   # shots since the last service at Day 1 00:00
ONSET, RAMP = 59_865, 1_800                           # vents start to block; fully blocked 1,800 shots later
CHANGE_AT = at(2, 2, 10)                              # night operator raises speed and hold pressure
STOP_FROM, STOP_TO = at(2, 6, 40), at(2, 11, 30)      # morning shift pulls the mould; tool room cleans the vents
REJECT_LIMIT = 3.0                                    # reaction plan: stop the press when camera rejects pass 3% in a lot
PEAK_ALARM = 980
MOMENTS = [(at(1, 9, 0), "Normal shift", False), (at(2, 3, 30), "Scrap spike", True), (at(3, 15, 0), "Customer rejection", False)]
DEFECTS = ["", "Short shot", "Burn mark", "Flash", "Silver streaks", "Sink mark"]
VALUE = {"resin": 22, "press": 30, "camera": 38, "assembly": 52}      # rupees lost per scrapped cover at each stage
SHIFT_H = 8                                                            # yield and scrap are shown for the last 8 hours
MACHINE_HOUR = 6500                                                    # rupees, assumed
ESCAPE_COST = {"Sorting at two customers": 60, "Return freight": 25, "Replacement lots": 194, "Line-stoppage claim": 180}   # rupees, thousand

STATIONS = [
    dict(id="resin", name="Resin store", system="ERP · materials",
         facts=[("Material", "Polypropylene with 20% talc, black"), ("Supplier", "Compounder S-11"), ("Certificate", "Melt flow checked on receipt")],
         rule="Release a resin lot only with a checked certificate",
         fmea=dict(mode="Off-spec or wrong resin", effect="Brittle or unstable parts", cause="Lot mix-up or melt flow out of range", control="Certificate check and melt-flow test on every lot", s=8, o=[2, 2, 2], d=3)),
    dict(id="dryer", name="Drying", system="MES · production",
         facts=[("Dryer", "D-2, hot air"), ("Setting", "80 °C for at least 2 hours"), ("Regrind limit", "20% of the mix")],
         rule="Dry for at least 2 hours and keep regrind under 20%",
         fmea=dict(mode="Material not dried enough", effect="Silver streaks and weak parts", cause="Hopper run low, so residence time is short", control="Residence timer and temperature alarm", s=6, o=[3, 3, 3], d=4)),
    dict(id="press", name="Moulding press", system="MES · production",
         facts=[("Press", "IM-4, 350 tonnes"), ("Mould", "T-118, 4 cavities, hot runner"), ("Cycle", "32 seconds, 450 covers an hour")],
         rule="Change process settings only with approval",
         fmea=dict(mode="Short shot or burn mark from trapped gas", effect="Incomplete clip tower: the cover does not latch", cause="Blocked vents in the mould", control="In-line camera on the top face", s=7, o=[3, 6, 6], d=5)),
    dict(id="camera", name="Camera check", system="QMS · vision",
         facts=[("Camera", "C-1, over the take-out conveyor"), ("Checks", "Outline, burn marks and flash on the top face"), ("Blind spot", "Clip towers on the underside")],
         rule="Stop the press when rejects pass 3% in a lot",
         fmea=dict(mode="Defect outside the camera's view", effect="A hidden short shot ships", cause="Clip towers are on the underside", control="Push-in force check at clip fitting", s=7, o=[2, 4, 5], d=6)),
    dict(id="assembly", name="Clip fitting", system="MES · production",
         facts=[("Station", "A-2, 4 metal clips a cover"), ("Push-in force limits", "40 to 90 N"), ("Retry", "One retry allowed")],
         rule="Scrap a cover that fails the force check twice",
         fmea=dict(mode="Clip not held by the tower", effect="Cover rattles or falls off", cause="Incomplete clip tower", control="Force monitor, with one retry allowed", s=7, o=[2, 4, 4], d=5)),
    dict(id="inspect", name="Final inspection", system="QMS · quality",
         facts=[("Checks", "Weight, fit on a checking fixture, appearance"), ("Sample", "5 covers a lot, after 24 hours"), ("Weight limits", "84.0 to 87.0 g")],
         rule="Check 5 covers from every lot after 24 hours",
         fmea=dict(mode="Sample misses a faulty cavity", effect="A defective lot ships", cause="5 covers a lot, not one from each cavity", control="Sampling plan", s=7, o=[3, 3, 3], d=7)),
    dict(id="dispatch", name="Dispatch", system="ERP · shipments",
         facts=[("Customers", "A at 22:00 and B at 06:00, daily"), ("Lot size", "900 covers, 2 hours of production")],
         rule="Scan every lot label at loading",
         fmea=dict(mode="Lots mixed at packing", effect="Traceability lost", cause="Labels applied by hand", control="Scan check at loading", s=6, o=[2, 2, 2], d=4)),
    dict(id="toolroom", name="Tool room", system="Maintenance · moulds",
         facts=[("Mould", "T-118"), ("Service", "Every 50,000 shots: clean vents, flush cooling")],
         rule="Service a mould every 50,000 shots",
         fmea=dict(mode="Mould run past its service interval", effect="Blocked vents: short shots and burn marks", cause="Service deferred under delivery pressure", control="Shot counter and service log. Nothing stops the press", s=7, o=[5, 6, 6], d=6)),
]


def _shots_at(t) -> float:
    """Shots since the last service, by the counter on the press."""
    if t >= STOP_TO:
        return core.hours_between(STOP_TO, t) * PER_HOUR
    return SHOTS_DAY1 + core.hours_between(at(1, 0), min(t, STOP_FROM)) * PER_HOUR


def _past(t) -> int:
    """Shots past the service interval, to the nearest hundred."""
    return int(round(_shots_at(t) - SERVICE_EVERY, -2))


def _when_shots(n: float):
    return at(1, 0) + timedelta(hours=(n - SHOTS_DAY1) / PER_HOUR)


def simulate(seed: int = 7, fault: str = "service_skipped") -> dict:
    """Run the press shot by shot. fault is "service_skipped" or "none"."""
    rng = random.Random(seed)
    faulty = fault == "service_skipped"
    now, t, lots, lot = MOMENTS[2][0], at(0, 0), [], None
    while t < now:
        if faulty and STOP_FROM <= t < STOP_TO:
            t, lot = STOP_TO, None
        if lot is None or len(lot["shots"]) >= LOT_SHOTS:
            i = len(lots)
            lot = {"lot": f"M-{2208 + i}", "start": t, "shots": [], "resin": f"R-{552 + (i + 3) // 18}",
                   "order": "Customer B" if (2208 + i) % 3 == 0 else "Customer A",
                   "hopper_c": round(rng.gauss(80, 0.6)), "residence_h": round(rng.gauss(2.4, 0.08), 1), "regrind_pct": 15,
                   "startup": core.split(rng, rng.binomialvariate(LOT_SHOTS * CAVITIES, 0.004), {"Start-up shots": 70, "Purging": 30}),
                   "resin_rejects": core.split(rng, rng.binomialvariate(LOT_SHOTS * CAVITIES, 0.001), {"Contamination": 55, "Wet bags": 30, "Wrong label": 15}),
                   "shipped_to": None, "dispatch": None}
            lots.append(lot)
        s = min(1.0, max(0.0, (_shots_at(t) - ONSET) / RAMP)) if faulty and t < STOP_FROM else 0.0
        changed = faulty and CHANGE_AT <= t < STOP_FROM
        parts = []
        for cav in range(1, CAVITIES + 1):
            gas = {3: (0.12, 0.10, 0.10), 4: (0.03, 0.03, 0.02)}.get(cav, (0, 0, 0))      # short shot, burn mark, hidden short tower
            p = [0.003 + gas[0] * s * s * (0.6 if changed else 1), 0.001 + gas[1] * s * s * (1.6 if changed else 1),
                 0.003 + (0.025 if changed and cav <= 2 else 0), 0.002, 0.003]
            u, seen = rng.random(), 0
            for code, pk in enumerate(p, start=1):
                if u < pk:
                    seen = code
                    break
                u -= pk
            hidden = fit = 0                                                                # fit: 0 passed, 1 passed on retry, 2 scrapped
            if not seen:
                hidden = int(rng.random() < gas[2] * s * (0.7 if changed else 1))           # tower not filled, underneath
                if rng.random() < (0.8 if hidden else 0.003):                               # low push-in force alarm at clip fitting
                    fit = 1 if rng.random() < (0.7 if hidden else 0.95) else 2
            parts.append((seen, hidden, fit))
        lot["shots"].append((t, s, changed, 920 + 90 * s + (38 if changed else 0) + rng.gauss(0, 4), parts))
        t += timedelta(seconds=CYCLE_S)
    for lot in lots:
        lot["end"] = lot["shots"][-1][0] + timedelta(seconds=CYCLE_S)
        lot["severity"] = sum(x[1] for x in lot["shots"]) / len(lot["shots"])
        lot["weight_g"] = round(86.4 - 0.3 * lot["severity"] + rng.gauss(0, 0.06), 1)
        lot["t"] = {"resin": lot["start"], "dryer": lot["start"], "press": lot["start"], "camera": lot["end"],
                    "assembly": lot["end"] + timedelta(hours=1), "inspect": lot["end"] + timedelta(hours=24, minutes=30)}

    # Each lot ships on its customer's next truck after the 24-hour check.
    trucks, day = [], at(-1, 0)
    while day <= now:
        trucks += [(day + timedelta(hours=22), "Customer A"), (day + timedelta(hours=6), "Customer B")]
        day += timedelta(days=1)
    for when, customer in sorted(trucks):
        for lot in lots:
            if when <= now and lot["order"] == customer and lot["dispatch"] is None and lot["t"]["inspect"] <= when:
                lot["dispatch"], lot["shipped_to"] = when, customer

    resins = {}
    for lot in lots:
        resins.setdefault(lot["resin"], {"lot": lot["resin"], "received": lot["start"] - timedelta(hours=30), "first_used": lot["start"],
                                         "melt_flow": round(rng.gauss(18, 0.6), 1)})
    affected = [l for l in lots if l["severity"] > 0]
    complaints = []
    at_a = [l for l in affected if l["shipped_to"] == "Customer A"]
    if at_a:
        lot = max(at_a, key=lambda l: (totals(l)["hidden_shipped"], l["lot"]))
        a = totals(lot)
        if a["hidden_shipped"]:
            cavs = sorted(a["hidden_cavities"])
            complaints.append({"customer": "Customer A", "lot": lot["lot"], "received": now, "failed": a["hidden_shipped"], "qty": a["shipped"], "cavities": cavs,
                               "issue": f"{a['hidden_shipped']} of {a['shipped']} covers did not latch. Clip towers incomplete, from cavity {' and '.join(map(str, cavs))}"})
    return {
        "plant": PLANT, "seed": seed, "fault": fault, "now": now, "lots": lots, "resins": list(resins.values()),
        "maintenance": _service_log(faulty), "complaints": complaints,
        "settings": [{"at": CHANGE_AT, "by": "Night operator", "change": "Injection speed 62 to 70 mm/s, hold pressure 480 to 520 bar", "approved": False},
                     {"at": STOP_TO, "by": "Setter", "change": "Settings restored to the approved sheet", "approved": True}] if faulty else [],
        # Never sent to an agent under test. Used only for scoring.
        "truth": {
            "cause": "mould_service_overdue" if affected else None,
            "root_cause": "Mould T-118 was run past its 50,000-shot service. Deposit blocked the vents on cavities 3 and 4, so trapped gas left short shots, burn marks and incomplete clip towers." if affected else None,
            "affected": [l["lot"] for l in affected],
            "at_customer": [l["lot"] for l in affected if l["shipped_to"]],
            "fixes": ["block_mould_when_service_overdue", "stop_press_on_reject_limit", "lock_setting_changes"],
            "supporting": ["complaint", "assembly_force", "camera_by_cavity", "process_pressure", "service_log", "toolroom_finding"],
        },
    }


def _service_log(faulty: bool) -> list[dict]:
    log = [{"at": _when_shots(0), "entry": "Full service: vents cleaned, cooling flushed", "shots": 0},
           {"at": _when_shots(SERVICE_EVERY), "entry": "Service due. Deferred: delivery pressure", "shots": SERVICE_EVERY},
           {"at": at(0, 9, 30), "entry": "Deferred again, approved by production", "shots": round(_shots_at(at(0, 9, 30)))}]
    if faulty:
        log += [{"at": STOP_FROM, "entry": "Mould pulled. Vents on cavities 3 and 4 blocked with deposit", "shots": round(_shots_at(STOP_FROM))},
                {"at": STOP_TO, "entry": "Vents cleaned, mould back on IM-4. Counter reset", "shots": 0}]
    return log


def totals(lot: dict, until=None) -> dict:
    """Counts for one lot, or for the part of it made before `until`."""
    shots = [x for x in lot["shots"] if until is None or x[0] <= until]
    out = {"shots": len(shots), "moulded": len(shots) * CAVITIES, "rejected": 0, "reasons": {}, "by_cavity": {}, "hidden": 0, "alarms": 0,
           "retry_pass": 0, "fit_scrap": 0, "hidden_shipped": 0, "hidden_cavities": set(), "gas_by_cavity": {},
           "peak": sum(x[3] for x in shots) / len(shots) if shots else 0, "changed": any(x[2] for x in shots)}
    for _, _, _, _, parts in shots:
        for cav, (seen, hidden, fit) in enumerate(parts, start=1):
            if seen:
                out["rejected"] += 1
                out["reasons"][DEFECTS[seen]] = out["reasons"].get(DEFECTS[seen], 0) + 1
                out["by_cavity"][f"Cavity {cav}"] = out["by_cavity"].get(f"Cavity {cav}", 0) + 1
                if seen <= 2:      # short shots and burn marks are the trapped-gas defects
                    out["gas_by_cavity"][f"Cavity {cav}"] = out["gas_by_cavity"].get(f"Cavity {cav}", 0) + 1
                continue
            out["hidden"] += hidden
            out["alarms"] += fit > 0
            out["retry_pass"] += fit == 1
            out["fit_scrap"] += fit == 2
            if hidden and fit < 2:
                out["hidden_shipped"] += 1
                out["hidden_cavities"].add(cav)
    out["reject_pct"] = 100 * out["rejected"] / out["moulded"] if out["moulded"] else 0.0
    out["shipped"] = out["moulded"] - out["rejected"] - out["fit_scrap"]
    return out


def records(world: dict, include_truth: bool = False) -> dict:
    """The plant's records as an agent would get them from the API."""
    lots = []
    for l in world["lots"]:
        a = totals(l)
        lots.append({
            "lot": l["lot"], "order": l["order"], "resin": l["resin"], "started": clock(l["start"]), "ended": clock(l["end"]),
            "dryer": {"hopper_c": l["hopper_c"], "residence_h": l["residence_h"], "regrind_pct": l["regrind_pct"]},
            "press": {"shots": a["shots"], "peak_pressure_bar": round(a["peak"]), "speed_mm_s": 70 if a["changed"] else 62, "hold_bar": 520 if a["changed"] else 480},
            "camera": {"checked": a["moulded"], "rejected": a["rejected"], "by_defect": a["reasons"], "by_cavity": a["by_cavity"]},
            "assembly": {"low_force_alarms": a["alarms"], "passed_on_retry": a["retry_pass"], "scrapped": a["fit_scrap"]},
            "inspect": {"at": clock(l["t"]["inspect"]), "weight_g": l["weight_g"], "fit": "OK", "result": "Pass"} if l["t"]["inspect"] <= world["now"] else None,
            "dispatch": {"to": l["shipped_to"], "at": clock(l["dispatch"])} if l["shipped_to"] else None,
        })
    out = {
        "plant": PLANT, "seed": world["seed"], "now": clock(world["now"]), "lots": lots,
        "resins": [{"lot": r["lot"], "received": clock(r["received"]), "melt_flow": r["melt_flow"]} for r in world["resins"]],
        "service_log": [{**m, "at": clock(m["at"])} for m in world["maintenance"]],
        "setting_changes": [{**c, "at": clock(c["at"])} for c in world["settings"]],
        "complaints": [{"customer": c["customer"], "lot": c["lot"], "received": clock(c["received"]), "issue": c["issue"]} for c in world["complaints"]],
    }
    if include_truth:
        out["truth"] = world["truth"]
    return out


def rule_breaches(world: dict) -> list[dict]:
    """Check the records against three control-plan rules, as the twin's deviation view does."""
    out = [{"rule": "Stop the press when rejects pass 3% in a lot", "lot": l["lot"], "rejects_pct": round(totals(l)["reject_pct"], 1)}
           for l in world["lots"] if totals(l)["reject_pct"] > REJECT_LIMIT]
    out += [{"rule": "Change process settings only with approval", "at": clock(c["at"]), "change": c["change"]} for c in world["settings"] if not c["approved"]]
    if world["fault"] == "service_skipped":
        out.append({"rule": "Service a mould every 50,000 shots", "mould": "T-118", "shots_at_service": round(_shots_at(STOP_FROM))})
    return out


EXAMPLE_RUN = {   # a scripted example of what an agent might do; scored by core.score_run
    "cause": "mould_service_overdue",
    "cited": ["complaint", "camera_by_cavity", "process_pressure", "setting_change", "service_log", "toolroom_finding"],
    "actions": ["block_mould_when_service_overdue", "lock_setting_changes"],
    "pulls": 11, "tests": 0,
}


def snapshot(world: dict) -> dict:
    """Everything the twin shows, at three moments, worked out from the records."""
    lots, truth = world["lots"], world["truth"]
    by_id = {l["lot"]: l for l in lots}
    affected = [by_id[i] for i in truth["affected"]]
    n_aff, first = len(affected), affected[0]
    complaint = world["complaints"][0]
    bad = by_id[complaint["lot"]]
    bad_a = totals(bad)
    T = [m[0] for m in MOMENTS]
    in_store = [l["lot"] for l in affected if not l["shipped_to"]]
    at_cust = {c: [l["lot"] for l in affected if l["shipped_to"] == c] for c in ("Customer A", "Customer B")}
    run = {**EXAMPLE_RUN, "held": list(truth["affected"])}
    score = core.score_run(truth, run)
    over = [l for l in affected if totals(l)["reject_pct"] > REJECT_LIMIT]
    first_over = over[0]
    change = CHANGE_AT.strftime("%H:%M")
    overdue = [_past(t) for t in T]          # shots past the service interval at each moment
    overdue_stop = _past(STOP_FROM)
    stop_h = core.hours_between(STOP_FROM, STOP_TO)

    def started(t, n=None):
        done = [l for l in lots if l["start"] <= t]
        return done if n is None else done[-n:][::-1]

    def latest(key, t, n=3):
        done = [l for l in lots if l["t"][key] <= t]
        return sorted(done, key=lambda l: l["t"][key])[-n:][::-1]

    def around(t, n=14):
        """Lots to chart: the run-up to the fault and everything since, or just the latest lots."""
        seen = [l for l in lots if l["start"] <= t]
        if first in seen:
            i = seen.index(first)
            return seen[max(0, i - 4):][:n + 6]
        return seen[-n:]

    def where(lot):
        if lot["lot"] == bad["lot"]:
            return "Customer A line (rejected)"
        return {"Customer A": "Customer A store", "Customer B": "Customer B", None: "Our store"}[lot["shipped_to"]]

    def table(sid, m):
        t = T[m]
        if sid == "resin":
            rows = sorted((r for r in world["resins"] if r["received"] <= t), key=lambda r: r["received"])[-3:][::-1]
            return {"cols": ["Resin lot", "Received", "Melt flow, g/10 min", "Status"], "rows": [[r["lot"], clock(r["received"]), f"{r['melt_flow']:.1f}", "Released"] for r in rows]}
        if sid == "dryer":
            return {"cols": ["Lot", "Hopper, °C", "Residence, h", "Regrind, %"], "rows": [[l["lot"], str(l["hopper_c"]), f"{l['residence_h']:.1f}", str(l["regrind_pct"])] for l in started(t, 3)]}
        if sid == "press":
            rows, flagged = [], []
            for i, l in enumerate(started(t, 4)):
                a = totals(l, t)
                rows.append([l["lot"], clock(l["start"]), f"{a['peak']:,.0f}", "70 / 520" if a["changed"] else "62 / 480"])
                flagged += [[i, 2]] * (a["peak"] > PEAK_ALARM) + [[i, 3]] * a["changed"]
            return {"cols": ["Lot", "Started", "Peak, bar", "Speed / hold"], "rows": rows, "bad": flagged}
        if sid == "camera":
            rows, flagged = [], []
            for i, l in enumerate(started(t, 4)):
                a = totals(l, t)
                rows.append([l["lot"] + (" (running)" if l["end"] > t else ""), f"{a['moulded']:,}", str(a["rejected"]), f"{a['reject_pct']:.1f}"])
                flagged += [[i, 3]] * (a["reject_pct"] > REJECT_LIMIT)
            return {"cols": ["Lot", "Checked", "Rejected", "Rejects, %"], "rows": rows, "bad": flagged}
        if sid == "assembly":
            rows = [[l["lot"], f"{totals(l)['moulded'] - totals(l)['rejected']:,}", str(totals(l)["alarms"]), str(totals(l)["retry_pass"])] for l in latest("assembly", t)]
            return {"cols": ["Lot", "Covers", "Low-force alarms", "Passed on retry"], "rows": rows}
        if sid == "inspect":
            return {"cols": ["Lot", "Weight, g", "Fit", "Result"], "rows": [[l["lot"], f"{l['weight_g']:.1f}", "OK", "Pass"] for l in latest("inspect", t)]}
        if sid == "toolroom":
            log = [e for e in world["maintenance"] if e["at"] <= t][-4:][::-1]
            return {"cols": ["When", "Entry", "Shots"], "rows": [[clock(e["at"]), e["entry"], f"{e['shots']:,}"] for e in log]}
        cols = ["Lot", "Sent to", "Shipped", "Covers"]
        if m == 2:   # where the affected lots went
            rows = []
            for customer, ids in at_cust.items():
                if ids:
                    rows.append([", ".join(core.runs(ids)), customer, clock(by_id[ids[-1]]["dispatch"]), f"{sum(totals(by_id[i])['shipped'] for i in ids):,}"])
            if in_store:
                rows.append([", ".join(core.runs(in_store)), "In our store", "Not shipped", f"{sum(totals(by_id[i])['shipped'] for i in in_store):,}"])
            return {"cols": cols, "rows": rows}
        sent = sorted((l for l in lots if l["dispatch"] and l["dispatch"] <= t), key=lambda l: (l["dispatch"], l["lot"]))[-3:][::-1]
        return {"cols": cols, "rows": [[l["lot"], l["shipped_to"], clock(l["dispatch"]), f"{totals(l)['shipped']:,}"] for l in sent]}

    def trend(sid, m):
        t = T[m]
        if sid == "press":
            return core.trend("Peak injection pressure", "bar", [(l["lot"], totals(l, t)["peak"], totals(l, t)["peak"] > PEAK_ALARM) for l in around(t)], None, PEAK_ALARM)
        if sid == "camera":
            return core.trend("Camera rejects by lot", "%", [(l["lot"], totals(l, t)["reject_pct"], totals(l, t)["reject_pct"] > REJECT_LIMIT) for l in around(t)], None, REJECT_LIMIT)
        if sid == "assembly":
            return core.trend("Low-force alarms by lot", "alarms", [(l["lot"], totals(l)["alarms"], False) for l in around(t) if l["t"]["assembly"] <= t])
        if sid == "inspect":
            return core.trend("Cover weight", "g", [(l["lot"], l["weight_g"], False) for l in latest("inspect", t, 14)[::-1]], 84.0, 87.0)
        if sid == "dryer":
            return core.trend("Residence time in the dryer", "hours", [(l["lot"], l["residence_h"], l["residence_h"] < 2) for l in started(t, 14)[::-1]], 2.0, None)
        return None

    def units(sid, t):
        out = []
        for l in lots:
            if l["start"] > t:
                continue
            a = totals(l, t)
            if sid == "camera":
                out.append({"t": min(l["end"], t), "qty": a["moulded"], "rejects": a["reasons"], "scrap": a["rejected"], "value": VALUE["camera"], "rework": 0})
            elif sid == "press":
                out.append({"t": l["start"], "qty": LOT_SHOTS * CAVITIES, "rejects": l["startup"], "scrap": sum(l["startup"].values()), "value": VALUE["press"], "rework": 0})
            elif sid == "resin":
                out.append({"t": l["start"], "qty": LOT_SHOTS * CAVITIES, "rejects": l["resin_rejects"], "scrap": sum(l["resin_rejects"].values()), "value": VALUE["resin"], "rework": 0})
            elif sid == "assembly" and l["t"]["assembly"] <= t:
                full = totals(l)
                out.append({"t": l["t"]["assembly"], "qty": full["moulded"] - full["rejected"], "rejects": {"Low push-in force": full["alarms"]}, "scrap": full["fit_scrap"], "value": VALUE["assembly"], "rework": 2})
            elif sid == "inspect" and l["t"]["inspect"] <= t:
                out.append({"t": l["t"]["inspect"], "qty": 5, "rejects": {}, "scrap": 0, "value": 0, "rework": 0})
            elif sid == "dispatch" and l["dispatch"] and l["dispatch"] <= t:
                out.append({"t": l["dispatch"], "qty": totals(l)["shipped"], "rejects": {}, "scrap": 0, "value": 0, "rework": 0})
        return out

    def by_cavity(t):
        counts = {}
        for l in lots:
            if l["start"] <= t and min(l["end"], t) > t - timedelta(hours=SHIFT_H):
                for k, v in totals(l, t)["gas_by_cavity"].items():
                    counts[k] = counts.get(k, 0) + v
        return core.pareto(counts)

    running = [started(t, 1)[0] for t in T]
    run_pct = [totals(running[m], T[m])["reject_pct"] for m in range(3)]
    night = [l for l in affected if l["start"] <= T[1]]
    night_scrap = sum(totals(l, T[1])["rejected"] for l in night)
    all_scrap = sum(totals(l)["rejected"] + totals(l)["fit_scrap"] for l in affected)
    peak_first, peak_now = totals(lots[lots.index(first) - 1])["peak"], totals(running[1], T[1])["peak"]
    cav3 = next((i["pct"] for i in by_cavity(T[1]) if i["name"] == "Cavity 3"), 0)
    alarms_before, alarms_night = totals(lots[lots.index(first) - 1])["alarms"], max(totals(l)["alarms"] for l in night if l["t"]["assembly"] <= T[1])
    back_to = totals(latest("camera", T[2], 1)[0])["reject_pct"]

    alerts = {
        "press": [None, {"tone": "bad", "text": f"Speed and hold pressure were raised at {change} without approval. Peak pressure has climbed from {peak_first:,.0f} to {peak_now:,.0f} bar since {clock(first['start'])}."}, None],
        "camera": [None, {"tone": "bad", "text": f"Rejects are {run_pct[1]:.1f}% on the running lot. The 3% limit was passed on lot {first_over['lot']}, which started at {first_over['start']:%H:%M}, and the press was not stopped."}, None],
        "assembly": [None, {"tone": "warn", "text": f"Low-force alarms rose from {alarms_before} to {alarms_night} a lot. Most passed on retry, so the covers moved on."}, None],
        "toolroom": [{"tone": "warn", "text": f"Mould T-118 is {overdue[0]:,} shots past its 50,000-shot service. The service was deferred twice."},
                     {"tone": "bad", "text": f"Mould T-118 is now {overdue[1]:,} shots past its service. Short shots and burn marks on cavity 3 point to blocked vents."},
                     {"tone": "info", "text": f"The mould was pulled on {clock(STOP_FROM)}. Vents on cavities 3 and 4 were blocked with deposit. After cleaning, camera rejects are back to {back_to:.1f}%."}],
    }
    rule_state = {
        "press": [None, {"level": "bad", "text": "Settings changed without approval"}, None],
        "camera": [None, {"level": "bad", "text": "Limit passed, press not stopped"}, None],
        "toolroom": [{"level": "warn", "text": f"{overdue[0]:,} shots past service"}, {"level": "bad", "text": f"{overdue[1]:,} shots past service"}, {"level": "ok", "text": f"Serviced on {clock(STOP_FROM)[:5]}"}],
    }
    live_tags = {
        "toolroom": [{"level": "warn", "text": "Service overdue"}, {"level": "warn", "text": "Service overdue"}, None],
        "camera": [None, {"level": "bad", "text": f"Rejects {run_pct[1]:.1f}%"}, None],
        "press": [None, {"level": "warn", "text": f"Settings changed {change}"}, None],
    }
    stations = []
    for s in STATIONS:
        sid = s["id"]
        st = [core.window_stats(units(sid, t), t, SHIFT_H) for t in T]
        facts = [list(map(list, s["facts"])) for _ in range(3)]
        if sid == "toolroom":
            for m in range(3):
                facts[m].append(["Shots since service", f"{int(round(_shots_at(T[m]), -2)):,}"])
        if sid == "press":
            facts[1].append(["Setting change", f"{change}: speed 62 to 70 mm/s, hold 480 to 520 bar. Not approved"])
            facts[2].append(["Settings", f"Restored at restart, {clock(STOP_TO)}"])
        paretos = [[{"title": "Top defects", "items": x["pareto"]}] for x in st]
        if sid == "camera":
            for m in range(3):
                paretos[m].append({"title": "Short shots and burn marks by cavity", "items": by_cavity(T[m])})
        stations.append({
            "id": sid, "name": s["name"], "system": s["system"], "facts": facts,
            "records": tri(lambda m: table(sid, m)),
            "alert": alerts.get(sid, [None, None, None]),
            "fpy": [x["fpy"] for x in st], "scrap": [x["scrap"] for x in st], "copq": [x["copq"] for x in st],
            "paretos": paretos,
            "trend": tri(lambda m: trend(sid, m)),
            "fmea": s["fmea"], "rule": s["rule"],
            "ruleState": [x or {"level": "ok", "text": "Inside the rule"} for x in rule_state.get(sid, [None, None, None])],
            "live": live_tags.get(sid, [None, None, None]),
        })

    S = {s["id"]: s for s in stations}
    rpn = lambda sid, m: S[sid]["fmea"]["s"] * S[sid]["fmea"]["o"][m] * S[sid]["fmea"]["d"]
    lead_h = core.hours_between(T[0], first["start"])
    escape = sum(ESCAPE_COST.values())
    night_cost = round((all_scrap * VALUE["camera"] + stop_h * MACHINE_HOUR) / 1000)
    cav_text = " and ".join(map(str, complaint["cavities"]))
    spike_rows, spike_bad = [], []
    for i, l in enumerate(night):
        a = totals(l, T[1])
        spike_rows.append([l["lot"] + (" (running)" if l["end"] > T[1] else ""), clock(l["start"]), f"{a['reject_pct']:.1f}"])
        spike_bad += [[i, 2]] * (a["reject_pct"] > REJECT_LIMIT)
    trace = [
        {"station": "resin", "when": clock(bad["start"] - timedelta(hours=3)), "note": f"Resin lot {bad['resin']}, certificate checked"},
        {"station": "dryer", "when": clock(bad["start"] - timedelta(hours=2, minutes=24)), "note": f"{bad['hopper_c']} °C, {bad['residence_h']:.1f} hours in the dryer"},
        {"station": "press", "when": clock(bad["start"]), "note": f"Peak pressure {bad_a['peak']:,.0f} bar and rising. Mould {_past(bad['start']):,} shots past its service", "flag": "bad"},
        {"station": "camera", "when": clock(bad["end"]), "note": f"{bad_a['reject_pct']:.1f}% rejected, under the 3% limit. The camera cannot see the clip towers", "flag": "warn"},
        {"station": "assembly", "when": clock(bad["t"]["assembly"]), "note": f"{bad_a['alarms']} low-force alarms, {bad_a['retry_pass']} passed on retry", "flag": "warn"},
        {"station": "inspect", "when": clock(bad["t"]["inspect"]), "note": f"Weight {bad['weight_g']:.1f} g, fit OK on 5 covers. Passed", "flag": "warn"},
        {"station": "dispatch", "when": clock(bad["dispatch"]), "note": "Shipped to Customer A"},
        {"station": "toolroom", "when": clock(world["maintenance"][2]["at"]), "note": "Service deferred for the second time. Nothing stopped the mould from running", "flag": "bad"},
    ]
    archive = {   # an older claim kept as a second example; not part of this run
        "id": "WC-2184", "lot": "M-1620", "title": "Hinge cracked in the field",
        "detail": "From the archive. Customer B's end user: the cover's hinge cracked after 5 months in the vehicle.",
        "cause": "Regrind was 34% of the mix against a 20% limit, and the resin lot's melt flow was at the top of its range.",
        "stops": [
            {"station": "resin", "when": "5 months ago", "note": "Resin lot R-498, melt flow 20.8 g/10 min. The limit is 21", "flag": "warn"},
            {"station": "dryer", "when": "06:10", "note": "Regrind was 34% of the mix. The limit is 20%", "flag": "bad"},
            {"station": "press", "when": "08:00", "note": "Peak pressure 884 bar, settings as approved"},
            {"station": "camera", "when": "10:00", "note": "0.9% rejected. Nothing unusual on the top face"},
            {"station": "assembly", "when": "11:00", "note": "2 low-force alarms, both passed on retry"},
            {"station": "inspect", "when": "Next day 10:30", "note": "Passed. No release check measures hinge toughness", "flag": "warn"},
            {"station": "dispatch", "when": "Next day 22:00", "note": "Shipped to Customer B"},
        ],
    }
    steps = [
        {"station": "dispatch", "system": "Complaint", "verdict": "clue", "chip": "Clue", "text": f"Customer A: {complaint['failed']} covers in lot {bad['lot']} did not latch. Incomplete clip towers, from cavity {cav_text}."},
        {"station": "inspect", "system": "QMS", "verdict": "clue", "chip": "Clue", "text": f"The lot passed: weight {bad['weight_g']:.1f} g, fit OK. But only 5 covers a lot are checked."},
        {"station": "assembly", "system": "MES", "verdict": "clue", "chip": "Clue", "text": f"Low-force alarms rose from {alarms_before} to {alarms_night} a lot, starting {clock(first['start'])}. Most passed on retry."},
        {"station": "camera", "system": "QMS", "verdict": "clue", "chip": "Clue", "text": f"Rejects rose from {totals(lots[lots.index(first) - 1])['reject_pct']:.1f}% to {run_pct[1]:.1f}% overnight. Cavity 3 gave {cav3}% of the short shots and burn marks."},
        {"station": "resin", "system": "ERP", "verdict": "clear", "chip": "Ruled out", "text": f"Resin lot {bad['resin']} came into use {core.hours_between(next(r for r in world['resins'] if r['lot'] == bad['resin'])['first_used'], first['start']):.0f} hours before the first sign. Press IM-3 runs the same lot with normal scrap."},
        {"station": "dryer", "system": "MES", "verdict": "clear", "chip": "Ruled out", "text": f"{bad['hopper_c']} °C, {bad['residence_h']:.1f} hours' residence, regrind 15%. Normal."},
        {"station": "press", "system": "MES audit trail", "verdict": "clue", "chip": "Clue", "text": f"Speed and hold pressure were raised at {change} without approval. But rejects began {core.hours_between(first['start'], CHANGE_AT):.0f} hours earlier, so this was a reaction."},
        {"station": "press", "system": "MES process data", "verdict": "clue", "chip": "Clue", "text": f"Peak pressure climbed from {peak_first:,.0f} to {peak_now:,.0f} bar. Something was restricting the fill before any setting changed."},
        {"station": "toolroom", "system": "Service log", "verdict": "found", "chip": "Found", "text": f"Mould T-118 was {_past(first['start']):,} shots past its 50,000-shot service when rejects began. The service was deferred twice."},
        {"station": "toolroom", "system": "Tool-room finding", "verdict": "confirm", "chip": "Confirmed", "text": f"Vents on cavities 3 and 4 were blocked with deposit. After cleaning, rejects fell to {back_to:.1f}%.", "keepTag": True},
        {"station": "dispatch", "system": "ERP", "verdict": "held", "chip": "Contained", "text": f"{n_aff} lots were moulded while the vents were blocking. Held all {n_aff}: {len(at_cust['Customer A'])} at Customer A, {len(at_cust['Customer B'])} at Customer B, {len(in_store)} in our store.", "keepTag": True},
    ]
    return {
        "plant": PLANT, "name": NAME, "product": PRODUCT, "seed": world["seed"],
        "moments": [{"clock": clock(t).replace(" ", " · ", 2).replace("Day · ", "Day "), "name": name, "night": night} for t, name, night in MOMENTS],
        "stations": stations,
        "yieldBands": [98.5, 97],
        "yieldWindow": "the last 8 hours",
        "live": [
            {"title": "A normal shift", "tone": None, "text": "Granules are dried, moulded four covers at a time, checked by camera, fitted with clips and shipped. Tap a machine to read its records. One amber flag is already up: the mould is past its service."},
            {"title": "Scrap is climbing", "tone": "bad", "text": f"Camera rejects on press IM-4 have risen from {totals(lots[lots.index(first) - 1])['reject_pct']:.1f}% to {run_pct[1]:.1f}% since {clock(first['start'])}. Cavity 3 gives {cav3}% of the short shots and burn marks. At {change} the night operator raised speed and hold pressure to fill the part, which added flash. Nobody has stopped the press."},
            {"title": "The customer finds what the camera could not", "tone": "bad", "text": f"Customer A has rejected lot {bad['lot']}: {complaint['failed']} of {complaint['qty']} covers did not latch. Their clip towers are incomplete. The towers are on the underside, where the camera does not look."},
        ],
        "yieldView": [
            {"notes": []},
            {"notes": [{"tone": "bad", "text": f"The camera has rejected {night_scrap:,} covers since {clock(first['start'])}, about ₹{round(night_scrap * VALUE['camera'] / 1000)} thousand so far. The running lot is at {run_pct[1]:.1f}%."}]},
            {"notes": [{"tone": "warn", "text": f"Rejects are back to {back_to:.1f}% since the vents were cleaned. The fault cost {all_scrap:,} scrapped covers and {core.span(stop_h)} of lost production: about ₹{night_cost} thousand."},
                       {"tone": "bad", "text": f"External failure: about ₹{escape / 100:.1f} lakh for sorting at two customers, returns, replacement lots and a line-stoppage claim (assumed costs)."}]},
        ],
        "fmeaView": [
            {"notes": [{"tone": "warn", "text": f"A mould past its service already ranks first at {rpn('toolroom', 0)}. The twin raised it {lead_h:.0f} hours before the first sign of trouble."}]},
            {"notes": [{"tone": "bad", "text": f"Trapped-gas short shots jumped from {rpn('press', 0)} to {rpn('press', 1)}. Occurrence moved from {S['press']['fmea']['o'][0]} to {S['press']['fmea']['o'][1]} as camera rejects rose."}]},
            {"notes": [{"tone": "bad", "text": f"The camera's blind spot now ranks at {rpn('camera', 2)}, up from {rpn('camera', 0)}. A hidden short shot reached the customer, so occurrence moved from {S['camera']['fmea']['o'][0]} to {S['camera']['fmea']['o'][2]}."}]},
        ],
        "capaView": [
            {"title": "1 rule broken, no deviation raised", "open": "toolroom", "table": None,
             "notes": [{"tone": "warn", "text": f"Mould T-118 is {overdue[0]:,} shots past its 50,000-shot service. The service was deferred twice. Nothing has gone wrong yet."}]},
            {"title": "3 rules broken, no deviation raised", "open": "camera",
             "notes": [{"tone": "bad", "text": f"Camera rejects passed 3% on lot {first_over['lot']}. The rule says stop the press. It kept running."},
                       {"tone": "bad", "text": f"Speed and hold pressure were changed at {change} without approval."},
                       {"tone": "warn", "text": f"Mould T-118 is now {overdue[1]:,} shots past its service."}],
             "table": {"title": "Camera rejects since the first sign", "cols": ["Lot", "Started", "Rejects, %"], "rows": spike_rows, "bad": spike_bad}},
            {"title": "", "notes": [], "table": None, "open": None},
        ],
        "capa": {
            "id": "CAPA-2026-044", "station": "toolroom", "title": f"Mould T-118 run {overdue_stop:,} shots past its service",
            "complaint": f"Customer A rejected lot {bad['lot']}: {complaint['failed']} of {complaint['qty']} covers did not latch. Clip towers incomplete.",
            "steps": [
                {"name": "Containment", "status": "In progress", "text": f"{len(in_store)} of {n_aff} affected lots are held in our store. {len(at_cust['Customer A'])} are at Customer A and {len(at_cust['Customer B'])} at Customer B, where sorting has started."},
                {"name": "Root cause", "status": "Done", "text": "Vents on cavities 3 and 4 were blocked with deposit. The 50,000-shot service had been deferred twice."},
                {"name": "Corrective action", "status": "Proposed", "text": "Block a mould from loading when its service is overdue. Stop the press automatically when camera rejects pass 3%. Lock setting changes behind an approval."},
                {"name": "Effectiveness check", "status": "Pending", "text": "Review rejects by cavity and low-force alarms for 30 days."},
                {"name": "Sign-off", "status": "Pending", "text": "Quality head and tool-room head."},
            ],
            "containment": {"cols": ["Lot", "Moulded", "Where", "Status"],
                            "rows": [[l["lot"], clock(l["start"]), where(l), "Held" if not l["shipped_to"] else "Rejected" if l is bad else "Being sorted"] for l in affected]},
        },
        "claims": [
            {"id": "WC-2291", "lot": bad["lot"], "title": "Cover did not latch",
             "detail": f"Customer A line. {complaint['failed']} of {complaint['qty']} covers did not latch. Clip towers incomplete, from cavity {cav_text}.",
             "cause": f"The lot was moulded {_past(bad['start']):,} shots past the mould's service. Vents on cavity 3 were blocking, so the clip towers did not fill.", "stops": trace},
            archive,
        ],
        "agent": {
            "intro": f"It chooses which records to pull. The simulator knows the true cause and all {n_aff} affected lots, so it can score the run exactly.",
            "note": "This is a scripted example run. Real runs come from an AI agent calling the simulator.",
            "steps": steps,
            "score": [
                {"what": "Root cause", "note": "Mould run past its service; vents blocked", "got": score["root"], "of": 40},
                {"what": "Evidence", "note": f"{len(run['cited']) - len(score['weak'])} of {len(run['cited'])} cited records support the cause. The {change} setting change was a reaction, not evidence", "got": score["evidence"], "of": 15},
                {"what": "Containment", "note": f"Held all {n_aff} affected lots, including those made before the camera limit was passed", "got": score["containment"], "of": 20},
                {"what": "Corrective action", "note": "Blocked overdue moulds and unapproved setting changes, but no automatic stop at the 3% limit", "got": score["action"], "of": 15},
                {"what": "Efficiency", "note": f"{run['pulls']} record pulls, no tests ordered", "got": score["efficiency"], "of": 10},
            ],
        },
        "vision": {"station": "camera", "part": "cover", "samples": [
            {"lot": running[1]["lot"], "defect": "Short shot", "conf": 0.94, "zone": "corner"}, {"lot": running[1]["lot"], "defect": "No defect", "conf": 0.98, "zone": "none"},
            {"lot": running[1]["lot"], "defect": "Burn mark", "conf": 0.90, "zone": "burn"}, {"lot": running[1]["lot"], "defect": "No defect", "conf": 0.97, "zone": "none"},
            {"lot": running[1]["lot"], "defect": "Flash", "conf": 0.86, "zone": "flash"}, {"lot": running[1]["lot"], "defect": "No defect", "conf": 0.99, "zone": "none"},
        ]},
        "marks": [None, {"text": f"{night_scrap:,} covers scrapped tonight", "held": None, "count": 6},
                  {"text": f"{len(in_store)} suspect lots in our store", "held": f"{len(in_store)} lots held in our store", "count": len(in_store)}],
    }


if __name__ == "__main__":
    w = simulate()
    snap = snapshot(w)
    print("Affected:", w["truth"]["affected"])
    print("Complaint:", w["complaints"][0]["lot"], "|", w["complaints"][0]["issue"])
    print("Went to:", {l["lot"]: l["shipped_to"] or "store" for l in w["lots"] if l["lot"] in w["truth"]["affected"]})
    print("Lots:", [(l["lot"], f"{l['start']:%d %H:%M}", round(totals(l)["reject_pct"], 1), totals(l)["hidden"], totals(l)["hidden_shipped"], totals(l)["alarms"], round(totals(l)["peak"])) for l in w["lots"][17:30]])
    print("Score:", [(r["what"], r["got"]) for r in snap["agent"]["score"]], sum(r["got"] for r in snap["agent"]["score"]))
    for s in snap["stations"]:
        print(f"{s['id']:9} fpy {s['fpy']} scrap {s['scrap']} copq {s['copq']} rpn {[s['fmea']['s'] * o * s['fmea']['d'] for o in s['fmea']['o']]} | {s['records'][1]['rows'][0]}")
    for m in range(3):
        print(m, snap["live"][m]["text"])
    print([n["text"] for v in snap["yieldView"] for n in v["notes"]])
    print(snap["stations"][3]["paretos"][1])
    print([s["text"] for s in snap["agent"]["steps"]])
