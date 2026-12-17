"""HTTP endpoints for the plant database: data sources per station, connecting them, OEE, questions per plant,
and raising a ServiceNow record from an approved finding."""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import datetime

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from . import PLANTS, known, pg, read, schema, scope, status, template, write

router = APIRouter()
LINES = {"fasteners": "Fastener line 1", "moulding": "Press hall IM-4", "tablets": "Solid dose suite 2", "steel": "CRAP line 1", "car": "Assembly line A", "tractor": "Tractor line 1", "backhoe": "BHL line 1"}
UNIT = {"steel": "coil", "car": "batch", "moulding": "lot", "fasteners": "lot", "tablets": "batch", "tractor": "batch", "backhoe": "batch"}
PLURAL = {"coil": "coils", "batch": "batches", "lot": "lots"}


def _plant(p: str) -> str:
    if not known(p):
        raise HTTPException(404, "unknown plant")
    return schema(p)


def _station(p: str, sid: str) -> dict:
    s = _plant(p)
    rows = read(f"SELECT * FROM {s}.stations WHERE station = :s", {"s": sid})[1]
    if not rows:
        raise HTTPException(404, "unknown station")
    return rows[0]


def _user(request: Request) -> str:
    u = request.session.get("user") if "session" in request.scope else None
    return (u or {}).get("email") or "demo"


# ---------- data sources a station can connect to ----------

