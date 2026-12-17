"""From pulled rows to the plant's own records, and syncs that repeat it on a schedule.

A mapping takes the raw rows a connection pulled and writes them into one of the plant's record tables, the same
tables the investigation, the audit pack and the twin read:

    batches        sap_afpo      batch, order, material, customer, quantity, start time
    passes         mes_passes    batch, station, time                (station names or ids)
    readings       ign_history   tag, value, time, batch             (batch found from the passes when missing)
    alarms         ign_alarms    source, event, active and clear times
    lab            lab_results   batch, test, value, unit, time
    complaints     sap_qmel      notification, batch, customer, date, text
    deliveries     sap_likp      delivery, customer, batch, date, quantity

Each target has key fields; a row with the same key replaces the old one, so a sync can run again without doubling
records. "Replace" clears the table's synthetic rows first. Real records only go into a plant the workspace built:
the seven demo plants stay synthetic and shared.

A sync is a saved connection item plus a mapping and an interval. The scheduler (one loop in the web process) runs
due syncs for every workspace; each run pulls, keeps the raw rows, maps them and remembers the newest time it saw, so
the next run maps only newer rows.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from ..plantdb import CUSTOM, engine, known, pg, read, schema, scope, set_tenant, _tenant, write
from .core import ConnectorError, store
from .types import TYPES

log = logging.getLogger("qinv.sync")
router = APIRouter()

# target -> table, fields (name, label, type, required), key fields, words that suggest a source column
TARGETS = {
    "batches": {"label": "Batches / production orders", "table": "sap_afpo", "key": ["charg"], "ts": "gstrp",
                "fields": [("charg", "Batch", "str", True), ("aufnr", "Order", "str", False), ("matnr", "Material", "str", False),
                           ("kunnr", "Customer / order for", "str", False), ("psmng", "Quantity", "num", False), ("gstrp", "Start time", "ts", False)]},
    "passes": {"label": "Station passes (genealogy)", "table": "mes_passes", "key": ["lot", "station"], "ts": "ts",
               "fields": [("lot", "Batch", "str", True), ("station", "Station", "station", True), ("ts", "Time", "ts", True)]},
    "readings": {"label": "Machine readings (tags)", "table": "ign_history", "key": ["tag_path", "ts"], "ts": "ts",
                 "fields": [("tag_path", "Tag", "tag", True), ("value", "Value", "num", True), ("ts", "Time", "ts", True), ("lot", "Batch (optional)", "str", False)]},
    "alarms": {"label": "Alarms", "table": "ign_alarms", "key": ["source", "active_ts"], "ts": "active_ts",
               "fields": [("source", "Source / asset", "str", True), ("event", "Event", "str", True), ("active_ts", "Active from", "ts", True), ("clear_ts", "Cleared at", "ts", False)]},
    "lab": {"label": "Lab results", "table": "lab_results", "key": ["lot", "test", "ts"], "ts": "ts",
            "fields": [("lot", "Batch", "str", True), ("test", "Test", "str", True), ("value", "Value", "num", True), ("unit", "Unit", "str", False), ("ts", "Time", "ts", True)]},
    "complaints": {"label": "Customer complaints", "table": "sap_qmel", "key": ["qmnum"], "ts": "erdat",
                   "fields": [("qmnum", "Notification / number", "str", True), ("charg", "Batch", "str", True), ("kunnr", "Customer", "str", False),
                              ("erdat", "Date", "ts", True), ("qmtxt", "Text", "str", True)]},
    "deliveries": {"label": "Deliveries", "table": "sap_likp", "key": ["vbeln", "charg"], "ts": "wadat",
                   "fields": [("vbeln", "Delivery", "str", True), ("kunnr", "Customer", "str", True), ("charg", "Batch", "str", True), ("wadat", "Date", "ts", True), ("menge", "Quantity", "num", False)]},
}
HINTS = {
    "charg": ["batch", "charg", "lot", "heat", "serial"], "aufnr": ["manufacturingorder", "order", "aufnr", "workorder"], "matnr": ["material", "matnr", "product", "item"],
    "kunnr": ["customer", "kunnr", "soldto", "shipto", "dealer"], "psmng": ["quantity", "qty", "psmng", "plannedtotalqty", "totalquantity"],
    "gstrp": ["start", "gstrp", "basicstart", "created", "date"], "lot": ["batch", "lot", "charg", "serial", "chassis", "vin"], "station": ["station", "operation", "workcenter", "arbpl", "machine"],
    "ts": ["timestamp", "time", "ts", "date", "source_ts", "sourcetimestamp", "created"], "tag_path": ["tag", "node", "tagpath", "name"], "value": ["value", "val", "reading", "result"],
    "source": ["source", "asset", "equipment", "machine"], "event": ["event", "message", "description", "text"], "active_ts": ["active", "start", "raised", "time"],
    "clear_ts": ["clear", "end", "resolved"], "test": ["test", "characteristic", "parameter", "inspection"], "unit": ["unit", "uom"],
    "qmnum": ["number", "notification", "qmnum", "id"], "erdat": ["opened", "created", "date", "erdat", "reported"], "qmtxt": ["short_description", "description", "text", "subject", "title"],
    "vbeln": ["delivery", "vbeln", "document"], "wadat": ["goodsissue", "wadat", "shipped", "date"], "menge": ["quantity", "qty", "menge"],
}


def suggest(target: str, columns: list[str]) -> dict:
    """A first guess at which source column fills each field, by name."""
    out, used = {}, set()
    norm = {c: re.sub(r"[^a-z0-9]", "", c.lower()) for c in columns}
    for name, *_ in TARGETS[target]["fields"]:
        for w in HINTS.get(name, [name]):
            hit = next((c for c in columns if c not in used and (norm[c] == w or w in norm[c])), None)
            if hit:
                out[name] = hit
                used.add(hit)
                break
    return out


def parse_ts(v) -> str | None:
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v / 1000 if v > 1e11 else v, timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")
    s = str(v).strip()
    m = re.match(r"^/Date\((-?\d+)", s)          # OData v2
    if m:
        return parse_ts(int(m.group(1)))
    if re.match(r"^\d{10,13}$", s):
        return parse_ts(int(s))
    s = s.replace("Z", "+00:00")
    for fmt in (None, "%d.%m.%Y %H:%M:%S", "%d.%m.%Y", "%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y%m%d"):
        try:
            d = datetime.fromisoformat(s) if fmt is None else datetime.strptime(s, fmt)
            if d.tzinfo:
                d = d.astimezone(timezone.utc).replace(tzinfo=None)
            return d.isoformat(timespec="seconds")
        except ValueError:
            continue
    return None


def _num(v):
    try:
        return float(str(v).replace(",", "")) if v not in (None, "") else None
    except ValueError:
        return None


class MapSpec(BaseModel):
    target: str
    fields: dict[str, str] = {}                       # target field -> source column
    tags: dict[str, dict] = {}                        # source tag -> {tag_path} of an existing tag, or {station, unit, lo, hi, description}
    mode: str = "append"                              # append | replace


def _plant_info(p: str) -> dict:
    s = schema(p)
    st = {r["station"]: r["name"] for r in read(f"SELECT station, name FROM {s}.stations", None, 500)[1]}
    tags = {r["tag_path"]: r for r in read(f"SELECT tag_path, station, unit, description, lo, hi FROM {s}.ign_tags", None, 2000)[1]}
    return {"stations": st, "by_name": {v.lower(): k for k, v in st.items()}, "tags": tags}


def transform(p: str, spec: MapSpec, rows: list[dict], since: str | None = None) -> dict:
    """Map raw rows to target rows. Returns rows, new tags, skipped count and reasons, and the newest time seen."""
    T = TARGETS[spec.target]
    info = _plant_info(p)
    out, new_tags, why, newest = [], {}, {}, since
    line = next(iter(info["tags"]), "[default]Line/").split("/")[0] if info["tags"] else "[default]Line"
    for r in rows:
        x, bad = {}, None
        for name, label, kind, req in T["fields"]:
            col = spec.fields.get(name)
            v = r.get(col) if col else None
            if kind == "ts":
                v = parse_ts(v)
            elif kind == "num":
                v = _num(v)
            elif kind == "station":
                s = str(v or "").strip()
                v = s if s in info["stations"] else info["by_name"].get(s.lower())
                if s and not v:
                    bad = f"station '{s[:30]}' is not on this plant's line"
            elif kind == "tag":
                src = str(v or "").strip()
                m = spec.tags.get(src)
                if not m:
                    bad = f"tag '{src[:40]}' not mapped" if src else "no tag"
                    v = None
                elif m.get("tag_path"):
                    v = m["tag_path"]
                else:
                    stn = m.get("station") or ""
                    if stn not in info["stations"]:
                        bad = f"tag '{src[:40]}' has no station"
                    v = f"{line}/{info['stations'].get(stn, 'Station')}/{re.sub(r'[^A-Za-z0-9_.-]', '', src.split('/')[-1])[:40] or 'Tag'}"
                    new_tags[v] = {"tag_path": v, "station": stn, "unit": m.get("unit", ""), "description": m.get("description") or src[:60],
                                   "lo": _num(m.get("lo")), "hi": _num(m.get("hi"))}
            elif v is not None:
                v = str(v)[:400]
            if req and v in (None, "") and not bad:
                bad = f"{label.lower()} missing"
            x[name] = v
        tsv = x.get(T["ts"])
        if not bad and since and tsv and tsv <= since:
            bad = "older than the last sync"
        if bad:
            why[bad.split(" '")[0] if "'" in bad else bad] = why.get(bad.split(" '")[0] if "'" in bad else bad, 0) + 1
            continue
        if tsv and (newest is None or tsv > newest):
            newest = tsv
        out.append(x)
    return {"rows": out, "new_tags": list(new_tags.values()), "skipped": sum(why.values()), "why": why, "newest": newest}


def _derive_lots(p: str, rows: list[dict]) -> int:
    """Readings without a batch get the batch that was at the tag's station at that time (from the passes)."""
    s = schema(p)
    tags = {r["tag_path"]: r["station"] for r in read(f"SELECT tag_path, station FROM {s}.ign_tags", None, 5000)[1]}
    passes: dict[str, list] = {}
    for r in read(f"SELECT lot, station, ts FROM {s}.mes_passes ORDER BY ts", None, 200000)[1]:
        passes.setdefault(r["station"], []).append((str(r["ts"]).replace(" ", "T")[:19], r["lot"]))
    n = 0
    for r in rows:
        if r.get("lot"):
            continue
        seq = passes.get(tags.get(r["tag_path"], ""), [])
        lot = None
        for t, l in seq:
            if t <= r["ts"]:
                lot = l
            else:
                break
        r["lot"] = lot
        n += lot is not None
    return n


