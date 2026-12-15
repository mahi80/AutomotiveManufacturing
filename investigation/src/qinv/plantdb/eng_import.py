"""A plant's own engineering files, imported and merged into its engineering data.

Kinds: BOM (all revisions of each variant), ECO list, control plan, specifications and SOPs, and goods-receipt
weights. Each arrives as CSV or Excel (specifications as PDF, Word or text), is checked column by column, and is kept
as received with its fingerprint. The engineering tools then work on the demo data plus these files: imported rows
win where a part, variant or ECO has the same id.

Also here: the plant's machining allowance standard (editable), the STL reader for a finished part's volume and mass,
and the proposal that turns an uploaded drawing's GD&T into a wastage check. A STEP model needs a CAD kernel on the
server, which is not installed; export STL from CAD for the mass, and type face areas from CAD's measure tool.
"""
from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
import math
import re
import struct
import uuid
import zipfile
from datetime import datetime

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from . import known, pg, read, scope, write
from .eng_data import ALLOWANCES, PACKS

router = APIRouter()
KINDS = {"bom": "BOM", "eco": "ECO list", "control": "Control plan", "spec": "Specification or SOP", "weights": "Goods-receipt weights"}
MAX = 8 * 1024 * 1024

# columns each kind needs (first) and may have; several header spellings are accepted for each
COLS = {
    "bom": {"need": {"variant": ["variant", "model", "material", "matnr", "fg"], "rev": ["bom rev", "bom revision", "alternative", "bom alt", "rev"],
                     "pn": ["part no", "part number", "component", "idnrk", "item no", "part"], "qty": ["qty", "quantity", "menge"]},
            "may": {"part_rev": ["part rev", "component rev", "item rev", "revision level"], "name": ["description", "name", "text", "maktx"],
                    "station": ["station", "operation", "work center", "workcentre", "arbpl"], "supplier": ["supplier", "vendor", "lifnr"],
                    "cost": ["unit cost", "cost", "price"], "sc": ["special", "sc/cc", "characteristic class", "sc"], "drawing": ["drawing"],
                    "spec": ["spec", "specification", "torque"], "gross_kg": ["gross", "input weight", "rm weight"], "net_kg": ["net", "finished weight", "finish weight"],
                    "released": ["released", "status"]}},
    "eco": {"need": {"id": ["eco", "ecn", "change no", "change number", "aennr", "id"], "old": ["old part", "from part", "old"], "new": ["new part", "to part", "new"]},
            "may": {"title": ["title", "description", "subject"], "status": ["status"], "effective": ["effective", "valid from", "date"], "station": ["station", "operation"],
                    "reason": ["reason"], "risk": ["risk"], "updated": ["documents updated", "updated", "docs"]}},
    "control": {"need": {"feature": ["characteristic", "feature", "parameter"], "pn": ["part no", "part number", "part"]},
                "may": {"station": ["station", "operation", "process"], "lo": ["lower", "lsl", "min"], "hi": ["upper", "usl", "max"], "unit": ["unit", "uom"],
                        "method": ["method", "gauge", "measurement"], "freq": ["frequency", "sample"], "sc": ["class", "special", "sc"], "tag": ["tag"], "reaction": ["reaction"]}},
    "weights": {"need": {"pn": ["part no", "part number", "material", "matnr", "part"], "kg": ["kg", "weight", "gross"]},
                "may": {"batch": ["batch", "lot", "charg", "heat"], "date": ["date", "budat", "received"], "source": ["source", "movement"]}},
}

