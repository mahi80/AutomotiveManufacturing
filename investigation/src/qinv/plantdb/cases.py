"""Investigation cases, and replays of closed cases.

A case starts from a customer complaint (or from a live run) and keeps everything an 8D needs: a number, an owner,
a status (open → investigating → contained → root cause → corrective action → verifying → closed), the investigation
run with its cited steps, D1–D8 text drafted from that run and edited by the team, every change as a dated event, and
the effectiveness check: after the fix, the root-cause tag's readings must stay inside their limits. A case closes
only with a root cause, a corrective action and a passed effectiveness check.

A replay runs the investigator on closed cases whose answers are known (an answer key: complaint, true root-cause
station, optionally the tag, and the affected batches) and scores each run: cause found, and how many affected batches
it found and how many it named wrongly. That is how a pilot measures the tool on a plant's own history. For the demo
plants the sample key comes from the fault the simulator planted.
"""
from __future__ import annotations

import csv
import io
import json
import re
import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from . import CUSTOM, PLANTS, known, pg, read, schema, scope, template, tenant, write
from .investigate import run_investigation

router = APIRouter()
STATUSES = ["open", "investigating", "contained", "root_cause", "corrective_action", "verifying", "closed"]
STATUS_LABEL = {"open": "Open", "investigating": "Investigating", "contained": "Contained", "root_cause": "Root cause found",
                "corrective_action": "Corrective action", "verifying": "Verifying effectiveness", "closed": "Closed"}
DS = ["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8"]
D_LABEL = {"D1": "Team", "D2": "Problem", "D3": "Containment", "D4": "Root cause", "D5": "Corrective action", "D6": "Implement and verify",
           "D7": "Prevent recurrence", "D8": "Closure"}
DEMO_ROOT = {"steel": "cal", "moulding": "toolroom", "fasteners": "oven", "tablets": "granulation"}
TARGET = {"cause": 0.8, "recall": 0.9}


def _now():
    n = datetime.utcnow().replace(microsecond=0)
    return n if pg() else n.isoformat()


def _user(request: Request) -> str:
    return (((request.session.get("user") or {}).get("email")) if "session" in request.scope else None) or "demo"


def ensure() -> None:
    ts = "TIMESTAMP" if pg() else "TEXT"
    write(f"CREATE TABLE IF NOT EXISTS qi_app.cases (id TEXT, plant TEXT, number TEXT, title TEXT, complaint TEXT, lot TEXT, status TEXT, owner TEXT, "
          f"data TEXT, created_by TEXT, created_at {ts}, updated_at {ts})", {})
    write(f"CREATE TABLE IF NOT EXISTS qi_app.case_events (case_id TEXT, plant TEXT, at {ts}, email TEXT, kind TEXT, text TEXT)", {})
    write(f"CREATE TABLE IF NOT EXISTS qi_app.replays (id TEXT, plant TEXT, at {ts}, email TEXT, mode TEXT, summary TEXT, results TEXT)", {})


def _p(p: str) -> None:
    if not known(p):
        raise HTTPException(404, "unknown plant")


def _rows(sql: str, params: dict, limit: int = 500) -> list[dict]:
    try:
        return read(sql, params, limit)[1]
    except Exception:
        return []


def _event(cid: str, p: str, email: str, kind: str, text: str) -> None:
    write("INSERT INTO qi_app.case_events VALUES (:c, :p, :t, :e, :k, :x)", {"c": cid, "p": scope(p), "t": _now(), "e": email, "k": kind, "x": text[:1000]})


def draft(run: dict, complaint: dict | None, owner: str) -> dict:
    """D1–D8 drafted from an investigation run; the team edits them."""
    steps = run.get("steps") or []
    pick = lambda *v: " ".join(s["text"] for s in steps if s.get("verdict") in v)
    acts = [a for a in run.get("actions") or [] if a]
    root = run.get("root") or {}
    return {
        "D1": f"Owner {owner}. Add the quality, production and maintenance people on this case.",
        "D2": (f"{complaint['kunnr']}: {complaint['qmtxt']} (notification {complaint['qmnum']}, batch {complaint['charg']})." if complaint else pick("clue")[:600]),
        "D3": pick("held") or "Not contained yet.",
        "D4": pick("found", "confirm") or "Not found yet.",
        "D5": "; ".join(acts) + ("." if acts else ""),
        "D6": (f"Implement the actions, then run the effectiveness check on {root.get('tag')}." if root.get("tag") else "Implement the actions and verify them."),
        "D7": (f"Update the PFMEA and the control plan for {root.get('tag')} at the {root.get('station')} station; check other lines with the same machine." if root.get("tag") else ""),
        "D8": "",
    }