def load(p: str, spec: MapSpec, mapped: dict) -> dict:
    """Write mapped rows into the plant's table: replace or append, rows with the same key replaced."""
    if not CUSTOM.match(p):
        raise HTTPException(400, "Real records go into a plant your workspace built (home page → Your plants). The demo plants stay synthetic.")
    T = TARGETS[spec.target]
    s, table = schema(p), T["table"]
    rows = mapped["rows"]
    derived = _derive_lots(p, rows) if spec.target == "readings" and rows else 0
    cols = [f[0] for f in T["fields"]]
    extra = {"readings": {"quality": 192}, "alarms": {"priority": "High", "acked": False}, "complaints": {"qmart": "Q1", "status": "OSNO"}, "batches": {"werks": "1000"}}.get(spec.target, {})
    with engine().begin() as c:
        existing = {r[1] for r in c.execute(text(f"PRAGMA {s}.table_info({table})")).all()} if not pg() else \
            {r[0] for r in c.execute(text("SELECT column_name FROM information_schema.columns WHERE table_schema = :s AND table_name = :t"), {"s": s, "t": table}).all()}
        if not existing:
            raise HTTPException(500, f"{table} is missing in this plant")
        if spec.mode == "replace":
            c.execute(text(f"DELETE FROM {s}.{table}"))
        for t in mapped["new_tags"]:
            c.execute(text(f"DELETE FROM {s}.ign_tags WHERE tag_path = :tp"), {"tp": t["tag_path"]})
            c.execute(text(f"INSERT INTO {s}.ign_tags (tag_path, station, unit, description, lo, hi) VALUES (:tag_path, :station, :unit, :description, :lo, :hi)"), t)
        use = [k for k in cols + list(extra) if k in existing]
        if rows and spec.mode != "replace":
            keys = T["key"]
            c.execute(text(f"DELETE FROM {s}.{table} WHERE " + " AND ".join(f"{k} = :{k}" for k in keys)),
                      [{k: (_ts(r[k]) if k in ("ts", "active_ts", "erdat", "wadat", "gstrp") else r[k]) for k in keys} for r in rows])
        if rows:
            c.execute(text(f"INSERT INTO {s}.{table} ({', '.join(use)}) VALUES ({', '.join(':' + k for k in use)})"),
                      [{k: (_ts(r.get(k)) if k in ("ts", "active_ts", "clear_ts", "erdat", "wadat", "gstrp") else r.get(k, extra.get(k))) for k in use} for r in rows])
    return {"written": len(rows), "new_tags": len(mapped["new_tags"]), "batches_found": derived, "table": table, "mode": spec.mode}


