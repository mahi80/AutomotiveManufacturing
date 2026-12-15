"""Engineering tools on top of the plant records: what a PLM system adds to a quality investigation.

- ECO impact: for an engineering change, every variant, drawing, document, work instruction, PFMEA and control-plan
  row it touches, which of them were updated, and its approvals. For an implemented change, a change-point test
  against the plant's own batches: did failures start when the change landed?
- BOM compare: two variants or two BOM revisions; added, removed and changed parts, supplier and cost impact, risks.
- Drawing check: title block, revision against the released BOM, missing tolerances, and drawing tolerances against
  the control-plan limits the plant actually enforces. Uploaded drawings are read by the vision model and checked the same way.
- Engineering search: questions answered from specifications, drawings, SOPs and the control plan, with citations.
- Assembly instructions: drafted from the BOM, the specifications and the control plan for one station, then checked
  by a validator for missing torque, inspection, safety steps and open changes. Drafts wait for approval.
- Design review: a release gate over BOM, drawings, changes, work instructions, special characteristics and approvals.

All engineering data is simulated (see eng_data.py). With ANTHROPIC_API_KEY set, search answers and instruction
wording come from Claude; every output is checked against the records either way.
"""
from __future__ import annotations

import json
import math
import os
import re
from collections import Counter
from datetime import datetime

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from . import known, pg, read, schema, scope, template, tenant, write
from .eng_data import PACKS

router = APIRouter()
ROLES = ["Design", "Quality", "Manufacturing"]


_CACHE: dict = {}


def pack(p: str) -> dict:
    """The plant's engineering data: the demo pack merged with the files the plant imported."""
    import time
    from .eng_import import overlay
    if not known(p):
        raise HTTPException(404, "unknown plant")
    key = scope(p)
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < 2:
        return hit[1]
    P = overlay(p, PACKS.get(template(p)))
    if not P["parts"] and not P["docs"]:
        raise HTTPException(404, "No engineering data for this plant yet: import a BOM, ECO list, control plan or specification.")
    st = _stations(p)
    names = {v["name"].lower(): k for k, v in st.items()}
    for x in P["parts"].values():
        s_ = (x.get("station") or "").strip()
        x["station"] = s_ if s_ in st else names.get(s_.lower(), s_)
    for e in P["ecos"]:
        e["station"] = e["station"] if e["station"] in st else names.get(str(e["station"]).lower(), e["station"])
        if not e.get("variants"):
            e["variants"] = {v: [r for r, lines in vd["revs"].items() if any(c[1] in lines for c in e["changes"])] for v, vd in P["variants"].items()}
    _CACHE[key] = (time.time(), P)
    return P


def _drop_cache(p: str) -> None:
    _CACHE.pop(scope(p), None)


def _q(sql: str, params: dict | None = None, limit: int = 2000) -> list[dict]:
    try:
        return read(sql, params, limit)[1]
    except Exception:
        return []


def _ts(v) -> str:
    return str(v or "")[:19].replace(" ", "T")


def _stations(p: str) -> dict:
    return {r["station"]: r for r in _q(f"SELECT station, name, seq, rule FROM {schema(p)}.stations ORDER BY seq")}


def _tags(p: str) -> list[dict]:
    rows = _q(f"SELECT tag_path, station, unit, description, lo, hi FROM {schema(p)}.ign_tags")
    for r in rows:
        r["tag"] = r["tag_path"].rsplit("/", 1)[-1]
    return rows


def _rng(lo, hi, unit="") -> str:
    u = f" {unit}" if unit else ""
    if lo is not None and hi is not None:
        return f"{lo:g}–{hi:g}{u}"
    if lo is not None:
        return f"at least {lo:g}{u}"
    if hi is not None:
        return f"at most {hi:g}{u}"
    return "no tolerance"


def _user(request: Request | None) -> str:
    if request is None or "session" not in request.scope:
        return "demo"
    return ((request.session.get("user") or {}).get("email")) or "demo"


# ------------------------------------------------------------------ approvals

def _ensure() -> None:
    ts = "TIMESTAMP" if pg() else "TEXT"
    write(f"CREATE TABLE IF NOT EXISTS qi_app.eng_approvals (plant TEXT, item TEXT, role TEXT, decision TEXT, note TEXT, by_user TEXT, at {ts})", {})


def approvals(p: str, item: str, defaults: dict | None = None) -> dict:
    out = {r: (defaults or {}).get(r, "Pending") for r in ROLES}
    try:
        _ensure()
        for r in read("SELECT role, decision, by_user, note, at FROM qi_app.eng_approvals WHERE plant = :p AND item = :i ORDER BY at", {"p": scope(p), "i": item}, 200)[1]:
            try:
                n = json.loads(r["note"] or "{}")
            except ValueError:
                n = {}
            who = n.get("name") or r["by_user"]
            out[r["role"]] = f"{r['decision']} by {who}" + (f" ({str(r['at'])[:10]}): {n['reason']}" if n.get("reason") else "")
    except Exception:
        pass
    return out


class Approve(BaseModel):
    item: str
    role: str
    decision: str = "Approved"
    reason: str = ""
    signed_name: str = ""


@router.post("/api/plant/{p}/eng/approve")
def approve(p: str, body: Approve, request: Request):
    pack(p)
    from .team import can_sign, chain
    if body.role not in ROLES or body.decision not in ("Approved", "Rejected"):
        raise HTTPException(400, "role must be Design, Quality or Manufacturing; decision Approved or Rejected")
    email = _user(request)
    if not can_sign(None if email == "demo" else email, body.role):
        raise HTTPException(403, f"Signing as {body.role} needs the {body.role.lower()} role. Ask your workspace admin.")
    if len(body.reason.strip()) < 3 or len(body.signed_name.strip()) < 2:
        raise HTTPException(400, "Type your full name and the reason for signing.")
    _ensure()
    now = datetime.utcnow().replace(microsecond=0)
    rec = {"role": body.role, "decision": body.decision, "by": email, "name": body.signed_name.strip()[:80], "reason": body.reason.strip()[:400], "at": now.isoformat()}
    note = json.dumps({**rec, "hash": chain(body.item[:80], rec)})
    write("INSERT INTO qi_app.eng_approvals VALUES (:p, :i, :r, :d, :n, :u, :t)",
          {"p": scope(p), "i": body.item[:80], "r": body.role, "d": body.decision, "n": note, "u": email, "t": now if pg() else now.isoformat()})
    return {"ok": True, "approvals": approvals(p, body.item)}


