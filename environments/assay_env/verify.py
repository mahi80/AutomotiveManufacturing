"""Score one investigation against what the simulator knows.

It follows the twin's score_run (twin/sim/sim/core.py): root cause 40, evidence 15,
containment 20, corrective action 15, efficiency 10. Five things are tighter here, because
an agent in training will find any way to points that does not need the work:

  root cause   the right cause earns its points only as far as the report shows it: it must
               cite the record that shows the fault and the log that explains it
  evidence     a cited source counts only if the agent pulled it, and citing sources that
               do not bear on the cause costs points
  action       each wrong action costs 5
  efficiency   counts only when the cause is right and shown, so guessing fast earns nothing
  containment  lots a careful engineer might also hold are neither asked for nor punished

Solved is stricter than the points. It needs the right cause, every affected lot held, a sound report, and a hold that is not a
recall of everything: at most SPARE lots held that the fault did not touch. Without that last part, naming the likeliest cause
and holding the whole plant counts as solved whenever the guess is right, because no lot can then be missed.
"""
from __future__ import annotations

import math

WEIGHTS = {"root": 40, "evidence": 15, "containment": 20, "action": 15, "efficiency": 10}
NEUTRAL = {"complaint", "control_plan", "lots"}          # always fair to cite; they neither earn nor cost. A plant's kit names its own
FREE_PULLS, SOLVED_AT = 6, 80
SPARE = 2                    # lots held for no reason that a solved investigation may have: one either side of a run whose ends are unclear


def verify(truth: dict, report: dict | None, used: dict) -> dict:
    """truth: the planted fault. report: what the agent handed in, or None. used: {"pulls", "tests", "sources", and the plant's "neutral" sources}."""
    if not report:
        return {**dict.fromkeys(WEIGHTS, 0), "total": 0, "reward": 0.0, "solved": False, "missed": sorted(truth["affected"]),
                "needless": [], "wrong_actions": [], "weak_evidence": [], "note": "No report was handed in"}
    affected, held = set(truth["affected"]), set(report["hold_lots"])
    missed, needless = affected - held, held - affected - set(truth["tolerated"])
    right = report["cause"] == truth["cause"]
    cited = [c for c in dict.fromkeys(report["evidence"]) if c not in used.get("neutral", NEUTRAL)]
    good = [c for c in cited if c in truth["supporting"] and c in used["sources"]]
    precision = len(good) / len(cited) if cited else 0.0
    recall = len(set(good) & set(truth["decisive"])) / len(truth["decisive"])
    root = round(WEIGHTS["root"] * recall) if right else 0
    evidence = round(WEIGHTS["evidence"] * precision * recall) if right else 0

    containment = max(0, round(WEIGHTS["containment"] * len(affected & held) / len(affected)
                               - 3.5 * len(missed & set(truth["at_customer"])) - len(needless)))
    chosen, fixes = set(report["actions"]), set(truth["fixes"])
    action = max(0, round(WEIGHTS["action"] * len(chosen & fixes) / len(fixes) - 5 * len(chosen - fixes)))
    efficiency = max(0, WEIGHTS["efficiency"] - math.ceil(max(0, used["pulls"] - FREE_PULLS) / 3) - 2 * used["tests"]) if root and evidence else 0

    points = {"root": root, "evidence": evidence, "containment": containment, "action": action, "efficiency": efficiency}
    total = sum(points.values())
    return {**points, "total": total, "reward": total / 100,
            # Solved means what a customer would accept: the right cause, every affected lot held, and a sound report.
            # A lot missed in the store counts too, because it ships next. So does a hold far wider than the fault:
            # recalling everything misses nothing and shows nothing.
            "solved": right and not missed and len(needless) <= SPARE and total >= SOLVED_AT,
            "missed": sorted(missed), "needless": sorted(needless), "wrong_actions": sorted(chosen - fixes),
            "weak_evidence": [c for c in cited if c not in good]}
