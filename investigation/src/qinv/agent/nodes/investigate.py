"""Nodes of the investigation loop: intake -> frame -> plan -> execute/update (loop) -> verify -> scope -> draft -> approve.

Deterministic logic decides what is true. An LLM (optional, `llm` in the run config) only proposes
extra hypotheses and wording; it never computes an answer from memory.
"""
from __future__ import annotations

from langchain_core.runnables import RunnableConfig
from langgraph.types import interrupt

from ...ledger.checker import check
from ...ledger.models import Evidence, Ledger
from ...report.eightd import draft_8d
from ..state import InvestigationState
from ..tools import records as T

STATION_NAMES = {"heading": "Cold heading", "furnace": "Heat-treatment furnace", "plating": "Plating",
                 "oven": "Baking oven", "inspect": "Final inspection"}
CONFIRM_RATIO = 0.6   # share of failing lots breached at a station, needed to confirm (bench-tuned)


def _db(config: RunnableConfig):
    return config["configurable"]["db"]


def intake(state: InvestigationState, config: RunnableConfig) -> dict:
    db = _db(config)
    case = T.resolve_case(db, state["case"]["complaint_id"])
    ledger = Ledger()
    ledger.add(Evidence(claim_id="c-case", claim=f"Complaint {case['complaint_id']} concerns batch {case['batch_id']}",
                        record_type="complaints", record_id=case["source_record"], field="batch_id", value=case["batch_id"]))
    lineage = {"backward": T.trace_genealogy(db, case["batch_id"], "backward")}
    return {"case": case, "ledger": ledger, "lineage": lineage,
            "budget": state.get("budget") or {"max_steps": 12, "steps": 0}}


def frame(state: InvestigationState, config: RunnableConfig) -> dict:
    """3-6 competing hypotheses: one per station the batch passed, plus incoming material. Never one guess."""
    db = _db(config)
    stations = {r["station"] for r in T.get_process_window(db, state["case"]["batch_id"])}
    hyps = [{"id": f"h-{s}", "cause_type": "process", "claim": f"{STATION_NAMES.get(s, s)} ran outside its limit while the lot was there",
             "station": s, "status": "open", "confidence": 0.0, "supports": [], "against": [], "next_test": "process_window"}
            for s in sorted(stations)]
    hyps.append({"id": "h-material", "cause_type": "material", "claim": "Incoming material caused the failure",
                 "station": None, "status": "open", "confidence": 0.0, "supports": [], "against": [], "next_test": "genealogy"})
    llm = config["configurable"].get("llm")
    if llm is not None:  # optional: extra hypotheses from the defect taxonomy and similar closed cases
        similar = T.find_similar_cases(db, state["case"].get("symptom", ""))
        hyps += llm.propose_hypotheses(state["case"], similar, existing=[h["claim"] for h in hyps])
    return {"hypotheses": hyps[:6] if len(hyps) > 6 else hyps}


def plan(state: InvestigationState, config: RunnableConfig) -> dict:
    """Most discriminating test first: stations where the failing batch actually breached a limit."""
    db = _db(config)
    breached = {r["station"] for r in T.get_process_window(db, state["case"]["batch_id"]) if r["signal"]}
    open_h = [h for h in state["hypotheses"] if h["status"] == "open"]
    rank = lambda h: 0 if h["station"] in breached else (1 if h["cause_type"] == "material" else 2)
    order = sorted(open_h, key=rank)
    return {"plan": [h["id"] for h in order]}


