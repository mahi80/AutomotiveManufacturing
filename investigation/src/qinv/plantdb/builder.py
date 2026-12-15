"""Plants a client builds from a template line, with their own stations.

A client starts from the car, tractor or backhoe line and renames, removes, reorders or adds stations; a new station
gets a machine kind and, if it measures something, a parameter with its unit and limits. The simulator then runs the
client's line: synthetic batches pass the client's stations, the planted fault and its check stay where they are, and
the records (SAP, MES, Ignition, lab, OEE) and the 3D twin's snapshot come from that one run. The plant belongs to the
workspace that built it and gets a database schema of its own.

The fault station, the check station that samples it and the shipping station must stay in the line (they can be
renamed), so every plant still has one hidden fault an investigation can be scored on. All data is synthetic.
"""
from __future__ import annotations

import copy
import json
import os
import re
import sqlite3
import sys
import types
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from . import custom_plants, engine, pg, read, schema, tenant, write
from . import _seed_plant  # noqa: F401  (seeding a schema is shared with the demo plants)

router = APIRouter()
SIM_DIR = Path(os.environ.get("TWIN_SIM_DIR") or Path(__file__).resolve().parents[4] / "twin" / "sim")
TEMPLATES = ("car", "tractor", "backhoe")
KINDS = {"manual": "Manual assembly bench", "torque": "Nutrunner / torque station", "hoist": "Hoist and fixture", "machining": "Machining centre",
         "weldcell": "Welding cell (robots)", "press": "Press", "blank": "Cutting / blanking", "coil": "Coil line", "rack": "Rack / store",
         "gauge": "Gauge / measuring fixture", "dip": "Dip tank", "seal": "Sealing / dispensing", "booth": "Paint or blast booth", "oven": "Oven",
         "tunnel": "Inspection tunnel", "hydraulic": "Hydraulic assembly", "hose": "Hose crimping", "fill": "Fluid fill", "wheels": "Wheel and tyre fitting",
         "cab": "Cab / ROPS fitting", "marriage": "Marriage (body to chassis)", "closures": "Doors and closures", "test": "Test / inspection booth",
         "dyno": "Run test / dynamometer", "yard": "Yard / dispatch"}


def _sim():
    if str(SIM_DIR) not in sys.path:
        sys.path.insert(0, str(SIM_DIR))
    from sim import backhoe, car, line, plantdb, tractor  # noqa: E402
    return {"car": car, "tractor": tractor, "backhoe": backhoe}, line, plantdb


def _required(m) -> dict[str, str]:
    return {m.FAULT["station"]: "hides this line's fault", m.FAULT["check"]["station"]: "samples the fault's check", m.STATIONS[-1]["id"]: "ships the batches"}


@router.get("/api/plant-templates")
def templates():
    mods, _, _ = _sim()
    return {"templates": [{"id": t, "name": mods[t].NAME.replace("Virtual ", ""), "product": mods[t].PRODUCT, "stations": len(mods[t].STATIONS)} for t in TEMPLATES],
            "kinds": KINDS}


@router.get("/api/plant-templates/{t}")
def template_detail(t: str):
    mods, _, _ = _sim()
    if t not in mods:
        raise HTTPException(404, "unknown template")
    m = mods[t]
    req = _required(m)
    F, C = m.FAULT, m.FAULT["check"]
    extra = {F["station"]: {"label": F["label"], "unit": F["unit"], "lo": F["limit"][0], "hi": F["limit"][1], "mean": F["normal"][0]},
             C["station"]: {"label": C["label"], "unit": C["unit"], "lo": C.get("min"), "hi": None, "mean": C["normal"][0]}}
    return {"id": t, "name": m.NAME.replace("Virtual ", ""), "product": m.PRODUCT, "kinds": KINDS,
            "stations": [{"id": s["id"], "name": s["name"], "shop": s["shop"], "kind": s["kind"], "required": req.get(s["id"]),
                          "measure": ({k: s["measure"][k] for k in ("label", "unit", "lo", "hi", "mean")} if s.get("measure") else extra.get(s["id"]))} for s in m.STATIONS]}


class Measure(BaseModel):
    label: str = Field(max_length=60)
    unit: str = Field(default="", max_length=12)
    lo: float | None = None
    hi: float | None = None
    nominal: float | None = None


class StationIn(BaseModel):
    from_id: str | None = None          # a template station, kept (and maybe renamed)
    name: str = Field(max_length=60)
    shop: str = Field(default="", max_length=30)
    kind: str = "manual"
    measure: Measure | None = None       # for a new station: a measured parameter with limits


class PlantIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    template: str
    location: str = Field(default="", max_length=60)
    stations: list[StationIn]


def _slug(name: str, taken: set) -> str:
    base = re.sub(r"[^a-z0-9]+", "", name.lower())[:10] or "st"
    sid, n = base, 2
    while sid in taken:
        sid, n = f"{base}{n}", n + 1
    taken.add(sid)
    return sid