TEMPLATES = {
    "bom": "variant,bom rev,part no,part rev,description,qty,station,supplier,unit cost,sc,drawing,spec,gross kg,net kg\n"
           "TR50-2WD,A,TC-1001,C,Transmission case casting,1,machining,Foundry A,18500,SC,D-TC-1001,Mating face flat within 40 µm,96.0,84.0\n"
           "TR50-2WD,A,BL-5012,D,Joint bolt M16x1.5x110 10.9 zinc flake,12,axle,Fastener supplier F2,92,SC,D-BL-5012,300 N·m ±15,,\n"
           "TR50-2WD,A,AX-7700,A,Rear axle housing machined,1,raxle,Foundry B,15600,,D-AX-7700,,52.0,45.5\n",
    "eco": "eco,title,status,effective date,station,old part,new part,reason,risk,documents updated\n"
           "ECO-TR-130,Rear axle housing from a second foundry,implemented,2026-01-05,raxle,RA-2001/B,AX-7700/A,Second source,Casting weight and machining stock differ,D-AX-7700\n",
    "control": "part no,characteristic,station,lower,upper,unit,method,frequency,class,tag\n"
               "TC-1001,Mating face flatness,machining,,40,µm,In-machine probe,Every part,SC,FaceFlatness\n"
               "AX-7700,Bearing bore,raxle,95.000,95.035,mm,Bore gauge,1 per 10,SC,\n",
    "weights": "part no,batch,date,kg,source\nTC-1001,H-2201,2026-01-03,90.4,Goods receipt\nTC-1001,H-2202,2026-01-04,90.1,Goods receipt\n"
               "AX-7700,H-3101,2026-01-04,51.2,Goods receipt\nAX-7700,H-3102,2026-01-05,51.6,Goods receipt\n",
    "spec": "SPEC-AX-02 Rear axle housing machining, rev 1.\nBearing bores 95.000-95.035 mm (H7), cylindricity 0.015. Face the housing flange flat within 0.05 mm.\n"
            "Machining stock on the cast flange 3 mm; on cored bores 1.5 mm per side. Weigh one casting per heat at goods receipt.\n",
}

DENSITY = {"grey iron": 7.2, "ductile iron": 7.1, "cast steel": 7.85, "steel": 7.85, "stainless": 7.9, "aluminium": 2.7, "aluminum": 2.7, "brass": 8.5, "crca": 7.85, "hsla": 7.85}


def _check(p: str) -> None:
    if not known(p):
        raise HTTPException(404, "unknown plant")


def _user(request: Request) -> str:
    u = request.session.get("user") if "session" in request.scope else None
    return (u or {}).get("email") or "demo"


def ensure() -> None:
    ts = "TIMESTAMP" if pg() else "TEXT"
    write(f"CREATE TABLE IF NOT EXISTS qi_app.eng_import (id TEXT, plant TEXT, kind TEXT, filename TEXT, sha256 TEXT, rows INTEGER, data TEXT, "
          f"summary TEXT, uploaded_by TEXT, uploaded_at {ts})", {})
    write("CREATE TABLE IF NOT EXISTS qi_app.eng_allowance (plant TEXT, rule TEXT, text TEXT, stock_mm DOUBLE PRECISION)" if pg()
          else "CREATE TABLE IF NOT EXISTS qi_app.eng_allowance (plant TEXT, rule TEXT, text TEXT, stock_mm REAL)", {})


def _drop(p: str) -> None:
    from .engineering import _drop_cache
    _drop_cache(p)


def _rows(sql: str, params: dict) -> list[dict]:
    try:
        return read(sql, params, 500)[1]
    except Exception:
        return []


# ------------------------------------------------------------------ reading files

def _table(data: bytes, name: str) -> list[dict]:
    if name.lower().endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        ws = load_workbook(io.BytesIO(data), read_only=True, data_only=True).active
        it = ws.iter_rows(values_only=True)
        head = [str(h or "").strip() for h in next(it, [])]
        return [dict(zip(head, ["" if v is None else str(v) for v in r])) for r in it if any(v is not None for v in r)][:5000]
    text = data.decode("utf-8-sig", errors="replace")
    if not text.strip():
        return []
    dialect = csv.Sniffer().sniff(text[:4000], delimiters=",;\t|")
    return list(csv.DictReader(io.StringIO(text), dialect=dialect))[:5000]


def _map(head: list[str], spec: dict) -> tuple[dict, list[str]]:
    used, out = set(), {}
    norm = {h: re.sub(r"[_\-]+", " ", h.lower()).strip() for h in head}
    for group in ("need", "may"):
        for key, words in spec[group].items():
            for w in words:
                h = next((h for h in head if h not in used and (norm[h] == w or re.search(r"(^|\s)" + re.escape(w) + r"(\s|$)", norm[h]))), None)
                if h:
                    out[key], _ = h, used.add(h)
                    break
    missing = [k for k in spec["need"] if k not in out]
    return out, missing


def _num(v):
    try:
        s = str(v).strip().replace(",", "")
        return float(s) if s not in ("", "-", "–", "None") else None
    except ValueError:
        return None


