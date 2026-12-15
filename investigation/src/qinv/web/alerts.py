"""Issue detection on incoming data: what the twin lights up before anyone opens a case.

Flow: Ignition sends tag values -> our read-only adapter writes process_signals -> a reading outside
its control-plan limit opens an issue at that machine. SAP sends goods-receipt usage decisions -> a
deviation opens an issue at the wire store. Each issue lists the lots exposed, where they are now and
any customer complaint already linked, so the engineer can go straight to the investigation.
"""
from __future__ import annotations

from datetime import timedelta

from ..query.sandbox import Staging

MACHINE_TO_STATION = {"OVN-1": ("oven", "Baking oven"), "FUR-1": ("furnace", "Heat-treatment furnace"),
                      "PLT-1": ("plating", "Plating")}
GAP = timedelta(minutes=10)


def _lots_status(db: Staging, lots: list[str]) -> list[dict]:
    if not lots:
        return []
    ids = ",".join(f"'{b}'" for b in lots)
    ship = {r["batch_id"]: r for r in db.run(f"select * from shipments where batch_id in ({ids})")}
    return [{"batch_id": b, "status": "shipped" if b in ship else "in plant",
             "customer_id": ship[b]["customer_id"] if b in ship else None} for b in lots]


def _complaints(db: Staging, lots: list[str]) -> list[dict]:
    if not lots:
        return []
    ids = ",".join(f"'{b}'" for b in lots)
    return db.run(f"select complaint_id, batch_id, symptom from complaints where batch_id in ({ids}) order by 1")


def detect(db: Staging) -> list[dict]:
    issues = []
    rows = db.run("select machine_id, ts, signal, value, limit_lo, limit_hi, source_record from process_signals "
                  "where value < limit_lo or value > limit_hi order by machine_id, ts", max_rows=100000)
    episodes: list[list[dict]] = []
    for r in rows:
        if episodes and episodes[-1][-1]["machine_id"] == r["machine_id"] and r["ts"] - episodes[-1][-1]["ts"] <= GAP:
            episodes[-1].append(r)
        else:
            episodes.append([r])
    for n, ep in enumerate(episodes, 1):
        first, last = ep[0], ep[-1]
        station, name = MACHINE_TO_STATION.get(first["machine_id"], (first["machine_id"].lower(), first["machine_id"]))
        low = first["value"] < first["limit_lo"]
        values = [e["value"] for e in ep]
        lots = [r["batch_id"] for r in db.run(
            f"select distinct batch_id from process_steps where machine_id = '{first['machine_id']}' "
            f"and end_ts >= '{first['ts']}' and start_ts <= '{last['ts']}' order by 1")]
        issues.append({
            "id": f"I{n:03d}", "station": station, "station_name": name,
            "type": "Process limit breach", "source": "Ignition tag history",
            "title": f"{name}: {first['signal']} {'below' if low else 'above'} limit",
            "detail": f"{len(ep)} readings from {first['ts']:%d %b %H:%M} to {last['ts']:%d %b %H:%M}, "
                      f"{min(values) if low else max(values):g} against a limit of {first['limit_lo']:g}–{first['limit_hi']:g}.",
            "records": [first["source_record"], last["source_record"]],
            "start": str(first["ts"]), "end": str(last["ts"]),
            "lots": _lots_status(db, lots), "complaints": _complaints(db, lots),
        })
    for d in db.run("select * from incoming_inspections where deviation order by batch_id"):
        lots = [r["child_batch"] for r in db.run(
            f"select distinct child_batch from batch_edges where parent_batch = '{d['batch_id']}' order by 1")]
        issues.append({
            "id": f"I{len(issues) + 1:03d}", "station": "wire", "station_name": "Wire store",
            "type": "Incoming material deviation", "source": "SAP goods-receipt inspection (QALS/QAVE)",
            "title": f"Wire coil {d['batch_id']} accepted with a deviation",
            "detail": f"Usage decision {d['decision']}: {d['meaning']}. The coil was released to production.",
            "records": [d["source_record"]], "start": None, "end": None,
            "lots": _lots_status(db, lots), "complaints": _complaints(db, lots),
        })
    return issues