def _tag(label: str) -> str:
    return "".join(w.capitalize() for w in re.findall(r"[A-Za-z0-9]+", label))[:28] or "Value"


def build_module(body: PlantIn):
    mods, line, _ = _sim()
    if body.template not in mods:
        raise HTTPException(400, "template must be car, tractor or backhoe")
    T = mods[body.template]
    if not 5 <= len(body.stations) <= 40:
        raise HTTPException(400, "A line needs 5 to 40 stations.")
    tmpl = {s["id"]: s for s in T.STATIONS}
    req = _required(T)
    kept = [s.from_id for s in body.stations if s.from_id]
    missing = [f"{tmpl[r]['name']} ({why})" for r, why in req.items() if r not in kept]
    if missing:
        raise HTTPException(400, "Keep these stations (rename them if you like): " + "; ".join(missing) + ".")
    if body.stations[-1].from_id != T.STATIONS[-1]["id"]:
        raise HTTPException(400, f"{tmpl[T.STATIONS[-1]['id']]['name']} must stay the last station.")
    fi, ci = kept.index(T.FAULT["station"]), kept.index(T.FAULT["check"]["station"])
    if ci < fi:
        raise HTTPException(400, f"{tmpl[T.FAULT['check']['station']]['name']} checks {tmpl[T.FAULT['station']]['name']}, so it must come after it.")
    taken = set(tmpl)
    stations = []
    for s in body.stations:
        if s.from_id:
            if s.from_id not in tmpl or s.from_id in {x["id"] for x in stations}:
                raise HTTPException(400, f"unknown or repeated template station {s.from_id}")
            d = copy.deepcopy(tmpl[s.from_id])
            d["name"] = s.name.strip() or d["name"]
            d["shop"] = s.shop.strip() or d["shop"]
            if s.kind in KINDS:
                d["kind"] = s.kind
        else:
            sid = _slug(s.name, taken)
            m = s.measure
            meas = None
            if m and m.label.strip() and (m.lo is not None or m.hi is not None):
                lo, hi = m.lo, m.hi
                if lo is not None and hi is not None and lo >= hi:
                    raise HTTPException(400, f"{s.name}: the lower limit must be below the upper limit.")
                mean = m.nominal if m.nominal is not None else ((lo + hi) / 2 if lo is not None and hi is not None else (lo * 1.1 if lo is not None else hi * 0.8))
                span = (hi - lo) if lo is not None and hi is not None else abs(mean) * 0.2 or 1
                dp = 0 if span >= 20 else 1 if span >= 2 else 2 if span >= 0.2 else 3
                meas = (f"m_{sid}", _tag(m.label), m.label.strip(), m.unit.strip(), mean, span / 10, lo, hi, dp)
            rule = f"{meas[2]} within {meas[6] if meas[6] is not None else ''}–{meas[7] if meas[7] is not None else ''} {meas[3]}, every batch" if meas else f"{s.name.strip()}: checked by the operator"
            d = line.station(sid, s.name.strip(), s.shop.strip() or "Assembly", s.kind if s.kind in KINDS else "manual", f"MES · {(s.shop or 'assembly').lower()}",
                             [("Station", s.name.strip()), ("Added by", "your plant layout")], rule,
                             (f"{s.name.strip()} out of standard", "Defect reaches the customer", "Process variation", "Operator check", 5, 2, 4),
                             rate=0.004, rework=2000, reasons={"Rework": 100}, measure=meas)
        stations.append(d)
    hours = -T.STATIONS[0]["off"] if T.STATIONS[0].get("off") else 8.0
    line.timeline(stations, hours)
    P = types.ModuleType(f"custom_{body.template}")
    P.__dict__.update({k: v for k, v in T.__dict__.items() if not k.startswith("__")})
    P.STATIONS, P.NAME = stations, body.name.strip()
    P.simulate = lambda seed=5, fault=None, **kw: line.simulate(P, seed, fault, **kw)
    P.snapshot = lambda world: line.snapshot(P, world)
    return P, T


def _clean(snap: dict) -> dict:
    """Drop story steps, trace stops and claims that name a station the client removed."""
    ids = {s["id"] for s in snap["stations"]}
    snap["agent"]["steps"] = [s for s in snap["agent"]["steps"] if s["station"] in ids]
    for c in snap["claims"]:
        c["stops"] = [s for s in c["stops"] if s["station"] in ids]
    snap["claims"] = [c for c in snap["claims"] if c["stops"]]
    return snap


def _new_schema(pid: str) -> None:
    eng = engine()
    if not pg():
        folder = Path(str(eng.url.database)).parent
        sqlite3.connect(folder / f"qi_{pid}.db").close()
        eng.dispose()   # new connections attach the new file


