"""8D draft. Every statement carries the claim ids it rests on; the checker rejects uncited critical statements."""
from __future__ import annotations

from ..ledger.models import Ledger


def draft_8d(case: dict, findings: dict, ledger: Ledger) -> dict:
    h = findings.get("confirmed")
    held = [l for l in findings.get("scope", []) if l["status"] == "in plant"]
    shipped = [l for l in findings.get("scope", []) if l["status"] == "shipped"]
    s = lambda text, cites, critical=True: {"text": text, "cites": cites, "critical": critical}
    return {
        "D2_problem": [s(f"Complaint {case['complaint_id']}: {case.get('symptom', '')} on batch {case['batch_id']}", ["c-case"])],
        "D3_containment": [s(f"Hold {len(held)} lots in plant; {len(shipped)} lots already shipped to "
                             f"{len({l['customer_id'] for l in shipped})} customers", h["supports"] if h else [])],
        "D4_root_cause": [s(h["claim"], h["supports"])] if h else [s("Root cause not confirmed; see open questions", [], False)],
        "D5_D7_actions": [s("Corrective and preventive actions: to be written by the quality engineer", [], False)],
        "scope_rule": findings.get("rule"),
        "gaps": findings.get("gaps", []),
    }
