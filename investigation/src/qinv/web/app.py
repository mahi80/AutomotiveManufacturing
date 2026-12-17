"""Working prototype: pick a complaint, watch the investigation, check every cited record, approve the 8D.

Runs on the simulated SAP-shaped plant in qinv.demo. Start with:
    uvicorn qinv.web.app:app --port 8000
"""
from __future__ import annotations

import itertools

import os
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment
from langgraph.types import Command

from ..agent.graph import build_graph
from ..agent.tools.records import fetch_field
from ..api.app import ApprovalLog
from ..demo.transform import demo_staging
from . import auth as site_auth
from .. import plantdb
from ..plantdb.api import router as plant_router
from ..plantdb.evidence import router as evidence_router
from ..plantdb.investigate import router as investigate_router
from ..plantdb.engineering import router as engineering_router
from ..plantdb.eng_import import router as eng_import_router
from ..plantdb.builder import router as builder_router
from ..connectors.api import router as connectors_router
from ..connectors.mapping import router as mapping_router, scheduler_loop
from ..plantdb import TenantScope
from ..plantdb.team import Guard, on_sign_in, router as team_router
from .nucleus import router as nucleus_router
from .sapchat import router as sapchat_router
from ..plantdb.cases import router as cases_router

RAW_TABLES = [("QMEL", "Quality notifications"), ("QMUR", "Notification causes"), ("AFPO", "Order items: lot made"),
              ("AFRU", "Order confirmations: station times"), ("MSEG", "Goods movements"), ("QALS", "Inspection lots"),
              ("QAVE", "Usage decisions"), ("LIKP", "Deliveries"), ("LIPS", "Delivery items: lot shipped"),
              ("ignition_history", "Ignition tag history")]

NODE_TEXT = {
    "intake": "Read the complaint and traced the lot back to its input batches",
    "frame": "Listed competing causes",
    "plan": "Ordered tests: the most telling one first",
        "verify": "Re-read every cited record",
    "scope": "Found every lot that shares the cause",
    "draft": "Drafted the 8D with a source for each statement",
    "approve": "Waiting for the quality engineer",
}

env = Environment(autoescape=True)
PAGE = env.from_string("""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{{ title }}</title>
<style>
:root{--ink:#14212B;--muted:#5b6b78;--line:#dde3e8;--bg:#f4f6f8;--amber:#E39A2D;--steel:#2F6EA5;--ok:#2e7d4f;--bad:#b23b3b}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 Inter,system-ui,sans-serif;color:var(--ink);background:var(--bg)}
header{background:var(--ink);color:#fff;padding:14px 28px;display:flex;align-items:baseline;gap:16px}
header b{font-size:17px}header span{color:#b8c4ce;font-size:13px}
main{max-width:1180px;margin:0 auto;padding:24px 28px 60px}
a{color:var(--steel)}h1{font-size:24px;margin:4px 0 4px}h2{font-size:17px;margin:28px 0 10px}
.note{background:#fff7e8;border-left:4px solid var(--amber);padding:10px 14px;margin:12px 0 20px;font-size:14px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}.card{background:#fff;border:1px solid var(--line);border-radius:8px;padding:16px 18px}
table{width:100%;border-collapse:collapse;background:#fff;font-size:14px}th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;color:var(--muted);font-weight:600;background:#fafbfc}
code{font:12.5px ui-monospace,Menlo,Consolas,monospace;background:#eef2f5;padding:1px 5px;border-radius:4px}
.chip{display:inline-block;font-size:12px;font-weight:600;padding:2px 9px;border-radius:999px}
.confirmed{background:#e3f3ea;color:var(--ok)}.eliminated{background:#eceff2;color:var(--muted)}.open{background:#fff1dc;color:#9a5b00}
.ok{color:var(--ok);font-weight:700}.bad{color:var(--bad);font-weight:700}
button{font:600 14px Inter,system-ui,sans-serif;border:0;border-radius:6px;padding:8px 16px;cursor:pointer}
.primary{background:var(--steel);color:#fff}.secondary{background:#e6ebef;color:var(--ink)}
ol.trace{margin:0;padding-left:20px}ol.trace li{margin:4px 0}.muted{color:var(--muted)}
.d{margin:10px 0}.d b{display:block;font-size:13px;color:var(--muted)}
.cite{font-size:11.5px;color:var(--steel);margin-left:6px}
</style></head><body>
<header><b>Quality investigation</b><span>Prototype · simulated fastener plant · SAP-shaped records + Ignition tag history</span>
<span style="margin-left:auto"><a style="color:#fff" href="/classic">Investigations</a> · <a style="color:#fff" href="/twin/">3D twin</a>{% if user %} · {{ user }} · <a style="color:#b8c4ce" href="/logout">Sign out</a>{% endif %}</span></header>
<main>{{ body|safe }}</main></body></html>""")

