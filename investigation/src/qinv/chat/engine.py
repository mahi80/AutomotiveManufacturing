"""Plant chatbot: answers questions from the plant's records through the same read-only tools the
investigation uses. Every factual answer comes from a query result, never from a model's memory.

Default: a deterministic router (no API key needed). If ANTHROPIC_API_KEY is set, Claude chooses the
tool and its arguments; the answer is still built from the tool's rows.
"""
from __future__ import annotations

import json
import os
import re

import httpx

from ..agent.tools import records as T
from ..query.sandbox import Staging
from .connect import CONNECT_ANSWER

STATIONS = {"oven": "oven", "bake": "oven", "baking": "oven", "furnace": "furnace", "heat": "furnace",
            "plating": "plating", "heading": "heading", "inspection": "inspect", "inspect": "inspect"}
HELP = ("Try: “Why did complaint 300001 fail?”, “Where did lot B11 go?”, “What was lot B25 made from?”, "
        "“Show oven temperature breaches”, “List open complaints”, or “How do we connect this to our real systems?”")


def _lot(text: str) -> str | None:
    m = re.search(r"\b[Bb](\d{1,2})\b", text)
    return f"B{int(m.group(1)):02d}" if m else None


def _complaint(text: str) -> str | None:
    m = re.search(r"\b(3\d{5})\b", text)
    return m.group(1) if m else None


def _station(text: str) -> str | None:
    t = text.lower()
    return next((v for k, v in STATIONS.items() if k in t), None)


# ---- tools the router (or Claude) can call; each returns (answer, extra) ----

def tool_connect(db, **_):
    return CONNECT_ANSWER, {}


def tool_list_complaints(db, **_):
    rows = db.run("select complaint_id, batch_id, customer_id, symptom from complaints order by complaint_id")
    lines = [f"- {r['complaint_id']}: {r['symptom']} (lot {r['batch_id']}, customer {r['customer_id']})" for r in rows]
    return "Open customer complaints (QMEL):\n" + "\n".join(lines), {"cites": [f"QMEL:{r['complaint_id']}" for r in rows]}


def tool_investigate(db, complaint_id: str | None = None, lot: str | None = None, run_investigation=None, **_):
    if not complaint_id and lot:
        rows = db.run(f"select complaint_id from complaints where batch_id = '{T._q(lot)}'")
        complaint_id = rows[0]["complaint_id"] if rows else None
    if not complaint_id:
        return "Which complaint? Give the notification number (e.g. 300001) or the lot (e.g. B07).", {}
    result = run_investigation(complaint_id)
    f = result["findings"]
    if not f.get("confirmed"):
        ruled = [h["claim"] for h in result["hypotheses"] if h["status"] == "eliminated"]
        return (f"No cause confirmed for {complaint_id}. The records rule out: " + "; ".join(ruled[:6]) +
                ". I won't guess; this goes to the engineer as an open point."), {"investigation": result}
    h = f["confirmed"]
    held = [l["batch_id"] for l in f["scope"] if l["status"] == "in plant"]
    shipped = [l["batch_id"] for l in f["scope"] if l["status"] == "shipped"]
    ev = [e for e in result["evidence"] if e["claim_id"] in h["supports"]]
    text = (f"Complaint {complaint_id}: {h['claim']}. Evidence: " + "; ".join(f"{e['claim']} [{e['record_id']}]" for e in ev) +
            f". {len(f['scope'])} lots share the cause: hold {', '.join(held) or 'none'} in plant; "
            f"already shipped {', '.join(shipped) or 'none'}.")
    return text, {"investigation": result, "station": h.get("station")}


def tool_where_lot(db, lot: str | None = None, **_):
    if not lot:
        return "Which lot? For example: “Where did lot B11 go?”", {}
    rows = db.run(f"select * from shipments where batch_id = '{T._q(lot)}'")
    if not rows:
        return f"Lot {lot} has no delivery in the records: it is still in the plant.", {}
    r = rows[0]
    return f"Lot {lot} shipped to customer {r['customer_id']} in delivery {r['delivery_id']} [{r['source_record']}].", {"cites": [r["source_record"]]}


def tool_made_from(db, lot: str | None = None, **_):
    if not lot:
        return "Which lot? For example: “What was lot B25 made from?”", {}
    rows = T.trace_genealogy(db, lot, "backward")
    if not rows:
        return f"No input batches recorded for lot {lot}.", {}
    dec = {d["batch_id"]: d for d in T.incoming_decisions(db, [r["batch_id"] for r in rows])}
    parts = []
    for r in rows:
        d = dec.get(r["batch_id"])
        gr = f", goods-receipt decision {d['decision']}{' (' + d['meaning'] + ')' if d and d['meaning'] else ''} [{d['source_record']}]" if d else ""
        parts.append(f"{r['batch_id']} via order {r['via_order']} [{r['source_record']}]{gr}")
    return f"Lot {lot} was made from: " + "; ".join(parts) + ".", {}


