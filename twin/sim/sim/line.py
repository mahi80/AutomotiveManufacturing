"""A shared engine for assembly plants with many workstations (car, tractor, backhoe loader).

Each plant module describes its stations, one hidden fault and the words of its story; this engine
runs the batches through the stations, plants the fault, ships the batches and writes the same
records and twin snapshot as the older hand-written plants. Everything is simulated.

The fault always has the same shape, because it is the shape of most real escapes:
a control-plan value at one station drifts out of its limit at night, the only check that would
catch it samples day shift only, the batches pass every release test, ship, and a customer finds it.
"""
from __future__ import annotations

import random
from datetime import timedelta

from . import core
from .core import clock, tri


def simulate(P, seed: int = 5, fault: str | None = None, first: int = 600, last: int = 790, window: tuple | None = None) -> dict:
    """Run plant P. fault is P.FAULT_NAME or "none"."""
    fault = fault or P.FAULT_NAME
    rng = random.Random(seed)
    broken = fault == P.FAULT_NAME
    F = P.FAULT
    fault_from, fault_to = window or (P.FAULT_FROM, P.FAULT_TO)
    now = P.MOMENTS[2][0]
    check = F["check"]
    batches = []
    for n in range(first, last + 1):
        t_end = core.at(1, 21, 0) + P.BATCH_GAP * (n - 640)
        t = {s["id"]: (t_end + timedelta(hours=s["off"]) if s["off"] is not None else None) for s in P.STATIONS}
        ft = t[F["station"]]
        bad = broken and fault_from <= ft < fault_to
        if bad:
            hours = (ft - fault_from).total_seconds() / 3600
            v = rng.gauss(*F["bad"]) + F.get("drift", 0) * hours
        else:
            v = rng.gauss(*F["normal"])
        sampled = check["from"] <= t[check.get("by", check["station"])].hour < check["to"]
        true_check = round(rng.gauss(*(check["bad"] if bad else check["normal"])), check.get("dp", 1))
        b = {
            "lot": f"{P.LOT_PREFIX}-{n:04d}", "serials": f"{P.SERIAL} …{n * P.BATCH:05d}–{n * P.BATCH + P.BATCH - 1:05d}",
            "order": P.ORDERS[(n - 640) % len(P.ORDERS)], "t": t, "bad": bad,
            F["field"]: round(v, F.get("dp", 1)),
            "sampled": sampled, check["field"]: true_check if sampled else None, "true_check": true_check,
            "rejects": {}, "scrap": {}, "shipped_to": None,
            "latent": rng.binomialvariate(P.BATCH, F["latent"]) if bad else 0,
        }
        for s in P.STATIONS:
            m = s.get("measure")
            if m and m["field"] not in b:
                v = rng.gauss(m["mean"], m["sd"])
                # normal readings stay inside the control plan, so the planted fault is the only breach
                if m.get("lo") is not None:
                    v = max(v, m["lo"] + 0.25 * m["sd"])
                if m.get("hi") is not None:
                    v = min(v, m["hi"] - 0.25 * m["sd"])
                b[m["field"]] = round(v, m.get("dp", 1))
            found = rng.binomialvariate(P.BATCH, s["rate"]) if s["rate"] else 0
            b["rejects"][s["id"]] = core.split(rng, found, s["reasons"])
            b["scrap"][s["id"]] = rng.binomialvariate(found, s["scrap_share"]) if found else 0
        batches.append(b)

    final, ship = P.STATIONS[-2]["id"], P.STATIONS[-1]["id"]
    trucks, day = [], core.at(-2, 0)
    while day <= now:
        trucks += [(day + timedelta(hours=9), P.ORDERS[0]), (day + timedelta(hours=15), P.REGIONS[1])]
        if day.weekday() in (2, 5):
            trucks.append((day + timedelta(hours=11), P.REGIONS[2]))
        day += timedelta(days=1)
    for when, region in sorted(trucks):
        for b in batches:
            if when <= now and b["order"] == region and b["t"][ship] is None and b["t"][final] + timedelta(hours=6) <= when:
                b["t"][ship], b["shipped_to"] = when, region

    affected = [b for b in batches if b["bad"]]
    complaints = []
    first_region = [b for b in affected if b["shipped_to"] == P.REGIONS[0] and b["latent"]]
    if first_region:
        b = first_region[0]
        complaints.append({"customer": P.COMPLAINT_FROM, "lot": b["lot"], "received": now, "cracked": b["latent"], "qty": P.BATCH,
                           "issue": P.COMPLAINT.format(n=b["latent"], lot=b["lot"], unit=P.ITEM)})
    return {
        "plant": P.PLANT, "seed": seed, "fault": fault, "now": now, "lots": batches,
        "alarms": [{"asset": F["alarm"][0], "event": F["alarm"][1], "from": fault_from, "to": fault_to}] if broken else [],
        "complaints": complaints,
        "truth": {
            "cause": F["cause"] if affected else None,
            "root_cause": F["root_cause"] if affected else None,
            "affected": [b["lot"] for b in affected],
            "at_customer": [b["lot"] for b in affected if b["shipped_to"]],
            "fixes": F["fixes"],
            "supporting": F["supporting"],
        },
    }


