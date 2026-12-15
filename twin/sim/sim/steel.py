"""Virtual stainless steel plant: grade 304 cold-rolled coils, 2B finish, for deep drawing.

simulate() runs the plant for four days and can hide one fault in it: a burner in zone 3 of the
cold annealing furnace trips at night, the strip runs below its annealing temperature, and the line
is not slowed. Night coils are released on the line record because the lab works days, so the
under-annealed coils ship. snapshot() turns the records into what the twin shows at three moments.
Everything is simulated; no company's process or data is used.
"""
from __future__ import annotations

import random
from datetime import timedelta

from . import core
from .core import at, clock, span, tri

PLANT, NAME, PRODUCT = "steel", "Virtual stainless steel plant", "Grade 304 cold-rolled coils, 2B finish"
COIL_T = 20                               # tonnes in a coil
QTY = COIL_T * 10                         # counted in 100 kg units for yield maths
COIL_GAP = timedelta(minutes=25)
T_LO, T_HI = 1040, 1100                   # control plan: strip temperature in the annealing furnace, °C
HARD_MAX, ELONG_MIN = 92, 40              # release limits: hardness HRB, elongation %
LAB_FROM, LAB_TO = 6, 22                  # the lab tests coils annealed between these hours; night coils go on the line record
ORDERS = ["Customer A"] * 4 + ["Customer C"] * 2 + ["Customer B"]
FAULT_FROM, FAULT_TO = at(1, 23, 10), at(2, 4, 40)
MOMENTS = [(at(1, 9, 30), "Normal shift", False), (at(2, 4, 20), "Hidden fault", True), (at(4, 10, 40), "Customer rejection", False)]
ESCAPE_COST = {"Sorting blanks at Customer A": 120, "Return freight": 95, "Replacement coils": 1450, "Press downtime claim": 600}   # rupees, thousand