# ------------------------------------------------------------------ change point

def change_point(p: str, eco: dict) -> dict:
    """Batches built at the change's station before and after it took effect, and which of them failed."""
    s = schema(p)
    eff = eco.get("effective")
    if not eff:
        return {"tested": False, "text": "Not in production yet."}
    passes = _q(f"SELECT lot, ts FROM {s}.mes_passes WHERE station = :st ORDER BY ts", {"st": eco["station"]}, 5000)
    tags = _tags(p)
    bad = set()
    for t in tags:
        cond = []
        if t["lo"] is not None:
            cond.append(f"value < {float(t['lo'])}")
        if t["hi"] is not None:
            cond.append(f"value > {float(t['hi'])}")
        if cond:
            bad |= {r["lot"] for r in _q(f"SELECT DISTINCT lot FROM {s}.ign_history WHERE tag_path = :tp AND ({' OR '.join(cond)})", {"tp": t["tag_path"]})}
    bad |= {r["charg"] for r in _q(f"SELECT charg FROM {s}.sap_qmel")}
    before = [r for r in passes if _ts(r["ts"]) < eff]
    after = [r for r in passes if _ts(r["ts"]) >= eff]
    fa = [r for r in after if r["lot"] in bad]
    fb = [r for r in before if r["lot"] in bad]
    res = {"tested": True, "effective": eff, "station": eco["station"], "before": len(before), "before_failed": len(fb),
           "after": len(after), "after_failed": len(fa), "after_clean": len(after) - len(fa), "failed_lots": sorted({r["lot"] for r in fa + fb})}
    if fa:
        first, last = min(_ts(r["ts"]) for r in fa), max(_ts(r["ts"]) for r in fa)
        gap_h = (datetime.fromisoformat(first) - datetime.fromisoformat(eff)).total_seconds() / 3600
        clean_both_sides = [r for r in after if r["lot"] not in bad and (_ts(r["ts"]) < first or _ts(r["ts"]) > last)]
        res.update(window=[first, last], gap_hours=round(gap_h, 1), clean_outside_window=len(clean_both_sides))
        share_clean = (len(after) - len(fa)) / max(1, len(after))
        if not fb and gap_h >= 4 and share_clean >= 0.7 and clean_both_sides:
            res["verdict"] = "ruled_out"
            res["text"] = (f"{len(after) - len(fa)} of {len(after)} batches built since {eco['id']} took effect ({eff[5:16].replace('T', ' ')}) are clean. "
                           f"The {len(fa)} failing batches fall only between {first[5:16].replace('T', ' ')} and {last[11:16]}, starting {gap_h:.0f} hours after the change, "
                           f"with clean batches on the new part before and after that window. The change does not explain the failures.")
        elif gap_h < 4 and len(fa) / max(1, len(after)) > 3 * (len(fb) / max(1, len(before))):
            res["verdict"] = "suspect"
            res["text"] = f"Failures start within {gap_h:.0f} hours of {eco['id']} and stay high after it: the change is a likely cause."
        else:
            res["verdict"] = "inconclusive"
            res["text"] = f"{len(fa)} of {len(after)} batches after the change failed and {len(fb)} of {len(before)} before it. Not enough to rule the change in or out."
    else:
        res["verdict"] = "ruled_out"
        res["text"] = f"None of the {len(after)} batches built since {eco['id']} took effect failed."
    ppap = [d for d in pack(p)["docs"] if d["type"] == "PPAP" and any(c[1].split("/")[0] in d["refs"] for c in eco["changes"])]
    if ppap:
        res["ppap"] = {"id": ppap[0]["id"], "text": ppap[0]["text"]}
    return res


def eco_summary_for_agent(p: str) -> list[dict]:
    """Implemented changes and their change-point test, for the investigation agent."""
    try:
        P = pack(p)
    except HTTPException:
        return []
    out = []
    for e in P["ecos"]:
        if e["status"] == "implemented":
            cp = change_point(p, e)
            out.append({"eco": e["id"], "title": e["title"], "station": e["station"], "effective": e["effective"], "risk": e["risk"],
                        "verdict": cp.get("verdict"), "test": cp.get("text"), "ppap": (cp.get("ppap") or {}).get("text")})
    return out


# ------------------------------------------------------------------ ECO impact

def _where_used(P: dict, key: str) -> list[str]:
    return [f"{v} rev {r}" for v, vd in P["variants"].items() for r, lines in vd["revs"].items() if key in lines]


@router.get("/api/plant/{p}/eng/summary")
def summary(p: str):
    P = pack(p)
    st = _stations(p)
    return {"product": P["product"],
            "variants": [{"id": v, "name": d["name"], "release": d["release"], "revs": list(d["revs"])} for v, d in P["variants"].items()],
            "ecos": [{"id": e["id"], "title": e["title"], "status": e["status"], "station": e["station"], "station_name": st.get(e["station"], {}).get("name", e["station"])} for e in P["ecos"]],
            "drawings": [{"no": d["no"], "title": d["title"], "rev": d["rev"]} for d in P["drawings"]],
            "stations": [{"id": k, "name": v["name"], "has_parts": any(x["station"] == k for x in P["parts"].values()), "wi": P["wi"].get(k, {}).get("id")} for k, v in st.items()],
            "ai": bool(os.environ.get("ANTHROPIC_API_KEY")), "imported": sorted(set(P.get("imported", [])))}