def _breach(P, v):
    lo, hi = P.FAULT["limit"]
    return (lo is not None and v < lo) or (hi is not None and v > hi)


def records(P, world: dict, include_truth: bool = False) -> dict:
    F, first = P.FAULT, P.STATIONS[0]["id"]
    rows = []
    for b in world["lots"]:
        if b["t"][first] > world["now"]:
            continue
        r = {"batch": b["lot"], "serials": b["serials"], "order": b["order"]}
        for s in P.STATIONS[:-1]:
            if b["t"][s["id"]] and b["t"][s["id"]] <= world["now"]:
                d = {"at": clock(b["t"][s["id"]])}
                m = s.get("measure")
                if m:
                    d[m["field"]] = b[m["field"]]
                if s["id"] == F["station"]:
                    d[F["field"]] = b[F["field"]]
                if s["id"] == F["check"]["station"]:
                    d[F["check"]["field"]] = b[F["check"]["field"]] if b["sampled"] else "not sampled (night)"
                r[s["id"]] = d
        r["ship"] = {"to": b["shipped_to"], "at": clock(b["t"][P.STATIONS[-1]["id"]])} if b["shipped_to"] else None
        r["rejects"] = b["rejects"]
        rows.append(r)
    out = {"plant": P.PLANT, "seed": world["seed"], "now": clock(world["now"]), "batches": rows,
           "alarms": [{**a, "from": clock(a["from"]), "to": clock(a["to"])} for a in world["alarms"]],
           "complaints": [{"customer": c["customer"], "batch": c["lot"], "received": clock(c["received"]), "issue": c["issue"]} for c in world["complaints"]]}
    if include_truth:
        out["truth"] = world["truth"]
    return out


def rule_breaches(P, world: dict) -> list[dict]:
    F = P.FAULT
    return [{"batch": b["lot"], "at": clock(b["t"][F["station"]]), F["field"]: b[F["field"]]} for b in world["lots"] if _breach(P, b[F["field"]])]


