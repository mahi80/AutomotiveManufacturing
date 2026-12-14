"""Deterministic evidence checker. Re-fetches each cited record and compares the field value.

The LLM never sits in this path: a claim passes only if the record says what the claim says.
"""
from __future__ import annotations

from typing import Callable, Protocol

from .models import Evidence, Ledger


class RecordFetcher(Protocol):
    def __call__(self, record_type: str, record_id: str, field: str): ...


def _same(a, b) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= 1e-9 * max(1.0, abs(float(a)))
    return str(a).strip() == str(b).strip()


def check(ledger: Ledger, fetch: Callable[[str, str, str], object]) -> list[dict]:
    """Returns one failure per evidence item that cannot be confirmed. Empty list = all verified."""
    failures = []
    for ev in ledger.items.values():
        try:
            actual = fetch(ev.record_type, ev.record_id, ev.field)
        except KeyError:
            failures.append({"claim_id": ev.claim_id, "reason": "record not found", "critical": ev.critical})
            continue
        if not _same(actual, ev.value):
            failures.append({"claim_id": ev.claim_id, "reason": f"field {ev.field} is {actual!r}, claim says {ev.value!r}",
                             "critical": ev.critical})
    return failures


def unsupported(statements: list[dict], ledger: Ledger) -> list[str]:
    """Statements in a draft that cite nothing, or cite claim ids not in the ledger."""
    bad = []
    for s in statements:
        cites = s.get("cites", [])
        if s.get("critical", True) and (not cites or any(c not in ledger.items for c in cites)):
            bad.append(s["text"])
    return bad
