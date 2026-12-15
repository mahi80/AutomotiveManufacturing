"""A live investigation over one plant's records, from the customer complaint alone.

With ANTHROPIC_API_KEY set, Claude runs it: it calls the tools below (complaint, genealogy, machine values,
lab results, alarms, out-of-limit search, deliveries) as it sees fit, then writes its findings as steps.
Without a key, a rule-based investigator makes the same kind of queries in a fixed order. Either way every
step cites records that exist in the plant database, and nothing is scripted. All plant data is simulated.
"""
from __future__ import annotations

import json
import os
from collections import Counter

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import known, read, schema, template
from .engineering import eco_summary_for_agent, search_docs

router = APIRouter()
UNIT = {"steel": "coil", "moulding": "lot", "fasteners": "lot"}
plural = lambda u: u + ("es" if u.endswith("h") else "s")


class Ctx:
    def __init__(self, p: str, focus: str | None = None):
        if not known(p):
            raise HTTPException(404, "unknown plant")
        self.p, self.s, self.pulls, self.focus = p, schema(p), 0, focus
        st = read(f"SELECT station, name, seq, rule FROM {self.s}.stations ORDER BY seq")[1]
        self.stations = {r["station"]: r for r in st}
        self.order = [r["station"] for r in st]
        self.limits = {r["tag_path"]: r for r in read(f"SELECT tag_path, station, unit, description, lo, hi FROM {self.s}.ign_tags")[1]}

    def q(self, sql: str, params: dict | None = None, limit: int = 200):
        self.pulls += 1
        try:
            return read(sql, params, limit)[1]
        except Exception:  # a table this plant has no rows for (no alarms, no lab) is not created
            return []

    # the tools, shared by Claude and the rule-based run
    def complaint(self):
        if self.focus:   # one complaint: a case, or a closed case being replayed
            return self.q(f"SELECT qmnum, charg, kunnr, erdat, qmtxt FROM {self.s}.sap_qmel WHERE qmnum = :q", {"q": self.focus}, limit=1)
        return self.q(f"SELECT qmnum, charg, kunnr, erdat, qmtxt FROM {self.s}.sap_qmel ORDER BY erdat DESC", limit=5)

    def genealogy(self, lot: str):
        return self.q(f"SELECT station, ts FROM {self.s}.mes_passes WHERE lot = :l ORDER BY ts", {"l": lot})

    def machine_values(self, lot: str):
        rows = self.q(f"SELECT tag_path, value, ts FROM {self.s}.ign_history WHERE lot = :l", {"l": lot})
        for r in rows:
            t = self.limits.get(r["tag_path"], {})
            r.update(station=t.get("station"), unit=t.get("unit"), lo=t.get("lo"), hi=t.get("hi"), tag=r["tag_path"].rsplit("/", 1)[-1],
                     outside=(t.get("lo") is not None and r["value"] < t["lo"]) or (t.get("hi") is not None and r["value"] > t["hi"]))
        return rows

    def lab(self, lot: str):
        own = self.q(f"SELECT test, value, unit, ts FROM {self.s}.lab_results WHERE lot = :l", {"l": lot})
        tests = self.q(f"SELECT test, COUNT(*) AS n FROM {self.s}.lab_results GROUP BY test")
        return {"this_lot": own, "tests_in_plant": tests}

    def alarms(self):
        return self.q(f"SELECT source, event, active_ts, clear_ts FROM {self.s}.ign_alarms")

    def out_of_limit(self, tag: str | None = None):
        rows = self.q(f"""SELECT h.lot, h.ts, h.tag_path, h.value, t.lo, t.hi, t.unit, t.station FROM {self.s}.ign_history h JOIN {self.s}.ign_tags t ON t.tag_path = h.tag_path
                          WHERE ((t.lo IS NOT NULL AND h.value < t.lo) OR (t.hi IS NOT NULL AND h.value > t.hi)) ORDER BY h.ts""", limit=500)
        return [r for r in rows if not tag or r["tag_path"].endswith("/" + tag) or r["tag_path"] == tag]

    def eco_changes(self):
        self.pulls += 1
        return eco_summary_for_agent(self.p)

    def spec(self, query: str):
        self.pulls += 1
        try:
            return [{k: h[k] for k in ("id", "kind", "title", "best")} for h in search_docs(self.p, query, 3)]
        except Exception:
            return []

    def deliveries(self, lots: list[str]):
        if not lots:
            return []
        return self.q(f"SELECT charg, kunnr, wadat FROM {self.s}.sap_likp WHERE charg IN ({', '.join(':l' + str(i) for i in range(len(lots)))})", {f"l{i}": l for i, l in enumerate(lots)})