def snapshot(P, world: dict) -> dict:
    F, C = P.FAULT, P.FAULT["check"]
    SPEC = {s["id"]: s for s in P.STATIONS}
    fs, cs, ship = F["station"], C["station"], P.STATIONS[-1]["id"]
    batches, truth = world["lots"], world["truth"]
    by_id = {b["lot"]: b for b in batches}
    affected = [by_id[i] for i in truth["affected"]]
    n_aff = len(affected)
    complaint = world["complaints"][0]
    bad = by_id[complaint["lot"]]
    T = [m[0] for m in P.MOMENTS]
    in_yard = [b["lot"] for b in affected if not b["shipped_to"]]
    missed = [b["lot"] for b in affected if b["shipped_to"] == P.REGIONS[2]]
    run = {**P.EXAMPLE_RUN, "held": [b["lot"] for b in affected if b["lot"] not in missed]}
    score = core.score_run(truth, run)
    fail_at, fixed_at = P.FAULT_FROM.strftime("%H:%M"), P.FAULT_TO.strftime("%H:%M")
    lo, hi = F["limit"]
    worst = max(affected, key=lambda b: b[F["field"]]) if hi is not None else min(affected, key=lambda b: b[F["field"]])
    fmt = lambda v: f"{v:,.{F.get('dp', 1)}f}" if F.get("dp", 1) else f"{v:,.0f}"
    limit_txt = (f"{lo}–{hi}" if lo is not None and hi is not None else f"≤ {hi}" if hi is not None else f"≥ {lo}") + f" {F['unit']}"
    unit = P.UNIT
    plural = unit + ("es" if unit.endswith("h") else "s")

    def known(t):
        return [b for b in affected if b["t"][fs] <= t]

    def latest(key, t, n=3):
        done = [b for b in batches if b["t"][key] is not None and b["t"][key] <= t]
        return sorted(done, key=lambda b: b["t"][key])[-n:][::-1]

    def where(b):
        if b["lot"] == bad["lot"]:
            return f"{P.COMPLAINT_FROM} (complaint)"
        return {None: "Our yard"}.get(b["shipped_to"], f"{b['shipped_to']} dealers")

    def table(sid, m):
        t = T[m]
        s = SPEC[sid]
        if sid == fs:
            cols = [unit.title(), "At", F["label"], "Status"]
            if known(t):
                return {"cols": cols, "badCol": 2, "rows": [[b["lot"], clock(b["t"][fs]), fmt(b[F["field"]]), "Out of limit"] for b in known(t)[::-1]]}
            return {"cols": cols, "rows": [[b["lot"], clock(b["t"][fs]), fmt(b[F["field"]]), "OK"] for b in latest(fs, t)]}
        if sid == cs:
            return {"cols": [unit.title(), "Checked", C["label"], "Result"],
                    "rows": [[b["lot"], clock(b["t"][cs]), f"{b[C['field']]} {C['unit']}" if b["sampled"] else "Not sampled (night)", "Pass"] for b in latest(cs, t)]}
        if sid == ship:
            cols = [unit.title(), "Sent to", "Shipped", P.ITEM.title() + "s"]
            if m == 2:
                rows = []
                for region in P.REGIONS:
                    group = [b for b in affected if b["shipped_to"] == region]
                    if group:
                        rows.append([", ".join(core.runs([b["lot"] for b in group])), region, clock(group[0]["t"][ship]), str(P.BATCH * len(group))])
                if in_yard:
                    rows.append([", ".join(core.runs(in_yard)), "In our yard", "Not shipped", str(P.BATCH * len(in_yard))])
                return {"cols": cols, "rows": rows}
            return {"cols": cols, "rows": [[b["lot"], b["shipped_to"], clock(b["t"][ship]), str(P.BATCH)] for b in latest(ship, t)]}
        ms = s.get("measure")
        if ms:
            return {"cols": [unit.title(), "Done", f"{ms['label']}, {ms['unit']}", "Status"],
                    "rows": [[b["lot"], clock(b["t"][sid]), f"{b[ms['field']]:.{ms.get('dp', 1)}f}", "OK"] for b in latest(sid, t)]}
        return {"cols": [unit.title(), "Done", "Check", "Status"], "rows": [[b["lot"], clock(b["t"][sid]), s.get("check", "Done"), "OK"] for b in latest(sid, t)]}

    def trend(sid, m):
        t = T[m]
        if sid == fs:
            if known(t):
                i0, i1 = batches.index(affected[0]), batches.index(affected[-1])
                show = [b for b in batches[max(0, i0 - 4):i1 + 4] if b["t"][fs] <= t]
            else:
                show = latest(fs, t, 14)[::-1]
            return core.trend(F["label"], F["unit"], [(b["lot"], b[F["field"]], _breach(P, b[F["field"]])) for b in show], lo, hi)
        if sid == cs:
            done = [b for b in latest(cs, t, 14)[::-1] if b["sampled"]]
            return core.trend(f"{C['label']}, sampled {plural}", C["unit"],
                              [(b["lot"], b[C["field"]], b[C["field"]] < C["min"]) for b in done], C["min"], None)
        ms = SPEC[sid].get("measure")
        if ms and ms.get("trend"):
            pts = [(b["lot"], b[ms["field"]], (ms.get("lo") is not None and b[ms["field"]] < ms["lo"]) or (ms.get("hi") is not None and b[ms["field"]] > ms["hi"])) for b in latest(sid, t, 14)[::-1]]
            return core.trend(ms["label"], ms["unit"], pts, ms.get("lo"), ms.get("hi"))
        return None

    def stats(sid, m):
        units = [{"t": b["t"][sid], "qty": P.BATCH, "rejects": b["rejects"][sid], "scrap": b["scrap"][sid], "value": SPEC[sid]["value"], "rework": SPEC[sid]["rework"]}
                 for b in batches if b["t"][sid] is not None]
        return core.window_stats(units, T[m])

    ctx = dict(n=n_aff, fail_at=fail_at, fixed_at=fixed_at, bad=bad[F["field"]], bad_lot=bad["lot"], worst=fmt(worst[F["field"]]), limit=limit_txt,
               cracked=complaint["cracked"], check=bad["true_check"], unit=unit, item=P.ITEM, at=bad["t"][fs].strftime("%H:%M"), customer=P.COMPLAINT_FROM,
               missed=", ".join(missed), held=len(run["held"]))
    S = P.story(ctx)
    alert = {"tone": "bad", "text": S["alert"]}
    stations = []
    for s in P.STATIONS:
        sid = s["id"]
        st = [stats(sid, m) for m in range(3)]
        hit = [sid == fs and bool(known(T[m])) for m in range(3)]
        facts = [list(map(list, s["facts"])) for _ in range(3)]
        if sid == fs:
            facts[1].append([F["alarm"][0], f"{F['alarm'][1]} {clock(P.FAULT_FROM)}"])
            facts[2].append([F["alarm"][0], f"{F['alarm'][1]} {clock(P.FAULT_FROM)}, cleared {clock(P.FAULT_TO)}"])
        stations.append({
            "id": sid, "name": s["name"], "system": s["system"], "facts": facts, "shop": s.get("shop", ""), "kind": s.get("kind", ""),
            "records": tri(lambda m: table(sid, m)),
            "alert": tri(lambda m: alert if hit[m] else None),
            "fpy": [x["fpy"] for x in st], "scrap": [x["scrap"] for x in st], "copq": [x["copq"] for x in st],
            "paretos": [[{"title": "Top defects", "items": x["pareto"]}] for x in st],
            "trend": tri(lambda m: trend(sid, m)),
            "fmea": {**{k: v for k, v in s["fmea"].items() if k != "o"}, "o": [5 if h else s["fmea"]["o"] for h in hit]},
            "rule": s["rule"],
            "ruleState": tri(lambda m: {"level": ["ok", "warn", "bad"][m], "text": f"Rule broken on {n_aff} {unit}es" if unit.endswith("h") else f"Rule broken on {n_aff} {unit}s"} if hit[m] else {"level": "ok", "text": f"No {unit}es outside the rule" if unit.endswith("h") else f"No {unit}s outside the rule"}),
            "live": [None, {"level": "bad", "text": S["live_tag"]} if sid == fs else None, None],
        })

    fsn = next(s for s in stations if s["id"] == fs)
    rpn = [fsn["fmea"]["s"] * o * fsn["fmea"]["d"] for o in fsn["fmea"]["o"]]
    copq_day = [sum(s["copq"][m] for s in stations) for m in range(3)]
    escape = sum(P.ESCAPE_COST.values())
    lot_rows = [[b["lot"], clock(b["t"][fs]), fmt(b[F["field"]])] for b in affected]
    trace = []
    for s in P.STATIONS:
        sid = s["id"]
        if sid == fs:
            note, flag = S["trace_fault"], "bad"
        elif sid == cs:
            note, flag = S["trace_check"], "warn"
        elif sid == ship:
            note, flag = f"Shipped to {bad['shipped_to']}", None
        else:
            ms = s.get("measure")
            note, flag = (f"{ms['label']} {bad[ms['field']]:.{ms.get('dp', 1)}f} {ms['unit']}" if ms else s.get("check", "Done")), None
        if s.get("key") or sid in (fs, cs, ship):
            trace.append({"station": sid, "when": clock(bad["t"][sid]), "note": note, **({"flag": flag} if flag else {})})
    return {
        "plant": P.PLANT, "name": P.NAME, "product": P.PRODUCT, "seed": world["seed"],
        "moments": [{"clock": clock(t).replace(" ", " · ", 2).replace("Day · ", "Day "), "name": name, "night": night} for t, name, night in P.MOMENTS],
        "stations": stations,
        "yieldBands": [97, 94],
        "yieldWindow": "the last 24 hours",
        "live": [
            {"title": "A normal shift", "tone": None, "text": S["normal"]},
            {"title": "A fault nobody sees", "tone": "bad", "text": S["fault"]},
            {"title": "The customer finds it", "tone": "bad", "text": S["found"]},
        ],
        "yieldView": [
            {"notes": []},
            {"notes": [{"tone": "warn", "text": f"{fsn['name']} shows {fsn['fpy'][1]}%. {S['hidden']}"}]},
            {"notes": [{"tone": "warn", "text": f"{fsn['name']} shows {fsn['fpy'][2]}%. The fault never appeared in these numbers."},
                       {"tone": "bad", "text": f"External failure from this one escape: about ₹{escape / 100:.0f} lakh for {S['cost_what']} (assumed costs). That is about {round(escape / max(1, copq_day[2]))} days of all internal rework."}]},
        ],
        "fmeaView": [
            {"notes": [{"tone": "warn", "text": f"{F['fmea_short']} already ranks first at {rpn[0]}: severe, and only day shift is checked."}]},
            {"notes": [{"tone": "bad", "text": f"{F['fmea_short']} jumped from {rpn[0]} to {rpn[1]}. The tag history shows the rule broken on {n_aff} {plural}."}]},
            {"notes": [{"tone": "bad", "text": f"{F['fmea_short']} stays at {rpn[2]} until the corrective action is proven."}]},
        ],
        "capaView": [
            {"title": "No broken rules, no open actions", "notes": [], "table": None, "open": None},
            {"title": f"Rule broken at {fsn['name'].lower()}", "open": fs,
             "notes": [{"tone": "warn", "text": f"“{SPEC[fs]['rule']}” is broken on {n_aff} {plural}. Nobody has raised a deviation. The twin found it from the Ignition tags."}],
             "table": {"title": S["capa_table"], "cols": [unit.title(), "At", F["label"]], "rows": lot_rows, "badCol": 2}},
            {"title": "", "notes": [], "table": None, "open": None},
        ],
        "capa": {
            "id": P.CAPA_ID, "station": fs, "title": S["capa_title"],
            "complaint": f"{P.COMPLAINT_FROM}: {complaint['issue']}.",
            "steps": [
                {"name": "Containment", "status": "In progress", "text": f"{n_aff - len(missed)} of {n_aff} affected {plural} held or recalled. " + (f"{', '.join(missed)} in {P.REGIONS[2]}." if missed else "")},
                {"name": "Root cause", "status": "Done", "text": S["root"]},
                {"name": "Corrective action", "status": "Proposed", "text": S["action"]},
                {"name": "Effectiveness check", "status": "Pending", "text": S["effect"]},
                {"name": "Sign-off", "status": "Pending", "text": "Quality head."},
            ],
            "containment": {"cols": [unit.title(), F["label"], "Where", "Status"], "rows": [[b["lot"], fmt(b[F["field"]]), where(b), "Not held" if b["lot"] in missed else "Held"] for b in affected]},
        },
        "claims": [
            {"id": P.CLAIM_ID, "lot": bad["lot"], "title": S["claim_title"], "detail": f"{P.COMPLAINT_FROM}. {complaint['issue']}.", "cause": S["claim_cause"], "stops": trace},
            P.ARCHIVE,
        ],
        "agent": {
            "intro": f"It chooses which records to pull and which test to order. The simulator knows the true cause and all {n_aff} affected {plural}, so it can score the run exactly.",
            "note": "This is a scripted example run. Real runs come from an AI agent calling the simulator.",
            "steps": S["steps"],
            "score": [
                {"what": "Root cause", "note": S["score_cause"], "got": score["root"], "of": 40},
                {"what": "Evidence", "note": "Every cited record exists and supports the cause", "got": score["evidence"], "of": 15},
                {"what": "Containment", "note": f"Held {len(run['held'])} of {n_aff} affected {plural}" + (f". Missed {', '.join(score['missed'])}" if score["missed"] else ""), "got": score["containment"], "of": 20},
                {"what": "Corrective action", "note": S["score_action"], "got": score["action"], "of": 15},
                {"what": "Efficiency", "note": f"{run['pulls']} record pulls, {run['tests']} {S['test_name']}", "got": score["efficiency"], "of": 10},
            ],
        },
        "vision": None,
        "marks": [None, {"text": f"{len(known(T[1]))} {plural} {S['mark1']}", "held": None, "count": len(known(T[1]))},
                  {"text": f"{len(in_yard)} suspect {plural} in our yard", "held": f"{len(in_yard)} {plural} held in our yard", "count": len(in_yard)}],
    }


