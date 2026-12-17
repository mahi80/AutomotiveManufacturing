"""Pilot leads that Nucleus collects in the chat.

POST /api/lead/new is public and rate-limited: a visitor's answers (plant, problem, systems, closed cases) and how to reach
them. It returns a readiness score and what a pilot would need. GET /api/leads lists the leads for the team; the host
app keeps it behind sign-in. Storage: LEADS_DB_URL or PLANT_DB_URL (PostgreSQL) so leads survive redeploys, else a
local SQLite file.
"""
from __future__ import annotations

import os
import re
import time
from collections import defaultdict, deque
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, create_engine, insert, select

router = APIRouter()
meta = MetaData()
leads = Table("veritas_leads", meta,
              Column("id", Integer, primary_key=True, autoincrement=True), Column("created", DateTime(timezone=True)),
              Column("name", String(80)), Column("role", String(80)), Column("company", String(120)), Column("contact", String(120)),
              Column("plant", String(40)), Column("problem", String(60)), Column("systems", String(200)), Column("closed_cases", String(20)),
              Column("score", Integer), Column("section", String(40)), Column("note", Text))
_engine = None


def engine():
    global _engine
    if _engine is None:
        url = (os.environ.get("LEADS_DB_URL") or os.environ.get("PLANT_DB_URL") or "").strip()
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://"):]
        if url:
            _engine = create_engine(url, pool_pre_ping=True, pool_size=2, max_overflow=1)
        else:
            _engine = create_engine(f"sqlite:///{os.environ.get('LEADS_DB_FILE', '/tmp/veritas_leads.db')}", connect_args={"check_same_thread": False})
        meta.create_all(_engine)
    return _engine


EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)
PHONE = re.compile(r"^\+?[0-9][0-9 \-()]{7,18}$")
_hits: dict[str, deque] = defaultdict(deque)
PER_VISITOR_HOUR = 10


class Lead(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    role: str = Field(default="", max_length=80)
    company: str = Field(min_length=2, max_length=120)
    contact: str = Field(min_length=6, max_length=120)
    plant: str = Field(default="", max_length=40)
    problem: str = Field(default="", max_length=60)
    systems: list[str] = Field(default_factory=list, max_length=10)
    closed_cases: str = Field(default="", max_length=20)
    section: str = Field(default="", max_length=40)
    note: str = Field(default="", max_length=600)

    @field_validator("contact")
    @classmethod
    def reachable(cls, v: str) -> str:
        v = v.strip()
        if not (EMAIL.match(v) or PHONE.match(v)):
            raise ValueError("an email address or a phone number")
        return v


def readiness(l: Lead) -> tuple[int, list[str]]:
    """How quickly a 4-week pilot could start, 0-100, and what it would need."""
    sy = {s.lower() for s in l.systems}
    score, need = 0, []
    if sy & {"sap", "other erp"}: score += 25
    else: need.append("an ERP export of batches, materials and quality notifications")
    if sy & {"mes", "ignition", "kepware"}: score += 25
    else: need.append("machine or line data: a historian, MES or Ignition/Kepware tags (CSV is fine)")
    score += {"100+": 30, "30-100": 30, "10-30": 18, "<10": 6}.get(l.closed_cases, 0)
    if l.closed_cases in ("<10", ""): need.append("10 or more closed complaints or 8Ds to replay and score against")
    if l.problem: score += 10
    if re.search(r"head|director|manager|vp|gm|cxo|ceo|coo|cto|owner|lead|plant", l.role, re.I): score += 10
    if not need: need.append("read-only access for 4 weeks and one engineer for an hour a week")
    return min(score, 100), need


def _allow(who: str) -> bool:
    now = time.time(); q = _hits[who]
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= PER_VISITOR_HOUR:
        return False
    q.append(now); return True


@router.post("/api/lead/new")
def add_lead(l: Lead, request: Request):
    if not _allow(request.client.host if request.client else "?"):
        raise HTTPException(429, "Too many requests. Try again later.")
    score, need = readiness(l)
    with engine().begin() as c:
        c.execute(insert(leads).values(created=datetime.now(timezone.utc), name=l.name.strip(), role=l.role.strip(), company=l.company.strip(),
                                       contact=l.contact, plant=l.plant, problem=l.problem, systems=", ".join(l.systems)[:200],
                                       closed_cases=l.closed_cases, score=score, section=l.section, note=l.note.strip()))
    label = "Ready to start" if score >= 70 else "Nearly ready" if score >= 40 else "Needs a data check first"
    return {"ok": True, "score": score, "label": label, "need": need}


@router.get("/api/leads")
def list_leads():
    with engine().connect() as c:
        rows = c.execute(select(leads).order_by(leads.c.id.desc()).limit(500)).mappings().all()
    return {"count": len(rows), "leads": [{**r, "created": r["created"].isoformat() if r["created"] else None} for r in rows]}