@router.get("/api/plant/{p}/eng/eco/{eco_id}")
def eco_impact(p: str, eco_id: str):
    P = pack(p)
    e = next((x for x in P["ecos"] if x["id"] == eco_id), None)
    if not e:
        raise HTTPException(404, "unknown ECO")
    st = _stations(p)
    old_new = [(P["parts"][a], P["parts"][b]) for a, b in e["changes"]]
    pns = {n["pn"] for _, n in old_new}
    changes = [{"part": n["pn"], "name": n["name"], "from": f"rev {o['rev']} · {o['supplier']}", "to": f"rev {n['rev']} · {n['supplier']}",
                "sc": n["sc"], "cost_delta": (n["cost"] - o["cost"]) * n["qty"]} for o, n in old_new]
    variants = sorted({u for _, n in old_new for u in _where_used(P, f"{n['pn']}/{n['rev']}")})
    items = []
    for d in P["drawings"]:
        if d["pn"] in pns:
            new_rev = next(n["rev"] for _, n in old_new if n["pn"] == d["pn"])
            ok = d["no"] in e["updated"] and d["rev"] == new_rev
            items.append({"kind": "Drawing", "id": d["no"], "title": d["title"], "rev": d["rev"], "status": "updated" if ok else "needs update",
                          "why": f"Part goes to rev {new_rev}; drawing is at rev {d['rev']}." if not ok else f"At rev {d['rev']}."})
    for d in P["docs"]:
        if pns & set(d["refs"]) or d["station"] == e["station"]:
            items.append({"kind": d["type"], "id": d["id"], "title": d["title"], "rev": d["rev"],
                          "status": "updated" if d["id"] in e["updated"] else ("review" if d["type"] in ("PFMEA", "Specification", "SOP") else "needs update"),
                          "why": "Updated for this change." if d["id"] in e["updated"] else "Mentions the changed part or station; not yet reviewed for this change."})
    w = P["wi"].get(e["station"])
    if w and not any(i["id"] == w["id"] for i in items):
        items.append({"kind": "Work instruction", "id": w["id"], "title": st.get(e["station"], {}).get("name", ""), "rev": w["rev"],
                      "status": "updated" if w["id"] in e["updated"] else "needs update", "why": f"Written for BOM rev {w['bom_rev']}."})
    for t in _tags(p):
        if t["station"] == e["station"]:
            items.append({"kind": "Control plan", "id": t["tag"], "title": t["description"], "rev": "live", "status": "review",
                          "why": f"Limit {_rng(t['lo'], t['hi'], t['unit'])}: check it still fits the changed part."})
    order = {"needs update": 0, "review": 1, "updated": 2}
    items.sort(key=lambda i: order[i["status"]])
    cp = change_point(p, e)
    counts = Counter(i["status"] for i in items)
    return {"eco": {k: e[k] for k in ("id", "title", "status", "effective", "reason", "risk", "station")}, "station_name": st.get(e["station"], {}).get("name", e["station"]),
            "changes": changes, "variants": variants, "items": items, "counts": dict(counts), "change_point": cp,
            "approvals": approvals(p, e["id"], e["approvals"]),
            "report": f"{e['id']} touches {len(variants)} BOM revisions and {len(items)} documents and checks: {counts.get('needs update', 0)} need updating, "
                      f"{counts.get('review', 0)} need review, {counts.get('updated', 0)} done."}


# ------------------------------------------------------------------ BOM compare

def _bom(P: dict, v: str, rev: str) -> list[dict]:
    if v not in P["variants"] or rev not in P["variants"][v]["revs"]:
        raise HTTPException(404, "unknown variant or revision")
    return [P["parts"][k] for k in P["variants"][v]["revs"][rev]]


@router.get("/api/plant/{p}/eng/bom")
def bom(p: str, variant: str, rev: str):
    P = pack(p)
    lines = _bom(P, variant, rev)
    return {"variant": variant, "rev": rev, "lines": lines, "cost": sum(x["cost"] * x["qty"] for x in lines)}


@router.get("/api/plant/{p}/eng/bom/diff")
def bom_diff(p: str, a: str, b: str):
    """a and b as VARIANT:REV, for example TR45-2WD:A."""
    P = pack(p)
    try:
        (va, ra), (vb, rb) = a.split(":"), b.split(":")
    except ValueError:
        raise HTTPException(400, "use VARIANT:REV")
    A, B = {x["pn"]: x for x in _bom(P, va, ra)}, {x["pn"]: x for x in _bom(P, vb, rb)}
    open_pns = {P["parts"][c[1]]["pn"] for e in P["ecos"] if e["status"] == "open" for c in e["changes"]}
    dwg = {d["pn"]: d for d in P["drawings"]}
    added = [B[k] for k in B if k not in A]
    removed = [A[k] for k in A if k not in B]
    changed = []
    for k in A.keys() & B.keys():
        o, n = A[k], B[k]
        what = [w for w, c in (("revision", o["rev"] != n["rev"]), ("supplier", o["supplier"] != n["supplier"]), ("quantity", o["qty"] != n["qty"]), ("cost", o["cost"] != n["cost"])) if c]
        if what:
            changed.append({"pn": k, "name": n["name"], "from": o, "to": n, "what": what})
    risks = []
    for x in added + [c["to"] for c in changed]:
        if x["sc"]:
            risks.append({"level": "high" if x["sc"] == "CC" else "medium", "text": f"{x['pn']} rev {x['rev']} ({x['name']}) is a {'critical' if x['sc'] == 'CC' else 'significant'} characteristic part: needs PPAP and a control-plan check."})
        if x["drawing"] and x["pn"] in dwg and dwg[x["pn"]]["rev"] != x["rev"]:
            risks.append({"level": "high", "text": f"{x['pn']} goes to rev {x['rev']} but drawing {dwg[x['pn']]['no']} is still rev {dwg[x['pn']]['rev']}."})
        if x["pn"] in open_pns and x["rev"] == max(r["rev"] for r in P["parts"].values() if r["pn"] == x["pn"]):
            risks.append({"level": "medium", "text": f"{x['pn']} rev {x['rev']} belongs to an ECO that is still open."})
    for c in changed:
        if "supplier" in c["what"]:
            risks.append({"level": "medium", "text": f"{c['pn']}: new supplier {c['to']['supplier']} (was {c['from']['supplier']})."})
    ca, cb = sum(x["cost"] * x["qty"] for x in A.values()), sum(x["cost"] * x["qty"] for x in B.values())
    return {"a": a, "b": b, "added": added, "removed": removed, "changed": changed, "cost_a": ca, "cost_b": cb, "cost_delta": cb - ca, "risks": risks,
            "summary": f"{len(added)} added, {len(removed)} removed, {len(changed)} changed; cost per unit {'+' if cb >= ca else '−'}₹{abs(cb - ca):,.0f}."}


# ------------------------------------------------------------------ drawings

def _words(t: str) -> set:
    return {w for w in re.findall(r"[a-z]{3,}", (t or "").lower()) if w not in STOP}