def _ts(v):
    if v is None:
        return None
    return datetime.fromisoformat(v) if pg() else v


# ------------------------------------------------------------------ endpoints

def _p(p: str) -> None:
    if not known(p):
        raise HTTPException(404, "unknown plant")


@router.get("/api/map-targets")
def targets():
    return {"targets": {k: {"label": v["label"], "fields": [{"name": f[0], "label": f[1], "type": f[2], "required": f[3]} for f in v["fields"]]} for k, v in TARGETS.items()}}


@router.get("/api/plant/{p}/map-context")
def context(p: str):
    _p(p)
    info = _plant_info(p)
    return {"writable": bool(CUSTOM.match(p)), "stations": [{"id": k, "name": v} for k, v in info["stations"].items()],
            "tags": [{"tag_path": k, "station": v["station"], "description": v["description"], "unit": v["unit"]} for k, v in info["tags"].items()]}


class Suggest(BaseModel):
    target: str
    columns: list[str]


@router.post("/api/plant/{p}/map/suggest")
def do_suggest(p: str, body: Suggest):
    _p(p)
    if body.target not in TARGETS:
        raise HTTPException(400, "unknown target")
    return {"fields": suggest(body.target, body.columns)}


class Apply(BaseModel):
    batch: str
    spec: MapSpec


