"""State of one investigation, carried through the LangGraph state machine."""
from __future__ import annotations

from typing import Literal, TypedDict

from ..ledger.models import Ledger


class Hypothesis(TypedDict):
    id: str
    cause_type: str                 # "process" | "material" | "inspection" | "usage"
    claim: str                      # e.g. "Baking oven breach caused the failure"
    station: str | None
    status: Literal["open", "confirmed", "eliminated"]
    confidence: float
    supports: list[str]             # claim ids in the ledger
    against: list[str]
    next_test: str | None


class Budget(TypedDict):
    max_steps: int
    steps: int


class InvestigationState(TypedDict, total=False):
    case: dict                      # complaint_id, batch_id, customer, symptom, deadline
    lineage: dict                   # backward / forward genealogy
    hypotheses: list[Hypothesis]
    ledger: Ledger
    plan: list[str]                 # hypothesis ids queued for testing, most discriminating first
    budget: Budget
    verify_failures: list[dict]
    findings: dict                  # confirmed cause, scope, gaps
    draft: dict                     # 8D sections with cited statements
    approval: dict                  # who approved, diff, when