STATIONS = [
    dict(id="melt", name="Melt shop", system="MES · melt shop", off=-26,
         facts=[("Furnaces", "Electric arc EAF-1, then AOD-1 converter"), ("Grade 304", "Cr 18.0–20.0 %, Ni 8.0–10.5 %, C ≤ 0.07 %"), ("Heat size", "About 80 t, four coils")],
         rule="Release a heat only with spectrometer chemistry inside the grade",
         fmea=dict(mode="Chemistry outside the grade", effect="Wrong strength or corrosion resistance", cause="Ferro-alloy addition error", control="Spectrometer on every heat", s=8, o=2, d=2),
         rate=0.002, scrap_share=0.8, value=16000, rework=2000, reasons={"Chemistry correction": 55, "Temperature low at tap": 45}),
    dict(id="caster", name="Continuous caster", system="MES · caster", off=-24,
         facts=[("Slab", "200 × 1,250 mm"), ("Casting speed", "0.8 to 1.2 m/min"), ("Mould level control", "Automatic")],
         rule="Hold casting speed within 0.8 to 1.2 m/min",
         fmea=dict(mode="Slab surface crack", effect="Slivers on the finished coil", cause="Mould level swings", control="Slab inspection and grinding", s=6, o=3, d=4),
         rate=0.006, scrap_share=0.3, value=17000, rework=2500, reasons={"Surface crack (ground)": 50, "Oscillation marks": 30, "Inclusions": 20}),
    dict(id="hotmill", name="Hot strip mill", system="MES · hot mill", off=-20,
         facts=[("Mill", "Roughing + Steckel finishing"), ("Finishing temperature", "Above 950 °C"), ("Hot band", "3.0 mm")],
         rule="Finish rolling above 950 °C",
         fmea=dict(mode="Edge cracks", effect="Edge trim loss, cracks at slitting", cause="Finishing temperature low", control="Edge inspection at coiling", s=6, o=3, d=4),
         rate=0.008, scrap_share=0.35, value=18000, rework=2500, reasons={"Edge crack": 46, "Scale pits": 32, "Thickness off": 22}),
    dict(id="hapl", name="Hot annealing and pickling", system="MES · HAPL", off=-14,
         facts=[("Annealing", "1,080 °C, then shot blast"), ("Pickling acid", "Nitric + hydrofluoric"), ("Acid check", "Every shift")],
         rule="Check pickling acid concentration every shift",
         fmea=dict(mode="Pickling stain or under-pickle", effect="Surface rejects after cold rolling", cause="Acid concentration drift", control="Titration every shift", s=5, o=3, d=4),
         rate=0.01, scrap_share=0.2, value=18500, rework=3000, reasons={"Pickling stain": 48, "Scale left": 34, "Over-pickle": 18}),
    dict(id="crm", name="Cold rolling mill", system="MES · cold mill", off=-6,
         facts=[("Mill", "20-high Sendzimir"), ("Reduction", "73 %, 3.0 → 0.8 mm"), ("Thickness limits", "0.76 to 0.84 mm")],
         rule="Gauge thickness along every coil",
         fmea=dict(mode="Thickness outside tolerance", effect="Press problems at the customer", cause="Roll wear or gauge drift", control="X-ray gauge along every coil", s=6, o=3, d=3),
         rate=0.012, scrap_share=0.25, value=19500, rework=3000, reasons={"Thickness off": 44, "Roll marks": 36, "Edge wave": 20}),
    dict(id="cal", name="Cold annealing line", system="Ignition · line PLC + MES", off=0,
         facts=[("Furnace", "Five gas-fired zones, then pickling"), ("Strip temperature", f"{T_LO:,} to {T_HI:,} °C"), ("Line speed", "40 m/min")],
         rule="Strip temperature 1,040 to 1,100 °C; slow the line if a zone drops",
         fmea=dict(mode="Strip under-annealed", effect="Hard, low-elongation coil cracks in deep drawing at the customer", cause="Burner trip while the line keeps its speed", control="Alarm on the line PLC only. Night coils are not lab-tested", s=8, o=2, d=7),
         rate=0.004, scrap_share=0.4, value=20500, rework=3500, reasons={"Surface stain": 60, "Strip break": 40}),
    dict(id="inspect", name="Inspection and testing", system="QMS · lab", off=2,
         facts=[("Tests", "Hardness, tensile, elongation, surface"), ("Release limits", f"Hardness ≤ {HARD_MAX} HRB, elongation ≥ {ELONG_MIN} %"), ("Lab hours", "06:00 to 22:00")],
         rule="Mechanical test before release; night coils released on the line record",
         fmea=dict(mode="Bad coil released", effect="A coil fails at the customer", cause="Night coils not lab-tested", control="Line record review", s=7, o=2, d=6),
         rate=0.01, scrap_share=0.3, value=21000, rework=2500, reasons={"Surface defect (camera)": 52, "Hardness high": 28, "Flatness": 20}),
    dict(id="dispatch", name="Coil dispatch", system="ERP · shipments", off=None,
         facts=[("Customers", "A (sinks) and B (exhaust) daily, C (tubes) on Friday"), ("Coil", f"{COIL_T} t")],
         rule="Scan every coil label at loading",
         fmea=dict(mode="Coil mixed at loading", effect="Traceability lost", cause="Manual labels", control="Scan check at loading", s=6, o=2, d=4),
         rate=0.0, scrap_share=0.0, value=21000, rework=0, reasons={}),
]
SPEC = {s["id"]: s for s in STATIONS}