def _load(p: str, cid: str) -> dict:
    ensure()
    rows = _rows("SELECT * FROM qi_app.cases WHERE plant = :p AND id = :i", {"p": scope(p), "i": cid}, 1)
    if not rows:
        raise HTTPException(404, "unknown case")
    r = rows[0]
    r["data"] = json.loads(r["data"] or "{}")
    return r


def _save(r: dict) -> None:
    write("UPDATE qi_app.cases SET title = :t, status = :s, owner = :o, data = :d, updated_at = :u WHERE id = :i AND plant = :p",
          {"t": r["title"], "s": r["status"], "o": r["owner"], "d": json.dumps(r["data"], default=str), "u": _now(), "i": r["id"], "p": r["plant"]})


def _pub(r: dict, events: bool = False) -> dict:
    out = {k: r[k] for k in ("id", "number", "title", "complaint", "lot", "status", "owner", "created_by")}
    out.update(status_label=STATUS_LABEL[r["status"]], created_at=str(r["created_at"])[:16].replace("T", " "), updated_at=str(r["updated_at"])[:16].replace("T", " "),
               d=r["data"].get("d", {}), run=r["data"].get("run"), effectiveness=r["data"].get("effectiveness"), d_labels=D_LABEL, statuses=STATUS_LABEL)
    if events:
        out["events"] = [{**e, "at": str(e["at"])[:16].replace("T", " ")} for e in
                         _rows("SELECT at, email, kind, text FROM qi_app.case_events WHERE plant = :p AND case_id = :c ORDER BY at", {"p": r["plant"], "c": r["id"]})]
    return out


# ------------------------------------------------------------------ cases

@router.get("/api/plant/{p}/complaints")
def complaints(p: str):
    _p(p)
    rows = _rows(f"SELECT qmnum, charg, kunnr, erdat, qmtxt FROM {schema(p)}.sap_qmel ORDER BY erdat DESC", {}, 200)
    ensure()
    open_ = {r["complaint"] for r in _rows("SELECT complaint FROM qi_app.cases WHERE plant = :p", {"p": scope(p)}, 1000)}
    return {"complaints": [{**r, "erdat": str(r["erdat"])[:16], "has_case": r["qmnum"] in open_} for r in rows]}


class NewCase(BaseModel):
    complaint: str | None = None
    title: str = Field(default="", max_length=160)
    run: dict | None = None


@router.post("/api/plant/{p}/cases")
async def create(p: str, body: NewCase, request: Request):
    _p(p)
    ensure()
    run = body.run or await run_investigation(p, body.complaint)
    qn = body.complaint or run.get("complaint")
    comp = _rows(f"SELECT qmnum, charg, kunnr, erdat, qmtxt FROM {schema(p)}.sap_qmel WHERE qmnum = :q", {"q": qn}, 1) if qn else []
    comp = comp[0] if comp else None
    user = _user(request)
    n = len(_rows("SELECT id FROM qi_app.cases WHERE plant LIKE :w", {"w": tenant() + "|%"}, 100000)) + 1
    cid = "cs-" + uuid.uuid4().hex[:10]
    found = any(s.get("verdict") == "found" for s in run.get("steps") or [])
    title = body.title.strip() or (comp["qmtxt"][:120] if comp else "Customer complaint")
    data = {"run": run, "d": draft(run, comp, user), "effectiveness": None}
    write("INSERT INTO qi_app.cases VALUES (:i, :p, :n, :t, :c, :l, :s, :o, :d, :u, :at, :up)",
          {"i": cid, "p": scope(p), "n": f"CASE-{datetime.utcnow():%Y}-{n:03d}", "t": title, "c": qn, "l": comp["charg"] if comp else run.get("lot"),
           "s": "root_cause" if found else "investigating", "o": user, "d": json.dumps(data, default=str), "u": user, "at": _now(), "up": _now()})
    _event(cid, p, user, "created", f"Case opened from complaint {qn}; investigation run ({run.get('mode', 'rules')}) {'found a root cause' if found else 'did not find a root cause yet'}.")
    return _pub(_load(p, cid), True)