def rules_run(c: Ctx) -> dict:
    unit = UNIT.get(template(c.p), "batch")
    first, last = c.order[0], c.order[-1]
    comp = c.complaint()
    if not comp:
        return {"steps": [], "message": "No complaint on record."}
    k = comp[0]
    lot = k["charg"]
    c.complaint_no, c.lot = k["qmnum"], lot
    steps = [{"station": last, "system": "SAP QM notification", "verdict": "clue", "chip": "Clue", "text": f"{k['kunnr']}: {k['qmtxt']}."}]
    passes = c.genealogy(lot)
    vals = c.machine_values(lot)
    ok = [v for v in vals if not v["outside"] and v["station"]]
    bad = [v for v in vals if v["outside"]]
    seen = set()
    for v in sorted(ok, key=lambda v: c.order.index(v["station"]) if v["station"] in c.order else 99):
        if v["station"] in seen or len(seen) >= 2:
            continue
        seen.add(v["station"])
        lim = f"{v['lo'] if v['lo'] is not None else '–'} to {v['hi'] if v['hi'] is not None else '–'}"
        steps.append({"station": v["station"], "system": "Ignition tag history", "verdict": "clear", "chip": "Ruled out",
                      "text": f"{v['tag']} {v['value']:g} {v['unit']} on {lot}, inside {lim}."})
    for e in c.eco_changes():
        if e["verdict"] == "ruled_out":
            steps.append({"station": e["station"], "system": "PLM engineering change", "verdict": "clear", "chip": "Ruled out",
                          "text": f"{e['eco']} ({e['title'][0].lower() + e['title'][1:]}) took effect the day before. " + e["test"].split(". ")[1] + "."})
        elif e["verdict"] == "suspect":
            steps.append({"station": e["station"], "system": "PLM engineering change", "verdict": "clue", "chip": "Clue", "text": f"{e['eco']}: {e['test']}"})
    labs = c.lab(lot)
    if labs["tests_in_plant"] and not labs["this_lot"]:
        check = passes[-2]["station"] if len(passes) >= 2 else last
        steps.append({"station": check, "system": "Lab and QMS", "verdict": "clue", "chip": "Clue",
                      "text": f"No {labs['tests_in_plant'][0]['test'].lower()} on record for {lot}: the check samples only some {plural(unit)}."})
    elif labs["this_lot"]:
        t = labs["this_lot"][0]
        check = passes[-2]["station"] if len(passes) >= 2 else last
        steps.append({"station": check, "system": "Lab", "verdict": "clue", "chip": "Clue", "text": f"{t['test']} {t['value']:g} {t['unit']} on {lot}."})
    root = None
    if bad:
        b = max(bad, key=lambda v: abs((v["value"] - (v["hi"] if v["hi"] is not None and v["value"] > v["hi"] else v["lo"] or 0))))
        root = b
        lim = f"{b['lo'] if b['lo'] is not None else '–'} to {b['hi'] if b['hi'] is not None else '–'}"
        steps.append({"station": b["station"], "system": "Ignition tag history", "verdict": "found", "chip": "Found",
                      "text": f"{b['tag']} {b['value']:g} {b['unit']} on {lot}, outside the control plan ({lim} {b['unit']})."})
        al = [a for a in c.alarms() if str(a["active_ts"]) <= str(b["ts"]) <= str(a["clear_ts"] or "9999")]
        if al:
            a = al[0]
            steps.append({"station": b["station"], "system": "Ignition alarm journal", "verdict": "confirm", "chip": "Confirmed",
                          "text": f"{a['source']}: “{a['event']}” from {str(a['active_ts'])[11:16]} to {str(a['clear_ts'])[11:16]}, covering {lot}."})
    if not root:
        steps.append({"station": passes[-2]["station"] if len(passes) >= 2 else last, "system": "Ignition tag history", "verdict": "clue", "chip": "Clue", "keepTag": True,
                      "text": f"No machine value outside its control-plan limit for {lot}. The cause is outside the tag data (maintenance, material or a slow drift); an engineer takes over."})
    affected, shipped = [], []
    if root:
        hits = c.out_of_limit(root["tag"])
        affected = sorted({h["lot"] for h in hits})
        shipped = c.deliveries(affected)
        where = Counter(d["kunnr"] for d in shipped)
        held = [l for l in affected if l not in {d["charg"] for d in shipped}]
        steps.append({"station": last, "system": "SAP deliveries", "verdict": "held", "chip": "Contained", "keepTag": True,
                      "text": f"{len(affected)} {plural(unit)} share the cause ({', '.join(affected)}). Hold {len(held)} in the plant; recall {len(shipped)} from "
                              + ", ".join(f"{k} ({n})" for k, n in where.items()) + "."})
    rule = c.stations.get(root["station"], {}).get("rule", "") if root else ""
    return {"steps": steps, "pulls": c.pulls, "root": {"station": root["station"], "tag": root["tag"]} if root else None, "affected": affected,
            "actions": [f"Stop the machine on its alarm at {c.stations.get(root['station'], {}).get('name', '')}" if root else "", f"Check night production against “{rule}”" if rule else "",
                        f"Alarm on {root['tag']} before it leaves its limit" if root else ""]}