HOME = env.from_string("""
<h1>Open customer complaints</h1>
<div class="note">Everything here is simulated. The records are shaped like SAP tables (QMEL, AFRU, MSEG, QALS, LIPS…) and Ignition tag history, so the same mapping will read a real plant's exports.</div>
<table><tr><th>Notification</th><th>Lot</th><th>Customer</th><th>Complaint</th><th></th></tr>
{% for c in complaints %}<tr><td><code>QMEL {{ c.complaint_id }}</code></td><td>{{ c.batch_id }}</td><td>{{ c.customer_id }}</td><td>{{ c.symptom }}</td>
<td><form method="post" action="/case/{{ c.complaint_id }}"><button class="primary">Investigate</button></form></td></tr>{% endfor %}</table>
<h2>Records loaded</h2>
<table><tr><th>Source table</th><th>What it holds</th><th>Rows</th></tr>
{% for t, what, n in raw %}<tr><td><code>{{ t }}</code></td><td>{{ what }}</td><td>{{ n }}</td></tr>{% endfor %}</table>
""")

CASE = env.from_string("""
<p><a href="/classic">← All complaints</a></p>
<h1>Notification {{ s.case.complaint_id }}: {{ s.case.symptom }}</h1>
<p class="muted">Lot {{ s.case.batch_id }} · customer {{ s.case.customer_id }} · source <code>{{ s.case.source_record }}</code></p>
{% if f.confirmed %}<div class="note"><b>Cause found:</b> {{ f.confirmed.claim }}. <b>{{ f.scope|length }}</b> lots share it:
{{ held|length }} still in plant, {{ shipped|length }} shipped.</div>
{% else %}<div class="note"><b>No cause confirmed.</b> The records do not explain this complaint. The system lists what it ruled out and stops, rather than guess.</div>{% endif %}
<div class="grid">
<div class="card"><h2 style="margin-top:0">Competing causes</h2>
<table><tr><th>Cause</th><th>Status</th><th>Evidence</th></tr>
{% for h in s.hypotheses %}<tr><td>{{ h.claim }}</td><td><span class="chip {{ h.status }}">{{ h.status }}</span></td>
<td>{% for c in h.supports + h.against %}<span class="cite">[{{ c }}]</span>{% endfor %}</td></tr>{% endfor %}</table></div>
<div class="card"><h2 style="margin-top:0">What it did</h2><ol class="trace">
{% for t in trace %}<li>{{ t }}</li>{% endfor %}</ol></div></div>

<h2>Evidence ledger</h2>
<p class="muted">Every statement points to one field of one source record. The checker re-read each record before showing this page.</p>
<table><tr><th>Id</th><th>Statement</th><th>Source record</th><th>Field = value</th><th>Re-checked</th></tr>
{% for e in evidence %}<tr><td class="cite">{{ e.claim_id }}</td><td>{{ e.claim }}</td><td><code>{{ e.record_id }}</code></td>
<td><code>{{ e.field }} = {{ e.value }}</code></td><td>{% if e.ok %}<span class="ok">✓ matches</span>{% else %}<span class="bad">✗ {{ e.why }}</span>{% endif %}</td></tr>{% endfor %}</table>

{% if f.scope %}<h2>Lots to act on</h2><p class="muted">Rule: {{ f.rule }}.</p>
<table><tr><th>Lot</th><th>Status</th><th>Customer</th><th>Delivery</th></tr>
{% for l in f.scope %}<tr><td>{{ l.batch_id }}</td><td>{{ "Hold in plant" if l.status == "in plant" else "Shipped: contact customer" }}</td>
<td>{{ l.customer_id or "" }}</td><td>{{ l.delivery_id or "" }}</td></tr>{% endfor %}</table>{% endif %}

<h2>8D draft</h2><div class="card">
{% for key, label in sections %}{% if s.draft.get(key) %}<div class="d"><b>{{ label }}</b>
{% for st in s.draft[key] %}{{ st.text }}{% for c in st.cites %}<span class="cite">[{{ c }}]</span>{% endfor %}<br>{% endfor %}</div>{% endif %}{% endfor %}
{% if s.draft.gaps %}<div class="d"><b>Open points for the engineer</b>{% for g in s.draft.gaps %}{{ g }}<br>{% endfor %}</div>{% endif %}
</div>

<h2>Approval</h2>
{% if s.approval %}<div class="card">{{ s.approval.decision|capitalize }} by {{ s.approval.by }}. Log entry <code>{{ s.approval.log[:16] }}…</code></div>
{% else %}<form method="post" action="/case/{{ s.case.complaint_id }}/decide?run={{ run }}" style="display:flex;gap:10px">
<button class="primary" name="decision" value="approved">Approve 8D draft</button>
<button class="secondary" name="decision" value="rejected">Reject</button></form>
<p class="muted">Nothing is sent to SAP or the customer. Approval is recorded in a hash-chained log.</p>{% endif %}
""")