@router.get("/api/plant/{p}/cases")
def list_cases(p: str):
    _p(p)
    ensure()
    rows = _rows("SELECT * FROM qi_app.cases WHERE plant = :p ORDER BY created_at DESC", {"p": scope(p)})
    for r in rows:
        r["data"] = json.loads(r["data"] or "{}")
    return {"cases": [_pub(r) for r in rows], "statuses": STATUS_LABEL}


@router.get("/api/plant/{p}/cases/{cid}")
def get_case(p: str, cid: str):
    _p(p)
    return _pub(_load(p, cid), True)


class Edit(BaseModel):
    status: str | None = None
    owner: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, max_length=160)
    d: dict[str, str] | None = None
    note: str = Field(default="", max_length=1000)


@router.post("/api/plant/{p}/cases/{cid}")
def edit(p: str, cid: str, body: Edit, request: Request):
    _p(p)
    r = _load(p, cid)
    user = _user(request)
    if body.d:
        for k, v in body.d.items():
            if k in DS and v != r["data"]["d"].get(k):
                r["data"]["d"][k] = v[:3000]
                _event(cid, p, user, "d_update", f"{k} {D_LABEL[k]} updated.")
    if body.owner and body.owner != r["owner"]:
        _event(cid, p, user, "owner", f"Owner changed from {r['owner']} to {body.owner}.")
        r["owner"] = body.owner.strip().lower()
    if body.title and body.title != r["title"]:
        r["title"] = body.title.strip()
    if body.status and body.status != r["status"]:
        if body.status not in STATUSES:
            raise HTTPException(400, "unknown status")
        if body.status == "closed":
            d = r["data"]["d"]
            missing = [lab for k, lab in (("D4", "a root cause (D4)"), ("D5", "a corrective action (D5)")) if not d.get(k, "").strip() or d.get(k, "").startswith("Not ")]
            if not (r["data"].get("effectiveness") or {}).get("passed"):
                missing.append("a passed effectiveness check")
            if missing:
                raise HTTPException(400, "To close the case, add " + ", ".join(missing) + ".")
            if not r["data"]["d"].get("D8"):
                r["data"]["d"]["D8"] = f"Closed by {user} on {datetime.utcnow():%d %b %Y}."
        _event(cid, p, user, "status", f"Status {STATUS_LABEL[r['status']]} → {STATUS_LABEL[body.status]}." + (f" {body.note}" if body.note else ""))
        if body.status == "corrective_action" and not r["data"].get("action_at"):
            r["data"]["action_at"] = datetime.utcnow().isoformat(timespec="seconds")
        r["status"] = body.status
    elif body.note:
        _event(cid, p, user, "note", body.note)
    _save(r)
    return _pub(_load(p, cid), True)


@router.post("/api/plant/{p}/cases/{cid}/run")
async def rerun(p: str, cid: str, request: Request):
    r = _load(p, cid)
    run = await run_investigation(p, r["complaint"])
    r["data"]["run"] = run
    _event(cid, p, _user(request), "run", f"Investigation run again ({run.get('mode')}): {sum(1 for s in run.get('steps', []) if s.get('verdict') == 'found')} root-cause finding(s).")
    _save(r)
    return _pub(_load(p, cid), True)