TOOLS = [
    {"name": "complaint", "description": "The customer complaints in SAP QM for this plant: notification, batch (charg), customer, date, text.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "genealogy", "description": "Every station a batch passed through, with times (MES).", "input_schema": {"type": "object", "properties": {"lot": {"type": "string"}}, "required": ["lot"]}},
    {"name": "machine_values", "description": "Ignition tag values recorded for a batch, each with its station, unit, control-plan limits and whether it is outside them.", "input_schema": {"type": "object", "properties": {"lot": {"type": "string"}}, "required": ["lot"]}},
    {"name": "lab", "description": "Lab or sample-check results for a batch, and which tests the plant records at all.", "input_schema": {"type": "object", "properties": {"lot": {"type": "string"}}, "required": ["lot"]}},
    {"name": "alarms", "description": "The Ignition alarm journal: source, event, active and clear times.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "out_of_limit", "description": "All recorded readings outside their control-plan limits, optionally for one tag name (the last part of the tag path).", "input_schema": {"type": "object", "properties": {"tag": {"type": "string"}}}},
    {"name": "eco_changes", "description": "Engineering changes (ECOs) from PLM that went into production, each with a change-point test against this plant's batches (failures before and after it took effect).", "input_schema": {"type": "object", "properties": {}}},
    {"name": "spec", "description": "Search specifications, drawings, SOPs, PFMEA and the control plan; returns cited snippets.", "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "deliveries", "description": "SAP deliveries for a list of batches: which customer got which batch and when.", "input_schema": {"type": "object", "properties": {"lots": {"type": "array", "items": {"type": "string"}}}, "required": ["lots"]}},
]


async def claude_run(c: Ctx) -> dict:
    key = os.environ["ANTHROPIC_API_KEY"]
    st = "; ".join(f"{sid} = {c.stations[sid]['name']} (rule: {c.stations[sid]['rule']})" for sid in c.order)
    system = ("You are a quality engineer investigating a customer complaint in a manufacturing plant, using only the tools. Start from the complaint. "
              "Find the root cause, prove it with records, and scope every affected batch and where it went. A recent engineering change is a common competing cause: "
              "check eco_changes and rule it in or out with its change-point test. Use few tool calls. Station ids: " + st + ". "
              "When done, reply with JSON only: {\"steps\":[{\"station\":\"<station id>\",\"system\":\"<record source>\",\"verdict\":\"clue|clear|found|confirm|held\","
              "\"chip\":\"Clue|Ruled out|Found|Confirmed|Contained\",\"text\":\"<one sentence citing the record>\"}],\"root\":{\"station\":\"\",\"tag\":\"\"},"
              "\"affected\":[],\"actions\":[\"\"]}. 5 to 8 steps, in the order you found them; the last step is containment at the last station.")
    ask = f"Investigate customer complaint {c.focus} for this plant." if c.focus else "Investigate the latest customer complaint for this plant."
    msgs = [{"role": "user", "content": ask}]
    body = {"model": os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5"), "max_tokens": 1800, "system": system, "tools": TOOLS}
    async with httpx.AsyncClient() as h:
        for _ in range(12):
            r = await h.post("https://api.anthropic.com/v1/messages", json={**body, "messages": msgs}, timeout=90,
                             headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
            r.raise_for_status()
            out = r.json()
            msgs.append({"role": "assistant", "content": out["content"]})
            calls = [b for b in out["content"] if b.get("type") == "tool_use"]
            if not calls:
                text = "".join(b.get("text", "") for b in out["content"] if b.get("type") == "text")
                res = json.loads(text[text.find("{"): text.rfind("}") + 1])
                res["steps"] = [s for s in res.get("steps", []) if s.get("station") in c.stations and s.get("verdict") in ("clue", "clear", "found", "confirm", "held")]
                if res["steps"]:
                    res["steps"][-1]["keepTag"] = True
                res["pulls"] = c.pulls
                return res
            results = []
            for b in calls:
                fn = getattr(c, b["name"], None)
                try:
                    data = fn(**(b.get("input") or {})) if fn and b["name"] in {t["name"] for t in TOOLS} else {"error": "unknown tool"}
                except Exception as e:
                    data = {"error": type(e).__name__}
                results.append({"type": "tool_result", "tool_use_id": b["id"], "content": json.dumps(data, default=str)[:12000]})
            msgs.append({"role": "user", "content": results})
    raise RuntimeError("the agent did not finish")


async def run_investigation(p: str, complaint: str | None = None, mode: str = "auto") -> dict:
    """One investigation: of one complaint, or of the latest. mode "rules" skips the model (for replays without a budget)."""
    c = Ctx(p, complaint)
    head = c.complaint()
    meta = {"complaint": head[0]["qmnum"] if head else complaint, "lot": head[0]["charg"] if head else None}
    if os.environ.get("ANTHROPIC_API_KEY") and mode != "rules":
        try:
            return {"mode": "claude", **meta, **(await claude_run(c))}
        except Exception as e:
            c = Ctx(p, complaint)
            return {"mode": "rules", **meta, "fallback": f"Claude run failed ({type(e).__name__}); rule-based run shown.", **rules_run(c)}
    return {"mode": "rules", **meta, **rules_run(c)}


class Run(BaseModel):
    complaint: str | None = None
    mode: str = "auto"


@router.post("/api/plant/{p}/investigate")
async def investigate(p: str, body: Run | None = None):
    return await run_investigation(p, body.complaint if body else None, body.mode if body else "auto")