SECTIONS = [("D2_problem", "D2 Problem"), ("D3_containment", "D3 Containment"), ("D4_root_cause", "D4 Root cause"),
            ("D5_D7_actions", "D5–D7 Actions")]

db = demo_staging()
graph, log, runs = build_graph(), ApprovalLog(), itertools.count(1)
traces: dict[str, list[str]] = {}
app = FastAPI(title="Quality investigation prototype")
app.include_router(plant_router)
app.include_router(evidence_router)
app.include_router(investigate_router)
app.include_router(engineering_router)
app.include_router(eng_import_router)
app.include_router(builder_router)
app.include_router(connectors_router)
app.include_router(mapping_router)
app.include_router(team_router)
app.include_router(cases_router)
app.include_router(nucleus_router)
app.include_router(sapchat_router)


@app.on_event("startup")
async def _seed_plant_db() -> None:
    plantdb.start_background()
    if os.environ.get("SYNC_SCHEDULER", "1") == "1":   # runs due syncs for every workspace
        import asyncio
        app.state.sync_task = asyncio.create_task(scheduler_loop())

app.add_middleware(Guard)         # role checks and the activity log, inside the workspace scope
app.add_middleware(TenantScope)   # inside the session middleware that install() adds, so it sees the signed-in user
def _signed_in(email: str) -> None:
    log.append({"event": "sign_in", "user": email})
    try:
        on_sign_in(email)
    except Exception:
        pass


site_auth.install(app, PAGE, on_login=_signed_in)
# the public VERITAS site (no sign-in), with its assistant Nucleus at /api/nucleus
@app.get("/veritas", include_in_schema=False)
def veritas_root():
    return RedirectResponse("/veritas/")


app.mount("/veritas", StaticFiles(directory=Path(__file__).resolve().parent / "veritas", html=True), name="veritas")
app.mount("/static", StaticFiles(directory=Path(__file__).resolve().parent / "static"), name="static")
TWIN_DIR = Path(os.environ.get("TWIN_STATIC_DIR", Path(__file__).resolve().parents[3] / "twin_static"))
if TWIN_DIR.is_dir():
    app.mount("/twin", StaticFiles(directory=TWIN_DIR, html=True), name="twin")


def _user(request: Request) -> str | None:
    return (request.scope.get("session") or {}).get("user", {}).get("email") if "session" in request.scope else None


def _cfg(run: str):
    return {"configurable": {"thread_id": run, "db": db}}


def render_case(complaint_id: str, run: str, user: str | None = None) -> str:
    s = graph.get_state(_cfg(run)).values
    f = s.get("findings", {})
    evidence = []
    for e in s["ledger"].items.values():
        try:
            actual = fetch_field(db, e.record_type, e.record_id, e.field)
            ok, why = str(actual) == str(e.value), f"record says {actual}"
        except KeyError:
            ok, why = False, "record not found"
        evidence.append({**e.model_dump(), "ok": ok, "why": why})
    body = CASE.render(s=s, f=f, evidence=evidence, trace=traces[run], run=run, sections=SECTIONS,
                       held=[l for l in f.get("scope", []) if l["status"] == "in plant"],
                       shipped=[l for l in f.get("scope", []) if l["status"] == "shipped"])
    return PAGE.render(title=f"Notification {complaint_id}", body=body, user=user)


@app.get("/")
def root():
    return RedirectResponse("/twin/" if TWIN_DIR.is_dir() else "/classic")