def _control_for(P: dict, pn: str, feature: str) -> dict | None:
    """A control-plan row the plant imported for this part and characteristic."""
    fw = _words(feature)
    best, score = None, 0.0
    for c in P.get("controls", []):
        if pn and c.get("pn") != pn:
            continue
        cw = _words(c.get("feature", ""))
        sc = len(fw & cw) / max(1, len(fw | cw))
        if sc > score:
            best, score = c, sc
    return best if score >= 0.4 else None


def check_drawing(p: str, d: dict) -> dict:
    try:
        P = pack(p)
    except HTTPException:
        P = {}
    tags = {t["tag"]: t for t in _tags(p)}
    f = []
    for k, label in (("drawn", "Drawn by"), ("checked", "Checked by"), ("approved", "Approved by"), ("date", "Date")):
        if not d.get(k):
            f.append({"level": "high" if k in ("checked", "approved") else "medium", "area": "Title block", "text": f"{label} is empty."})
    if not d.get("material") and "assembly" not in (d.get("title") or "").lower() and "schedule" not in (d.get("title") or "").lower():
        f.append({"level": "medium", "area": "Title block", "text": "No material given."})
    pn = d.get("pn")
    if pn and P:
        used = sorted({P["parts"][k]["rev"] for v in P["variants"].values() for k in v["revs"][v["release"]] if P["parts"][k]["pn"] == pn})
        if used and d.get("rev") not in used:
            f.append({"level": "high", "area": "Revision", "text": f"Drawing is rev {d.get('rev')}; the released BOM uses rev {', '.join(used)}."})
        for e in P["ecos"]:
            if e["status"] == "open" and any(P["parts"][c[1]]["pn"] == pn for c in e["changes"]):
                f.append({"level": "medium", "area": "Revision", "text": f"{e['id']} is open on this part and the drawing has not been revised for it."})
    for x in d.get("dims") or []:
        lo, hi = x.get("lo"), x.get("hi")
        name = x.get("feature") or "Dimension"
        if lo is None and hi is None:
            f.append({"level": "high" if x.get("sc") else "medium", "area": "Tolerance", "text": f"{name}: no tolerance."})
        t = tags.get(x.get("tag") or "")
        if not t and P:
            c = _control_for(P, pn or "", name)
            if c and c.get("tag") in tags:
                t = tags[c["tag"]]
            elif c:
                t = {"lo": c.get("lo"), "hi": c.get("hi"), "unit": c.get("unit") or x.get("unit", "")}
        if t:
            if (t["lo"], t["hi"]) != (lo, hi):
                looser = (t["lo"] is not None and lo is not None and t["lo"] < lo) or (t["hi"] is not None and hi is not None and t["hi"] > hi)
                f.append({"level": "high" if looser else "medium", "area": "Control plan",
                          "text": f"{name}: drawing says {_rng(lo, hi, x.get('unit', ''))}, the control plan checks {_rng(t['lo'], t['hi'], t['unit'])}"
                                  + (". The plant accepts parts the drawing rejects." if looser else ".")})
        elif x.get("sc") and lo is not None or x.get("sc") and hi is not None:
            f.append({"level": "low", "area": "Control plan", "text": f"{name} is a {'critical' if x['sc'] == 'CC' else 'significant'} characteristic with no recorded check in the control plan."})
    lv = Counter(i["level"] for i in f)
    return {"findings": f, "status": "fail" if lv["high"] else "warn" if f else "pass", "counts": dict(lv)}


@router.get("/api/plant/{p}/eng/drawings")
def drawings(p: str):
    P = pack(p)
    out = [{**d, "check": check_drawing(p, d), "source": "PLM"} for d in P["drawings"]]
    for u in _q("SELECT id, filename, uploaded_at, status, summary FROM qi_app.uploads WHERE plant = :p AND kind = 'drawing' ORDER BY uploaded_at DESC", {"p": scope(p)}, 20):
        try:
            s = json.loads(u["summary"] or "{}")
        except Exception:
            s = {}
        fl = s.get("fields") or {}
        if not fl:
            out.append({"no": u["filename"], "title": s.get("message", "Uploaded drawing"), "rev": "", "dims": [], "source": "upload", "upload_id": u["id"],
                        "check": {"findings": [{"level": "medium", "area": "Reading", "text": s.get("message", "Not read yet.")}], "status": "warn", "counts": {}}})
            continue
        d = {"no": fl.get("drawing_no") or u["filename"], "pn": fl.get("part_no"), "rev": fl.get("rev"), "title": fl.get("title"), "material": fl.get("material"),
             "drawn": fl.get("drawn_by"), "checked": fl.get("checked_by"), "approved": fl.get("approved_by"), "date": fl.get("date"),
             "dims": [{"id": str(i + 1), "feature": x.get("feature"), "nominal": x.get("nominal"), "lo": x.get("lo"), "hi": x.get("hi"), "unit": x.get("unit", ""), "sc": x.get("sc", "")}
                      for i, x in enumerate(fl.get("dims") or [])], "notes": fl.get("notes") or [], "scale": fl.get("scale", "")}
        out.append({**d, "check": check_drawing(p, d), "source": "upload", "upload_id": u["id"], "confidence": fl.get("confidence")})
    return {"drawings": out}


class Measure(BaseModel):
    values: dict[str, float]


@router.post("/api/plant/{p}/eng/drawings/{no}/measure")
def measure(p: str, no: str, body: Measure):
    d = next((x for x in pack(p)["drawings"] if x["no"] == no), None)
    if not d:
        raise HTTPException(404, "unknown drawing")
    res = []
    for x in d["dims"]:
        if x["id"] in body.values:
            v = body.values[x["id"]]
            ok = (x["lo"] is None or v >= x["lo"]) and (x["hi"] is None or v <= x["hi"])
            res.append({"id": x["id"], "feature": x["feature"], "value": v, "limit": _rng(x["lo"], x["hi"], x["unit"]), "ok": ok})
    return {"results": res, "ok": all(r["ok"] for r in res)}


# ------------------------------------------------------------------ engineering search

WORD = re.compile(r"[a-z]{2,}-\d{3,4}|[a-z]+\d*|\d+(?:\.\d+)?", re.I)
STOP = set("the a an of to and or for on in at is are what which how do does with by from this that it be as after before per every".split())


