"""HTTP endpoints for real connections: types, test before saving, save, browse, preview, pull into the raw store."""
from __future__ import annotations

import json
import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..plantdb import known, pg, read, scope, tenant, write
from .core import ConnectorError, seal, store, unseal
from .types import TYPES, make_client_cert, timed

router = APIRouter()


def _ensure() -> None:
    ts = "TIMESTAMP" if pg() else "TEXT"
    write(f"CREATE TABLE IF NOT EXISTS qi_app.connector (id TEXT, plant TEXT, type TEXT, name TEXT, config TEXT, secret TEXT, created_by TEXT, created_at {ts}, last_test TEXT)", {})


def _p(p: str) -> None:
    if not known(p):
        raise HTTPException(404, "unknown plant")


def _user(request: Request) -> str:
    return (((request.session.get("user") or {}).get("email")) if "session" in request.scope else None) or "demo"


def _split(t: str, values: dict) -> tuple[dict, dict]:
    if t not in TYPES:
        raise HTTPException(400, "unknown connector type")
    names = {f["name"]: f for f in TYPES[t].fields}
    cfg = {k: str(v)[:2000] for k, v in values.items() if k in names and not names[k].get("secret")}
    sec = {k: str(v)[:4000] for k, v in values.items() if k in names and names[k].get("secret") and v not in (None, "")}
    missing = [names[k]["label"] for k, f in names.items() if f.get("required") and not (cfg.get(k) or sec.get(k))]
    if missing:
        raise HTTPException(400, "Fill in: " + ", ".join(missing))
    return cfg, sec


def _load(p: str, cid: str) -> dict:
    _ensure()
    rows = read("SELECT id, type, name, config, secret, created_by, created_at, last_test FROM qi_app.connector WHERE plant = :p AND id = :i", {"p": scope(p), "i": cid}, 1)[1]
    if not rows:
        raise HTTPException(404, "unknown connection")
    r = rows[0]
    r["cfg"], r["sec"] = json.loads(r["config"] or "{}"), unseal(r["secret"])
    return r


def _public(r: dict) -> dict:
    t = TYPES[r["type"]]
    masked = {f["name"]: ("••••••" if f.get("secret") and r["sec"].get(f["name"]) else r["cfg"].get(f["name"], "")) for f in t.fields}
    return {"id": r["id"], "type": r["type"], "type_label": t.label, "name": r["name"], "values": masked, "created_by": r["created_by"],
            "created_at": str(r["created_at"])[:16].replace("T", " "), "last_test": json.loads(r["last_test"] or "null"),
            "client_cert": bool(r["sec"].get("cert_pem"))}


async def _call(coro):
    try:
        return await timed(coro)
    except ConnectorError as e:
        raise HTTPException(502, str(e))


@router.get("/api/connector-types")
def types():
    return {"types": [{"type": t.type, "label": t.label, "blurb": t.blurb, "fields": t.fields, "presets": t.presets} for t in TYPES.values()],
            "store": store.backend}


class Draft(BaseModel):
    type: str
    name: str = Field(default="", max_length=80)
    values: dict = {}


@router.post("/api/plant/{p}/connectors/test")
async def test_draft(p: str, body: Draft):
    _p(p)
    cfg, sec = _split(body.type, body.values)
    if body.type == "opcua" and cfg.get("security") == "basic256sha256":
        raise HTTPException(400, "Save the connection first: it creates the client certificate your server must trust.")
    msg, ms = await _call(TYPES[body.type].test(cfg, sec))
    return {"ok": True, "message": msg, "latency_ms": ms}


@router.post("/api/plant/{p}/connectors")
def save(p: str, body: Draft, request: Request):
    _p(p)
    cfg, sec = _split(body.type, body.values)
    if body.type == "opcua":
        sec.update(make_client_cert())
    _ensure()
    cid = "cn-" + uuid.uuid4().hex[:10]
    now = datetime.utcnow().replace(microsecond=0)
    write("INSERT INTO qi_app.connector VALUES (:i, :p, :t, :n, :c, :s, :u, :at, :lt)",
          {"i": cid, "p": scope(p), "t": body.type, "n": (body.name or TYPES[body.type].label).strip(), "c": json.dumps(cfg), "s": seal(sec),
           "u": _user(request), "at": now if pg() else now.isoformat(), "lt": None})
    return _public(_load(p, cid))