def _sources(p: str, sid: str) -> list[dict]:
    s, st = _plant(p), _station(p, sid)
    tags = read(f"SELECT tag_path, unit, description, lo, hi FROM {s}.ign_tags WHERE station = :s", {"s": sid})[1]
    wc = st["work_center"]
    line = LINES[template(p)]
    device = re.sub(r"[^A-Za-z0-9]", "", st["name"])
    out = []
    if tags:
        out.append({"type": "ignition", "label": "Ignition tags", "system": "Ignition gateway · Tag Historian",
                    "endpoint": "https://ignition.plant.local:8043 (Gateway Network)",
                    "auth": ["Ignition API key with a read-only security level, sent as X-Ignition-API-Token", "TLS on the Gateway Network; tag writes blocked by role"],
                    "items": [{"id": t["tag_path"], "label": t["tag_path"], "detail": f"{t['description']} ({t['unit']})" + (f" · limit {t['lo'] if t['lo'] is not None else ''}–{t['hi'] if t['hi'] is not None else ''}" if (t["lo"] is not None or t["hi"] is not None) else "")} for t in tags]})
        out.append({"type": "opcua", "label": "Kepware / OPC UA", "system": "KEPServerEX OPC UA server",
                    "endpoint": "opc.tcp://kepware.plant.local:49320",
                    "auth": ["SecurityPolicy Basic256Sha256, Sign & Encrypt", "X.509 client certificate trusted in KEPServerEX + read-only user"],
                    "items": [{"id": t["tag_path"], "label": f"ns=2;s={line.replace(' ', '')}.{device}.{t['tag_path'].rsplit('/', 1)[-1]}", "detail": t["description"]} for t in tags]})
        out.append({"type": "mqtt", "label": "MQTT Sparkplug B", "system": "Ignition MQTT Transmission → broker",
                    "endpoint": "mqtts://broker.plant.local:8883",
                    "auth": ["TLS 1.2+ with a client certificate", "Subscribe-only ACL on spBv1.0/#"],
                    "items": [{"id": t["tag_path"], "label": f"spBv1.0/{line.replace(' ', '')}/DDATA/Edge1/{device} · {t['tag_path'].rsplit('/', 1)[-1]}", "detail": t["description"]} for t in tags]})
    out.append({"type": "sap", "label": "SAP S/4HANA (OData / CDS)", "system": "SAP S/4HANA · read-only user QI_READER",
                "endpoint": "https://s4.company.local/sap/opu/odata/sap/ (API_PRODUCTION_ORDER_2_SRV, API_QUALITYNOTIFICATION)",
                "auth": ["OAuth 2.0 client credentials (communication arrangement) or SAML bearer via SAP BTP", "Communication user QI_READER with display-only roles"],
                "items": [{"id": "sap_afru", "label": "AFRU · order confirmations", "detail": f"Work center {wc}: yield and scrap per operation"},
                          {"id": "sap_afpo", "label": "AFPO · production orders", "detail": f"Orders and batches ({UNIT[template(p)]}s)"},
                          {"id": "sap_mseg", "label": "MSEG · goods movements", "detail": "101 goods receipt, 601 delivery"},
                          {"id": "sap_qmel", "label": "QMEL · quality notifications", "detail": "Customer complaints (Q1)"},
                          {"id": "sap_likp", "label": "LIKP / LIPS · deliveries", "detail": "Which customer got which batch"}]})
    inst = os.environ.get("SN_INSTANCE", "").strip().rstrip("/")
    sn_base = (inst if inst.startswith("http") else f"https://{inst}.service-now.com") if inst else "https://<instance>.service-now.com"
    out.append({"type": "servicenow", "label": "ServiceNow (OAuth 2.0)", "system": "ServiceNow ITSM + CMDB · OAuth client credentials" + (" · live instance" if inst and os.environ.get("SN_CLIENT_ID") else " · demo mode"),
                "endpoint": f"{sn_base}/api/now/table/",
                "auth": [f"1. POST {sn_base}/oauth_token.do  grant_type=client_credentials, client_id, client_secret",
                         "2. Bearer access token back (default life 30 min), refreshed automatically",
                         "3. GET /api/now/table/cmdb_ci_equipment?name=" + st["name"] + "  (this station as a CI)",
                         "4. GET /api/now/table/incident, /problem  filtered by CI; POST /problem when an engineer approves",
                         "Needs: OAuth app (Machine Identity Console or Application Registry), an inbound auth profile and an API access policy for the Table API. Secret kept in Key Vault"],
                "items": [{"id": "cmdb_ci", "label": "cmdb_ci_equipment · this station", "detail": f"{st['name']} as a configuration item, work center {wc}"},
                          {"id": "incident", "label": "incident · stops and alarms", "detail": "Downtime at this station raised as incidents"},
                          {"id": "problem", "label": "problem · root-cause records", "detail": "Problems raised from investigations (CAPA)"},
                          {"id": "change_request", "label": "change_request · fixes", "detail": "Changes that close a problem, e.g. a burner repair"}]})
    cam = re.sub(r"[^a-z0-9]", "", sid.lower())
    out.append({"type": "camera", "label": "Camera / vision system", "system": "IP camera (RTSP/ONVIF) or smart camera (Cognex, Keyence) via the edge connector",
                "endpoint": f"rtsp://cam-{cam}.plant.local:554/stream1",
                "auth": ["Camera user with view-only rights; stream stays on the plant network", "The edge connector keeps frames only on an event and blurs faces before upload"],
                "items": [{"id": "on_reject", "label": "Frame on every reject", "detail": "Saved with station, time and the batch on the station"},
                          {"id": "on_alarm", "label": "Frames on a machine alarm", "detail": "5 s before and after the Ignition alarm"},
                          {"id": "sample", "label": "One frame every 50 parts", "detail": "A baseline for the defect model"}]})
    out.append({"type": "postgres", "label": "MES / LIMS database", "system": "PostgreSQL · read-only role",
                "endpoint": "postgresql://mes.plant.local:5432/mes",
                "auth": ["Read-only role, TLS required (sslmode=verify-full)", "Password or Entra ID token kept in Key Vault"],
                "items": [{"id": "mes_passes", "label": "mes_passes", "detail": f"Each {UNIT[template(p)]} passing this station"},
                          {"id": "lab_results", "label": "lab_results", "detail": "Lab tests per batch"},
                          {"id": "oee_shift", "label": "oee_shift", "detail": "OEE per station and shift"},
                          {"id": "downtime", "label": "downtime", "detail": "Stops and their reasons"}]})
    return out