def execute_and_update(state: InvestigationState, config: RunnableConfig) -> dict:
    db = _db(config)
    hyps = [dict(h) for h in state["hypotheses"]]
    if not state["plan"]:
        return {}
    target = next(h for h in hyps if h["id"] == state["plan"][0])
    ledger = state["ledger"]
    batch = state["case"]["batch_id"]
    if target["cause_type"] == "process":
        window = [r for r in T.get_process_window(db, batch) if r["station"] == target["station"]]
        breaches = [r for r in window if r["signal"]]
        if breaches:
            b = breaches[0]
            cid = ledger.add(Evidence(claim_id=f"c-{target['id']}-breach",
                                      claim=f"{b['signal']} at {target['station']} was {b['value']} (limit {b['limit_lo']}-{b['limit_hi']}) while batch {batch} was there",
                                      record_type="process_signals", record_id=b["signal_record"], field="value", value=b["value"]))
            target["supports"].append(cid)
            failing = [batch] + [r["batch_id"] for r in state["case"].get("related_failures", [])]
            cmp = T.compare_lots(db, target["station"], failing)
            f, c = cmp["failing"], cmp["control"]
            ratio_f = f["breached"] / f["lots"] if f["lots"] else 0
            ratio_c = c["breached"] / c["lots"] if c["lots"] else 0
            target["confidence"] = round(ratio_f - ratio_c, 2)
            target["status"] = "confirmed" if ratio_f >= CONFIRM_RATIO and ratio_f > ratio_c else "open"
        else:
            target["status"] = "eliminated"
            if window:
                cid = ledger.add(Evidence(claim_id=f"c-{target['id']}-clean", critical=False,
                                          claim=f"No limit breach at {target['station']} while batch {batch} was there",
                                          record_type="process_steps", record_id=window[0]["step_record"], field="station",
                                          value=target["station"]))
                target["against"].append(cid)
    else:  # material: was any input batch accepted with a deviation or rejected at goods receipt?
        parents = [r["batch_id"] for r in state["lineage"]["backward"]]
        decisions = T.incoming_decisions(db, parents)
        flagged = [d for d in decisions if d["deviation"]]
        if flagged:
            d = flagged[0]
            cid = ledger.add(Evidence(claim_id=f"c-{target['id']}-gr", record_type="incoming_inspections",
                                      claim=f"Input batch {d['batch_id']} of lot {batch}: {d['meaning']} (usage decision {d['decision']})",
                                      record_id=d["source_record"], field="decision", value=d["decision"]))
            edge = next(r for r in state["lineage"]["backward"] if r["batch_id"] == d["batch_id"])
            cid2 = ledger.add(Evidence(claim_id=f"c-{target['id']}-used", record_type="batch_edges",
                                       claim=f"Lot {batch} was made from input batch {d['batch_id']} (order {edge['via_order']})",
                                       record_id=edge["source_record"], field="parent_batch", value=d["batch_id"]))
            target.update(status="confirmed", confidence=1.0, input_batch=d["batch_id"], supports=[cid, cid2],
                          claim=f"Input batch {d['batch_id']} ({d['meaning'].lower()}) caused the failure")
        else:
            target["status"] = "eliminated"
            for d in decisions:
                cid = ledger.add(Evidence(claim_id=f"c-{target['id']}-ok-{d['batch_id']}", critical=False, record_type="incoming_inspections",
                                          claim=f"Input batch {d['batch_id']} passed goods-receipt inspection (decision {d['decision']})",
                                          record_id=d["source_record"], field="decision", value=d["decision"]))
                target["against"].append(cid)
    target["next_test"] = None
    b = dict(state["budget"]); b["steps"] += 1
    return {"hypotheses": hyps, "ledger": ledger, "budget": b, "plan": state["plan"][1:]}


def route_after_update(state: InvestigationState) -> str:
    """Keep testing after a cause is confirmed, so the alternatives are eliminated with evidence too."""
    if state["budget"]["steps"] >= state["budget"]["max_steps"] or not state["plan"]:
        return "verify"          # all tested, or budget spent: verify what we have
    return "execute"


def verify(state: InvestigationState, config: RunnableConfig) -> dict:
    db = _db(config)
    failures = check(state["ledger"], lambda rt, rid, f: T.fetch_field(db, rt, rid, f))
    return {"verify_failures": failures}


def route_after_verify(state: InvestigationState) -> str:
    critical = [f for f in state["verify_failures"] if f["critical"]]
    if critical and state["budget"]["steps"] < state["budget"]["max_steps"]:
        return "plan"
    return "scope"


def scope(state: InvestigationState, config: RunnableConfig) -> dict:
    db = _db(config)
    confirmed = [h for h in state["hypotheses"] if h["status"] == "confirmed"]
    if not confirmed:
        return {"findings": {"confirmed": None, "scope": [], "rule": None,
                             "gaps": ["No cause confirmed within budget; open hypotheses listed for the engineer"]}}
    h = confirmed[0]
    if h["cause_type"] == "material":
        lots = T.compute_scope_material(db, h["input_batch"])
        rule = f"every lot made from input batch {h['input_batch']}"
    else:
        lots = T.compute_scope(db, h["station"])
        rule = f"every lot processed at {h['station']} while a signal was outside its limit"
    return {"findings": {"confirmed": h, "scope": lots, "rule": rule,
                         "gaps": [f["reason"] for f in state.get("verify_failures", [])]}}


def draft(state: InvestigationState, config: RunnableConfig) -> dict:
    return {"draft": draft_8d(state["case"], state["findings"], state["ledger"])}


def approve(state: InvestigationState, config: RunnableConfig) -> dict:
    if config["configurable"].get("auto_approve_for_tests"):
        return {"approval": {"by": "test", "decision": "approved"}}
    decision = interrupt({"draft": state["draft"], "ask": "Approve, edit or reject this 8D draft"})
    return {"approval": decision}