def simulate(seed: int = 11, fault: str = "burner_trip", first: int = 2200, last: int = 2580, window: tuple | None = None) -> dict:
    """Run the plant. fault is "burner_trip" or "none"."""
    rng = random.Random(seed)
    broken = fault == "burner_trip"
    fault_from, fault_to = window or (FAULT_FROM, FAULT_TO)
    now = MOMENTS[2][0]
    coils, heats = [], {}
    for n in range(first, last + 1):
        t_cal = at(1, 21, 0) + COIL_GAP * (n - 2350)
        t = {sid: (t_cal + timedelta(hours=SPEC[sid]["off"]) if SPEC[sid]["off"] is not None else None) for sid in SPEC}
        k = n // 4
        if k not in heats:
            heats[k] = {"heat": f"H-{6100 + k - first // 4}", "cr": round(rng.gauss(18.3, 0.12), 2), "ni": round(rng.gauss(8.15, 0.04), 2),
                        "c": round(rng.gauss(0.045, 0.004), 3), "tapped": t["melt"]}
        strip = rng.gauss(1068, 6)
        if broken and fault_from <= t_cal < fault_to:
            strip = rng.gauss(1012, 5)                     # zone 3 burner off, line at full speed
        under = strip < T_LO
        lab = LAB_FROM <= t_cal.hour < LAB_TO
        hardness = round(rng.gauss(95, 1.0) if under else rng.gauss(84, 1.6))
        elong = round(rng.gauss(34, 1.5) if under else rng.gauss(52, 2.0))
        coil = {
            "coil": f"C-{n}", "order": ORDERS[(n - 2350) % len(ORDERS)], "heat": heats[k]["heat"], "t": t,
            "cast_speed": round(rng.gauss(1.0, 0.04), 2), "finish_c": round(rng.gauss(985, 8)), "acid_ok": True,
            "thick_mm": round(rng.gauss(0.80, 0.008), 3), "strip_c": round(strip), "speed": 40,
            "lab": lab, "hardness": hardness if lab else None, "elong": elong if lab else None,
            "true_hardness": hardness, "true_elong": elong, "under": under,
            "rejects": {}, "scrap": {}, "shipped_to": None,
            "latent": rng.binomialvariate(1800, 0.11) if under else 0,   # blanks that will crack in deep drawing
        }
        t["inspect"] = t_cal + timedelta(hours=2 if lab else 1)
        for s in STATIONS:
            found = rng.binomialvariate(QTY, s["rate"]) if s["rate"] else 0
            coil["rejects"][s["id"]] = core.split(rng, found, s["reasons"])
            coil["scrap"][s["id"]] = rng.binomialvariate(found, s["scrap_share"]) if found else 0
        coils.append(coil)

    trucks, day = [], at(-2, 0)
    while day <= now:
        trucks += [(day + timedelta(hours=13), "Customer A"), (day + timedelta(hours=16, minutes=30), "Customer B")]
        if day.weekday() == 4:
            trucks.append((day + timedelta(hours=10), "Customer C"))
        day += timedelta(days=1)
    for when, customer in sorted(trucks):
        for c in coils:
            if when <= now and c["order"] == customer and c["t"]["dispatch"] is None and c["t"]["inspect"] <= when:
                c["t"]["dispatch"], c["shipped_to"] = when, customer

    affected = [c for c in coils if c["under"]]
    complaints = []
    at_a = [c for c in affected if c["shipped_to"] == "Customer A" and c["latent"]]
    if at_a:
        c = at_a[-1]
        complaints.append({"customer": "Customer A", "lot": c["coil"], "received": now, "cracked": c["latent"], "qty": 1800,
                           "issue": f"{c['latent']} of 1,800 sink blanks cracked at the corners during deep drawing"})
    return {
        "plant": PLANT, "seed": seed, "fault": fault, "now": now, "lots": coils, "heats": list(heats.values()),
        "alarms": [{"asset": "CAL zone 3 burner", "event": "Flame failure, burner tripped", "from": fault_from, "to": fault_to}] if broken else [],
        "complaints": complaints,
        "truth": {
            "cause": "under_anneal" if affected else None,
            "root_cause": "Strip under-annealed: zone 3 burner tripped at night, the line kept its speed, and night coils were released without a lab test." if affected else None,
            "affected": [c["coil"] for c in affected],
            "at_customer": [c["coil"] for c in affected if c["shipped_to"]],
            "fixes": ["slow_line_on_zone_temp", "test_night_coils", "escalate_burner_alarm"],
            "supporting": ["complaint", "cal_strip_temp", "burner_alarm", "lab_gap", "retest"],
        },
    }


