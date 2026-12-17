"""Anonymous visitor signals: where people get stuck on the VERITAS site.

The page sends small events (no cookies, no personal data): which section was viewed, where a click did nothing,
repeated clicks, back-and-forth scrolling, long pauses, words people selected, questions asked and questions Nucleus
could not answer, and the nudges Nucleus showed. POST /api/insight/event is public and rate-limited;
GET /api/insight (the summary) is for the team, so the host app keeps it behind sign-in.
"""
from __future__ import annotations

import json
import os
import time
from collections import Counter, defaultdict, deque

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter()

KINDS = {"view", "hover", "rage", "dead", "thrash", "dwell", "select", "exit", "ask", "unanswered", "nudge", "nudge_open"}
CONFUSION = {"rage", "dead", "thrash", "dwell", "select", "unanswered"}
EVENTS: deque = deque(maxlen=5000)
LOG = os.environ.get("INSIGHT_LOG", "/tmp/veritas_insight.jsonl")
PER_VISITOR_HOUR = 300
_hits: dict[str, deque] = defaultdict(deque)


class Event(BaseModel):
    sid: str = Field(min_length=4, max_length=24, pattern=r"^[a-z0-9]+$")
    kind: str
    section: str = Field(default="", max_length=40)
    detail: str = Field(default="", max_length=160)


def _allow(who: str) -> bool:
    now = time.time(); q = _hits[who]
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= PER_VISITOR_HOUR:
        return False
    q.append(now)
    return True


@router.post("/api/insight/event", status_code=204)
def event(e: Event, request: Request):
    if e.kind not in KINDS:
        raise HTTPException(422, "unknown kind")
    if not _allow(request.client.host if request.client else "?"):
        raise HTTPException(429, "too many events")
    row = {"t": round(time.time()), "sid": e.sid, "kind": e.kind, "section": e.section, "detail": " ".join(e.detail.split())[:160]}
    EVENTS.append(row)
    try:
        with open(LOG, "a") as f:
            f.write(json.dumps(row) + "\n")
    except OSError:
        pass


@router.get("/api/insight")
def summary():
    ev = list(EVENTS)
    by_kind = Counter(e["kind"] for e in ev)
    confusion = Counter((e["section"] or "page", e["kind"]) for e in ev if e["kind"] in CONFUSION)
    by_section: dict[str, dict] = defaultdict(lambda: defaultdict(int))
    for (sec, k), n in confusion.items():
        by_section[sec][k] += n
    return {
        "visitors": len({e["sid"] for e in ev}),
        "events": len(ev),
        "by_kind": dict(by_kind),
        "unclear_sections": sorted(({"section": s, **d, "total": sum(d.values())} for s, d in by_section.items()), key=lambda r: -r["total"]),
        "selected_words": Counter(e["detail"].lower() for e in ev if e["kind"] == "select").most_common(20),
        "questions": Counter(e["detail"] for e in ev if e["kind"] == "ask").most_common(30),
        "unanswered": Counter(e["detail"] for e in ev if e["kind"] == "unanswered").most_common(20),
        "nudges_opened": by_kind.get("nudge_open", 0), "nudges_shown": by_kind.get("nudge", 0),
        "recent": ev[-50:],
    }