@router.post("/api/plant/{p}/cases/{cid}/effectiveness")
def effectiveness(p: str, cid: str, request: Request):
    """After the fix, the root-cause tag's readings must stay inside their limits."""
    r = _load(p, cid)
    root = (r["data"].get("run") or {}).get("root") or {}
    tag = root.get("tag")
    if not tag:
        raise HTTPException(400, "The run named no root-cause tag. Edit D4 and verify by hand, or run the investigation again.")
    s = schema(p)
    t = _rows(f"SELECT tag_path, lo, hi, unit, description FROM {s}.ign_tags", {}, 5000)
    t = next((x for x in t if x["tag_path"].endswith("/" + tag) or x["tag_path"] == tag), None)
    if not t:
        raise HTTPException(400, f"{tag} is not a tag of this plant.")
    cond = " OR ".join(c for c in ([f"value < {float(t['lo'])}"] if t["lo"] is not None else []) + ([f"value > {float(t['hi'])}"] if t["hi"] is not None else []))
    last_bad = _rows(f"SELECT MAX(ts) AS m FROM {s}.ign_history WHERE tag_path = :t AND ({cond})", {"t": t["tag_path"]}, 1)[0]["m"] if cond else None
    marks = [datetime.fromisoformat(str(x).replace(" ", "T")[:19]) for x in (r["data"].get("action_at"), last_bad) if x]
    if last_bad:   # readings come back to the minute: start after the minute of the last bad one
        marks[-1] = marks[-1] + timedelta(minutes=1)
    since = max(marks).isoformat(timespec="seconds") if marks else None
    after = _rows(f"SELECT COUNT(*) AS n FROM {s}.ign_history WHERE tag_path = :t AND ts > :s", {"t": t["tag_path"], "s": _ts(since)}, 1)[0]["n"] if since else 0
    bad = _rows(f"SELECT COUNT(*) AS n FROM {s}.ign_history WHERE tag_path = :t AND ts > :s AND ({cond})", {"t": t["tag_path"], "s": _ts(since)}, 1)[0]["n"] if since and cond else 0
    passed = after >= 5 and bad == 0
    lim = f"{t['lo'] if t['lo'] is not None else ''}–{t['hi'] if t['hi'] is not None else ''} {t['unit']}"
    res = {"passed": passed, "tag": t["tag_path"], "since": str(since or "")[:16].replace("T", " "), "readings": after, "outside": bad, "limit": lim,
           "text": (f"{after} readings of {t['description']} since {str(since)[:16].replace('T', ' ')}, none outside {lim}." if passed else
                    f"{after} readings since {str(since)[:16].replace('T', ' ')}, {bad} outside {lim}." + (" At least 5 readings are needed." if after < 5 else "")),
           "checked_at": datetime.utcnow().isoformat(timespec="seconds")}
    r["data"]["effectiveness"] = res
    _event(cid, p, _user(request), "effectiveness", ("Passed: " if passed else "Not passed: ") + res["text"])
    _save(r)
    return _pub(_load(p, cid), True)


def _ts(v):
    if v is None:
        return None
    v = str(v).replace(" ", "T")[:19]
    return datetime.fromisoformat(v) if pg() else v


# ------------------------------------------------------------------ replay

def sample_key(p: str) -> list[dict]:
    """The answer key the simulator's planted fault gives, for each complaint on record."""
    s = schema(p)
    t = template(p)
    rows = []
    comps = _rows(f"SELECT qmnum, charg FROM {s}.sap_qmel", {}, 200)
    if t in DEMO_ROOT and p in PLANTS:
        import sys
        from .builder import SIM_DIR
        if str(SIM_DIR) not in sys.path:
            sys.path.insert(0, str(SIM_DIR))
        from sim import plantdb as sp
        truth = sp.MODULES[t].simulate()["truth"]
        return [{"complaint": c["qmnum"], "root_station": DEMO_ROOT[t], "root_tag": "", "affected": truth["affected"]} for c in comps]
    from .builder import _sim
    mods, _, _ = _sim()
    F = mods[t].FAULT
    tag = _rows(f"SELECT tag_path, lo, hi FROM {s}.ign_tags", {}, 5000)
    tg = next((x for x in tag if x["tag_path"].endswith("/" + F["tag"])), None)
    affected = []
    if tg:
        cond = " OR ".join(c for c in ([f"value < {float(tg['lo'])}"] if tg["lo"] is not None else []) + ([f"value > {float(tg['hi'])}"] if tg["hi"] is not None else []))
        affected = sorted({r["lot"] for r in _rows(f"SELECT DISTINCT lot FROM {s}.ign_history WHERE tag_path = :t AND ({cond})", {"t": tg["tag_path"]}, 5000) if r["lot"]})
    for c in comps:
        rows.append({"complaint": c["qmnum"], "root_station": F["station"], "root_tag": F["tag"], "affected": affected})
    return rows


def parse_key(data: bytes, name: str) -> list[dict]:
    from .eng_import import _table
    rows = _table(data, name)
    out = []
    for r in rows:
        k = {re.sub(r"[^a-z]", "", (h or "").lower()): v for h, v in r.items()}
        comp = k.get("complaint") or k.get("notification") or k.get("qmnum") or k.get("number")
        st = k.get("rootstation") or k.get("station") or k.get("causestation")
        if not comp or not st:
            continue
        aff = re.split(r"[;,\s|]+", k.get("affected") or k.get("affectedbatches") or k.get("batches") or "")
        out.append({"complaint": comp.strip(), "root_station": st.strip(), "root_tag": (k.get("roottag") or k.get("tag") or "").strip(), "affected": [a for a in aff if a]})
    if not out:
        raise HTTPException(400, "No cases read. Columns: complaint, root station, root tag (optional), affected (batches separated by ; or spaces).")
    return out[:30]


