"""Try your own complaint: a visitor pastes a complaint or a redacted 8D and gets root-cause hypotheses to test,
the check for each, and the data VERITAS would pull. Hypotheses only; the proof needs the plant's records.
POST /api/triage is public and rate-limited. Uses Claude when ANTHROPIC_API_KEY is set, else a keyword fallback.
"""
from __future__ import annotations

import json
import os
import re

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .nucleus import _allow

router = APIRouter()

PROMPT = """You are the VERITAS investigator. A manufacturer pasted a customer complaint, NCR or redacted 8D. Do a first triage.
Return JSON only, no markdown, with exactly these keys:
{"summary": "<one line: the failure, the part, where it showed up>",
 "hypotheses": [{"cause": "<short>", "why": "<what in the complaint points to it>", "check": "<the one test or record that would confirm or kill it>"}],
 "data": [{"system": "<SAP QM | SAP PP | SAP MM | MES | historian / Ignition | LIMS | supplier records | warranty claims | drawings>", "what": "<exact records or tags>"}],
 "containment": "<one sensible first containment step>",
 "missing": "<what the complaint does not say that matters most>"}
Give 3 to 4 hypotheses ranked most likely first, covering process, material or supplier, measurement, and design or handling where relevant. 4 to 6 data rows.
Keep every value under 25 words. Use the plant's words (heat, lot, batch, station, torque, CoA). Never claim a root cause is proven. If the text is not a manufacturing problem, return {"summary": "not a manufacturing complaint", "hypotheses": [], "data": [], "containment": "", "missing": ""}.{lang}"""

FALLBACK = [
    (r"torque|loose|bolt|nut|fasten", [("Torque tool drift or wrong program", "Loose joints after assembly", "Torque traces for the affected batch vs limits"),
                                     ("Fastener out of spec from supplier lot", "Joint relaxes in service", "Incoming hardness and thread gauge results for the lot")]),
    (r"crack|break|snap|fractur|brittle", [("Heat treatment out of window", "Brittle failure", "Furnace temperature and time records for the lot"),
                                          ("Material from a different heat or grade", "Cracks across one lot", "Mill certificate vs incoming test")]),
    (r"leak|seal|water|ingress", [("Seal or gasket damaged at assembly", "Leak at a joint", "Leak-test results and assembly station data"),
                                 ("Wrong seal revision", "Started after a change", "ECO history and BOM revision")]),
    (r"dimension|size|oversize|undersize|out of spec|tolerance|thickness", [("Gauge or CMM calibration drift", "Parts measured OK but fail at customer", "Calibration records and MSA"),
                                                                           ("Tool wear past its change limit", "Gradual drift", "Tool change log vs part count")]),
    (r"dissol|moisture|tablet|assay|potency", [("Granulation moisture out of range", "Release test failure", "LOD readings for the batch"),
                                               ("Raw material lot variation", "Several batches affected", "CoA and incoming tests for API and excipients")]),
    (r"scratch|dent|paint|finish|flash|burr|visual", [("Handling or fixture damage", "Surface defects", "Inspection images and line handling points"),
                                                     ("Process window drift (press, paint, mould)", "Defect appears in runs", "Process parameters for the affected runs")]),
]


class Triage(BaseModel):
    text: str = Field(min_length=15, max_length=4000)
    lang: str = Field(default="en", pattern="^(en|hi)$")


def fallback(text: str) -> dict:
    hyps = []
    for pat, items in FALLBACK:
        if re.search(pat, text, re.I):
            hyps += [{"cause": c, "why": w, "check": k} for c, w, k in items]
    if not hyps:
        hyps = [{"cause": "Process parameter out of window", "why": "Most complaints trace to a station reading", "check": "Station readings for the affected batch vs limits"},
                {"cause": "Supplier material variation", "why": "Common when several batches are affected", "check": "Supplier lot, CoA and incoming test results"},
                {"cause": "Measurement or inspection miss", "why": "Parts passed in-house but failed outside", "check": "Calibration and inspection records"}]
    return {"summary": text.strip().split("\n")[0][:140], "hypotheses": hyps[:4],
            "data": [{"system": "SAP QM", "what": "Complaint, inspection lots and usage decisions for the batches"},
                     {"system": "SAP PP", "what": "Production orders, confirmations and batch genealogy"},
                     {"system": "MES / historian", "what": "Station readings for the batch window (torque, temperature, pressure)"},
                     {"system": "Supplier records", "what": "Supplier lots, CoAs and incoming results"}],
            "containment": "Quarantine stock from the same batch and supplier lot until the check is done.",
            "missing": "Batch or serial numbers, and when the failure started.", "ai": False}


@router.post("/api/triage")
async def triage(body: Triage, request: Request):
    if not _allow(request.client.host if request.client else "?"):
        raise HTTPException(429, "Too many requests. Try again in a while.")
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return fallback(body.text)
    lang = " Write every value in simple Hindi (Devanagari), keeping technical names like SAP, MES, 8D in English." if body.lang == "hi" else ""
    try:
        async with httpx.AsyncClient(timeout=45) as c:
            r = await c.post("https://api.anthropic.com/v1/messages", headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                             json={"model": os.environ.get("NUCLEUS_MODEL") or os.environ.get("ANTHROPIC_MODEL") or "claude-sonnet-5-5", "max_tokens": 3000,
                                   "system": PROMPT.replace("{lang}", lang), "messages": [{"role": "user", "content": body.text}]})
        r.raise_for_status()
        out = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
        out = out[out.find("{"):out.rfind("}") + 1]
        j = json.loads(out, strict=False)
        return {"summary": str(j.get("summary", ""))[:300], "hypotheses": list(j.get("hypotheses", []))[:5], "data": list(j.get("data", []))[:8],
                "containment": str(j.get("containment", ""))[:300], "missing": str(j.get("missing", ""))[:300], "ai": True}
    except (httpx.HTTPError, ValueError, AttributeError, TypeError) as e:
        return {**fallback(body.text), "why": type(e).__name__ + (" · " + r.json().get("stop_reason", "") if "r" in dir() and isinstance(e, ValueError) else "")}
