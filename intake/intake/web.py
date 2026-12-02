"""The review page: where a person compares what was read with the file it came from.

Runs at the plant, on the machine that holds the records. It listens on this machine only and has no login in this
slice; the name given at start-up is written next to every correction, confirmation and approval.

Every change is sent by the page itself (htmx). A request that does not come from the page is refused, so another
web site open in the same browser cannot approve a release behind the reviewer's back.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup, escape

from . import pipeline
from .extract import field_kinds
from .link import label
from .records import REVIEW_BELOW, TYPES
from .store import Store

HERE = Path(__file__).parent
NAMES = {"incoming_inspection": "Incoming inspection", "supplier_car": "Supplier corrective action request", "nonconformance": "Nonconformance report",
         "defect_log": "Reject record", "warranty_return": "Complaint or warranty return", "eight_d": "8D report"}
FAMILIES = {"supplier": "Supplier", "in_process": "In process", "warranty": "Customer"}
STATUS = {"needs_review": ("hold", "On hold"), "ok": ("clear", "Read cleanly"), "reviewed": ("confirmed", "Confirmed")}
RELEASE = {"blocked": ("blocked", "Release blocked"), "ready": ("ready", "Ready to approve"), "approved": ("approved", "Approved for release")}
PARKED = {"needs_ocr": "Needs OCR", "unsupported": "Format not read yet", "unreadable": "Could not be opened", "unclassified": "No record type fits", "failed": "Could not be worked through",
          "picture": "A picture, not a record", "ocr_failed": "The model could not read it"}


def state(record: dict) -> tuple[str, str]:
    """The tag a record wears: its class and its words."""
    if record["status"] == "ok" and record.get("edited"):
        return "confirmed", "Corrected"
    return STATUS[record["status"]]


def _show(value: Any) -> str:
    if value is None or value == "" or value == [] or value == {}:
        return ""
    if value is True:
        return "Yes"
    if value is False:
        return "No"
    if isinstance(value, dict):
        return ", ".join(f"{k} {v}" for k, v in value.items())
    if isinstance(value, list):
        return ", ".join(f"{v:g}" if isinstance(v, float) else str(v) for v in value)
    return f"{value:g}" if isinstance(value, float) else str(value)


def _marked(text: str, pieces: list[str]) -> Markup:
    """The coded text, with what may still give something away marked."""
    out = escape(text)
    for piece in sorted(set(pieces), key=len, reverse=True):
        out = Markup(str(out).replace(str(escape(piece)), f'<mark class="left">{escape(piece)}</mark>'))
    return out


def view(record: dict, coded: Optional[dict]) -> dict:
    """Everything the record page shows, worked out here so that the template only lays it out."""
    kind = TYPES[record["record_type"]]
    kinds = field_kinds(kind.model)
    notes = {n["path"]: n for n in record["fields"]}
    left: dict[str, list[dict]] = {}
    for item in (coded or {}).get("left_behind", []):
        left.setdefault(item["path"], []).append(item)
    rows, tables = [], []
    for name, what in kinds.items():
        value = record["data"].get(name)
        if what == "rows":
            columns = [c for c in field_kinds(kind.row_model) if any(r.get(c) not in (None, "", []) for r in value or [])]
            body = []
            for n, row in enumerate(value or []):
                out = (coded or {}).get("data", {}).get(name, [{}] * (n + 1))[n]
                unsure = [x["path"].split(".")[-1] for x in record["fields"] if x["path"].startswith(f"{name}[{n}].") and x["confidence"] < REVIEW_BELOW]
                body.append({"cells": [{"plant": _show(row.get(c)), "coded": _marked(_show(out.get(c)), [i["text"] for i in left.get(f"{name}[{n}].{c}", [])]),
                                        "differs": _show(row.get(c)) != _show(out.get(c)), "unsure": c in unsure} for c in columns],
                             "where": next((x["where"] for x in record["fields"] if x["path"].startswith(f"{name}[{n}].")), "")})
            tables.append({"name": name.replace("_", " "), "columns": [c.replace("_", " ") for c in columns], "rows": body})
            continue
        note = notes.get(name)
        out = (coded or {}).get("data", {}).get(name)
        rows.append({
            "name": name, "label": name.replace("_", " "), "value": _show(value), "coded": _marked(_show(out), [i["text"] for i in left.get(name, [])]),
            "differs": _show(value) != _show(out), "note": note, "needed": name in kind.required and value in (None, "", []),
            "unsure": bool(note) and note["confidence"] < REVIEW_BELOW, "editable": what in ("text", "int", "float", "bool", "date"),
            "left": left.get(name, []), "hint": {"date": "a date, such as 7 Jan 2026", "int": "a whole number", "float": "a number", "bool": "yes or no"}.get(what, ""),
        })
    coded_extras = (coded or {}).get("extras", [])
    extras = [{"label": e["label"], "value": _show(e["value"]), "where": e.get("where", ""),
               "coded": _marked(_show(coded_extras[n]["value"]) if n < len(coded_extras) else "", [i["text"] for i in (coded or {}).get("left_behind", []) if i["path"].startswith(f"extras[{n}]")]),
               "coded_label": coded_extras[n]["label"] if n < len(coded_extras) else ""} for n, e in enumerate(record.get("extras", []))]
    other_left = [i for i in (coded or {}).get("left_behind", []) if i["path"] not in notes and not any(i["path"] == r["name"] for r in rows)]
    return {"rows": rows, "tables": tables, "extras": extras, "other_left": other_left,
            "status": state(record), "release": RELEASE[coded["release"]] if coded else None,
            "title": NAMES[record["record_type"]], "label": label(record), "family": FAMILIES[record["family"]]}


def create_app(store: Store, reviewer: str = "reviewer") -> FastAPI:
    app = FastAPI(title="Assay intake review", docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=str(HERE / "templates"))
    templates.env.globals.update(NAMES=NAMES, FAMILIES=FAMILIES, STATUS=STATUS, RELEASE=RELEASE, PARKED=PARKED, reviewer=reviewer, label=label, state=state)

    def page(request: Request, name: str, **context) -> HTMLResponse:
        return templates.TemplateResponse(request, name, context)

    def find(record_id: str) -> tuple[dict, Optional[dict]]:
        record = store.records.find_one({"_id": record_id})
        if record is None:
            raise HTTPException(404, "No such record.")
        return record, store.coded.find_one({"record_id": record_id})

    def from_page(request: Request) -> None:
        if request.headers.get("HX-Request") != "true":
            raise HTTPException(403, "Changes are made from the review page.")

    def body(request: Request, record_id: str, message: str = "", error: str = "", changed: str = "") -> HTMLResponse:
        record, coded = find(record_id)
        history = list(store.reviews.find({"record_id": record_id}).sort("at", 1))
        file = store.files.find_one({"_id": record["source"]["sha"]})
        return page(request, "_record.html", r=record, c=coded, v=view(record, coded), history=history, file=file, message=message, error=error, changed=changed)

    @app.get("/", response_class=HTMLResponse)
    def queue(request: Request):
        waiting = list(store.records.find({"status": "needs_review"}).sort([("plant", 1), ("record_type", 1)]))
        plants = []
        for plant in store.plants.find().sort("_id", 1):
            run = plant.get("last_run", {})
            release = {state: store.coded.count_documents({"plant": plant["_id"], "release": state}) for state in RELEASE}
            plants.append({"code": plant["_id"], "profile": plant.get("profile_name", ""), "at": run.get("at", ""),
                           "files": store.files.count_documents({"plant": plant["_id"]}),
                           "parked": store.files.count_documents({"plant": plant["_id"], "status": {"$ne": "read"}}),
                           "records": store.records.count_documents({"plant": plant["_id"]}),
                           "hold": store.records.count_documents({"plant": plant["_id"], "status": "needs_review"}),
                           "cases": store.cases.count_documents({"plant": plant["_id"]}), **release})
        parked = list(store.files.find({"status": {"$ne": "read"}}).sort([("plant", 1), ("status", 1)]))
        ready = store.coded.count_documents({"release": "ready"})
        return page(request, "queue.html", waiting=waiting, plants=plants, parked=parked, ready=ready)

    @app.get("/records", response_class=HTMLResponse)
    def records(request: Request, plant: str = "", kind: str = "", status: str = "", release: str = ""):
        query = {k: v for k, v in (("plant", plant), ("record_type", kind), ("status", status)) if v}
        found = list(store.records.find(query).sort([("plant", 1), ("record_type", 1), ("extracted_at", 1)]).limit(2000))
        states = {c["record_id"]: c["release"] for c in store.coded.find({"plant": plant} if plant else {})}
        if release:
            found = [r for r in found if states.get(r["_id"]) == release]
        chosen = {"plant": plant, "kind": kind, "status": status, "release": release}
        return page(request, "records.html", records=found, states=states, chosen=chosen, plants=[p["_id"] for p in store.plants.find().sort("_id", 1)])

    @app.get("/records/{record_id}", response_class=HTMLResponse)
    def record(request: Request, record_id: str):
        record, coded = find(record_id)
        history = list(store.reviews.find({"record_id": record_id}).sort("at", 1))
        file = store.files.find_one({"_id": record["source"]["sha"]})
        return page(request, "record.html", r=record, c=coded, v=view(record, coded), history=history, file=file, message="", error="", changed="")

    @app.get("/records/{record_id}/edit", response_class=HTMLResponse)
    def edit(request: Request, record_id: str, path: str):
        record, coded = find(record_id)
        row = next((row for row in view(record, coded)["rows"] if row["name"] == path and row["editable"]), None)
        if row is None:
            raise HTTPException(404, "This value cannot be corrected here.")
        return page(request, "_edit.html", r=record, row=row)

    @app.post("/records/{record_id}/correct", response_class=HTMLResponse)
    def correct(request: Request, record_id: str, path: str = Form(...), value: str = Form("")):
        from_page(request)
        find(record_id)
        try:
            pipeline.correct(store, record_id, path, value, reviewer)
        except ValueError as problem:
            return body(request, record_id, error=str(problem))
        return body(request, record_id, message=f"Saved: {path.replace('_', ' ')}.", changed=path)

    @app.post("/records/{record_id}/confirm", response_class=HTMLResponse)
    def confirm(request: Request, record_id: str):
        from_page(request)
        find(record_id)
        pipeline.confirm(store, record_id, reviewer)
        return body(request, record_id, message="Confirmed as read.")

    @app.post("/records/{record_id}/approve", response_class=HTMLResponse)
    def approve(request: Request, record_id: str):
        from_page(request)
        find(record_id)
        try:
            pipeline.approve(store, record_id, reviewer)
        except ValueError as problem:
            return body(request, record_id, error=str(problem))
        return body(request, record_id, message="Approved for release.")

    @app.get("/files", response_class=HTMLResponse)
    def files(request: Request, plant: str = ""):
        found = list(store.files.find({"plant": plant} if plant else {}).sort([("plant", 1), ("names", 1)]))
        return page(request, "files.html", files=found, chosen=plant, plants=[p["_id"] for p in store.plants.find().sort("_id", 1)])

    @app.get("/files/{sha}/original")
    def original(sha: str):
        file = store.files.find_one({"_id": sha})
        if file is None or not store.original(sha, file["ext"]).exists():
            raise HTTPException(404, "The original is not in the store.")
        return FileResponse(store.original(sha, file["ext"]), filename=Path(file["names"][0]).name)

    @app.get("/cases", response_class=HTMLResponse)
    def cases(request: Request):
        return page(request, "cases.html", cases=list(store.cases.find().sort([("plant", 1)])))

    @app.get("/cases/{case_id}", response_class=HTMLResponse)
    def case(request: Request, case_id: str):
        found = store.cases.find_one({"_id": case_id})
        if found is None:
            raise HTTPException(404, "No such case. Cases are rebuilt at every run; open the list again.")
        ids = [e["record_id"] for e in found["records"]]
        full = {r["_id"]: r for r in store.records.find({"_id": {"$in": ids}})}
        states = {c["record_id"]: c["release"] for c in store.coded.find({"record_id": {"$in": ids}})}
        lanes = {family: [e for e in found["records"] if e["family"] == family] for family in FAMILIES}
        return page(request, "case.html", case=found, lanes=lanes, full=full, states=states)

    return app