def records(world: dict, include_truth: bool = False) -> dict:
    out = {
        "plant": PLANT, "seed": world["seed"], "now": clock(world["now"]),
        "coils": [{
            "coil": c["coil"], "order": c["order"], "heat": c["heat"],
            "caster": {"at": clock(c["t"]["caster"]), "speed_m_min": c["cast_speed"]},
            "hotmill": {"at": clock(c["t"]["hotmill"]), "finish_c": c["finish_c"]},
            "crm": {"at": clock(c["t"]["crm"]), "thickness_mm": c["thick_mm"]},
            "cal": {"at": clock(c["t"]["cal"]), "strip_c": c["strip_c"], "speed_m_min": c["speed"]},
            "inspect": {"at": clock(c["t"]["inspect"]), "hardness_hrb": c["hardness"], "elongation_pct": c["elong"],
                        "released_on": "lab test" if c["lab"] else "line record"},
            "dispatch": {"to": c["shipped_to"], "at": clock(c["t"]["dispatch"])} if c["shipped_to"] else None,
            "rejects": c["rejects"],
        } for c in world["lots"] if c["t"]["melt"] <= world["now"]],
        "heats": [{**h, "tapped": clock(h["tapped"])} for h in world["heats"]],
        "alarms": [{**a, "from": clock(a["from"]), "to": clock(a["to"])} for a in world["alarms"]],
        "complaints": [{"customer": c["customer"], "coil": c["lot"], "received": clock(c["received"]), "issue": c["issue"]} for c in world["complaints"]],
    }
    if include_truth:
        out["truth"] = world["truth"]
    return out


def rule_breaches(world: dict) -> list[dict]:
    return [{"coil": c["coil"], "annealed": clock(c["t"]["cal"]), "strip_c": c["strip_c"]} for c in world["lots"] if c["strip_c"] < T_LO]


EXAMPLE_RUN = {"cause": "under_anneal", "cited": ["complaint", "cal_strip_temp", "burner_alarm", "lab_gap", "retest"],
               "actions": ["slow_line_on_zone_temp", "test_night_coils"], "pulls": 9, "tests": 1}