@router.get("/api/plant/{p}/connectors")
def list_(p: str):
    _p(p)
    _ensure()
    out = []
    for r in read("SELECT id, type, name, config, secret, created_by, created_at, last_test FROM qi_app.connector WHERE plant = :p ORDER BY created_at", {"p": scope(p)}, 100)[1]:
        try:
            r["cfg"], r["sec"] = json.loads(r["config"] or "{}"), unseal(r["secret"])
        except ConnectorError:
            r["cfg"], r["sec"] = json.loads(r["config"] or "{}"), {}
        if r["type"] in TYPES:
            out.append(_public(r))
    return {"connectors": out, "store": store.backend, "workspace": tenant()}


@router.delete("/api/plant/{p}/connectors/{cid}")
def delete(p: str, cid: str):
    _p(p)
    _load(p, cid)
    write("DELETE FROM qi_app.connector WHERE plant = :p AND id = :i", {"p": scope(p), "i": cid})
    return {"ok": True}


@router.post("/api/plant/{p}/connectors/{cid}/test")
async def test_saved(p: str, cid: str):
    r = _load(p, cid)
    try:
        msg, ms = await timed(TYPES[r["type"]].test(r["cfg"], r["sec"]))
        res = {"ok": True, "message": msg, "latency_ms": ms, "at": datetime.utcnow().isoformat(timespec="seconds")}
    except ConnectorError as e:
        res = {"ok": False, "message": str(e), "at": datetime.utcnow().isoformat(timespec="seconds")}
    write("UPDATE qi_app.connector SET last_test = :lt WHERE plant = :p AND id = :i", {"lt": json.dumps(res), "p": scope(p), "i": cid})
    return res


@router.get("/api/plant/{p}/connectors/{cid}/browse")
async def browse(p: str, cid: str):
    r = _load(p, cid)
    items, ms = await _call(TYPES[r["type"]].browse(r["cfg"], r["sec"]))
    return {"items": items, "latency_ms": ms}


class Pull(BaseModel):
    item: str = Field(max_length=4000)
    limit: int = 50


@router.post("/api/plant/{p}/connectors/{cid}/preview")
async def preview(p: str, cid: str, body: Pull):
    r = _load(p, cid)
    data, ms = await _call(TYPES[r["type"]].fetch(r["cfg"], r["sec"], body.item, max(1, min(body.limit, 50))))
    return {**data, "latency_ms": ms}


@router.post("/api/plant/{p}/connectors/{cid}/pull")
async def pull(p: str, cid: str, body: Pull):
    r = _load(p, cid)
    data, ms = await _call(TYPES[r["type"]].fetch(r["cfg"], r["sec"], body.item, max(1, min(body.limit, 5000))))
    try:
        saved = store.save(scope(p), cid, r["name"], body.item, data["rows"])
    except Exception as e:
        raise HTTPException(502, f"Read {data['count']} rows but could not store them ({store.backend}): {type(e).__name__} {str(e)[:160]}")
    return {**saved, "latency_ms": ms, "columns": data["columns"]}


@router.get("/api/plant/{p}/connectors/{cid}/client-cert")
def client_cert(p: str, cid: str):
    r = _load(p, cid)
    if not r["sec"].get("cert_pem"):
        raise HTTPException(404, "no client certificate for this connection")
    return Response(r["sec"]["cert_pem"], media_type="application/x-pem-file", headers={"content-disposition": 'attachment; filename="qinv-opcua-client.pem"'})


@router.get("/api/plant/{p}/raw")
def raw_batches(p: str):
    _p(p)
    return {"batches": store.batches(scope(p)), "store": store.backend}


@router.get("/api/plant/{p}/raw/{batch}")
def raw_sample(p: str, batch: str):
    _p(p)
    return {"rows": store.sample(scope(p), batch, 50), "store": store.backend}


def servicenow_for(p: str) -> dict | None:
    """The plant's saved ServiceNow connection, if any, for raising problems in the client's own instance."""
    try:
        _ensure()
        rows = read("SELECT id FROM qi_app.connector WHERE plant = :p AND type = 'servicenow' ORDER BY created_at DESC", {"p": scope(p)}, 1)[1]
        return _load(p, rows[0]["id"]) if rows else None
    except Exception:
        return None
