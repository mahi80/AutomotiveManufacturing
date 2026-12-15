"""Turn each simulated plant into the tables a real plant would have, for the demo PostgreSQL.

Per plant: SAP-shaped tables (orders, confirmations, goods movements, deliveries, quality notifications),
Ignition-shaped tags, tag history and alarms, MES station passes, lab results, and OEE per station and shift.
Everything comes from the same simulator run as the twin, so the database and the 3D twin agree.

Run:  python -m sim.plantdb   (writes investigation/src/qinv/plantdb/seed/<plant>.json.gz)
"""
from __future__ import annotations

import gzip
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

from . import backhoe, car, fasteners, line, moulding, steel, tablets, tractor

OUT = Path(__file__).resolve().parents[3] / "investigation" / "src" / "qinv" / "plantdb" / "seed"

# field on a lot -> (station, tag name, unit, description, kind) ; kind "tag" goes to Ignition history, "lab" to lab results
FIELDS = {
    "fasteners": {
        "head_height_mm": ("heading", "HeadHeight", "mm", "Bolt head height", "tag"),
        "pitch_dia_mm": ("rolling", "PitchDiameter", "mm", "Thread pitch diameter", "tag"),
        "furnace_c": ("furnace", "FurnaceTemp", "°C", "Hardening furnace temperature", "tag"),
        "coating_um": ("plating", "CoatingThickness", "µm", "Zinc coating thickness", "tag"),
        "bath_ph": ("plating", "BathPH", "pH", "Plating bath pH", "tag"),
        "wait_h": ("oven", "WaitBeforeBake", "h", "Hours from plating to baking", "tag"),
        "hardness_hrc": ("inspect", "Hardness", "HRC", "Core hardness", "lab"),
        "tensile_mpa": ("inspect", "Tensile", "MPa", "Tensile strength", "lab"),
    },
    "moulding": {
        "regrind_pct": ("resin", "RegrindShare", "%", "Regrind in the blend", "tag"),
        "hopper_c": ("dryer", "DryerTemp", "°C", "Dryer hopper temperature", "tag"),
        "residence_h": ("dryer", "Residence", "h", "Resin residence time in the dryer", "tag"),
        "weight_g": ("press", "ShotWeight", "g", "Average shot weight", "tag"),
    },
    "tablets": {
        "kneading_s": ("granulation", "KneadingTime", "s", "Wet kneading time", "tag"),
        "inlet_c": ("drying", "InletTemp", "°C", "Fluid bed inlet air temperature", "tag"),
        "drying_min": ("drying", "DryingTime", "min", "Drying time", "tag"),
        "blend_min": ("blending", "BlendTime", "min", "Blending time", "tag"),
        "main_force_kn": ("compression", "MainForce", "kN", "Main compression force", "tag"),
        "avg_weight_mg": ("compression", "TabletWeight", "mg", "Average tablet weight", "tag"),
        "weight_gain_pct": ("coating", "WeightGain", "%", "Coating weight gain", "tag"),
        "lod_pct": ("qc", "LossOnDrying", "%", "Granule loss on drying", "lab"),
        "assay_pct": ("qc", "Assay", "%", "Assay", "lab"),
        "dissolution_pct": ("qc", "Dissolution30", "%", "Dissolution at 30 minutes", "lab"),
        "friability_pct": ("qc", "Friability", "%", "Friability", "lab"),
    },
    "steel": {
        "cast_speed": ("caster", "CastingSpeed", "m/min", "Continuous caster speed", "tag"),
        "finish_c": ("hotmill", "FinishTemp", "°C", "Hot mill finishing temperature", "tag"),
        "thick_mm": ("crm", "ExitThickness", "mm", "Cold mill exit thickness", "tag"),
        "strip_c": ("cal", "StripTemp", "°C", "Strip temperature in the annealing furnace", "tag"),
        "speed": ("cal", "LineSpeed", "m/min", "Annealing line speed", "tag"),
        "hardness": ("inspect", "Hardness", "HRB", "Hardness", "lab"),
        "elong": ("inspect", "Elongation", "%", "Elongation", "lab"),
    },
    "car": line.fields(car),
    "tractor": line.fields(tractor),
    "backhoe": line.fields(backhoe),
}
# control-plan limits for tags that have one: (low, high)
LIMITS = {
    "steel": {"strip_c": (1040, 1100), "cast_speed": (0.8, 1.2), "finish_c": (950, None), "thick_mm": (0.76, 0.84)},
    "car": line.limits(car),
    "tractor": line.limits(tractor),
    "backhoe": line.limits(backhoe),
    "fasteners": {"wait_h": (None, 4)},
    "tablets": {"kneading_s": (180, 240)},
    "moulding": {},
}
MODULES = {"fasteners": fasteners, "moulding": moulding, "tablets": tablets, "steel": steel, "car": car, "tractor": tractor, "backhoe": backhoe}
MATERIAL = {"fasteners": "M10-109-ZN", "moulding": "FBC-4CAV-PA66", "tablets": "MET-500-FC", "steel": "SS304-2B-0.8", "car": "CMP-SEDAN-B", "tractor": "TR-50HP-4WD", "backhoe": "BHL-3DX-90"}
LINE = {"fasteners": "Fastener line 1", "moulding": "Press hall IM-4", "tablets": "Solid dose suite 2", "steel": "CRAP line 1", "car": "Assembly line A", "tractor": "Tractor line 1", "backhoe": "BHL line 1"}

iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%S") if isinstance(t, datetime) else None


def tables(plant: str, m=None, fields: dict | None = None, limits: dict | None = None, material: str | None = None, line_name: str | None = None,
           world: dict | None = None) -> dict[str, list[dict]]:
    """plant names the kind of plant (one of MODULES); m, fields, limits, material and line_name override it, for a plant a
    client built from a template with its own stations (see qinv.plantdb.builder)."""
    m = m or MODULES[plant]
    FIELDS_, LIMITS_ = fields or FIELDS[plant], limits if limits is not None else LIMITS[plant]
    material, line_name = material or MATERIAL[plant], line_name or LINE[plant]
    w = world or m.simulate()
    rng = random.Random(7)
    stations = [s for s in m.STATIONS]
    sids = [s["id"] for s in stations]
    name = {s["id"]: s["name"] for s in stations}
    lot_key = "coil" if plant == "steel" else "lot"
    now = w["now"]
    out: dict[str, list[dict]] = {k: [] for k in (
        "stations", "ign_tags", "ign_history", "ign_alarms", "mes_passes", "lab_results",
        "sap_afpo", "sap_afru", "sap_mseg", "sap_likp", "sap_qmel", "oee_shift", "downtime")}

    for i, s in enumerate(stations):
        out["stations"].append({"station": s["id"], "name": s["name"], "seq": i + 1, "system": s.get("system", ""),
                                "rule": s.get("rule", ""), "work_center": f"WC-{plant[:3].upper()}-{i + 1:02d}"})
    for field, (sid, tag, unit, desc, kind) in FIELDS_.items():
        if kind == "tag":
            lo, hi = LIMITS_.get(field, (None, None))
            out["ign_tags"].append({"tag_path": f"[default]{line_name}/{name[sid]}/{tag}", "station": sid, "unit": unit, "description": desc, "lo": lo, "hi": hi})

    lots = [l for l in w["lots"] if l["t"].get(sids[0]) is None or l["t"][sids[0]] <= now]
    for n, l in enumerate(lots):
        lot = l[lot_key]
        t = l["t"]
        first = next((t[s] for s in sids if t.get(s)), None)
        if first is None or first > now:
            continue
        aufnr = f"{100000 + n:07d}"
        rej = l.get("rejects", {})
        qty = 200 if plant == "steel" else m.BATCH if plant in ("car", "tractor", "backhoe") else 5000 if plant == "fasteners" else 885 if plant == "moulding" else 300000
        out["sap_afpo"].append({"aufnr": aufnr, "matnr": material, "charg": lot, "kunnr": l.get("order") or l.get("shipped_to"),
                                "psmng": qty, "gstrp": iso(first), "werks": "1000"})
        for k, sid in enumerate(sids):
            ts = t.get(sid)
            if not ts or ts > now:
                continue
            bad = sum((rej.get(sid) or {}).values()) if isinstance(rej.get(sid), dict) else 0
            out["sap_afru"].append({"aufnr": aufnr, "vornr": f"{(k + 1) * 10:04d}", "arbpl": f"WC-{plant[:3].upper()}-{k + 1:02d}", "station": sid,
                                    "budat": iso(ts), "lmnga": max(0, qty - bad), "xmnga": bad})
            out["mes_passes"].append({"lot": lot, "station": sid, "ts": iso(ts)})
        for field, (sid, tag, unit, desc, kind) in FIELDS_.items():
            v = l.get(field)
            ts = t.get(sid)
            if v is None or ts is None or ts > now or isinstance(v, bool):
                continue
            if kind == "tag":
                out["ign_history"].append({"ts": iso(ts), "tag_path": f"[default]{line_name}/{name[sid]}/{tag}", "lot": lot, "value": float(v), "quality": 192})
            else:
                out["lab_results"].append({"lot": lot, "test": desc, "value": float(v), "unit": unit, "ts": iso(ts)})
        out["sap_mseg"].append({"mblnr": f"49{n:08d}", "bwart": "101", "charg": lot, "matnr": material, "menge": qty, "budat": iso(t.get(sids[-2]) or first), "kunnr": None})
        ship = l.get("shipped_to")
        disp = t.get(sids[-1]) or t.get("dispatch") or l.get("dispatch")
        if ship and disp and disp <= now:
            vbeln = f"80{n:06d}"
            out["sap_likp"].append({"vbeln": vbeln, "kunnr": ship, "charg": lot, "wadat": iso(disp), "menge": qty})
            out["sap_mseg"].append({"mblnr": f"49{n + 50000:08d}", "bwart": "601", "charg": lot, "matnr": material, "menge": qty, "budat": iso(disp), "kunnr": ship})

    for n, c in enumerate(w["complaints"]):
        out["sap_qmel"].append({"qmnum": f"{300001 + n:09d}", "qmart": "Q1", "charg": c["lot"], "kunnr": c["customer"], "erdat": iso(c["received"]), "qmtxt": c["issue"], "status": "OSNO"})
    for a in w.get("alarms", []):
        out["ign_alarms"].append({"source": a["asset"], "event": a["event"], "active_ts": iso(a["from"]), "clear_ts": iso(a["to"]), "priority": "High", "acked": False})

    # OEE per station and 8-hour shift over the last three days, from the confirmations
    start = (now - timedelta(days=3)).replace(hour=6, minute=0)
    shift = start
    while shift + timedelta(hours=8) <= now:
        end = shift + timedelta(hours=8)
        for k, sid in enumerate(sids):
            rows = [r for r in out["sap_afru"] if r["station"] == sid and shift.isoformat() <= r["budat"] < end.isoformat()]
            total = sum(r["lmnga"] + r["xmnga"] for r in rows)
            good = sum(r["lmnga"] for r in rows)
            if not total:
                continue
            down = rng.choice([0, 0, 10, 15, 25, 40])
            planned = 480
            avail = (planned - down) / planned
            perf = min(1.0, rng.uniform(0.86, 0.97))
            qual = good / total
            out["oee_shift"].append({"station": sid, "shift_start": iso(shift), "planned_min": planned, "downtime_min": down,
                                     "total_count": total, "good_count": good, "availability": round(avail, 4), "performance": round(perf, 4),
                                     "quality": round(qual, 4), "oee": round(avail * perf * qual, 4)})
            if down:
                out["downtime"].append({"station": sid, "start_ts": iso(shift + timedelta(minutes=rng.randint(20, 400))), "minutes": down,
                                        "reason": rng.choice(["Changeover", "Minor stop", "Material wait", "Maintenance", "Quality hold"])})
        shift = end
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for p in MODULES:
        t = tables(p)
        path = OUT / f"{p}.json.gz"
        with gzip.open(path, "wt", encoding="utf-8") as f:
            json.dump(t, f, ensure_ascii=False, separators=(",", ":"))
        print(p, {k: len(v) for k, v in t.items()}, f"{path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