def score(run: dict, key: dict, names: dict) -> dict:
    root = run.get("root") or {}
    st = key["root_station"]
    st = st if st in names else next((k for k, v in names.items() if v.lower() == st.lower()), st)
    cause = bool(root) and root.get("station") == st and (not key["root_tag"] or (root.get("tag") or "").endswith(key["root_tag"].split("/")[-1]))
    truth, got = set(key["affected"]), set(run.get("affected") or [])
    recall = len(truth & got) / len(truth) if truth else (1.0 if not got else 0.0)
    precision = len(truth & got) / len(got) if got else (1.0 if not truth else 0.0)
    pts = round(50 * cause + 30 * recall + 20 * precision)
    return {"complaint": key["complaint"], "expected": f"{names.get(st, st)}" + (f" · {key['root_tag']}" if key["root_tag"] else ""),
            "found": f"{names.get(root.get('station'), root.get('station') or '—')}" + (f" · {root.get('tag')}" if root.get("tag") else ""),
            "cause_ok": cause, "recall": round(recall, 2), "precision": round(precision, 2), "missed": sorted(truth - got), "extra": sorted(got - truth),
            "points": pts, "mode": run.get("mode"), "steps": len(run.get("steps") or []), "pulls": run.get("pulls")}


@router.get("/api/plant/{p}/replay/sample-key")
def sample(p: str):
    _p(p)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["complaint", "root station", "root tag", "affected"])
    for k in sample_key(p):
        w.writerow([k["complaint"], k["root_station"], k["root_tag"], " ".join(k["affected"])])
    return Response(buf.getvalue(), media_type="text/csv", headers={"content-disposition": f'attachment; filename="{p}-answer-key.csv"'})


@router.post("/api/plant/{p}/replay")
async def replay(p: str, request: Request, mode: str = Form("rules"), file: UploadFile | None = File(None)):
    _p(p)
    ensure()
    key = parse_key(await file.read(2_000_000), file.filename or "key.csv") if file else sample_key(p)
    names = {r["station"]: r["name"] for r in _rows(f"SELECT station, name FROM {schema(p)}.stations", {}, 500)}
    results = []
    for k in key:
        run = await run_investigation(p, k["complaint"], "rules" if mode != "ai" else "auto")
        if not run.get("steps"):
            results.append({"complaint": k["complaint"], "expected": k["root_station"], "found": "complaint not in the records", "cause_ok": False,
                            "recall": 0.0, "precision": 0.0, "missed": k["affected"], "extra": [], "points": 0, "mode": run.get("mode")})
            continue
        results.append(score(run, k, names))
    n = len(results)
    summ = {"cases": n, "cause_accuracy": round(sum(r["cause_ok"] for r in results) / n, 2) if n else 0,
            "recall": round(sum(r["recall"] for r in results) / n, 2) if n else 0, "precision": round(sum(r["precision"] for r in results) / n, 2) if n else 0,
            "points": round(sum(r["points"] for r in results) / n) if n else 0, "target": TARGET, "key": "your answer key" if file else "the planted fault (sample key)"}
    summ["meets_target"] = summ["cause_accuracy"] >= TARGET["cause"] and summ["recall"] >= TARGET["recall"]
    rid = "rp-" + uuid.uuid4().hex[:10]
    write("INSERT INTO qi_app.replays VALUES (:i, :p, :t, :e, :m, :s, :r)",
          {"i": rid, "p": scope(p), "t": _now(), "e": _user(request), "m": mode, "s": json.dumps(summ), "r": json.dumps(results)})
    return {"id": rid, "summary": summ, "results": results}


@router.get("/api/plant/{p}/replays")
def replays(p: str):
    _p(p)
    ensure()
    return {"replays": [{"id": r["id"], "at": str(r["at"])[:16].replace("T", " "), "email": r["email"], "mode": r["mode"], "summary": json.loads(r["summary"])}
                        for r in _rows("SELECT id, at, email, mode, summary FROM qi_app.replays WHERE plant = :p ORDER BY at DESC", {"p": scope(p)}, 30)]}