def _corpus(p: str) -> list[dict]:
    P = pack(p)
    st = _stations(p)
    items = [{"id": d["id"], "kind": d["type"], "title": f"{d['title']} (rev {d['rev']})", "text": d["text"], "station": d["station"]} for d in P["docs"]]
    for d in P["drawings"]:
        dims = "; ".join(f"{x['feature']} {_rng(x['lo'], x['hi'], x['unit'])}" + (f" ({x['sc']})" if x["sc"] else "") for x in d["dims"])
        items.append({"id": d["no"], "kind": "Drawing", "title": f"{d['title']} (rev {d['rev']})", "text": f"Part {d['pn']} rev {d['rev']}. {dims}. " + " ".join(d["notes"]), "station": ""})
    for k, x in P["parts"].items():
        if x["spec"]:
            items.append({"id": k.replace("/", " rev "), "kind": "Part", "title": x["name"], "text": f"{x['pn']} rev {x['rev']}, {x['name']}, from {x['supplier']}: {x['spec']}.", "station": x["station"]})
    for t in _tags(p):
        items.append({"id": f"CP-{t['tag']}", "kind": "Control plan", "title": f"{t['description']} at {st.get(t['station'], {}).get('name', t['station'])}",
                      "text": f"{t['description']}: {_rng(t['lo'], t['hi'], t['unit'])}, recorded by Ignition tag {t['tag']} on every batch.", "station": t["station"]})
    for i, c in enumerate(P.get("controls", [])):
        items.append({"id": f"CP-{c.get('pn', '')}-{i + 1}", "kind": "Control plan", "title": f"{c['feature']} ({c.get('pn', '')})",
                      "text": f"{c.get('pn', '')} {c['feature']}: {_rng(c.get('lo'), c.get('hi'), c.get('unit', ''))}; {c.get('method', '')} {c.get('freq', '')}. From {c.get('source', 'the control plan')}.",
                      "station": c.get("station", "")})
    for k, s in st.items():
        if s.get("rule"):
            items.append({"id": f"CP-{k}", "kind": "Control plan", "title": s["name"], "text": f"{s['name']}: {s['rule']}.", "station": k})
    return items


def _stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf) and not re.match(r"[a-z]{2}-\d", w):
            return w[: -len(suf)]
    return w


def _toks(s: str) -> list[str]:
    return [_stem(w.lower()) for w in WORD.findall(s) if w.lower() not in STOP]


def search_docs(p: str, q: str, k: int = 5) -> list[dict]:
    items = _corpus(p)
    docs = [Counter(_toks(i["title"] + " " + i["text"] + " " + i["id"])) for i in items]
    df = Counter(w for d in docs for w in d)
    qt = _toks(q)
    scored = []
    for i, d in zip(items, docs):
        s = sum(math.log(1 + len(items) / df[w]) * (2.5 if re.match(r"[a-z]{2}-\d", w) else 1) for w in set(qt) if w in d)
        if s > 0:
            sents = re.split(r"(?<=[.;])\s+", i["text"])
            best = max(sents, key=lambda x: len(set(_toks(x)) & set(qt)))
            scored.append({**i, "score": round(s, 2), "best": best})
    return sorted(scored, key=lambda x: -x["score"])[:k]


class Ask(BaseModel):
    q: str