def _preview(p: str, sid: str, typ: str, items: list[str]) -> dict:
    s = _plant(p)
    if typ in ("ignition", "opcua", "mqtt"):
        tags = [i for i in items][:6] or [r["tag_path"] for r in read(f"SELECT tag_path FROM {s}.ign_tags WHERE station=:s", {"s": sid})[1]]
        cols, rows = read(f"SELECT ts, tag_path, value, lot, quality FROM {s}.ign_history WHERE tag_path IN ({', '.join(':t' + str(i) for i in range(len(tags)))}) ORDER BY ts DESC",
                          {f"t{i}": t for i, t in enumerate(tags)}, limit=8)
        src = "ign_history"
    elif typ == "sap":
        table = next((i for i in items if i.startswith("sap_")), "sap_afru")
        where = " WHERE station = :s" if table == "sap_afru" else ""
        order = {"sap_afru": "budat", "sap_afpo": "gstrp", "sap_mseg": "budat", "sap_qmel": "erdat", "sap_likp": "wadat"}[table]
        cols, rows = read(f"SELECT * FROM {s}.{table}{where} ORDER BY {order} DESC", {"s": sid}, limit=8)
        src = table
    elif typ == "camera":
        passes = read(f"SELECT lot, ts FROM {s}.mes_passes WHERE station = :s ORDER BY ts DESC", {"s": sid}, limit=8)[1]
        bad = {r["lot"] for r in read(f"SELECT DISTINCT h.lot FROM {s}.ign_history h JOIN {s}.ign_tags t ON t.tag_path = h.tag_path WHERE t.station = :s AND ((t.lo IS NOT NULL AND h.value < t.lo) OR (t.hi IS NOT NULL AND h.value > t.hi))", {"s": sid})[1]}
        trig = items[0] if items else "on_reject"
        cols = ["frame_id", "ts", "lot", "trigger", "model_verdict", "confidence", "stored"]
        rows = [{"frame_id": "F-" + sid[:3].upper() + "-" + hashlib.md5((str(r["lot"]) + str(r["ts"])).encode()).hexdigest()[:5].upper(), "ts": r["ts"], "lot": r["lot"], "trigger": trig,
                 "model_verdict": "Defect suspected" if r["lot"] in bad else "OK", "confidence": 0.81 if r["lot"] in bad else 0.97, "stored": "Blob, faces blurred"} for r in passes]
        return {"source_table": "Edge connector frame events (simulated)", "cols": cols, "rows": rows}
    elif typ == "servicenow":
        st = _station(p, sid)
        pick = next((i for i in ("incident", "problem", "change_request", "cmdb_ci") if i in items), "cmdb_ci")
        if pick == "incident":
            dt = read(f"SELECT start_ts, minutes, reason FROM {s}.downtime WHERE station = :s ORDER BY start_ts DESC", {"s": sid}, limit=8)[1]
            cols = ["number", "opened_at", "short_description", "cmdb_ci", "u_downtime_min", "state"]
            rows = [{"number": f"INC{30200 + i:07d}", "opened_at": d["start_ts"], "short_description": f"{d['reason']} at {st['name']}", "cmdb_ci": st["name"],
                     "u_downtime_min": d["minutes"], "state": "Resolved"} for i, d in enumerate(dt)]
            src = "downtime → incident"
        elif pick in ("problem", "change_request"):
            try:
                recs = read("SELECT number, created_at, short_description, lot, mode FROM qi_app.sn_records WHERE plant = :p ORDER BY created_at DESC", {"p": scope(p)}, limit=8)[1]
            except Exception:
                recs = []
            cols = ["number", "opened_at", "short_description", "u_lot", "state"]
            rows = [{"number": r["number"] if pick == "problem" else r["number"].replace("PRB", "CHG"), "opened_at": r["created_at"], "short_description": r["short_description"],
                     "u_lot": r["lot"], "state": "Root cause analysis" if pick == "problem" else "Scheduled"} for r in recs] or \
                   [{"number": "(none yet)", "opened_at": "", "short_description": "Raise one from the investigation's containment step", "u_lot": "", "state": ""}]
            src = "qi_app.sn_records"
        else:
            cols = ["name", "sys_class_name", "u_work_center", "location", "operational_status", "u_ignition_tags"]
            n = read(f"SELECT COUNT(*) AS n FROM {s}.ign_tags WHERE station = :s", {"s": sid})[1][0]["n"]
            rows = [{"name": st["name"], "sys_class_name": "cmdb_ci_equipment", "u_work_center": st["work_center"], "location": LINES[template(p)],
                     "operational_status": "Operational", "u_ignition_tags": n}]
            src = "stations → cmdb_ci"
        return {"source_table": f"ServiceNow {pick} ({src})", "cols": cols, "rows": rows}
    else:
        table = next((i for i in items if i in ("mes_passes", "lab_results", "oee_shift", "downtime")), "mes_passes")
        has_station = table in ("mes_passes", "oee_shift", "downtime")
        order = {"mes_passes": "ts", "lab_results": "ts", "oee_shift": "shift_start", "downtime": "start_ts"}[table]
        cols, rows = read(f"SELECT * FROM {s}.{table}{' WHERE station = :s' if has_station else ''} ORDER BY {order} DESC", {"s": sid}, limit=8)
        src = table
    return {"source_table": f"{s}.{src}", "cols": cols, "rows": rows}


