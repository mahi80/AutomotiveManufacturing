"""HTTP API: open a case, read the draft, approve. Every access and decision goes to an append-only,
hash-chained approval log."""
from __future__ import annotations

import hashlib
import json
import time

from fastapi import FastAPI, HTTPException
from langgraph.types import Command

from ..agent.graph import build_graph
from ..query.sandbox import Staging


class ApprovalLog:
    def __init__(self):
        self.rows, self.last = [], "0" * 64

    def append(self, event: dict) -> str:
        body = json.dumps({**event, "ts": time.time(), "prev": self.last}, sort_keys=True, default=str)
        self.last = hashlib.sha256(body.encode()).hexdigest()
        self.rows.append({"hash": self.last, "body": body})
        return self.last


def create_app(db: Staging) -> FastAPI:
    app, graph, log = FastAPI(title="Quality investigation"), build_graph(), ApprovalLog()

    def cfg(case_id):
        return {"configurable": {"thread_id": case_id, "db": db}}

    @app.post("/cases/{complaint_id}")
    def open_case(complaint_id: str, user: str):
        log.append({"event": "open", "case": complaint_id, "user": user})
        graph.invoke({"case": {"complaint_id": complaint_id}}, cfg(complaint_id))
        return graph.get_state(cfg(complaint_id)).values.get("draft")

    @app.post("/cases/{complaint_id}/decision")
    def decide(complaint_id: str, user: str, decision: str, edits: dict | None = None):
        if decision not in ("approved", "rejected", "edited"):
            raise HTTPException(400, "decision must be approved, rejected or edited")
        h = log.append({"event": decision, "case": complaint_id, "user": user, "edits": edits})
        graph.invoke(Command(resume={"by": user, "decision": decision, "edits": edits, "log": h}), cfg(complaint_id))
        return {"logged": h}

    return app