@app.get("/classic", response_class=HTMLResponse)
def home(request: Request):
    complaints = db.run("select * from complaints order by complaint_id")
    raw = [(t, what, db.con.execute(f"select count(*) from {t}").fetchone()[0]) for t, what in RAW_TABLES]
    return PAGE.render(title="Quality investigation", body=HOME.render(complaints=complaints, raw=raw), user=_user(request))


def run_investigation(complaint_id: str) -> dict:
    """Runs the graph up to the approval step and returns everything a screen or the chatbot needs."""
    run = f"{complaint_id}-{next(runs)}"
    trace, queue = [], []
    for update in graph.stream({"case": {"complaint_id": complaint_id}}, _cfg(run), stream_mode="updates"):
        for node, val in update.items():
            if node == "__interrupt__" or not val:
                continue
            line = NODE_TEXT.get(node, node)
            if node == "frame":
                line += f" ({len(val['hypotheses'])})"
            if node == "plan":
                queue = list(val["plan"])
            if node == "execute" and queue:
                tested = next(h for h in val["hypotheses"] if h["id"] == queue[0])
                queue = list(val["plan"])
                line = f"Tested: {tested['claim'][0].lower() + tested['claim'][1:]} → {tested['status']}"
            trace.append(line)
    traces[run] = trace
    return result_of(run)


def result_of(run: str) -> dict:
    s = graph.get_state(_cfg(run)).values
    evidence = []
    for e in s["ledger"].items.values():
        try:
            actual = fetch_field(db, e.record_type, e.record_id, e.field)
            ok, why = str(actual) == str(e.value), f"record says {actual}"
        except KeyError:
            ok, why = False, "record not found"
        evidence.append({**e.model_dump(), "ok": ok, "why": why})
    return jsonable({"run": run, "case": s["case"], "hypotheses": s["hypotheses"], "trace": traces.get(run, []),
                     "evidence": evidence, "findings": s.get("findings", {}), "draft": s.get("draft", {}),
                     "approval": s.get("approval")})


def jsonable(x):
    import json
    return json.loads(json.dumps(x, default=str))


@app.post("/case/{complaint_id}")
def investigate(complaint_id: str):
    r = run_investigation(complaint_id)
    return RedirectResponse(f"/case/{complaint_id}?run={r['run']}", status_code=303)


# ---- JSON API used by the 3D twin's investigation view and chat ----

@app.get("/api/alerts")
def api_alerts():
    from .alerts import detect
    return jsonable({"through": db.run("select max(ts) as t from process_signals")[0]["t"], "issues": detect(db)})


@app.get("/api/complaints")
def api_complaints():
    return jsonable(db.run("select complaint_id, batch_id, customer_id, symptom from complaints order by complaint_id"))


@app.post("/api/investigate/{complaint_id}")
def api_investigate(complaint_id: str):
    return run_investigation(complaint_id)


@app.post("/api/decide/{run}")
def api_decide(request: Request, run: str, body: dict):
    if run not in traces or body.get("decision") not in ("approved", "rejected"):
        return JSONResponse({"error": "unknown run or decision"}, status_code=400)
    user = _user(request) or "local"
    h = log.append({"event": body["decision"], "run": run, "user": user})
    graph.invoke(Command(resume={"by": user, "decision": body["decision"], "log": h}), _cfg(run))
    traces[run].append(f"{body['decision'].capitalize()} by {user}; logged")
    return result_of(run)


@app.post("/api/chat")
def api_chat(request: Request, body: dict):
    from ..chat.engine import answer
    msg = str(body.get("message", ""))[:500]
    out = answer(db, msg, run_investigation)
    log.append({"event": "chat", "user": _user(request), "tool": out["tool"]})
    return jsonable(out)


@app.get("/case/{complaint_id}", response_class=HTMLResponse)
def show(request: Request, complaint_id: str, run: str):
    if run not in traces:
        return RedirectResponse("/classic")
    return render_case(complaint_id, run, _user(request))


@app.post("/case/{complaint_id}/decide")
def decide(request: Request, complaint_id: str, run: str, decision: str = Form(...), user: str = Form("")):
    user = _user(request) or user or "local"
    h = log.append({"event": decision, "case": complaint_id, "run": run, "user": user})
    graph.invoke(Command(resume={"by": user, "decision": decision, "log": h}), _cfg(run))
    traces[run].append(f"{decision.capitalize()} by {user}; logged")
    return RedirectResponse(f"/case/{complaint_id}?run={run}", status_code=303)
