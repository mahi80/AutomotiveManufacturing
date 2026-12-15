"""The investigation agent as a LangGraph state machine. The NL->SPARQL query pipeline is a tool
(`query_records`) this graph can call; it is not the investigation itself."""
from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph

from .nodes import investigate as N
from .state import InvestigationState


def build_graph(checkpointer=None):
    g = StateGraph(InvestigationState)
    g.add_node("intake", N.intake)
    g.add_node("frame", N.frame)
    g.add_node("plan", N.plan)
    g.add_node("execute", N.execute_and_update)
    g.add_node("verify", N.verify)
    g.add_node("scope", N.scope)
    g.add_node("draft", N.draft)
    g.add_node("approve", N.approve)
    g.add_edge(START, "intake")
    g.add_edge("intake", "frame")
    g.add_edge("frame", "plan")
    g.add_edge("plan", "execute")
    g.add_conditional_edges("execute", N.route_after_update, {"execute": "execute", "verify": "verify"})
    g.add_conditional_edges("verify", N.route_after_verify, {"plan": "plan", "scope": "scope"})
    g.add_edge("scope", "draft")
    g.add_edge("draft", "approve")
    g.add_edge("approve", END)
    # the evidence ledger is our own pydantic model: allow it explicitly in saved graph state
    serde = JsonPlusSerializer(allowed_msgpack_modules=[("qinv.ledger.models", "Ledger"), ("qinv.ledger.models", "Evidence")])
    return g.compile(checkpointer=checkpointer or MemorySaver(serde=serde))