def tool_signal(db, station: str | None = None, lot: str | None = None, **_):
    if lot:
        rows = [r for r in T.get_process_window(db, lot) if r["signal"]]
        if not rows:
            return f"No signal was outside its limit while lot {lot} went through the line.", {}
        r = rows[0]
        return (f"While lot {lot} was at {r['station']}, {r['signal']} was {r['value']} (limit {r['limit_lo']}–{r['limit_hi']}) "
                f"[{r['signal_record']}].", {"station": r["station"]})
    if not station:
        return "Which machine? Oven, furnace or plating.", {}
    machine = {"oven": "OVN-1", "furnace": "FUR-1", "plating": "PLT-1"}.get(station)
    if not machine:
        return f"No Ignition tags are mapped for {station} in this simulated plant.", {}
    rows = db.run(f"""select min(ts) as start, max(ts) as finish, count(*) as n, min(value) as lo, max(value) as hi,
        any_value(limit_lo) as llo, any_value(limit_hi) as lhi from process_signals
        where machine_id = '{machine}' and (value < limit_lo or value > limit_hi)""")[0]
    if not rows["n"]:
        return f"{station.capitalize()}: no readings outside the limit in the Ignition history.", {"station": station}
    return (f"{station.capitalize()}: {rows['n']} readings outside the {rows['llo']}–{rows['lhi']} limit, from {rows['start']} to "
            f"{rows['finish']} (values {rows['lo']}–{rows['hi']}), from Ignition tag history.", {"station": station})


def tool_records(db, **_):
    from ..web.app import RAW_TABLES
    parts = [f"{t} ({what}): {db.con.execute(f'select count(*) from {t}').fetchone()[0]} rows" for t, what in RAW_TABLES]
    return "Loaded records (simulated, SAP-shaped):\n- " + "\n- ".join(parts), {}


TOOLS = {"connect": tool_connect, "list_complaints": tool_list_complaints, "investigate": tool_investigate,
         "where_lot": tool_where_lot, "made_from": tool_made_from, "signal": tool_signal, "records": tool_records}


def route(text: str) -> tuple[str, dict]:
    t = text.lower()
    args = {"lot": _lot(text), "complaint_id": _complaint(text), "station": _station(text)}
    if re.search(r"connect|integrat|real (sap|system|plant|data)|production system|go live|hook (it )?up|live data", t):
        return "connect", {}
    if re.search(r"why|cause|investigat|root|fail", t) and (args["complaint_id"] or args["lot"]):
        return "investigate", args
    if re.search(r"made from|input|coil|supplier|genealog|raw material", t):
        return "made_from", args
    if re.search(r"where|ship|deliver|customer", t) and args["lot"]:
        return "where_lot", args
    if re.search(r"temp|signal|breach|limit|tag|ignition", t):
        return "signal", args
    if re.search(r"complaint|open case|notification", t):
        return "list_complaints", {}
    if re.search(r"table|record|data loaded|what data", t):
        return "records", {}
    return "help", {}


def _claude_route(text: str) -> tuple[str, dict] | None:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    schema = {"type": "object", "properties": {"tool": {"type": "string", "enum": list(TOOLS) + ["help"]},
              "complaint_id": {"type": "string"}, "lot": {"type": "string"}, "station": {"type": "string"}}, "required": ["tool"]}
    body = {"model": os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5"), "max_tokens": 200,
            "system": "Pick the one tool that answers the user's question about a fastener plant's quality records. "
                      "Lots look like B07, complaints like 300001, stations are oven, furnace, plating, heading, inspect. "
                      "Never answer the question yourself.",
            "tools": [{"name": "choose", "description": "Choose a tool and its arguments", "input_schema": schema}],
            "tool_choice": {"type": "tool", "name": "choose"},
            "messages": [{"role": "user", "content": text}]}
    try:
        r = httpx.post("https://api.anthropic.com/v1/messages", json=body, timeout=20,
                       headers={"x-api-key": key, "anthropic-version": "2023-06-01"})
        r.raise_for_status()
        block = next(b for b in r.json()["content"] if b["type"] == "tool_use")
        args = {k: v for k, v in block["input"].items() if k != "tool" and v}
        return block["input"]["tool"], args
    except Exception:
        return None          # fall back to the deterministic router


def answer(db: Staging, text: str, run_investigation) -> dict:
    tool, args = _claude_route(text) or route(text)
    if tool == "help" or tool not in TOOLS:
        return {"answer": "I answer from this plant's records only. " + HELP, "tool": "help"}
    text_out, extra = TOOLS[tool](db, run_investigation=run_investigation, **args)
    return {"answer": text_out, "tool": tool, **{k: v for k, v in extra.items() if k != "investigation"},
            "investigation": extra.get("investigation")}
