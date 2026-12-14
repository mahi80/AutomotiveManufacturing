"""Evidence ledger: every factual statement carries a machine-checkable reference."""
from __future__ import annotations

from pydantic import BaseModel, Field


class Evidence(BaseModel):
    claim_id: str
    claim: str
    record_type: str          # e.g. "QMEL", "MCH1", "batch_edges", "ignition.tag_history"
    record_id: str            # the source key, e.g. "000300001234" or "MAT1|B0412"
    field: str
    value: str | float | int | None
    critical: bool = True     # critical claims must verify before a human sees the draft


class Ledger(BaseModel):
    items: dict[str, Evidence] = Field(default_factory=dict)

    def add(self, ev: Evidence) -> str:
        self.items[ev.claim_id] = ev
        return ev.claim_id

    def cited(self, claim_ids: list[str]) -> list[Evidence]:
        return [self.items[c] for c in claim_ids if c in self.items]