def snapshot(world: dict) -> dict:
    coils, truth = world["lots"], world["truth"]
    by_id = {c["coil"]: c for c in coils}
    affected = [by_id[i] for i in truth["affected"]]
    n_aff = len(affected)
    complaint = world["complaints"][0]
    bad = by_id[complaint["lot"]]
    T = [m[0] for m in MOMENTS]
    in_store = [c["coil"] for c in affected if not c["shipped_to"]]
    missed = [c["coil"] for c in affected if c["shipped_to"] == "Customer B"]
    run = {**EXAMPLE_RUN, "held": [c["coil"] for c in affected if c["coil"] not in missed]}
    score = core.score_run(truth, run)
    fail_at, fixed_at = FAULT_FROM.strftime("%H:%M"), FAULT_TO.strftime("%H:%M")
    ids = lambda cs: ", ".join(core.runs([c["coil"] for c in cs]))

    def known(t):
        return [c for c in affected if c["t"]["cal"] <= t]

    def latest(key, t, n=3):
        done = [c for c in coils if c["t"][key] is not None and c["t"][key] <= t]
        return sorted(done, key=lambda c: c["t"][key])[-n:][::-1]

    def where(c):
        if c["coil"] == bad["coil"]:
            return "Customer A press shop (rejected)"
        return {"Customer A": "Customer A store", "Customer B": "Customer B", "Customer C": "Customer C", None: "Our coil yard"}[c["shipped_to"]]

    def table(sid, m):
        t = T[m]
        if sid == "melt":
            hs = sorted((h for h in world["heats"] if h["tapped"] <= t), key=lambda h: h["tapped"])[-3:][::-1]
            return {"cols": ["Heat", "Tapped", "Cr %", "Ni %"], "rows": [[h["heat"], clock(h["tapped"]), f"{h['cr']:.2f}", f"{h['ni']:.2f}"] for h in hs]}
        if sid == "caster":
            return {"cols": ["Coil", "Cast at", "Speed, m/min", "Status"], "rows": [[c["coil"], clock(c["t"]["caster"]), f"{c['cast_speed']:.2f}", "OK"] for c in latest("caster", t)]}
        if sid == "hotmill":
            return {"cols": ["Coil", "Rolled at", "Finish, °C", "Status"], "rows": [[c["coil"], clock(c["t"]["hotmill"]), str(c["finish_c"]), "OK"] for c in latest("hotmill", t)]}
        if sid == "hapl":
            return {"cols": ["Coil", "Pickled at", "Acid check", "Status"], "rows": [[c["coil"], clock(c["t"]["hapl"]), "In range", "OK"] for c in latest("hapl", t)]}
        if sid == "crm":
            return {"cols": ["Coil", "Rolled at", "Thickness, mm", "Status"], "rows": [[c["coil"], clock(c["t"]["crm"]), f"{c['thick_mm']:.3f}", "OK"] for c in latest("crm", t)]}
        if sid == "cal":
            cols = ["Coil", "Annealed", "Strip, °C", "Speed"]
            if known(t):
                return {"cols": cols, "badCol": 2, "rows": [[c["coil"], clock(c["t"]["cal"]), f"{c['strip_c']:,}", f"{c['speed']} m/min"] for c in known(t)[-6:][::-1]]}
            return {"cols": cols, "rows": [[c["coil"], clock(c["t"]["cal"]), f"{c['strip_c']:,}", f"{c['speed']} m/min"] for c in latest("cal", t)]}
        if sid == "inspect":
            return {"cols": ["Coil", "Hardness, HRB", "Elongation, %", "Released on"],
                    "rows": [[c["coil"], str(c["hardness"]) if c["lab"] else "Not tested", str(c["elong"]) if c["lab"] else "Not tested",
                              "Lab test" if c["lab"] else "Line record"] for c in latest("inspect", t)]}
        cols = ["Coil", "Sent to", "Shipped", "Tonnes"]
        if m == 2:
            rows = []
            for customer in ("Customer A", "Customer B", "Customer C"):
                group = [c for c in affected if c["shipped_to"] == customer]
                if group:
                    rows.append([ids(group), customer, clock(group[0]["t"]["dispatch"]), str(COIL_T * len(group))])
            if in_store:
                rows.append([", ".join(core.runs(in_store)), "In our coil yard", "Not shipped", str(COIL_T * len(in_store))])
            return {"cols": cols, "rows": rows}
        return {"cols": cols, "rows": [[c["coil"], c["shipped_to"], clock(c["t"]["dispatch"]), str(COIL_T)] for c in latest("dispatch", t)]}

    def trend(sid, m):
        t = T[m]
        series = {"caster": ("Casting speed", "m/min", "cast_speed", 0.8, 1.2), "hotmill": ("Finishing temperature", "°C", "finish_c", 950, None),
                  "crm": ("Thickness", "mm", "thick_mm", 0.76, 0.84)}
        if sid in series:
            title, unit, key, lo, hi = series[sid]
            pts = [(c["coil"], c[key], (lo is not None and c[key] < lo) or (hi is not None and c[key] > hi)) for c in latest(sid, t, 14)[::-1]]
            return core.trend(title, unit, pts, lo, hi)
        if sid == "cal":
            if known(t):
                first_i, last_i = coils.index(affected[0]), coils.index(affected[-1])
                show = [c for c in coils[max(0, first_i - 4):last_i + 4] if c["t"]["cal"] <= t]
            else:
                show = latest("cal", t, 14)[::-1]
            return core.trend("Strip temperature in the annealing furnace", "°C", [(c["coil"], c["strip_c"], c["strip_c"] < T_LO) for c in show], T_LO, T_HI)
        if sid == "inspect":
            done = [c for c in latest("inspect", t, 14)[::-1] if c["lab"]]
            return core.trend("Hardness of lab-tested coils", "HRB", [(c["coil"], c["hardness"], c["hardness"] > HARD_MAX) for c in done], None, HARD_MAX)
        return None

    def stats(sid, m):
        units = [{"t": c["t"][sid], "qty": QTY, "rejects": c["rejects"][sid], "scrap": c["scrap"][sid], "value": SPEC[sid]["value"], "rework": SPEC[sid]["rework"]}
                 for c in coils if c["t"][sid] is not None]
        return core.window_stats(units, T[m])

    cal_alert = {"tone": "bad", "text": f"Strip below {T_LO:,} °C on {n_aff} coils. Zone 3's burner tripped at {fail_at} and the line kept 40 m/min."}
    stations = []
    for s in STATIONS:
        sid = s["id"]
        st = [stats(sid, m) for m in range(3)]
        hit = [sid == "cal" and bool(known(T[m])) for m in range(3)]
        facts = [list(map(list, s["facts"])) for _ in range(3)]
        if sid == "cal":
            facts[1].append(["Line PLC alarm", f"Zone 3 flame failure {clock(FAULT_FROM)}. Not acknowledged"])
            facts[2].append(["Line PLC alarm", f"Zone 3 flame failure {clock(FAULT_FROM)}, burner relit {clock(FAULT_TO)}"])
        stations.append({
            "id": sid, "name": s["name"], "system": s["system"], "facts": facts,
            "records": tri(lambda m: table(sid, m)),
            "alert": tri(lambda m: cal_alert if hit[m] else None),
            "fpy": [x["fpy"] for x in st], "scrap": [x["scrap"] for x in st], "copq": [x["copq"] for x in st],
            "paretos": [[{"title": "Top defects", "items": x["pareto"]}] for x in st],
            "trend": tri(lambda m: trend(sid, m)),
            "fmea": {**{k: v for k, v in s["fmea"].items() if k != "o"}, "o": [5 if h else s["fmea"]["o"] for h in hit]},
            "rule": s["rule"],
            "ruleState": tri(lambda m: {"level": ["ok", "warn", "bad"][m], "text": f"Rule broken on {n_aff} coils"} if hit[m] else {"level": "ok", "text": "No coils outside the rule"}),
            "live": [None, {"level": "bad", "text": "Zone 3 burner off"} if sid == "cal" else None, None],
        })

    cal = next(s for s in stations if s["id"] == "cal")
    rpn = [cal["fmea"]["s"] * o * cal["fmea"]["d"] for o in cal["fmea"]["o"]]
    copq_day = [sum(s["copq"][m] for s in stations) for m in range(3)]
    escape = sum(ESCAPE_COST.values())
    coldest = min(affected, key=lambda c: c["strip_c"])
    lot_rows = [[c["coil"], clock(c["t"]["cal"]), f"{c['strip_c']:,} °C"] for c in affected]
    trace = [
        {"station": "melt", "when": clock(bad["t"]["melt"]), "note": f"Heat {bad['heat']}, chemistry inside grade 304"},
        {"station": "caster", "when": clock(bad["t"]["caster"]), "note": f"Cast at {bad['cast_speed']:.2f} m/min"},
        {"station": "hotmill", "when": clock(bad["t"]["hotmill"]), "note": f"Finished at {bad['finish_c']} °C"},
        {"station": "hapl", "when": clock(bad["t"]["hapl"]), "note": "Annealed and pickled, acid in range"},
        {"station": "crm", "when": clock(bad["t"]["crm"]), "note": f"Rolled to {bad['thick_mm']:.3f} mm"},
        {"station": "cal", "when": clock(bad["t"]["cal"]), "note": f"Strip {bad['strip_c']:,} °C. The limit is {T_LO:,} °C", "flag": "bad"},
        {"station": "inspect", "when": clock(bad["t"]["inspect"]), "note": "Night coil: released on the line record, not lab-tested", "flag": "warn"},
        {"station": "dispatch", "when": clock(bad["t"]["dispatch"]), "note": "Shipped to Customer A"},
    ]
    archive = {
        "id": "CC-0912", "lot": "C-1877", "title": "Edge cracks at slitting",
        "detail": "From the archive. Customer C found edge cracks when slitting for tubes, 5 weeks after delivery.",
        "cause": "Finishing temperature dropped to 931 °C after a descaler fault; edge inspection at coiling was skipped on that shift.",
        "stops": [
            {"station": "melt", "when": "6 weeks ago", "note": "Heat H-5880, chemistry in grade"},
            {"station": "caster", "when": "+2 h", "note": "Cast at 1.01 m/min"},
            {"station": "hotmill", "when": "+6 h", "note": "Finished at 931 °C. The limit is 950 °C", "flag": "bad"},
            {"station": "hapl", "when": "+12 h", "note": "Pickled, acid in range"},
            {"station": "crm", "when": "+20 h", "note": "0.80 mm"},
            {"station": "cal", "when": "+26 h", "note": "1,066 °C"},
            {"station": "inspect", "when": "+28 h", "note": "Edges not inspected on that shift", "flag": "bad"},
            {"station": "dispatch", "when": "+2 days", "note": "Shipped to Customer C"},
        ],
    }
    held_text = f"Held {len(run['held'])}. " + (f"{', '.join(missed)} at Customer B {'was' if len(missed) == 1 else 'were'} missed." if missed else "None missed.")
    steps = [
        {"station": "dispatch", "system": "Complaint", "verdict": "clue", "chip": "Clue", "text": "Customer A: blanks crack at the corners in deep drawing. Typical of hard, low-elongation strip."},
        {"station": "melt", "system": "MES", "verdict": "clear", "chip": "Ruled out", "text": f"Heat {bad['heat']}: chemistry inside grade 304."},
        {"station": "hotmill", "system": "MES", "verdict": "clear", "chip": "Ruled out", "text": f"Finished at {bad['finish_c']} °C. Normal."},
        {"station": "crm", "system": "MES", "verdict": "clear", "chip": "Ruled out", "text": f"Thickness {bad['thick_mm']:.3f} mm. Inside limits."},
        {"station": "inspect", "system": "QMS", "verdict": "clue", "chip": "Clue", "text": f"Coil {bad['coil']} was never lab-tested: annealed at {bad['t']['cal']:%H:%M}, when the lab is closed."},
        {"station": "cal", "system": "Ignition tag history", "verdict": "found", "chip": "Found", "text": f"Strip at {bad['strip_c']:,} °C while {bad['coil']} was annealed. The limit is {T_LO:,} °C."},
        {"station": "cal", "system": "Line PLC alarm log", "verdict": "confirm", "chip": "Confirmed", "text": f"Zone 3 burner tripped at {fail_at}, relit at {fixed_at}. Line speed never changed."},
        {"station": "inspect", "system": "Retest ordered", "verdict": "confirm", "chip": "Confirmed", "text": f"Retest of {bad['coil']}: {bad['true_hardness']} HRB, {bad['true_elong']} % elongation. Under-annealed. ₹12,000, 1 day.", "keepTag": True},
        {"station": "dispatch", "system": "ERP", "verdict": "held", "chip": "Contained", "text": f"{n_aff} coils annealed below temperature. {held_text}", "keepTag": True},
    ]
    return {
        "plant": PLANT, "name": NAME, "product": PRODUCT, "seed": world["seed"],
        "moments": [{"clock": clock(t).replace(" ", " · ", 2).replace("Day · ", "Day "), "name": name, "night": night} for t, name, night in MOMENTS],
        "stations": stations,
        "yieldBands": [99, 98],
        "yieldWindow": "the last 24 hours",
        "live": [
            {"title": "A normal shift", "tone": None, "text": "Heats become slabs, hot bands and cold-rolled coils, end to end. Every line writes records as it works. Tap a line to read them, and drag to look around."},
            {"title": "A fault nobody sees", "tone": "bad", "text": f"Zone 3's burner on the cold annealing line tripped at {fail_at}. The line kept 40 m/min, so the strip is running near {coldest['strip_c']:,} °C against a {T_LO:,} °C minimum. The lab is closed at night, so these coils will be released on the line record."},
            {"title": "The customer finds it", "tone": "bad", "text": f"Customer A has rejected coil {bad['coil']}: {complaint['cracked']} of 1,800 sink blanks cracked at the corners in deep drawing. They want containment within 24 hours."},
        ],
        "yieldView": [
            {"notes": []},
            {"notes": [{"tone": "warn", "text": f"The cold annealing line shows {cal['fpy'][1]}%. Under-annealed strip looks normal, so the fault does not appear in these numbers."}]},
            {"notes": [{"tone": "warn", "text": f"The cold annealing line shows {cal['fpy'][2]}%. Under-annealing never appeared in these numbers."},
                       {"tone": "bad", "text": f"External failure from this one escape: about ₹{escape / 100:.0f} lakh for sorting, returns, replacement coils and press downtime (assumed costs). That is about {escape / copq_day[2]:.1f} days of all internal scrap and rework, from one night's fault."}]},
        ],
        "fmeaView": [
            {"notes": [{"tone": "warn", "text": f"Under-annealed strip already ranks first at {rpn[0]}: severe, and night coils are not lab-tested, so detection is poor."}]},
            {"notes": [{"tone": "bad", "text": f"Under-annealing jumped from {rpn[0]} to {rpn[1]}. The tag history shows the strip below {T_LO:,} °C on {n_aff} coils."}]},
            {"notes": [{"tone": "bad", "text": f"Under-annealing stays at {rpn[2]} until the corrective action is proven."}]},
        ],
        "capaView": [
            {"title": "No broken rules, no open actions", "notes": [], "table": None, "open": None},
            {"title": "Rule broken at the cold annealing line", "open": "cal",
             "notes": [{"tone": "warn", "text": f"“Strip temperature 1,040 to 1,100 °C” is broken on {n_aff} coils. Nobody has raised a deviation. The twin found it from the Ignition tag history."}],
             "table": {"title": "Coils annealed below temperature", "cols": ["Coil", "Annealed", "Strip"], "rows": lot_rows, "badCol": 2}},
            {"title": "", "notes": [], "table": None, "open": None},
        ],
        "capa": {
            "id": "CAPA-2026-044", "station": "cal", "title": f"Strip under-annealed on {n_aff} coils",
            "complaint": f"Customer A rejected coil {bad['coil']}: {complaint['cracked']} of 1,800 blanks cracked in deep drawing.",
            "steps": [
                {"name": "Containment", "status": "In progress", "text": f"{n_aff - len(missed)} of {n_aff} affected coils are held. " + (f"{', '.join(missed)} at Customer B." if missed else "")},
                {"name": "Root cause", "status": "Done", "text": f"Zone 3 burner tripped from {fail_at} to {fixed_at}. The line kept its speed and night coils were released untested."},
                {"name": "Corrective action", "status": "Proposed", "text": "Interlock line speed to zone temperature. Lab-test the first and last night coil. Escalate burner alarms to the shift manager."},
                {"name": "Effectiveness check", "status": "Pending", "text": "Review strip temperature for every coil for 30 days."},
                {"name": "Sign-off", "status": "Pending", "text": "Quality head."},
            ],
            "containment": {"cols": ["Coil", "Strip", "Where", "Status"], "rows": [[c["coil"], f"{c['strip_c']:,} °C", where(c), "Not held" if c["coil"] in missed else "Held"] for c in affected]},
        },
        "claims": [
            {"id": "CC-1031", "lot": bad["coil"], "title": "Cracked in deep drawing",
             "detail": f"Customer A press shop. {complaint['cracked']} of 1,800 sink blanks cracked at the corners.",
             "cause": f"The coil was annealed at {bad['strip_c']:,} °C. The minimum is {T_LO:,} °C.", "stops": trace},
            archive,
        ],
        "agent": {
            "intro": f"It chooses which records to pull and which test to order. The simulator knows the true cause and all {n_aff} affected coils, so it can score the run exactly.",
            "note": "This is a scripted example run. Real runs come from an AI agent calling the simulator.",
            "steps": steps,
            "score": [
                {"what": "Root cause", "note": "Strip under-annealed after a burner trip", "got": score["root"], "of": 40},
                {"what": "Evidence", "note": "Every cited record exists and supports the cause", "got": score["evidence"], "of": 15},
                {"what": "Containment", "note": f"Held {len(run['held'])} of {n_aff} affected coils" + (f". Missed {', '.join(score['missed'])}" if score["missed"] else ""), "got": score["containment"], "of": 20},
                {"what": "Corrective action", "note": "Added the speed interlock and night testing, but not the alarm escalation", "got": score["action"], "of": 15},
                {"what": "Efficiency", "note": f"{run['pulls']} record pulls, {run['tests']} retest (₹12,000, 1 day)", "got": score["efficiency"], "of": 10},
            ],
        },
        "vision": None,
        "marks": [None, {"text": f"{len(known(T[1]))} coils annealed below temperature", "held": None, "count": len(known(T[1]))},
                  {"text": f"{len(in_store)} suspect coils in our yard", "held": f"{len(in_store)} coils held in our yard", "count": len(in_store)}],
    }


if __name__ == "__main__":
    w = simulate()
    snap = snapshot(w)
    print("Affected:", w["truth"]["affected"])
    print("Complaint:", w["complaints"][0])
    print("Went to:", {c["coil"]: c["shipped_to"] or "yard" for c in w["lots"] if c["coil"] in w["truth"]["affected"]})
    print("Score:", [(r["what"], r["got"]) for r in snap["agent"]["score"]], sum(r["got"] for r in snap["agent"]["score"]))
    for s in snap["stations"]:
        print(f"{s['id']:9} fpy {s['fpy']} scrap {s['scrap']} copq {s['copq']} | {s['records'][1]['rows'][:1]}")
    print(snap["live"][1]["text"])