async def _claude(system: str, user: str, max_tokens: int = 900) -> str:
    body = {"model": os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5"), "max_tokens": max_tokens, "system": system, "messages": [{"role": "user", "content": user}]}
    async with httpx.AsyncClient() as h:
        r = await h.post("https://api.anthropic.com/v1/messages", json=body, timeout=60,
                         headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01", "content-type": "application/json"})
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json()["content"] if b.get("type") == "text")


@router.post("/api/plant/{p}/eng/search")
async def search(p: str, body: Ask):
    hits = search_docs(p, body.q[:300])
    if not hits:
        return {"answer": "Nothing in the specifications, drawings or control plan matches that. Try a part number, a station or a characteristic.", "cites": [], "hits": [], "mode": "search"}
    ids = {h["id"] for h in hits}
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            src = "\n".join(f"[{h['id']}] {h['kind']}: {h['title']}. {h['text']}" for h in hits)
            out = await _claude("You answer engineering questions for a plant using only the sources given. Reply with JSON only: "
                                '{"answer":"<2-3 sentences, with values and units>","cites":["<source id>"],"applies_to":"<part, revision or station it applies to>",'
                                '"conflict":"<any disagreement between sources, else empty>"}. If the sources do not answer, say so.', f"Question: {body.q}\n\nSources:\n{src}")
            j = json.loads(out[out.find("{"): out.rfind("}") + 1])
            j["cites"] = [c for c in j.get("cites", []) if c in ids]
            if j["cites"]:
                return {**j, "hits": hits, "mode": "claude"}
        except Exception:
            pass
    top = hits[0]
    return {"answer": top["best"], "cites": [top["id"]], "applies_to": top["title"], "hits": hits, "mode": "search"}


# ------------------------------------------------------------------ assembly instructions

FASTENER = re.compile(r"\b(bolt|nut|screw|stud)s?\b", re.I)


def _facts(p: str, variant: str, rev: str, station: str) -> dict:
    P = pack(p)
    st = _stations(p)
    if station not in st:
        raise HTTPException(404, "unknown station")
    lines = [x for x in _bom(P, variant, rev) if x["station"] == station]
    tags = [t for t in _tags(p) if t["station"] == station]
    docs = [d for d in P["docs"] if d["station"] == station and d["type"] in ("Specification", "SOP", "Work instruction")]
    opens = [e for e in P["ecos"] if e["status"] == "open" and e["station"] == station]
    return {"P": P, "name": st[station]["name"], "rule": st[station].get("rule", ""), "lines": lines, "tags": tags, "docs": docs, "opens": opens}


def _lc(t: str) -> str:
    return t[:1].lower() + t[1:] if t[:2] != t[:2].upper() else t


def _draft(f: dict, station: str, capa: bool) -> list[dict]:
    P = f["P"]
    steps = [{"kind": "safety", "text": P["safety"].get(station, "Wear safety glasses and gloves. Check the station is clear before starting."), "refs": []}]
    for x in f["lines"]:
        steps.append({"kind": "pick", "text": f"Pick {x['qty']} × {x['name']} ({x['pn']} rev {x['rev']}). Scan the label; the system rejects the wrong revision.", "refs": [f"{x['pn']}/{x['rev']}"]})
        if FASTENER.search(x["name"]) and x["spec"]:
            steps.append({"kind": "fit", "text": f"Fit and tighten {_lc(x['name'].split(',')[0])} to {x['spec']}. The tool records every value.", "refs": [f"{x['pn']}/{x['rev']}"]})
        elif x["spec"]:
            steps.append({"kind": "fit", "text": f"Fit {_lc(x['name'].split(',')[0])}: {x['spec']}.", "refs": [f"{x['pn']}/{x['rev']}"]})
        else:
            steps.append({"kind": "fit", "text": f"Fit {_lc(x['name'].split(',')[0])} as shown on the station screen.", "refs": [f"{x['pn']}/{x['rev']}"]})
    for t in f["tags"]:
        steps.append({"kind": "inspect", "text": f"Check {_lc(t['description'])} is {_rng(t['lo'], t['hi'], t['unit'])} on the screen before releasing the {P['product'].lower()}.", "refs": [f"CP-{t['tag']}"]})
    if f["rule"]:
        steps.append({"kind": "inspect", "text": f"Control plan: {f['rule']}.", "refs": [f"CP-{station}"]})
    if capa and P["capa"].get(station):
        steps.insert(1, {"kind": "capa", "text": P["capa"][station], "refs": ["CAPA"]})
    return steps


def validate(f: dict, steps: list[dict], station: str, rev: str, variant: str) -> list[dict]:
    P = f["P"]
    flags = []
    text = " ".join(s["text"] for s in steps)
    if not any(s["kind"] == "safety" for s in steps):
        flags.append({"level": "high", "text": "No safety step."})
    for x in f["lines"]:
        if x["pn"] not in text:
            flags.append({"level": "high", "text": f"{x['pn']} ({x['name']}) is on the BOM but not in the steps."})
        if FASTENER.search(x["name"]) and not re.search(r"N·m", x["spec"] or ""):
            flags.append({"level": "high", "text": f"{x['pn']} is a fastener with no torque value in its specification."})
        m = re.search(r"(\d+)\s*N·m", x["spec"] or "")
        if m and m.group(1) not in text:
            flags.append({"level": "high", "text": f"Torque {m.group(1)} N·m for {x['pn']} is missing from the steps."})
        if x["sc"] and not f["tags"] and not f["rule"]:
            flags.append({"level": "medium", "text": f"{x['pn']} is a {'critical' if x['sc'] == 'CC' else 'significant'} characteristic but the station has no recorded check."})
    if not any(s["kind"] == "inspect" for s in steps):
        flags.append({"level": "medium", "text": "No inspection step before the part leaves the station."})
    for e in f["opens"]:
        flags.append({"level": "medium", "text": f"{e['id']} is open on this station ({e['title'].lower()}); this draft follows BOM rev {rev} and must be redone when it is released."})
    w = P["wi"].get(station)
    if w and w["bom_rev"] != rev:
        flags.append({"level": "low", "text": f"The current work instruction {w['id']} rev {w['rev']} was written for BOM rev {w['bom_rev']}; this draft replaces it for {variant} rev {rev}."})
    if not f["lines"]:
        flags.append({"level": "low", "text": "No BOM parts are fitted at this station for this variant; the steps cover checks only."})
    return flags


class AssemblyReq(BaseModel):
    variant: str
    rev: str
    station: str
    capa: bool = False


@router.post("/api/plant/{p}/eng/assembly")
async def assembly(p: str, body: AssemblyReq):
    f = _facts(p, body.variant, body.rev, body.station)
    steps = _draft(f, body.station, body.capa)
    mode = "rules"
    if os.environ.get("ANTHROPIC_API_KEY") and f["lines"]:
        try:
            facts = {"station": f["name"], "safety": steps[0]["text"], "parts": [{k: x[k] for k in ("pn", "rev", "name", "qty", "spec", "sc")} for x in f["lines"]],
                     "checks": [s["text"] for s in steps if s["kind"] in ("inspect", "capa")], "existing": [d["text"] for d in f["docs"]][:3]}
            out = await _claude("You write shop-floor assembly instructions. Use only the facts given. Short imperative sentences an operator can follow. "
                                "Keep every part number, revision and torque value exactly as given. Reply with JSON only: "
                                '{"steps":[{"kind":"safety|capa|pick|fit|inspect","text":"","refs":["<part no/rev or check id>"]}]}. Safety first; checks last.',
                                json.dumps(facts), 1400)
            cs = json.loads(out[out.find("{"): out.rfind("}") + 1]).get("steps") or []
            cs = [s for s in cs if s.get("kind") in ("safety", "capa", "pick", "fit", "inspect") and s.get("text")]
            if len(cs) >= 3:
                steps, mode = cs, "claude"
        except Exception:
            pass
    flags = validate(f, steps, body.station, body.rev, body.variant)
    item = f"WI:{body.variant}:{body.rev}:{body.station}"
    return {"station": body.station, "name": f["name"], "variant": body.variant, "rev": body.rev, "mode": mode, "steps": steps, "flags": flags,
            "sources": [d["id"] for d in f["docs"]], "item": item, "approvals": approvals(p, item),
            "status": "Blocked by the validator" if any(x["level"] == "high" for x in flags) else "Draft, waiting for approval"}


# ------------------------------------------------------------------ design review

@router.get("/api/plant/{p}/eng/review")
def design_review(p: str, variant: str, rev: str):
    P = pack(p)
    lines = _bom(P, variant, rev)
    st = _stations(p)
    tags = _tags(p)
    checks = []

    def add(name, status, detail, owner):
        checks.append({"check": name, "status": status, "detail": detail, "owner": owner})

    miss = [x["pn"] for x in lines if not x["supplier"] or x["cost"] is None]
    add("BOM complete", "fail" if miss else "pass", f"Missing supplier or cost: {', '.join(miss)}." if miss else f"{len(lines)} lines, each with supplier and cost.", "Design")
    dwg = {d["pn"]: d for d in P["drawings"] if d["pn"]}
    off = [f"{x['pn']} rev {x['rev']} vs drawing rev {dwg[x['pn']]['rev']}" for x in lines if x["pn"] in dwg and dwg[x["pn"]]["rev"] != x["rev"]]
    nodwg = [x["pn"] for x in lines if x["sc"] and not x["drawing"]]
    add("Drawing revisions match the BOM", "fail" if off else "pass", "; ".join(off) + "." if off else "Every drawn part is at its BOM revision.", "Design")
    if nodwg:
        add("Special-characteristic parts have drawings", "warn", f"No drawing for {', '.join(nodwg)}.", "Design")
    bad_d = [(d["no"], check_drawing(p, d)) for d in P["drawings"] if d["pn"] in {x["pn"] for x in lines} or not d["pn"]]
    hi = [f"{n}: {c['findings'][0]['text']}" for n, c in bad_d if c["status"] == "fail"]
    add("Drawings pass the drawing check", "fail" if hi else "pass", " ".join(hi[:3]) if hi else "No high findings.", "Design")
    keys = set(P["variants"][variant]["revs"][rev])
    eco_in = [e for e in P["ecos"] if any(c[1] in keys for c in e["changes"])]
    for e in eco_in:
        imp = eco_impact(p, e["id"])
        need = [i["id"] for i in imp["items"] if i["status"] == "needs update"]
        pend = [r for r, v in imp["approvals"].items() if not str(v).startswith("Approved")]
        add(f"{e['id']} documents updated", "fail" if need else "pass", f"Still to update: {', '.join(need)}." if need else "All documents updated.", "Manufacturing")
        if pend:
            add(f"{e['id']} approved", "fail", f"Waiting for {', '.join(pend)}.", "Quality")
    used = {x["station"] for x in lines}
    no_wi = [st.get(s, {}).get("name", s) for s in used if s not in P["wi"]]
    stale = [f"{P['wi'][s]['id']} (written for rev {P['wi'][s]['bom_rev']})" for s in used if s in P["wi"] and P["wi"][s]["bom_rev"] != rev and any(x["station"] == s and f"{x['pn']}/{x['rev']}" not in P["variants"][variant]["revs"][P["wi"][s]["bom_rev"]] for x in lines if P["wi"][s]["bom_rev"] in P["variants"][variant]["revs"])]
    add("Work instructions for every station", "warn" if no_wi else "pass",
        f"{len(no_wi)} stations have no released work instruction in PLM: {', '.join(sorted(no_wi)[:5])}{' and others' if len(no_wi) > 5 else ''}. Draft them in Assembly instructions." if no_wi else "All stations covered.", "Manufacturing")
    if stale:
        add("Work instructions match this BOM revision", "fail", f"Out of date: {', '.join(stale)}.", "Manufacturing")
    sc_st = {x["station"] for x in lines if x["sc"]}
    tagged = {t["station"] for t in tags}
    ruled = {k for k, v in st.items() if v.get("rule")}
    uncov = [st.get(s, {}).get("name", s) for s in sc_st if s not in tagged and s not in ruled]
    add("Special characteristics in the control plan", "fail" if uncov else "pass",
        f"No control-plan check at {', '.join(uncov)}." if uncov else f"{len(sc_st)} stations with special characteristics, all with a recorded check.", "Quality")
    pf = [d for d in P["docs"] if d["type"] == "PFMEA"]
    eco_st = {e["station"] for e in eco_in}
    missing_pf = [st.get(s, {}).get("name", s) for s in eco_st if not any(s in d["text"].lower().split() or d["station"] == s for d in pf)]
    add("PFMEA covers changed stations", "warn" if missing_pf or not pf else "pass",
        (f"{pf[0]['id']} rev {pf[0]['rev']} has no row for {', '.join(missing_pf)}." if missing_pf else f"{pf[0]['id']} rev {pf[0]['rev']} covers {', '.join(sorted(eco_st))}.") if pf else "No PFMEA in PLM.", "Quality")
    item = f"REL:{variant}:{rev}"
    ap = approvals(p, item, P["approvals"])
    pend = [r for r, v in ap.items() if not str(v).startswith("Approved")]
    add("Release approvals", "fail" if pend else "pass", f"Waiting for {', '.join(pend)}." if pend else "Design, Quality and Manufacturing signed.", "Programme")
    c = Counter(x["status"] for x in checks)
    return {"variant": variant, "rev": rev, "name": P["variants"][variant]["name"], "checks": checks, "counts": dict(c), "item": item, "approvals": ap,
            "verdict": "Not ready" if c["fail"] else "Ready with conditions" if c["warn"] else "Ready",
            "summary": f"{c.get('pass', 0)} passed, {c.get('warn', 0)} warnings, {c.get('fail', 0)} blocking"}


# ------------------------------------------------------------------ BOM wastage against the drawing and the actuals

def _actual(p: str, P: dict, m: dict) -> dict | None:
    """Actual gross weight per unit: the plant's imported goods-receipt weights, else simulated receipts for the demo parts."""
    ws = P.get("weights", {}).get(m["pn"])
    if ws:
        ks = [w["kg"] for w in ws]
        return {"mean": round(sum(ks) / len(ks), 2), "min": min(ks), "max": max(ks), "batches": len(ks), "source": f"Your file: {ws[0]['source']}",
                "rows": [{"lot": w["batch"] or w["date"], "kg": w["kg"]} for w in ws[-12:]], "imported": True}
    if m.get("actual_mean"):
        return {"mean": m["actual_mean"], "min": m["actual_mean"], "max": m["actual_mean"], "batches": 0, "source": "Typed in", "rows": []}
    if not m.get("actual"):
        return None
    import random
    lots = _q(f"SELECT lot FROM {schema(p)}.mes_passes WHERE station = :s ORDER BY ts", {"s": m["actual"]["station"]}, 5000)
    rows = []
    for r in lots[-60:]:
        rnd = random.Random(f"{p}{m['pn']}{r['lot']}")
        rows.append({"lot": r["lot"], "kg": round(rnd.gauss(m["actual"]["mean"], m["actual"]["sd"]), 2)})
    ks = [r["kg"] for r in rows] or [m["actual"]["mean"]]
    return {"mean": round(sum(ks) / len(ks), 2), "min": min(ks), "max": max(ks), "batches": len(rows), "source": m["actual"]["source"] + " (simulated)", "rows": rows[-12:]}


def wastage_item(p: str, m: dict, P: dict | None = None, allow: dict | None = None) -> dict:
    from .eng_import import allowances
    P = P or pack(p)
    allow = allow or allowances(p)
    part = next((x for x in P["parts"].values() if x["pn"] == m["pn"]), {"name": m.get("label") or m["pn"]})
    lines, missing = [], []
    net = m.get("net_kg")
    justified = None
    if m.get("form") == "Sheet" and m.get("blank_m2") and m.get("flat_m2") and m.get("thickness_mm"):
        net = round(m["flat_m2"] * m["thickness_mm"] * m["density"], 2)
        blank = round(m["blank_m2"] * m["thickness_mm"] * m["density"], 2)
        lines.append({"feature": "Blank minus flat pattern (trim, nesting, profile allowance)", "gdt": (m.get("features") or [["", ""]])[0][1],
                      "rule": f"Blank {m['blank_m2']} m² − flat pattern {m['flat_m2']} m² × {m['thickness_mm']} mm", "kg": round(blank - net, 2)})
        justified = blank
    elif net:
        for feat, gdt, rule, qty in m.get("features") or []:
            a = allow.get(rule)
            if not a or qty in (None, ""):
                missing.append(f"{feat}: {'no allowance rule' if not a else 'area or volume not given'}")
                continue
            vol = float(qty) if a["stock_mm"] is None else float(qty) * a["stock_mm"] / 10
            lines.append({"feature": feat, "gdt": gdt, "rule": a["text"] + (f": {a['stock_mm']:g} mm on {float(qty):g} cm²" if a["stock_mm"] is not None else f": {float(qty):g} cm³"),
                          "kg": round(vol * m["density"] / 1000, 2), "plant_rule": bool(a.get("plant"))})
        if lines:
            justified = round(net + sum(l["kg"] for l in lines), 2)
    else:
        missing.append("finished mass")
    act = _actual(p, P, m)
    bom = m.get("bom_gross_kg")
    if bom is None:
        missing.append("BOM gross weight")
    if act is None:
        missing.append("actual weights")
    ref = act["mean"] if act else justified
    tol = 0.02 * (ref or bom or 1)
    if bom is None or ref is None:
        verdict, text, gap = "incomplete", "Not enough to judge yet: " + ", ".join(missing) + ".", 0
    else:
        gap = round(bom - ref, 2)
        against = f"the {act['mean']} kg actually used" if act else f"the {justified} kg the drawing justifies"
        if abs(gap) <= tol:
            verdict, text = "justified", f"The BOM's {bom} kg matches {against}."
        elif gap > 0:
            verdict, text = "overstated", f"The BOM claims {bom} kg against {against}: wastage is overstated by {gap} kg per unit."
        else:
            verdict, text = "understated", f"The BOM claims {bom} kg against {against}: wastage is understated by {-gap} kg per unit, so standard cost and material orders run short."
        if justified and act:
            text += f" The drawing justifies {justified} kg."
            if act["mean"] - justified > 0.02 * justified:
                text += f" Actual use is {round(act['mean'] - justified, 2)} kg above what the drawing needs: check the supplier's casting or forging weight, or scrap on the line."
        if not act:
            text += " No actual weights yet, so this compares against the drawing only."
    vol_units = m.get("volume") if m.get("volume") is not None else P.get("volume", 0)
    price = m.get("price_kg") or 0
    impact = round(abs(gap) * price * (vol_units or 0)) if verdict in ("overstated", "understated") else 0
    pct = lambda g: round(100 * (g - net) / g, 1) if g and net else None
    return {"pn": m["pn"], "name": part.get("name", m["pn"]), "label": m.get("label") or part.get("name", m["pn"]), "form": m.get("form", ""), "material": m.get("material", ""),
            "drawing": m.get("drawing", ""), "net_kg": net, "bom_gross_kg": bom, "bom_waste_pct": pct(bom), "justified_gross_kg": justified, "justified_waste_pct": pct(justified),
            "actual": act, "actual_waste_pct": pct(act["mean"]) if act else None, "lines": lines, "missing": missing, "verdict": verdict, "text": text,
            "billed": m.get("billed", ""), "price_kg": price, "volume": vol_units or 0, "impact_inr": impact, "source": m.get("source", "demo")}


@router.get("/api/plant/{p}/eng/wastage")
def wastage(p: str):
    from .eng_import import allowances
    P = pack(p)
    allow = allowances(p)
    items = [wastage_item(p, m, P, allow) for m in P.get("material", [])]
    done = {i["pn"] for i in items}
    for x in P["parts"].values():   # imported BOM lines with gross and net weights: BOM against the actual receipts
        if x.get("source") and x.get("gross_kg") and x.get("net_kg") and x["pn"] not in done:
            done.add(x["pn"])
            items.append(wastage_item(p, {"pn": x["pn"], "net_kg": x["net_kg"], "bom_gross_kg": x["gross_kg"], "density": 7.85, "form": "", "drawing": x.get("drawing", ""),
                                          "features": [], "source": x["source"], "price_kg": 0}, P, allow))
    return {"items": items, "allowances": allow, "total_impact_inr": sum(i["impact_inr"] for i in items),
            "note": "Allowances are typical values until the plant sets its own below. Demo weights and goods movements are simulated; imported files are used as given."}


class Feature(BaseModel):
    feature: str
    gdt: str = ""
    rule: str
    qty: float | None = None


class CustomWastage(BaseModel):
    pn: str
    drawing: str = ""
    material: str = ""
    form: str = "Casting"
    density: float = 7.85
    net_kg: float | None = None
    bom_gross_kg: float | None = None
    price_kg: float | None = None
    volume: int | None = None
    actual_mean: float | None = None
    features: list[Feature] = []
    thickness_mm: float | None = None
    blank_m2: float | None = None
    flat_m2: float | None = None


@router.post("/api/plant/{p}/eng/wastage/check")
def wastage_check(p: str, body: CustomWastage):
    P = pack(p)
    m = body.model_dump()
    m["features"] = [(f.feature, f.gdt, f.rule, f.qty) for f in body.features]
    m["source"] = "your drawing"
    return wastage_item(p, m, P)


@router.get("/api/plant/{p}/eng/wastage/proposal/{upload_id}")
def wastage_proposal(p: str, upload_id: str):
    from .eng_import import proposal
    return proposal(p, upload_id, pack(p))