@router.post("/api/plant/{p}/map/apply")
def apply(p: str, body: Apply):
    _p(p)
    if body.spec.target not in TARGETS:
        raise HTTPException(400, "unknown target")
    rows = store.rows(scope(p), body.batch)
    if not rows:
        raise HTTPException(404, "no rows in that pull")
    m = transform(p, body.spec, rows)
    res = load(p, body.spec, m)
    return {**res, "read": len(rows), "skipped": m["skipped"], "why": m["why"]}


# ------------------------------------------------------------------ syncs

def _ensure() -> None:
    ts = "TIMESTAMP" if pg() else "TEXT"
    write(f"CREATE TABLE IF NOT EXISTS qi_app.sync (id TEXT, plant TEXT, connector_id TEXT, item TEXT, spec TEXT, every_min INTEGER, enabled BOOLEAN, "
          f"cursor_ts TEXT, last_run {ts}, last_status TEXT, created_by TEXT, created_at {ts})", {})


class SyncIn(BaseModel):
    connector_id: str
    item: str = Field(max_length=4000)
    spec: MapSpec
    every_min: int = 60
    limit: int = 2000


async def run_sync(p: str, row: dict) -> dict:
    """One run: pull, keep the raw rows, map the new ones, remember the newest time."""
    from .api import _load
    spec = MapSpec(**json.loads(row["spec"]))
    started = datetime.utcnow().replace(microsecond=0)
    try:
        conn = _load(p, row["connector_id"])
        data = await TYPES[conn["type"]].fetch(conn["cfg"], conn["sec"], row["item"], 2000)
        saved = store.save(scope(p), conn["id"], conn["name"], row["item"], data["rows"])
        m = transform(p, spec, data["rows"], row.get("cursor_ts"))
        res = load(p, spec.model_copy(update={"mode": "append"}), m)
        status = {"ok": True, "at": started.isoformat(), "read": data["count"], "written": res["written"], "skipped": m["skipped"], "why": m["why"], "batch": saved["batch"]}
        cursor = m["newest"] or row.get("cursor_ts")
    except (ConnectorError, HTTPException) as e:
        status, cursor = {"ok": False, "at": started.isoformat(), "error": getattr(e, "detail", None) or str(e)}, row.get("cursor_ts")
    except Exception as e:  # keep the scheduler alive; the status says what failed
        log.exception("sync %s failed", row["id"])
        status, cursor = {"ok": False, "at": started.isoformat(), "error": f"{type(e).__name__}: {str(e)[:200]}"}, row.get("cursor_ts")
    write("UPDATE qi_app.sync SET last_run = :t, last_status = :s, cursor_ts = :c WHERE plant = :p AND id = :i",
          {"t": started if pg() else started.isoformat(), "s": json.dumps(status), "c": cursor, "p": scope(p), "i": row["id"]})
    return status