def fields(P) -> dict:
    """Tags and lab values for the demo plant database: (station, tag, unit, description, kind)."""
    F, C = P.FAULT, P.FAULT["check"]
    out = {}
    for s in P.STATIONS:
        m = s.get("measure")
        if m:
            out[m["field"]] = (s["id"], m["tag"], m["unit"], m["label"], "tag")
    out[F["field"]] = (F["station"], F["tag"], F["unit"], F["label"], "tag")
    out[C["field"]] = (C["station"], C["tag"], C["unit"], C["label"], "lab")
    return out


def limits(P) -> dict:
    out = {m["field"]: (m.get("lo"), m.get("hi")) for s in P.STATIONS if (m := s.get("measure")) and (m.get("lo") is not None or m.get("hi") is not None)}
    out[P.FAULT["field"]] = P.FAULT["limit"]
    return out


def station(sid, name, shop, kind, system, facts, rule, fmea, rate=0.004, scrap=0.0, value=0, rework=2000, reasons=None, measure=None, key=False, check=None):
    """One workstation. fmea = (mode, effect, cause, control, s, o, d). measure = (field, tag, label, unit, mean, sd, lo, hi[, dp])."""
    mode, effect, cause, control, sv, ov, dv = fmea
    m = None
    if measure:
        f, tag, label, u, mean, sd, lo, hi, *dp = measure
        m = {"field": f, "tag": tag, "label": label, "unit": u, "mean": mean, "sd": sd, "lo": lo, "hi": hi, "dp": dp[0] if dp else 1, "trend": lo is not None or hi is not None}
    return {"id": sid, "name": name, "shop": shop, "kind": kind, "system": system, "facts": facts, "rule": rule,
            "fmea": dict(mode=mode, effect=effect, cause=cause, control=control, s=sv, o=ov, d=dv),
            "rate": rate, "scrap_share": scrap, "value": value, "rework": rework, "reasons": reasons or {}, "measure": m, "key": key, "check": check, "off": None}


def timeline(stations, hours: float):
    """Spread the stations over `hours` before the second-to-last (final check); the last one is shipping."""
    n = len(stations) - 2
    for i, s in enumerate(stations[:-1]):
        s["off"] = round(-hours * (n - i) / n, 2)
    stations[-1]["off"] = None
    return stations