class Connect(BaseModel):
    type: str
    items: list[str] = []


@router.get("/api/plantdb/status")
def plantdb_status():
    return status()


@router.get("/api/plant/{p}/station/{sid}/sources")
def station_sources(p: str, sid: str):
    return {"station": _station(p, sid), "sources": _sources(p, sid), "connections": _connections(p, sid)}


@router.post("/api/plant/{p}/station/{sid}/connect")
def station_connect(p: str, sid: str, body: Connect, request: Request):
    src = next((x for x in _sources(p, sid) if x["type"] == body.type), None)
    if not src:
        raise HTTPException(400, "unknown source type")
    t0 = time.perf_counter()
    preview = _preview(p, sid, body.type, body.items)
    ms = round((time.perf_counter() - t0) * 1000)
    write("INSERT INTO qi_app.connections VALUES (:p, :s, :t, :e, :i, :u, :c)",
          {"p": scope(p), "s": sid, "t": body.type, "e": src["endpoint"], "i": json.dumps(body.items), "u": _user(request), "c": datetime.utcnow() if pg() else datetime.utcnow().isoformat()})
    return {"ok": True, "latency_ms": ms, "source": src["label"], "endpoint": src["endpoint"], "preview": preview, "connections": _connections(p, sid)}


def _connections(p: str, sid: str | None = None) -> list[dict]:
    q = "SELECT station, source_type, endpoint, items, created_by, created_at FROM qi_app.connections WHERE plant = :p" + (" AND station = :s" if sid else "") + " ORDER BY created_at DESC"
    try:
        rows = read(q, {"p": scope(p), "s": sid})[1]
    except Exception:
        return []
    seen, out = set(), []
    for r in rows:
        k = (r["station"], r["source_type"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


@router.get("/api/plant/{p}/connections")
def plant_connections(p: str):
    _plant(p)
    return {"connections": _connections(p)}


@router.get("/api/plant/{p}/station/{sid}/oee")
def station_oee(p: str, sid: str):
    s = _plant(p)
    _, rows = read(f"SELECT shift_start, availability, performance, quality, oee, downtime_min, total_count, good_count FROM {s}.oee_shift WHERE station = :s ORDER BY shift_start DESC", {"s": sid}, limit=9)
    _, down = read(f"SELECT reason, SUM(minutes) AS minutes FROM {s}.downtime WHERE station = :s GROUP BY reason ORDER BY minutes DESC", {"s": sid}, limit=5)
    return {"shifts": rows, "downtime": down, "source": f"{s}.oee_shift"}


# ---------- questions about one plant, answered from its tables ----------

class Ask(BaseModel):
    q: str


def _fmt(rows: list[dict], cols: list[str], n: int = 8) -> str:
    return "\n".join("· " + ", ".join(f"{c} {r[c]}" for c in cols if r.get(c) is not None) for r in rows[:n])


@router.post("/api/plant/{p}/ask")
def plant_ask(p: str, body: Ask):
    s = _plant(p)
    q = body.q.strip()
    ql = q.lower()
    unit = UNIT[template(p)]
    m = re.search(r"\b([A-Z]{1,3}-\d{3,5})\b", q.upper())
    if m:
        lot = m.group(1)
        _, passes = read(f"SELECT station, ts FROM {s}.mes_passes WHERE lot = :l ORDER BY ts", {"l": lot})
        if not passes:
            return {"answer": f"I can't find {lot} in this plant's records.", "sql": [], "rows": 0}
        _, tags = read(f"SELECT h.tag_path, h.value, t.unit, t.lo, t.hi FROM {s}.ign_history h JOIN {s}.ign_tags t ON t.tag_path = h.tag_path WHERE h.lot = :l", {"l": lot})
        _, labs = read(f"SELECT test, value, unit FROM {s}.lab_results WHERE lot = :l", {"l": lot})
        _, dlv = read(f"SELECT vbeln, kunnr, wadat FROM {s}.sap_likp WHERE charg = :l", {"l": lot})
        bad = [t for t in tags if (t["lo"] is not None and t["value"] < t["lo"]) or (t["hi"] is not None and t["value"] > t["hi"])]
        lines = [f"{unit.capitalize()} {lot} passed {len(passes)} stations, from {passes[0]['ts']} to {passes[-1]['ts']}."]
        if tags:
            lines.append("Machine values: " + "; ".join(f"{t['tag_path'].rsplit('/', 1)[-1]} {t['value']:g} {t['unit']}" for t in tags) + ".")
        if bad:
            lines.append("Outside the control plan: " + "; ".join(f"{t['tag_path'].rsplit('/', 1)[-1]} {t['value']:g} (limit {t['lo'] if t['lo'] is not None else '–'} to {t['hi'] if t['hi'] is not None else '–'})" for t in bad) + ".")
        lines.append("Lab: " + ("; ".join(f"{x['test']} {x['value']:g} {x['unit']}" for x in labs) if labs else "not tested (released on the line record)") + ".")
        lines.append(f"Delivered to {dlv[0]['kunnr']} on {dlv[0]['wadat']}, delivery {dlv[0]['vbeln']}." if dlv else "Not shipped yet; still in the plant.")
        return {"answer": " ".join(lines), "sql": [f"{s}.mes_passes", f"{s}.ign_history", f"{s}.lab_results", f"{s}.sap_likp"], "rows": len(passes) + len(tags) + len(labs) + len(dlv)}
    if re.search(r"breach|outside|below|above|limit|out of spec|over", ql):
        _, rows = read(f"""SELECT h.lot, h.ts, h.tag_path, h.value, t.lo, t.hi, t.unit FROM {s}.ign_history h JOIN {s}.ign_tags t ON t.tag_path = h.tag_path
                         WHERE (t.lo IS NOT NULL AND h.value < t.lo) OR (t.hi IS NOT NULL AND h.value > t.hi) ORDER BY h.ts""", limit=200)
        if not rows:
            return {"answer": "No tag readings outside their control-plan limits in this plant's history.", "sql": [f"{s}.ign_history"], "rows": 0}
        from collections import Counter
        by_tag = Counter(r["tag_path"].rsplit("/", 1)[-1] for r in rows)
        main = by_tag.most_common(1)[0][0]
        rows = [r for r in rows if r["tag_path"].endswith("/" + main)] + [r for r in rows if not r["tag_path"].endswith("/" + main)]
        lots = sorted({r["lot"] for r in rows if r["tag_path"].endswith("/" + main)})
        others = [f"{t} ({n})" for t, n in by_tag.most_common()[1:]]
        tag = main + (f"; also {', '.join(others)}" if others else "")
        main_rows = [r for r in rows if r["tag_path"].endswith("/" + main)]
        rows_ts = sorted(r["ts"] for r in main_rows)
        _, shipped = read(f"SELECT charg, kunnr FROM {s}.sap_likp WHERE charg IN ({', '.join(':l' + str(i) for i in range(len(lots)))})", {f"l{i}": l for i, l in enumerate(lots)})
        return {"answer": f"{len(main_rows)} readings outside limits on {len(lots)} {PLURAL[unit]} ({tag}), from {rows_ts[0]} to {rows_ts[-1]}: {', '.join(lots)}. "
                          f"{len(shipped)} of them already shipped ({', '.join(sorted({r['kunnr'] for r in shipped})) or 'none'}); {len(lots) - len(shipped)} still in the plant.",
                "sql": [f"{s}.ign_history", f"{s}.ign_tags", f"{s}.sap_likp"], "rows": len(rows)}
    if "oee" in ql or "efficiency" in ql or "downtime" in ql:
        _, rows = read(f"""SELECT o.station, st.name, ROUND(CAST(AVG(o.oee) AS NUMERIC), 3) AS oee, ROUND(CAST(AVG(o.availability) AS NUMERIC), 3) AS a,
                          ROUND(CAST(AVG(o.performance) AS NUMERIC), 3) AS pf, ROUND(CAST(AVG(o.quality) AS NUMERIC), 3) AS ql
                          FROM {s}.oee_shift o JOIN {s}.stations st ON st.station = o.station GROUP BY o.station, st.name ORDER BY oee""" if pg() else
                        f"""SELECT o.station, st.name, ROUND(AVG(o.oee), 3) AS oee, ROUND(AVG(o.availability), 3) AS a, ROUND(AVG(o.performance), 3) AS pf, ROUND(AVG(o.quality), 3) AS ql
                          FROM {s}.oee_shift o JOIN {s}.stations st ON st.station = o.station GROUP BY o.station, st.name ORDER BY oee""")
        _, down = read(f"SELECT reason, SUM(minutes) AS minutes FROM {s}.downtime GROUP BY reason ORDER BY minutes DESC", limit=3)
        low = rows[0]
        return {"answer": f"Lowest OEE over the last three days: {low['name']} at {float(low['oee']) * 100:.1f}% (availability {float(low['a']) * 100:.0f}%, performance {float(low['pf']) * 100:.0f}%, quality {float(low['ql']) * 100:.1f}%).\n"
                          + "\n".join(f"· {r['name']}: {float(r['oee']) * 100:.1f}%" for r in rows)
                          + "\nTop downtime reasons: " + ", ".join(f"{d['reason']} {d['minutes']} min" for d in down) + ".",
                "sql": [f"{s}.oee_shift", f"{s}.downtime"], "rows": len(rows)}
    if re.search(r"complaint|notification|qmel|customer", ql):
        _, rows = read(f"SELECT qmnum, charg, kunnr, erdat, qmtxt FROM {s}.sap_qmel ORDER BY erdat DESC")
        return {"answer": "Open quality notifications:\n" + "\n".join(f"· {r['qmnum']} on {unit} {r['charg']} from {r['kunnr']} ({r['erdat']}): {r['qmtxt']}" for r in rows),
                "sql": [f"{s}.sap_qmel"], "rows": len(rows)}
    if re.search(r"alarm", ql):
        _, rows = read(f"SELECT source, event, active_ts, clear_ts FROM {s}.ign_alarms ORDER BY active_ts DESC")
        return {"answer": ("Alarms:\n" + "\n".join(f"· {r['source']}: {r['event']}, {r['active_ts']} to {r['clear_ts']}" for r in rows)) if rows else "No alarms in this plant's Ignition history.",
                "sql": [f"{s}.ign_alarms"], "rows": len(rows)}
    if re.search(r"table|data|source|what can|connected", ql):
        st = status()["plants"].get(p, {})
        return {"answer": f"This plant's database has: " + ", ".join(f"{k} ({v} rows)" for k, v in st.items() if v) + f". Ask about a {unit} by its ID, readings outside limits, OEE, complaints or alarms.",
                "sql": [], "rows": 0}
    return {"answer": None, "sql": [], "rows": 0}


# ---------- ServiceNow ----------

class Raise(BaseModel):
    plant: str
    short_description: str
    description: str = ""
    lot: str = ""
    station: str = ""
    kind: str = "problem"  # problem or incident


async def _sn_token(client: httpx.AsyncClient, base: str) -> str:
    form = {"grant_type": "client_credentials", "client_id": os.environ["SN_CLIENT_ID"], "client_secret": os.environ["SN_CLIENT_SECRET"]}
    if os.environ.get("SN_USERNAME"):  # password grant, for instances without the client credentials grant enabled
        form.update(grant_type="password", username=os.environ["SN_USERNAME"], password=os.environ.get("SN_PASSWORD", ""))
    r = await client.post(f"{base}/oauth_token.do", data=form, timeout=20)
    r.raise_for_status()
    return r.json()["access_token"]


@router.get("/api/servicenow/status")
def sn_status():
    inst = os.environ.get("SN_INSTANCE", "")
    return {"mode": "live" if inst and os.environ.get("SN_CLIENT_ID") else "mock", "instance": inst or None}


@router.post("/api/servicenow/raise")
async def sn_raise(body: Raise, request: Request):
    if not known(body.plant) or body.kind not in ("problem", "incident"):
        raise HTTPException(400, "bad request")
    inst = os.environ.get("SN_INSTANCE", "").strip().rstrip("/")
    user = _user(request)
    from ..connectors.api import servicenow_for
    from ..connectors.core import ConnectorError
    from ..connectors.types import TYPES
    conn = servicenow_for(body.plant)
    live_instance = bool(inst and os.environ.get("SN_CLIENT_ID") and os.environ.get("SN_CLIENT_SECRET"))
    # The first commercial pilot is read-only. Guard only actual external writes so the
    # local/mock demonstration remains usable without enabling ServiceNow write-back.
    if conn or live_instance:
        if os.environ.get("SERVICENOW_WRITEBACK_ENABLED") != "1":
            raise HTTPException(403, "ServiceNow write-back is disabled. Enable it only after customer approval and a reviewed write-back workflow.")
        if os.environ.get("AUTH_MODE") != "off":
            from .team import roles_of
            if not roles_of(user) & {"admin", "quality"}:
                raise HTTPException(403, "Only a workspace admin or quality role may create a ServiceNow record.")
    now = datetime.utcnow()
    if conn:
        try:
            rec = await TYPES["servicenow"].create(conn["cfg"], conn["sec"], body.kind, {"short_description": body.short_description[:160], "description": body.description,
                                                                                         "category": "Quality", "impact": "2", "urgency": "2"})
        except ConnectorError as e:
            raise HTTPException(502, str(e))
        number, link, mode = rec["number"], rec["link"], "live"
    elif inst and os.environ.get("SN_CLIENT_ID") and os.environ.get("SN_CLIENT_SECRET"):
        base = inst if inst.startswith("http") else f"https://{inst}.service-now.com"
        async with httpx.AsyncClient() as client:
            token = await _sn_token(client, base)
            r = await client.post(f"{base}/api/now/table/{body.kind}", timeout=20,
                                  headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                                  json={"short_description": body.short_description[:160], "description": body.description,
                                        "category": "Quality", "impact": "2", "urgency": "2"})
            r.raise_for_status()
            rec = r.json()["result"]
        number, link, mode = rec.get("number"), f"{base}/nav_to.do?uri={body.kind}.do?sys_id={rec.get('sys_id')}", "live"
    else:
        prefix = "PRB" if body.kind == "problem" else "INC"
        try:
            n = read("SELECT COUNT(*) AS n FROM qi_app.sn_records")[1][0]["n"]
        except Exception:
            n = 0
        number, link, mode = f"{prefix}{40100 + int(n) + 1:07d}", None, "mock"
    write("INSERT INTO qi_app.sn_records VALUES (:n, :k, :p, :sd, :d, :l, :s, :u, :c, :m)",
          {"n": number, "k": body.kind, "p": scope(body.plant), "sd": body.short_description, "d": body.description, "l": body.lot, "s": body.station,
           "u": user, "c": now if pg() else now.isoformat(), "m": mode})
    return {"number": number, "kind": body.kind, "mode": mode, "link": link, "created_by": user}