def _sync_rows(where: str, params: dict) -> list[dict]:
    _ensure()
    return read(f"SELECT id, plant, connector_id, item, spec, every_min, enabled, cursor_ts, last_run, last_status, created_by, created_at FROM qi_app.sync WHERE {where} ORDER BY created_at",
                params, 500)[1]


def _pub(r: dict) -> dict:
    spec = json.loads(r["spec"])
    return {"id": r["id"], "connector_id": r["connector_id"], "item": r["item"], "target": spec["target"], "target_label": TARGETS[spec["target"]]["label"],
            "every_min": r["every_min"], "enabled": bool(r["enabled"]), "cursor": r["cursor_ts"], "last_run": str(r["last_run"] or "")[:16].replace("T", " "),
            "last_status": json.loads(r["last_status"] or "null"), "created_by": r["created_by"]}


@router.post("/api/plant/{p}/syncs")
async def create_sync(p: str, body: SyncIn, request: Request):
    _p(p)
    if not CUSTOM.match(p):
        raise HTTPException(400, "Syncs write into a plant your workspace built (home page → Your plants).")
    if body.spec.target not in TARGETS or not 5 <= body.every_min <= 10080:
        raise HTTPException(400, "Choose a target and an interval from 5 minutes to 7 days.")
    from .api import _load
    _load(p, body.connector_id)
    _ensure()
    sid = "sy-" + uuid.uuid4().hex[:10]
    now = datetime.utcnow().replace(microsecond=0)
    user = (((request.session.get("user") or {}).get("email")) if "session" in request.scope else None) or "demo"
    write("INSERT INTO qi_app.sync VALUES (:i, :p, :c, :it, :s, :e, :en, :cu, :lr, :ls, :u, :at)",
          {"i": sid, "p": scope(p), "c": body.connector_id, "it": body.item, "s": body.spec.model_dump_json(), "e": body.every_min, "en": True, "cu": None, "lr": None,
           "ls": None, "u": user, "at": now if pg() else now.isoformat()})
    plant_key = scope(p)
    row = _sync_rows("plant = :p AND id = :i", {"p": plant_key, "i": sid})[0]
    status = await run_sync(p, row)          # the first run happens now
    return {**_pub(_sync_rows("plant = :p AND id = :i", {"p": plant_key, "i": sid})[0]), "first_run": status}


@router.get("/api/plant/{p}/syncs")
def list_syncs(p: str):
    _p(p)
    return {"syncs": [_pub(r) for r in _sync_rows("plant = :p", {"p": scope(p)})], "scheduler": _scheduler["running"]}


@router.post("/api/plant/{p}/syncs/{sid}/run")
async def run_now(p: str, sid: str):
    _p(p)
    rows = _sync_rows("plant = :p AND id = :i", {"p": scope(p), "i": sid})
    if not rows:
        raise HTTPException(404, "unknown sync")
    return await run_sync(p, rows[0])


class Toggle(BaseModel):
    enabled: bool


@router.post("/api/plant/{p}/syncs/{sid}/enabled")
def toggle(p: str, sid: str, body: Toggle):
    _p(p)
    write("UPDATE qi_app.sync SET enabled = :e WHERE plant = :p AND id = :i", {"e": body.enabled, "p": scope(p), "i": sid})
    return {"ok": True}


@router.delete("/api/plant/{p}/syncs/{sid}")
def delete_sync(p: str, sid: str):
    _p(p)
    write("DELETE FROM qi_app.sync WHERE plant = :p AND id = :i", {"p": scope(p), "i": sid})
    return {"ok": True}


# ------------------------------------------------------------------ scheduler

_scheduler = {"running": False}


async def scheduler_loop(every: int = 60) -> None:
    """Runs due syncs for every workspace. One loop per web process; a sleeping instance runs nothing until it wakes."""
    _scheduler["running"] = True
    while True:
        try:
            await asyncio.sleep(every)
            now = datetime.utcnow()
            for r in _sync_rows("enabled = :e", {"e": True}):
                last = datetime.fromisoformat(str(r["last_run"]).replace(" ", "T")[:19]) if r["last_run"] else None
                if last and now - last < timedelta(minutes=int(r["every_min"])):
                    continue
                ws, _, p = r["plant"].partition("|")
                tok = set_tenant(ws)
                try:
                    await run_sync(p, r)
                finally:
                    _tenant.reset(tok)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("sync scheduler pass failed")
