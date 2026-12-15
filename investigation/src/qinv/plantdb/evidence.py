"""Uploads and audit evidence for each plant.

Uploads: warranty claim files (CSV or Excel), failure analysis reports (PDF or text), photos of handwritten
notes, and camera frames. Each upload is kept as it arrived, with a SHA-256 fingerprint, who sent it and when,
and what could be read from it, linked to the plant's batches.

Audit evidence: for ISO 9001:2015 and IATF 16949:2016, each clause an auditor asks about in a field-failure
case is checked against the records in the plant database and the uploads, and marked found, partial or
missing. The evidence pack is a zip of a printable report, the records behind it as CSV, the original
uploads, and a manifest of fingerprints so anyone can check nothing was changed.

All plant data is simulated. Reading handwriting needs a vision model (ANTHROPIC_API_KEY) or a document
OCR service; without one, the note is stored and waits for a person to type its fields.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import html
import io
import json
import os
import re
import zipfile
from collections import Counter
from datetime import datetime

import httpx
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, Response

from . import known, pg, read, schema, scope, template, write

router = APIRouter()
MAX_BYTES = 8 * 1024 * 1024
KINDS = {"warranty": "Warranty claims", "report": "Failure analysis report", "note": "Handwritten note", "frame": "Camera frame", "drawing": "Engineering drawing"}
LOT_RE = {"steel": r"\bC-\d{4}\b", "car": r"\bB-\d{4}\b", "tractor": r"\bT-\d{4}\b", "backhoe": r"\bL-\d{4}\b",
          "fasteners": r"\bL-\d{4}\b", "moulding": r"\bM-\d{4}\b", "tablets": r"\bB-\d{4}\b"}
UNIT = {"steel": "coil", "moulding": "lot", "fasteners": "lot"}
plural = lambda u: u + ("es" if u.endswith("h") else "s")


def _p(p: str) -> str:
    if not known(p):
        raise HTTPException(404, "unknown plant")
    return schema(p)


def _user(request: Request) -> str:
    u = request.session.get("user") if "session" in request.scope else None
    return (u or {}).get("email") or "demo"


def _now():
    n = datetime.utcnow().replace(microsecond=0)
    return n if pg() else n.isoformat()


def ensure_tables() -> None:
    ts = "TIMESTAMP" if pg() else "TEXT"
    write(f"CREATE TABLE IF NOT EXISTS qi_app.uploads (id TEXT, plant TEXT, kind TEXT, filename TEXT, mime TEXT, size INTEGER, sha256 TEXT, "
          f"station TEXT, lot TEXT, uploaded_by TEXT, uploaded_at {ts}, status TEXT, summary TEXT, content TEXT)", {})
    write(f"CREATE TABLE IF NOT EXISTS qi_app.audit_log (plant TEXT, standard TEXT, generated_by TEXT, generated_at {ts}, manifest_sha256 TEXT)", {})


def _known_lots(p: str) -> set[str]:
    return {r["charg"] for r in read(f"SELECT DISTINCT charg FROM {_p(p)}.sap_afpo", limit=5000)[1]}


# ---------- reading what arrived ----------

def _rows_from(data: bytes, name: str) -> list[dict]:
    if name.lower().endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        ws = load_workbook(io.BytesIO(data), read_only=True, data_only=True).active
        it = ws.iter_rows(values_only=True)
        head = [str(h or "").strip() for h in next(it, [])]
        return [dict(zip(head, ["" if v is None else str(v) for v in r])) for r in it if any(v is not None for v in r)][:20000]
    text = data.decode("utf-8-sig", errors="replace")
    dialect = csv.Sniffer().sniff(text[:4000], delimiters=",;\t|") if text.strip() else csv.excel
    return list(csv.DictReader(io.StringIO(text), dialect=dialect))[:20000]


def _col(head: list[str], *words: str) -> str | None:
    for w in words:
        for h in head:
            if w in h.lower().replace("_", " "):
                return h
    return None


def read_warranty(p: str, data: bytes, name: str) -> dict:
    rows = _rows_from(data, name)
    if not rows:
        return {"status": "error", "summary": {"message": "No rows found. Send a CSV or Excel file with a header row."}}
    head = list(rows[0].keys())
    c_lot = _col(head, "batch", "lot", "charg", "vin", "serial", "chassis", "machine")
    c_mode = _col(head, "failure", "defect", "symptom", "complaint", "issue", "fault")
    c_ntf = _col(head, "ntf", "no trouble", "result", "analysis")
    c_date = _col(head, "date", "reported", "claim")
    c_cost = _col(head, "cost", "amount", "value")
    known = _known_lots(p)
    pat = re.compile(LOT_RE.get(template(p), r"\b[A-Z]-\d{4}\b"))
    lots, modes, ntf, cost = Counter(), Counter(), 0, 0.0
    for r in rows:
        found = pat.findall(" ".join(str(v) for v in r.values())) if not c_lot else (pat.findall(str(r.get(c_lot, ""))) or [str(r.get(c_lot, "")).strip()])
        for lot in found:
            if lot:
                lots[lot] += 1
        if c_mode and r.get(c_mode):
            modes[str(r[c_mode]).strip()[:60]] += 1
        if c_ntf and re.search(r"\bntf\b|no trouble|no fault found|nff", str(r.get(c_ntf, "")), re.I):
            ntf += 1
        if c_cost:
            try:
                cost += float(re.sub(r"[^\d.\-]", "", str(r.get(c_cost, ""))) or 0)
            except ValueError:
                pass
    matched = sorted(l for l in lots if l in known)
    return {"status": "read", "summary": {
        "rows": len(rows), "columns": {"lot": c_lot, "failure mode": c_mode, "analysis / NTF": c_ntf, "date": c_date, "cost": c_cost},
        "lots_matched": len(matched), "lots_unknown": len([l for l in lots if l not in known]), "top_lots": [[l, n] for l, n in lots.most_common(8) if l in known],
        "failure_modes": [[m, n] for m, n in modes.most_common(6)], "ntf": ntf, "ntf_rate": round(ntf / len(rows), 3) if rows else 0, "cost_total": round(cost, 2),
        "message": f"{len(rows)} claims read; {len(matched)} batches matched to this plant's records; {ntf} marked no trouble found."}}


IMAGE = ("image/jpeg", "image/png", "image/webp", "image/gif")

# What the vision model is asked to pull out of each kind of upload. Every answer is JSON with a confidence.
PROMPTS = {
    "report": ("This is a quality document from a manufacturing plant: a CAPA, 8D, failure analysis, lab or teardown report. It may be a photo, "
               "a scan or handwritten. Read it and reply with JSON only: "
               '{"doc_type":"","number":"","date":"","customer":"","part":"","batches":[],"d1_team":"","d2_problem":"","d3_containment":"",'
               '"d4_root_cause":"","d5_corrective_action":"","d6_verification":"","d7_prevention":"","d8_closure":"","owner":"","status":"",'
               '"signatures":[],"confidence":0.0,"unreadable":[]}. Copy text as written, shortened only if very long; leave a field empty if it is not '
               "on the document; list batch, lot, VIN or serial numbers in batches; list words you could not read in unreadable."),
    "note": ("This is a photo of a handwritten shop-floor note from a manufacturing plant (shift log, rework tag or check sheet). Reply with JSON only: "
             '{"date":"","shift":"","station":"","batch":"","observation":"","action":"","readings":[],"signed_by":"","confidence":0.0,"unreadable":[]}. '
             "Copy text as written; put numbers with units in readings; leave a field empty if it is not on the note."),
    "warranty": ("This is a photo or scan of warranty claim forms or a claims list. Reply with JSON only: "
                 '{"claims":[{"claim_no":"","batch":"","date":"","failure_mode":"","analysis_result":"","cost":""}],"confidence":0.0,"unreadable":[]}. '
                 "One entry per claim; analysis_result is NTF when the part was found with no trouble."),
    "frame": ("This is a frame from a production-line camera. Describe only what is visible. Reply with JSON only: "
              '{"part":"","defect_visible":false,"defect_type":"","location_on_part":"","severity":"","confidence":0.0,"notes":""}. '
              "If no defect is visible, set defect_visible false. Do not guess beyond the picture."),
    "drawing": ("This is an engineering drawing (PDF, scan or photo). Read the title block and every dimension with a tolerance. Reply with JSON only: "
                '{"drawing_no":"","part_no":"","rev":"","title":"","material":"","scale":"","drawn_by":"","checked_by":"","approved_by":"","date":"",'
                '"dims":[{"feature":"","nominal":null,"lo":null,"hi":null,"unit":"","sc":"","gdt":""}],"mass_kg":null,"notes":[],"confidence":0.0,"unreadable":[]}. '
                "Give lo and hi as the limits (nominal plus and minus the tolerance); leave them null when no tolerance is shown. sc is CC or SC when the "
                "dimension carries a critical or significant characteristic symbol; gdt is the feature control frame as written (for example '⏥ 0.04 | A'), or a fit such as H7, or a surface finish such as Ra 3.2; mass_kg is the finished mass if the drawing states it. Leave a title-block field empty when the box is blank."),
}


def _vision_ready() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


async def ask_vision(kind: str, data: bytes, mime: str) -> dict:
    """Send an image or a PDF to the vision model with the prompt for this kind; return the JSON it gives back."""
    key = os.environ["ANTHROPIC_API_KEY"]
    block = ({"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": base64.b64encode(data).decode()}} if mime == "application/pdf"
             else {"type": "image", "source": {"type": "base64", "media_type": mime, "data": base64.b64encode(data).decode()}})
    body = {"model": os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5"), "max_tokens": 1500,
            "messages": [{"role": "user", "content": [block, {"type": "text", "text": PROMPTS[kind]}]}]}
    async with httpx.AsyncClient() as c:
        r = await c.post("https://api.anthropic.com/v1/messages", json=body, timeout=90,
                         headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
        r.raise_for_status()
        out = "".join(b.get("text", "") for b in r.json().get("content", []))
    return json.loads(out[out.find("{"): out.rfind("}") + 1])


def _no_vision(kind: str) -> dict:
    what = {"report": "the document", "note": "the handwriting", "warranty": "the claim forms", "frame": "the frame", "drawing": "the drawing"}[kind]
    return {"status": "needs_review", "summary": {"message": f"Stored as received. Reading {what} from an image needs the vision model, which is not connected here; "
                                                             "a person reviews it, or it is read once a model key or OCR service is added.", "via": "none"}}


def _lots_in(p: str, values) -> tuple[list[str], int]:
    pat = re.compile(LOT_RE.get(template(p), r"\b[A-Z]-\d{4}\b"))
    found = sorted({m for v in values for m in pat.findall(str(v))})
    known = _known_lots(p)
    return found, len([l for l in found if l in known])


def _from_vision(p: str, kind: str, f: dict) -> dict:
    conf = float(f.get("confidence") or 0)
    status = "read" if conf >= 0.8 else "needs_review"
    review = "" if conf >= 0.8 else " A person should confirm it."
    if kind == "report":
        lots, matched = _lots_in(p, f.get("batches", []) + [f.get("d2_problem", ""), f.get("d3_containment", "")])
        d = {k.split("_", 1)[1]: f.get(k, "") for k in ("d2_problem", "d3_containment", "d4_root_cause", "d5_corrective_action", "d7_prevention") if f.get(k)}
        d = {("root_cause" if k == "root_cause" else k): v for k, v in d.items()}
        return {"status": status, "summary": {"via": "vision", "fields": f, "lots": lots, "lots_matched": matched, "eight_d": d,
                "message": f"{f.get('doc_type') or 'Document'} {f.get('number') or ''} read from the image, confidence {conf:.0%}; {len(lots)} batch ids, {matched} matched. "
                           + (f"Root cause: {str(f.get('d4_root_cause'))[:120]}" if f.get("d4_root_cause") else "No root cause on the document.") + review}}
    if kind == "warranty":
        claims = f.get("claims") or []
        lots, matched = _lots_in(p, [c.get("batch", "") for c in claims])
        ntf = sum(1 for c in claims if re.search(r"ntf|no trouble|no fault", str(c.get("analysis_result", "")), re.I))
        return {"status": status, "summary": {"via": "vision", "rows": len(claims), "lots_matched": matched, "ntf": ntf, "claims": claims[:50],
                "failure_modes": [[m, n] for m, n in Counter(str(c.get("failure_mode", ""))[:60] for c in claims if c.get("failure_mode")).most_common(6)],
                "message": f"{len(claims)} claims read from the image, confidence {conf:.0%}; {matched} batches matched; {ntf} no trouble found.{review}"}}
    if kind == "drawing":
        return {"status": status, "summary": {"via": "vision", "fields": f,
                "message": f"Drawing {f.get('drawing_no') or ''} rev {f.get('rev') or '?'} read, {len(f.get('dims') or [])} dimensions, confidence {conf:.0%}.{review}"}}
    if kind == "frame":
        seen = "Defect visible: " + (f.get("defect_type") or "unspecified") + (f" at {f['location_on_part']}" if f.get("location_on_part") else "") if f.get("defect_visible") else "No defect visible"
        return {"status": "needs_review" if f.get("defect_visible") else status, "summary": {"via": "vision", "fields": f,
                "message": f"{seen} (model's reading, confidence {conf:.0%}). A defect call is always confirmed by a person."}}
    lots, matched = _lots_in(p, [f.get("batch", ""), f.get("observation", "")])
    return {"status": status, "summary": {"via": "vision", "fields": f, "lots": lots, "lots_matched": matched, "message": f"Note read from the photo, confidence {conf:.0%}.{review}"}}


async def read_any(p: str, kind: str, data: bytes, name: str, mime: str) -> dict:
    """Route an upload: text files and text PDFs are read directly; images and scanned PDFs go to the vision model."""
    lower = name.lower()
    is_pdf = lower.endswith(".pdf") or mime == "application/pdf"
    is_img = mime in IMAGE
    if kind == "warranty" and not (is_img or is_pdf):
        return read_warranty(p, data, name)
    text = ""
    if is_pdf:
        try:
            from pypdf import PdfReader
            text = "\n".join((pg_.extract_text() or "") for pg_ in PdfReader(io.BytesIO(data)).pages[:30])
        except Exception:
            text = ""
    elif not is_img:
        text = data.decode("utf-8", errors="replace")
    if kind == "report" and len(text.strip()) >= 40:
        res = read_text_report(p, text)
        if _vision_ready() and is_pdf:   # a text PDF can still hold tables, stamps and signatures the text layer loses
            try:
                v = _from_vision(p, kind, await ask_vision(kind, data, "application/pdf"))
                v["summary"]["text_chars"] = len(text)
                return v
            except Exception:
                pass
        return res
    if not (is_img or is_pdf):
        return {"status": "error", "summary": {"message": "This file type cannot be read. Send a PDF, a photo, CSV, Excel or text."}}
    if not _vision_ready():
        return _no_vision(kind)
    try:
        return _from_vision(p, kind, await ask_vision(kind, data, "application/pdf" if is_pdf else mime))
    except Exception as e:
        return {"status": "needs_review", "summary": {"via": "vision", "message": f"The vision model could not read it ({type(e).__name__}); a person reviews it."}}


def read_text_report(p: str, text: str) -> dict:
    lots = sorted(set(re.findall(LOT_RE.get(template(p), r"\b[A-Z]-\d{4}\b"), text)))
    known = _known_lots(p)

    def after(label: str) -> str:
        m = re.search(label + r"[^\n:]*[:\-]?\s*(.{10,400}?)(?:\n\s*\n|\n[A-Z0-9][^\n]{0,40}:|$)", text, re.I | re.S)
        return re.sub(r"\s+", " ", m.group(1)).strip()[:300] if m else ""
    d = {k: after(v) for k, v in {"problem": r"(?:D2|problem description|problem)", "containment": r"(?:D3|containment)",
                                    "root_cause": r"(?:D4|root cause)", "corrective_action": r"(?:D5|D6|corrective action)", "prevent": r"(?:D7|prevent)"}.items()}
    return {"status": "read", "summary": {"via": "text", "chars": len(text), "lots": lots[:20], "lots_matched": len([l for l in lots if l in known]), "eight_d": {k: v for k, v in d.items() if v},
                                          "message": f"{len(text):,} characters read; {len(lots)} batch ids found; " + (f"root cause: {d['root_cause'][:120]}" if d["root_cause"] else "no root cause section found.")}}


@router.post("/api/plant/{p}/uploads")
async def upload(p: str, request: Request, kind: str = Form(...), file: UploadFile = File(...), station: str = Form(""), lot: str = Form("")):
    _p(p)
    if kind not in KINDS:
        raise HTTPException(400, "unknown kind")
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File is over 8 MB")
    if not data:
        raise HTTPException(400, "Empty file")
    name = os.path.basename(file.filename or "upload")[:120]
    mime = file.content_type or "application/octet-stream"
    if name.lower().endswith(".pdf"):
        mime = "application/pdf"
    if kind in ("note", "frame") and mime not in IMAGE + ("application/pdf",):
        raise HTTPException(400, "Send a photo (JPEG, PNG or WebP) or a PDF scan")
    res = await read_any(p, kind, data, name, mime)
    if kind == "frame" and (station or lot):
        res["summary"]["message"] = res["summary"].get("message", "") + f" Linked to {station or 'no station'}{', batch ' + lot if lot else ''}."
    ensure_tables()
    sha = hashlib.sha256(data).hexdigest()
    uid = f"UP-{datetime.utcnow():%y%m%d%H%M%S}-{sha[:6]}"
    write("INSERT INTO qi_app.uploads VALUES (:i, :p, :k, :f, :m, :s, :h, :st, :l, :u, :t, :status, :sum, :c)",
          {"i": uid, "p": scope(p), "k": kind, "f": name, "m": mime, "s": len(data), "h": sha, "st": station[:40], "l": lot[:20], "u": _user(request), "t": _now(),
           "status": res["status"], "sum": json.dumps(res["summary"], ensure_ascii=False), "c": base64.b64encode(data).decode()})
    return {"id": uid, "sha256": sha, "kind": kind, "filename": name, "size": len(data), **res}


def _uploads(p: str) -> list[dict]:
    try:
        rows = read("SELECT id, kind, filename, mime, size, sha256, station, lot, uploaded_by, uploaded_at, status, summary FROM qi_app.uploads WHERE plant = :p ORDER BY uploaded_at DESC", {"p": scope(p)}, limit=200)[1]
    except Exception:
        return []
    for r in rows:
        r["summary"] = json.loads(r["summary"] or "{}")
    return rows


@router.get("/api/plant/{p}/uploads")
def list_uploads(p: str):
    _p(p)
    return {"uploads": _uploads(p), "vision": _vision_ready()}


@router.get("/api/plant/{p}/uploads/{uid}/file")
def upload_file(p: str, uid: str):
    rows = read("SELECT filename, mime, content FROM qi_app.uploads WHERE plant = :p AND id = :i", {"p": scope(p), "i": uid})[1]
    if not rows:
        raise HTTPException(404, "not found")
    r = rows[0]
    return Response(base64.b64decode(r["content"]), media_type=r["mime"], headers={"Content-Disposition": f'inline; filename="{r["filename"]}"'})


@router.get("/api/plant/{p}/samples/warranty")
def sample_warranty(p: str):
    """A warranty export to try the upload with: claims on this plant's shipped batches, some marked no trouble found."""
    s = _p(p)
    q = read(f"SELECT charg, kunnr, erdat, qmtxt FROM {s}.sap_qmel", limit=5)[1]
    shipped = read(f"SELECT charg, kunnr, wadat FROM {s}.sap_likp ORDER BY wadat DESC", limit=40)[1]
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["claim_no", "batch", "dealer", "claim_date", "failure_mode", "analysis_result", "cost_inr"])
    n = 1
    for c in q:
        for _ in range(3):
            w.writerow([f"WC-{9000 + n}", c["charg"], c["kunnr"], str(c["erdat"])[:10], c["qmtxt"][:60], "Confirmed", 18500]); n += 1
    modes = ["Paint chip", "Electrical fault", "Noise", "Leak", "Loose trim"]
    for i, r in enumerate(shipped[:24]):
        w.writerow([f"WC-{9000 + n}", r["charg"], r["kunnr"], str(r["wadat"])[:10], modes[i % 5], "NTF" if i % 4 == 0 else "Confirmed", 2500 + 500 * (i % 5)]); n += 1
    return Response(out.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{p}-warranty-sample.csv"'})


@router.get("/api/plant/{p}/samples/report")
def sample_report(p: str):
    s = _p(p)
    c = read(f"SELECT charg, kunnr, qmtxt FROM {s}.sap_qmel", limit=1)[1]
    lot = c[0]["charg"] if c else ""
    text = (f"8D report (sample, simulated plant)\n\nD2 Problem description: {c[0]['qmtxt'] if c else ''}\n\n"
            f"D3 Containment: Batches around {lot} held in the yard; dealers asked to stop deliveries.\n\n"
            f"D4 Root cause: to be confirmed. Night-shift records for {lot} to be reviewed against the control plan.\n\n"
            "D5 Corrective action: pending root cause.\n\nD7 Prevent recurrence: pending.\n")
    return Response(text, media_type="text/plain", headers={"Content-Disposition": f'attachment; filename="{p}-8D-sample.txt"'})


# ---------- audit evidence ----------

def _rows(sql: str, params: dict | None = None, limit: int = 500) -> list[dict]:
    try:
        return read(sql, params, limit)[1]
    except Exception:  # a table this plant has no rows for is not created
        return []


def _facts(p: str) -> dict:
    s = _p(p)
    unit = UNIT.get(template(p), "batch")
    tags = _rows(f"SELECT tag_path, station, unit, description, lo, hi FROM {s}.ign_tags", limit=200)
    breaches = _rows(f"""SELECT h.lot, h.ts, h.tag_path, h.value, t.lo, t.hi, t.unit FROM {s}.ign_history h JOIN {s}.ign_tags t ON t.tag_path = h.tag_path
                        WHERE (t.lo IS NOT NULL AND h.value < t.lo) OR (t.hi IS NOT NULL AND h.value > t.hi) ORDER BY h.ts""", limit=500)
    main = Counter(b["tag_path"] for b in breaches).most_common(1)
    main_tag = main[0][0] if main else None
    bad_lots = sorted({b["lot"] for b in breaches if b["tag_path"] == main_tag})
    stations = {r["station"]: r["name"] for r in _rows(f"SELECT station, name FROM {s}.stations")}
    tag_station = next((t["station"] for t in tags if t["tag_path"] == main_tag), None)
    complaints = _rows(f"SELECT qmnum, charg, kunnr, erdat, qmtxt FROM {s}.sap_qmel", limit=50)
    alarms = _rows(f"SELECT source, event, active_ts, clear_ts FROM {s}.ign_alarms", limit=50)
    shipped = _rows(f"SELECT charg, kunnr, wadat FROM {s}.sap_likp", limit=5000) if bad_lots else []
    ship_map = {r["charg"]: r for r in shipped}
    clot = complaints[0]["charg"] if complaints else None
    genealogy = _rows(f"SELECT p.station, st.name, p.ts FROM {s}.mes_passes p JOIN {s}.stations st ON st.station = p.station WHERE p.lot = :l ORDER BY p.ts", {"l": clot}) if clot else []
    tag_for_lot = _rows(f"SELECT h.tag_path, h.value, t.unit, t.lo, t.hi FROM {s}.ign_history h JOIN {s}.ign_tags t ON t.tag_path = h.tag_path WHERE h.lot = :l", {"l": clot}) if clot else []
    labs = _rows(f"SELECT test, value, unit, ts FROM {s}.lab_results WHERE lot = :l", {"l": clot}) if clot else []
    try:
        problems = _rows("SELECT number, kind, short_description, lot, created_by, created_at, mode FROM qi_app.sn_records WHERE plant = :p ORDER BY created_at", {"p": scope(p)})
    except Exception:
        problems = []
    oee = _rows(f"SELECT ROUND(CAST(AVG(oee) AS NUMERIC), 3) AS oee, COUNT(*) AS shifts FROM {s}.oee_shift")[0] if pg() else _rows(f"SELECT ROUND(AVG(oee), 3) AS oee, COUNT(*) AS shifts FROM {s}.oee_shift")[0]
    first = _rows(f"SELECT MIN(gstrp) AS first, MAX(gstrp) AS last, COUNT(*) AS n FROM {s}.sap_afpo")[0]
    ups = _uploads(p)
    return {"unit": unit, "tags": tags, "breaches": breaches, "main_tag": main_tag, "bad_lots": bad_lots, "stations": stations, "tag_station": tag_station,
            "complaints": complaints, "alarms": alarms, "ship_map": ship_map, "clot": clot, "genealogy": genealogy, "tag_for_lot": tag_for_lot, "labs": labs,
            "problems": problems, "oee": oee, "first": first, "uploads": ups}


def _eight_d(f: dict) -> list[dict]:
    tag = (f["main_tag"] or "").rsplit("/", 1)[-1]
    st = f["stations"].get(f["tag_station"], f["tag_station"] or "")
    shipped = [l for l in f["bad_lots"] if l in f["ship_map"]]
    held = [l for l in f["bad_lots"] if l not in f["ship_map"]]
    al = f["alarms"][0] if f["alarms"] else None
    c = f["complaints"][0] if f["complaints"] else None
    reps = sorted((u for u in f["uploads"] if u["kind"] == "report" and u["summary"].get("eight_d", {}).get("root_cause")),
                  key=lambda u: (u["summary"].get("via") == "vision", str(u["uploaded_at"])), reverse=True)
    rep = reps[0] if reps else None
    prb = f["problems"][-1] if f["problems"] else None
    return [
        {"d": "D1 Team", "text": "Quality engineer (lead), process engineer for " + st + ", maintenance, production supervisor, customer quality.", "src": "To be named by the plant"},
        {"d": "D2 Problem", "text": (f"{c['kunnr']}: {c['qmtxt']} (notification {c['qmnum']}, {c['erdat']})." if c else "No customer complaint on record."), "src": "SAP QM notification (sap_qmel)"},
        {"d": "D3 Containment", "text": (f"{len(f['bad_lots'])} {plural(f['unit'])} share the cause. {len(held)} still in the plant: hold them. {len(shipped)} shipped: " + ", ".join(sorted({f['ship_map'][l]['kunnr'] for l in shipped})) + "." if f["bad_lots"] else "No suspect batches found."), "src": "Ignition tag history, SAP deliveries (sap_likp)"},
        {"d": "D4 Root cause", "text": (f"{tag} at {st} was outside its control-plan limit on {', '.join(f['bad_lots'])}" + (f", during the alarm “{al['event']}” on {al['source']} from {al['active_ts']} to {al['clear_ts']}" if al else "") + "."
                                        + (f" Report {rep['filename']} states: {rep['summary']['eight_d']['root_cause'][:160]}" if rep else "")), "src": "Ignition tag history and alarm journal" + (", uploaded report" if rep else "")},
        {"d": "D5 Corrective action", "text": "Proposed: stop the machine on the alarm, check night production against the rule, alarm on the tag before it leaves its limit.", "src": "Proposed by the investigation; needs engineer approval"},
        {"d": "D6 Implement and verify", "text": (f"ServiceNow {prb['kind']} {prb['number']} raised by {prb['created_by']} on {prb['created_at']}." if prb else "Not raised yet: raise the ServiceNow problem from the CAPA view."), "src": "ServiceNow (qi_app.sn_records)"},
        {"d": "D7 Prevent recurrence", "text": "Update the PFMEA occurrence and detection for this failure mode; add the tag alarm to the control plan; extend the sample check to night shift.", "src": "PFMEA and control plan"},
        {"d": "D8 Close", "text": "Open until the effectiveness check (30 days of records inside the limit) is signed by the quality head.", "src": "Pending sign-off"},
    ]


def _clauses(p: str, std: str, f: dict) -> list[dict]:
    U = f["uploads"]
    by = Counter(u["kind"] for u in U)
    warranty = [u for u in U if u["kind"] == "warranty" and u["status"] == "read"]
    ntf = sum(u["summary"].get("ntf", 0) for u in warranty)
    reports = [u for u in U if u["kind"] == "report"]
    notes = [u for u in U if u["kind"] == "note"]
    clot, unit = f["clot"], f["unit"]
    gen = f"{len(f['genealogy'])} station passes for {unit} {clot}, from {f['genealogy'][0]['name']} to {f['genealogy'][-1]['name']}" if f["genealogy"] else ""
    common = {
        "trace": {"status": "found" if f["genealogy"] else "missing", "evidence": gen or "No genealogy for the complaint batch.", "src": "MES passes, SAP orders and deliveries"},
        "nc": {"status": "found" if f["bad_lots"] else "partial", "evidence": f"{len(f['bad_lots'])} {plural(unit)} identified from the tag history; {len([l for l in f['bad_lots'] if l not in f['ship_map']])} still in the plant to hold." if f["bad_lots"] else "No out-of-limit batches found.", "src": "Ignition tag history, SAP deliveries"},
        "ca": {"status": "found" if f["problems"] else "partial", "evidence": (f"8D drafted from records; ServiceNow {f['problems'][-1]['number']} raised." if f["problems"] else "8D drafted from records; corrective action not yet raised in ServiceNow."), "src": "8D below, ServiceNow"},
        "docs": {"status": "found", "evidence": f"Every record set and upload carries a SHA-256 fingerprint in the evidence pack manifest; {len(U)} uploads kept as received.", "src": "Evidence pack manifest"},
    }
    if std == "iso9001":
        return [
            {"clause": "7.5 Documented information", "ask": "Are records controlled, identified and protected?", **common["docs"]},
            {"clause": "8.5.2 Identification and traceability", "ask": "Can you trace the failed output back through the process?", **common["trace"]},
            {"clause": "8.7 Control of nonconforming outputs", "ask": "What did you do with the suspect outputs?", **common["nc"]},
            {"clause": "9.1.3 Analysis and evaluation", "ask": "Do you analyse monitoring data?", "status": "found", "evidence": f"{len(f['breaches'])} out-of-limit readings found across {len(f['tags'])} monitored tags; average OEE {float(f['oee']['oee'] or 0):.1%} over {f['oee']['shifts']} station shifts.", "src": "Ignition tags, OEE per shift"},
            {"clause": "9.2 Internal audit", "ask": "Show the evidence behind the audit finding.", "status": "found", "evidence": "This pack: clause checks, records as CSV, originals and fingerprints. Each pack generated is logged.", "src": "qi_app.audit_log"},
            {"clause": "9.3 Management review", "ask": "Are quality trends and actions reviewed?", "status": "partial", "evidence": f"Inputs ready: complaints {len(f['complaints'])}, open problems {len(f['problems'])}, OEE {float(f['oee']['oee'] or 0):.1%}. The review meeting record is the plant's.", "src": "Twin dashboards"},
            {"clause": "10.2 Nonconformity and corrective action", "ask": "Cause, action and effectiveness?", **common["ca"]},
        ]
    return [
        {"clause": "7.5.3.2.1 Record retention", "ask": "How long are records kept, and where?", "status": "partial", "evidence": f"Records from {str(f['first']['first'])[:10]} to {str(f['first']['last'])[:10]} ({f['first']['n']} orders) kept; set the retention per customer's requirements (often the life of the part plus one year).", "src": "Plant database"},
        {"clause": "8.5.2.1 Traceability", "ask": "Trace from the failed part back to its process data.", **common["trace"]},
        {"clause": "8.7 Control of nonconforming product", "ask": "Suspect product identified and held?", **common["nc"]},
        {"clause": "9.1.1.1 Monitoring of manufacturing processes", "ask": "Are process parameters monitored against the control plan?", "status": "found", "evidence": f"{len(f['tags'])} control-plan tags read from Ignition with their limits; {len(f['breaches'])} readings outside a limit.", "src": "Ignition tags and history"},
        {"clause": "10.2.3 Problem solving", "ask": "Structured problem solving with root cause?", "status": "found", "evidence": "8D drafted from the records (below), each step citing its source.", "src": "8D below"},
        {"clause": "10.2.4 Error-proofing", "ask": "Is the cause error-proofed, and the device tested?", "status": "partial", "evidence": "Proposed: interlock the machine on the alarm. Verification of the device is pending.", "src": "Corrective action"},
        {"clause": "10.2.5 Warranty management, including NTF", "ask": "Do you analyse warranty parts, including no-trouble-found?",
         "status": "found" if warranty else "missing",
         "evidence": (f"{len(warranty)} warranty file(s) read: {sum(u['summary'].get('rows', 0) for u in warranty)} claims, {ntf} no trouble found, {sum(u['summary'].get('lots_matched', 0) for u in warranty)} batch matches." if warranty else "No warranty claims uploaded. Upload the customer's warranty export."), "src": "Uploads"},
        {"clause": "10.2.6 Customer complaints and field failure analysis", "ask": "Complaints and returned parts analysed, problem solving started?",
         "status": "found" if f["complaints"] and (reports or f["problems"]) else "partial",
         "evidence": f"{len(f['complaints'])} complaint(s) in SAP QM; {len(reports)} failure analysis report(s) and {len(notes)} handwritten note(s) uploaded; " + ("problem solving started in ServiceNow." if f["problems"] else "problem not yet raised."), "src": "SAP QM, uploads, ServiceNow"},
        {"clause": "10.2 Corrective action", "ask": "Cause, action and effectiveness?", **common["ca"]},
    ]


@router.get("/api/plant/{p}/audit")
def audit(p: str, std: str = "iatf"):
    if std not in ("iatf", "iso9001"):
        raise HTTPException(400, "std is iatf or iso9001")
    f = _facts(p)
    cl = _clauses(p, std, f)
    return {"plant": p, "standard": "IATF 16949:2016" if std == "iatf" else "ISO 9001:2015", "clauses": cl, "eight_d": _eight_d(f),
            "counts": dict(Counter(c["status"] for c in cl)), "complaint_batch": f["clot"], "suspect": f["bad_lots"]}


def _csv(rows: list[dict]) -> bytes:
    if not rows:
        return b""
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows:
        w.writerow({k: ("" if v is None else v) for k, v in r.items()})
    return out.getvalue().encode()


def _report_html(p: str, a: dict, manifest: dict) -> str:
    e = html.escape
    chip = {"found": ("Evidence found", "#166534", "#dcfce7"), "partial": ("Partial", "#92400e", "#fef3c7"), "missing": ("Missing", "#991b1b", "#fee2e2")}
    rows = "".join(f"<tr><td><b>{e(c['clause'])}</b><div class=ask>{e(c['ask'])}</div></td><td><span class=chip style='color:{chip[c['status']][1]};background:{chip[c['status']][2]}'>{chip[c['status']][0]}</span></td>"
                   f"<td>{e(c['evidence'])}<div class=src>Source: {e(c['src'])}</div></td></tr>" for c in a["clauses"])
    d8 = "".join(f"<tr><td><b>{e(d['d'])}</b></td><td>{e(d['text'])}<div class=src>Source: {e(d['src'])}</div></td></tr>" for d in a["eight_d"])
    files = "".join(f"<tr><td>{e(k)}</td><td class=mono>{e(v)}</td></tr>" for k, v in manifest["files"].items())
    return f"""<!doctype html><html lang=en><head><meta charset=utf-8><title>Audit evidence · {e(a['standard'])} · {e(p)}</title><style>
body{{font:14px/1.5 "IBM Plex Sans",system-ui,sans-serif;color:#14181d;max-width:1000px;margin:32px auto;padding:0 24px}}h1{{font-size:24px;margin:0}}h2{{font-size:17px;margin:28px 0 8px}}
.meta{{color:#4a525c;margin:6px 0 18px}}table{{width:100%;border-collapse:collapse}}td,th{{border-top:1px solid #d9dde2;padding:9px 8px;vertical-align:top;text-align:left}}th{{font-size:12px;color:#6b737d}}
.chip{{font-size:12px;font-weight:600;padding:2px 9px;border-radius:999px;white-space:nowrap}}.ask{{color:#6b737d;font-size:12.5px}}.src{{color:#6b737d;font-size:12px;margin-top:3px}}.mono{{font:11.5px ui-monospace,monospace;word-break:break-all}}
.note{{background:#f4f6f8;border-radius:8px;padding:10px 12px;color:#4a525c;font-size:13px}}@media print{{body{{margin:0}}}}</style></head><body>
<h1>Audit evidence: {e(a['standard'])}</h1><div class=meta>Plant: {e(p)} (simulated) · Complaint batch {e(a['complaint_batch'] or '–')} · Generated {e(manifest['generated_at'])} UTC by {e(manifest['generated_by'])}</div>
<p class=note>Every statement cites the record it rests on. The records are in this pack as CSV, the uploads as received, and every file's SHA-256 is listed below so an auditor can check nothing was changed. All plant data is simulated.</p>
<h2>Clause by clause</h2><table><tr><th style=width:30%>Clause</th><th style=width:13%>Status</th><th>Evidence</th></tr>{rows}</table>
<h2>8D from the records</h2><table>{d8}</table>
<h2>Files and fingerprints (SHA-256)</h2><table>{files}</table></body></html>"""


@router.get("/api/plant/{p}/audit/report", response_class=HTMLResponse)
def audit_report(p: str, request: Request, std: str = "iatf"):
    a = audit(p, std)
    return _report_html(p, a, {"generated_at": datetime.utcnow().isoformat(timespec="seconds"), "generated_by": _user(request), "files": {"(open the evidence pack for file fingerprints)": ""}})


@router.get("/api/plant/{p}/audit/pack")
def audit_pack(p: str, request: Request, std: str = "iatf"):
    a = audit(p, std)
    f = _facts(p)
    s = _p(p)
    files: dict[str, bytes] = {
        "records/complaints_sap_qmel.csv": _csv(f["complaints"]),
        "records/out_of_limit_readings.csv": _csv(f["breaches"]),
        "records/alarms.csv": _csv(f["alarms"]),
        "records/complaint_batch_genealogy.csv": _csv(f["genealogy"]),
        "records/complaint_batch_tags.csv": _csv(f["tag_for_lot"]),
        "records/complaint_batch_lab.csv": _csv(f["labs"]),
        "records/suspect_batch_deliveries.csv": _csv([f["ship_map"][l] for l in f["bad_lots"] if l in f["ship_map"]]),
        "records/control_plan_tags.csv": _csv(f["tags"]),
        "records/servicenow_records.csv": _csv(f["problems"]),
        "records/uploads_register.csv": _csv([{k: (json.dumps(v, ensure_ascii=False) if isinstance(v, dict) else v) for k, v in u.items()} for u in f["uploads"]]),
        "audit.json": json.dumps(a, ensure_ascii=False, indent=1, default=str).encode(),
    }
    for u in f["uploads"][:40]:
        raw = read("SELECT content FROM qi_app.uploads WHERE id = :i AND plant = :p", {"i": u["id"], "p": scope(p)})[1]
        if raw:
            files[f"uploads/{u['id']}_{re.sub(r'[^A-Za-z0-9._-]', '_', u['filename'])}"] = base64.b64decode(raw[0]["content"])
    files = {k: v for k, v in files.items() if v}
    manifest = {"plant": p, "standard": a["standard"], "generated_at": datetime.utcnow().isoformat(timespec="seconds"), "generated_by": _user(request),
                "files": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}, "note": "All plant data is simulated."}
    report = _report_html(p, a, manifest).encode()
    files["report.html"] = report
    manifest["files"]["report.html"] = hashlib.sha256(report).hexdigest()
    mbytes = json.dumps(manifest, indent=1).encode()
    files["manifest.json"] = mbytes
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in files.items():
            z.writestr(k, v)
    try:
        ensure_tables()
        write("INSERT INTO qi_app.audit_log VALUES (:p, :s, :u, :t, :h)", {"p": scope(p), "s": std, "u": _user(request), "t": _now(), "h": hashlib.sha256(mbytes).hexdigest()})
    except Exception:
        pass
    name = f"{p}-{std}-evidence-{datetime.utcnow():%Y%m%d-%H%M}.zip"
    return Response(buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}"'})