def _doc_text(data: bytes, name: str) -> str:
    low = name.lower()
    if low.endswith(".pdf"):
        from pypdf import PdfReader
        return "\n".join((pg_.extract_text() or "") for pg_ in PdfReader(io.BytesIO(data)).pages[:60])
    if low.endswith(".docx"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            xml = z.read("word/document.xml").decode("utf-8", errors="replace")
        xml = re.sub(r"</w:p>", "\n", xml)
        return re.sub(r"<[^>]+>", "", xml)
    return data.decode("utf-8", errors="replace")


def parse(kind: str, data: bytes, name: str) -> dict:
    if kind == "spec":
        text = re.sub(r"[ \t]+", " ", _doc_text(data, name)).strip()
        if len(text) < 40:
            return {"ok": False, "issues": ["No text found. A scanned PDF needs OCR first; send a text PDF, Word or text file."], "rows": []}
        chunks, buf = [], ""
        for para in re.split(r"\n\s*\n|\n", text):
            if len(buf) + len(para) > 900 and buf:
                chunks.append(buf.strip())
                buf = ""
            buf += " " + para
        if buf.strip():
            chunks.append(buf.strip())
        first = text.split("\n", 1)[0][:90]
        return {"ok": True, "issues": [], "rows": [{"title": first, "text": c} for c in chunks[:200]], "message": f"{len(text):,} characters in {len(chunks)} passages."}
    rows = _table(data, name)
    if not rows:
        return {"ok": False, "issues": ["No rows found. Send CSV or Excel with a header row; download the template to see the columns."], "rows": []}
    cols, missing = _map(list(rows[0].keys()), COLS[kind])
    if missing:
        return {"ok": False, "issues": [f"Missing column: {m}. Accepted names: {', '.join(COLS[kind]['need'][m][:4])}." for m in missing], "rows": []}
    out, issues = [], []
    for i, r in enumerate(rows, 2):
        x = {k: str(r.get(h, "") or "").strip() for k, h in cols.items()}
        if kind == "bom":
            if not x["pn"]:
                continue
            x["qty"] = _num(x["qty"]) or 1
            for k in ("cost", "gross_kg", "net_kg"):
                x[k] = _num(x.get(k))
            if x.get("gross_kg") and x.get("net_kg") and x["net_kg"] > x["gross_kg"]:
                issues.append(f"Row {i}: {x['pn']} net weight is above gross weight.")
        elif kind == "eco":
            if not x["id"]:
                continue
            if x.get("effective"):
                try:
                    x["effective"] = datetime.fromisoformat(x["effective"][:19]).isoformat()
                except ValueError:
                    issues.append(f"Row {i}: date '{x['effective']}' not read; use YYYY-MM-DD.")
                    x["effective"] = ""
        elif kind == "control":
            x["lo"], x["hi"] = _num(x.get("lo")), _num(x.get("hi"))
            if x["lo"] is None and x["hi"] is None:
                issues.append(f"Row {i}: {x['feature']} has no limits.")
        elif kind == "weights":
            x["kg"] = _num(x["kg"])
            if x["kg"] is None:
                issues.append(f"Row {i}: weight not a number.")
                continue
        out.append(x)
    return {"ok": bool(out), "issues": issues[:30], "rows": out, "message": f"{len(out)} {'row' if len(out) == 1 else 'rows'} read; columns matched: {', '.join(f'{k} ← {h}' for k, h in cols.items())}."}


# ------------------------------------------------------------------ merging into the plant's engineering data

def imports(p: str) -> list[dict]:
    return _rows("SELECT id, kind, filename, sha256, rows, data, summary, uploaded_by, uploaded_at FROM qi_app.eng_import WHERE plant = :p ORDER BY uploaded_at", {"p": scope(p)})


def _split(key: str, default_rev: str = "A") -> tuple[str, str]:
    pn, _, rev = key.partition("/")
    return pn.strip(), (rev.strip() or default_rev)


def overlay(p: str, base: dict | None) -> dict:
    P = copy.deepcopy(base) if base else {"product": p.title(), "parts": {}, "variants": {}, "ecos": [], "drawings": [], "docs": [], "wi": {},
                                           "safety": {}, "capa": {}, "approvals": {}, "volume": 0, "material": []}
    P.setdefault("controls", [])
    P.setdefault("weights", {})
    P.setdefault("imported", [])
    for imp in imports(p):
        try:
            rows = json.loads(imp["data"] or "[]")
        except Exception:
            continue
        P["imported"].append(imp["kind"])
        src = imp["filename"]
        if imp["kind"] == "bom":
            byv: dict = {}
            for r in rows:
                rev = r.get("part_rev") or "A"
                key = f"{r['pn']}/{rev}"
                old = P["parts"].get(key, {})
                P["parts"][key] = {"pn": r["pn"], "rev": rev, "name": r.get("name") or old.get("name") or r["pn"], "station": r.get("station") or old.get("station", ""),
                                   "supplier": r.get("supplier") or old.get("supplier", ""), "cost": r["cost"] if r.get("cost") is not None else old.get("cost", 0),
                                   "qty": r["qty"], "sc": (r.get("sc") or "").upper()[:2] if (r.get("sc") or "").upper()[:2] in ("SC", "CC") else old.get("sc", ""),
                                   "drawing": r.get("drawing") or old.get("drawing", ""), "spec": r.get("spec") or old.get("spec", ""),
                                   "gross_kg": r.get("gross_kg"), "net_kg": r.get("net_kg"), "source": src}
                byv.setdefault(r["variant"], {}).setdefault(r["rev"], []).append(key)
                if str(r.get("released", "")).lower() in ("yes", "y", "released", "true", "1"):
                    byv[r["variant"]]["_rel"] = r["rev"]
            for v, revs in byv.items():
                rel = revs.pop("_rel", None) or max(revs)
                old = P["variants"].get(v)
                if old:   # same variant as the demo data: the file's revisions are added, or replace a revision of the same letter
                    old["revs"].update(revs)
                    old["release"], old["source"] = rel, src
                else:
                    P["variants"][v] = {"name": f"{v} (your BOM)", "release": rel, "revs": revs, "source": src}
        elif imp["kind"] == "eco":
            for r in rows:
                ch = []
                for o, n in [(r["old"], r["new"])]:
                    ok, nk = "/".join(_split(o)), "/".join(_split(n))
                    for k, other in ((ok, nk), (nk, ok)):
                        if k not in P["parts"]:
                            pn, rev = _split(k)
                            tmpl = P["parts"].get(other, {})
                            P["parts"][k] = {**{"name": pn, "station": r.get("station", ""), "supplier": "", "cost": 0, "qty": 1, "sc": "", "drawing": "", "spec": ""},
                                             **{kk: vv for kk, vv in tmpl.items() if kk not in ("pn", "rev", "source")}, "pn": pn, "rev": rev, "source": src}
                    ch.append([ok, nk])
                status = "open" if (r.get("status", "").lower().startswith("open") or not r.get("effective")) else "implemented"
                station = r.get("station") or P["parts"][ch[0][1]].get("station", "")
                e = {"id": r["id"], "title": r.get("title") or f"{ch[0][0]} to {ch[0][1]}", "status": status, "effective": r.get("effective") or None,
                     "station": station, "changes": ch, "variants": {}, "reason": r.get("reason", ""), "risk": r.get("risk", ""),
                     "updated": [s.strip() for s in re.split(r"[;,|]", r.get("updated", "")) if s.strip()],
                     "approvals": {"Design": "Pending", "Quality": "Pending", "Manufacturing": "Pending"}, "source": src}
                P["ecos"] = [x for x in P["ecos"] if x["id"] != e["id"]] + [e]
        elif imp["kind"] == "control":
            P["controls"] += [{**r, "source": src} for r in rows]
        elif imp["kind"] == "weights":
            for r in rows:
                P["weights"].setdefault(r["pn"], []).append({"batch": r.get("batch", ""), "kg": r["kg"], "date": r.get("date", ""), "source": r.get("source") or src})
        elif imp["kind"] == "spec":
            stem = re.sub(r"\.[a-z0-9]+$", "", src, flags=re.I)[:40]
            for i, r in enumerate(rows):
                refs = sorted(set(re.findall(r"\b[A-Z]{2,3}-\d{3,5}\b", r["text"])))
                P["docs"].append({"id": f"{stem}#{i + 1}" if len(rows) > 1 else stem, "type": "Specification", "title": r["title"], "rev": "", "station": "",
                                  "refs": refs, "text": r["text"], "source": src})
    return P


# ------------------------------------------------------------------ endpoints

@router.get("/api/plant/{p}/eng/template/{kind}")
def template(p: str, kind: str):
    _check(p)
    if kind not in TEMPLATES:
        raise HTTPException(404, "unknown kind")
    ext, mime = ("txt", "text/plain") if kind == "spec" else ("csv", "text/csv")
    return Response(TEMPLATES[kind], media_type=mime, headers={"content-disposition": f'attachment; filename="{kind}-template.{ext}"'})


@router.post("/api/plant/{p}/eng/import")
async def do_import(p: str, request: Request, kind: str = Form(...), file: UploadFile = File(...)):
    _check(p)
    if kind not in KINDS:
        raise HTTPException(400, "unknown kind")
    data = await file.read(MAX + 1)
    if len(data) > MAX:
        raise HTTPException(413, "File is over 8 MB.")
    name = (file.filename or f"{kind}.csv")[:120]
    try:
        res = parse(kind, data, name)
    except Exception as e:
        raise HTTPException(400, f"Could not read the file ({type(e).__name__}). Send CSV, Excel, PDF, Word or text.")
    if not res["ok"]:
        return {"ok": False, "issues": res["issues"]}
    ensure()
    iid = uuid.uuid4().hex[:12]
    now = datetime.utcnow().replace(microsecond=0)
    summary = {"message": res.get("message", ""), "issues": res["issues"]}
    write("INSERT INTO qi_app.eng_import VALUES (:i, :p, :k, :f, :h, :n, :d, :s, :u, :t)",
          {"i": iid, "p": scope(p), "k": kind, "f": name, "h": hashlib.sha256(data).hexdigest(), "n": len(res["rows"]), "d": json.dumps(res["rows"]),
           "s": json.dumps(summary), "u": _user(request), "t": now if pg() else now.isoformat()})
    _drop(p)
    return {"ok": True, "id": iid, **summary}


@router.get("/api/plant/{p}/eng/imports")
def list_imports(p: str):
    _check(p)
    out = []
    for r in imports(p):
        s = json.loads(r["summary"] or "{}")
        out.append({"id": r["id"], "kind": r["kind"], "label": KINDS.get(r["kind"], r["kind"]), "filename": r["filename"], "rows": r["rows"], "sha256": r["sha256"],
                    "uploaded_by": r["uploaded_by"], "uploaded_at": str(r["uploaded_at"])[:16].replace("T", " "), **s})
    return {"imports": out, "kinds": KINDS}


@router.delete("/api/plant/{p}/eng/imports/{iid}")
def delete_import(p: str, iid: str):
    _check(p)
    ensure()
    write("DELETE FROM qi_app.eng_import WHERE plant = :p AND id = :i", {"p": scope(p), "i": iid})
    _drop(p)
    return {"ok": True}


def allowances(p: str) -> dict:
    out = copy.deepcopy(ALLOWANCES)
    for r in _rows("SELECT rule, text, stock_mm FROM qi_app.eng_allowance WHERE plant = :p", {"p": scope(p)}):
        out[r["rule"]] = {"text": r["text"], "stock_mm": r["stock_mm"], "plant": True}
    return out


class Allowance(BaseModel):
    rule: str
    text: str
    stock_mm: float | None = None


@router.get("/api/plant/{p}/eng/allowances")
def get_allowances(p: str):
    _check(p)
    return {"allowances": allowances(p)}


@router.post("/api/plant/{p}/eng/allowances")
def set_allowance(p: str, body: Allowance):
    _check(p)
    if not re.match(r"^[a-z0-9_]{2,40}$", body.rule) or (body.stock_mm is not None and not 0 <= body.stock_mm <= 50):
        raise HTTPException(400, "rule: lowercase letters, digits and _; stock 0–50 mm")
    ensure()
    write("DELETE FROM qi_app.eng_allowance WHERE plant = :p AND rule = :r", {"p": scope(p), "r": body.rule})
    write("INSERT INTO qi_app.eng_allowance VALUES (:p, :r, :t, :s)", {"p": scope(p), "r": body.rule, "t": body.text[:200], "s": body.stock_mm})
    return {"allowances": allowances(p)}


# ------------------------------------------------------------------ STL: finished volume and mass

def stl_measure(data: bytes) -> dict:
    tris = []
    if data[:5].lower() == b"solid" and b"facet" in data[:2000]:
        v = [tuple(map(float, m)) for m in re.findall(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", data)]
        tris = [v[i:i + 3] for i in range(0, len(v) - 2, 3)]
    else:
        n = struct.unpack_from("<I", data, 80)[0]
        if 84 + 50 * n > len(data):
            raise ValueError("not an STL file")
        for i in range(n):
            f = struct.unpack_from("<12f", data, 84 + 50 * i)
            tris.append((f[3:6], f[6:9], f[9:12]))
    vol = area = 0.0
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for a, b, c in tris:
        vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
        u = [b[k] - a[k] for k in range(3)]
        w = [c[k] - a[k] for k in range(3)]
        cr = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        area += math.sqrt(sum(x * x for x in cr)) / 2
        for pnt in (a, b, c):
            for k in range(3):
                lo[k], hi[k] = min(lo[k], pnt[k]), max(hi[k], pnt[k])
    return {"triangles": len(tris), "volume_cm3": round(abs(vol) / 1000, 2), "area_cm2": round(area / 100, 1), "box_mm": [round(hi[k] - lo[k], 1) for k in range(3)]}


@router.post("/api/plant/{p}/eng/cad")
async def cad(p: str, file: UploadFile = File(...), density: float = Form(7.85)):
    _check(p)
    data = await file.read(60 * 1024 * 1024 + 1)
    name = (file.filename or "").lower()
    if name.endswith((".step", ".stp")):
        raise HTTPException(400, "STEP needs a CAD kernel that this server does not have yet. Export the part as STL from your CAD system and upload that.")
    try:
        m = stl_measure(data)
    except Exception:
        raise HTTPException(400, "Could not read this file as STL (binary or ASCII, in millimetres).")
    return {**m, "density": density, "mass_kg": round(m["volume_cm3"] * density / 1000, 3),
            "note": "Volume from the STL mesh, in millimetres. Check it against the mass your CAD system reports."}


def suggest_rule(feature: str, gdt: str) -> str | None:
    t = f"{feature} {gdt}".lower()
    if "⏥" in t or "flat" in t:
        return "flat_cast_face"
    if re.search(r"\bh6\b|it6|ground", t):
        return "bore_it6"
    if re.search(r"\bh[78]\b|it7|it8|bore|⌭|cylindric", t):
        return "bore_it7"
    if "profile grade" in t or "gear" in t:
        return "gear_grind"
    if "⌖" in t or "hole" in t or "drill" in t:
        return "drilled"
    if re.search(r"\bra\s*\d", t) or "finish" in t or "face" in t:
        return "ra_cast_face"
    return None


def density_for(material: str) -> float:
    m = (material or "").lower()
    return next((d for k, d in DENSITY.items() if k in m), 7.85)


def proposal(p: str, upload_id: str, P: dict) -> dict:
    rows = _rows("SELECT id, filename, summary FROM qi_app.uploads WHERE plant = :p AND id = :i AND kind = 'drawing'", {"p": scope(p), "i": upload_id})
    if not rows:
        raise HTTPException(404, "drawing upload not found")
    f = (json.loads(rows[0]["summary"] or "{}").get("fields")) or {}
    if not f:
        raise HTTPException(400, "This drawing has not been read yet (the vision model reads it on upload).")
    pn = f.get("part_no") or ""
    bom = next((x for x in P["parts"].values() if x["pn"] == pn and x.get("gross_kg")), None) or next((x for x in P["parts"].values() if x["pn"] == pn), {})
    ws = P.get("weights", {}).get(pn, [])
    feats = []
    for d in f.get("dims") or []:
        rule = suggest_rule(d.get("feature", ""), d.get("gdt", ""))
        if rule:
            feats.append({"feature": d.get("feature", ""), "gdt": d.get("gdt") or (f"{d.get('lo')}–{d.get('hi')} {d.get('unit', '')}" if d.get("lo") is not None else ""), "rule": rule, "qty": None})
    mat = f.get("material") or ""
    return {"pn": pn, "rev": f.get("rev", ""), "drawing": f.get("drawing_no") or rows[0]["filename"], "material": mat, "density": density_for(mat),
            "form": "Sheet" if re.search(r"sheet|crca|\d\.\d+\s*mm\b", mat.lower()) else "Casting", "net_kg": f.get("mass_kg") or bom.get("net_kg"),
            "bom_gross_kg": bom.get("gross_kg"), "price_kg": None, "features": feats, "weights": len(ws),
            "missing": [m for m, ok in (("finished mass (from the drawing, CAD or an STL)", f.get("mass_kg") or bom.get("net_kg")),
                                         ("BOM gross weight (import your BOM with a gross kg column)", bom.get("gross_kg")),
                                         ("actual weights (import goods-receipt weights)", ws)) if not ok]
                       + (["face areas or volumes for each feature (from CAD's measure tool)"] if feats else ["no GD&T features found that need machining stock"])}