@router.post("/api/plants")
def create(body: PlantIn, request: Request):
    _, _, plantdb = _sim()
    P, T = build_module(body)
    world = P.simulate()
    if not world["truth"]["affected"] or not world["complaints"]:
        raise HTTPException(400, "This layout does not let the planted fault reach a customer; keep the fault and check stations in order.")
    snap = _clean(P.snapshot(world))
    _, line, _ = _sim()
    tables = plantdb.tables(body.template, m=P, fields=line.fields(P), limits=line.limits(P), material=plantdb.MATERIAL[body.template],
                            line_name=body.name.strip()[:40], world=world)
    pid = "c" + uuid.uuid4().hex[:10]
    _new_schema(pid)
    with engine().begin() as c:
        _seed_plant(c, pid, tables)
    user = ((request.session.get("user") or {}).get("email") if "session" in request.scope else None) or "demo"
    now = datetime.utcnow().replace(microsecond=0)
    config = {"stations": [{"id": s["id"], "name": s["name"], "shop": s["shop"], "kind": s["kind"]} for s in P.STATIONS]}
    write("INSERT INTO qi_app.plants VALUES (:i, :t, :n, :tp, :l, :c, :s, :u, :at)",
          {"i": pid, "t": tenant(), "n": body.name.strip(), "tp": body.template, "l": body.location.strip(), "c": json.dumps(config),
           "s": json.dumps(snap, ensure_ascii=False), "u": user, "at": now if pg() else now.isoformat()})
    custom_plants(True)
    return {"id": pid, "name": body.name.strip(), "template": body.template, "stations": len(P.STATIONS),
            "batches": len(tables["sap_afpo"]), "readings": len(tables["ign_history"]), "tags": len(tables["ign_tags"])}


def _mine(pid: str) -> dict:
    r = custom_plants(True).get(pid)
    if not r or r["tenant"] != tenant():
        raise HTTPException(404, "unknown plant")
    return r


@router.get("/api/plants")
def mine():
    rows = [r for r in custom_plants(True).values() if r["tenant"] == tenant()]
    out = []
    for r in sorted(rows, key=lambda r: str(r["created_at"])):
        cfg = json.loads(r["config"] or "{}")
        out.append({"id": r["id"], "name": r["name"], "template": r["template"], "location": r["location"], "stations": len(cfg.get("stations", [])),
                    "created_by": r["created_by"], "created_at": str(r["created_at"])[:16].replace("T", " ")})
    return {"workspace": tenant(), "plants": out}


@router.get("/api/plants/{pid}/snapshot")
def snapshot(pid: str):
    r = _mine(pid)
    snap = read("SELECT snapshot FROM qi_app.plants WHERE id = :i", {"i": pid}, 1)[1][0]["snapshot"]
    return {"id": pid, "name": r["name"], "template": r["template"], "location": r["location"], "snapshot": json.loads(snap)}


@router.delete("/api/plants/{pid}")
def remove(pid: str):
    _mine(pid)
    s = schema(pid)
    with engine().begin() as c:
        if pg():
            c.execute(text(f"DROP SCHEMA IF EXISTS {s} CASCADE"))
        else:
            for (name,) in c.execute(text(f"SELECT name FROM {s}.sqlite_master WHERE type='table'")).all():
                c.execute(text(f"DROP TABLE IF EXISTS {s}.{name}"))
    write("DELETE FROM qi_app.plants WHERE id = :i AND tenant = :t", {"i": pid, "t": tenant()})
    from ..connectors.core import store
    store.delete_scope(f"{tenant()}|{pid}")
    for table in ("uploads", "eng_import", "eng_approvals", "eng_allowance", "connections", "sn_records", "audit_log", "connector", "sync", "cases", "case_events", "replays"):
        try:
            write(f"DELETE FROM qi_app.{table} WHERE plant = :p", {"p": f"{tenant()}|{pid}"})
        except Exception:
            pass
    custom_plants(True)
    return {"ok": True}


@router.get("/api/workspace")
def workspace(request: Request):
    user = (request.session.get("user") or {}) if "session" in request.scope else {}
    return {"email": user.get("email"), "workspace": tenant(), "plants": mine()["plants"]}


@router.post("/api/workspace/reset")
def reset():
    """Clear this workspace's uploads, imports, sign-offs, connection previews, ServiceNow records, audit log and pulled raw rows.
    Plants and saved connections (with their credentials) stay."""
    n = 0
    from ..connectors.core import store
    store.delete_scope(f"{tenant()}|")
    for table in ("uploads", "eng_import", "eng_approvals", "eng_allowance", "connections", "sn_records", "audit_log", "cases", "case_events", "replays"):
        try:
            k = read(f"SELECT COUNT(*) AS n FROM qi_app.{table} WHERE plant LIKE :p", {"p": f"{tenant()}|%"})[1][0]["n"]
            write(f"DELETE FROM qi_app.{table} WHERE plant LIKE :p", {"p": f"{tenant()}|%"})
            n += k
        except Exception:
            pass
    from .engineering import _CACHE
    _CACHE.clear()
    return {"ok": True, "removed": n, "workspace": tenant()}
