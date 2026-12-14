"""Grader for hidden-cause cases. The same grader scores the simulated bench (Gate 0), blind replays of
a plant's closed cases (Gate 2), CI regressions, and gives the rewards for GRPO training (phase 2)."""
from __future__ import annotations


def f1(pred: set, truth: set) -> float:
    if not pred and not truth:
        return 1.0
    tp = len(pred & truth)
    p = tp / len(pred) if pred else 0.0
    r = tp / len(truth) if truth else 0.0
    return round(2 * p * r / (p + r), 3) if p + r else 0.0


def grade(result: dict, truth: dict) -> dict:
    """result: final graph state. truth: {"station": ..., "affected_lots": [...]}"""
    confirmed = (result.get("findings") or {}).get("confirmed") or {}
    scope = {l["batch_id"] for l in (result.get("findings") or {}).get("scope", [])}
    failures = result.get("verify_failures", [])
    score = {
        "cause_match": float((confirmed.get("cause_type") == truth.get("cause_type", "process")
                              and confirmed.get("station") == truth["station"]) if confirmed
                             else truth.get("cause_type") is None),
        "lot_f1": f1(scope, set(truth["affected_lots"])),
        "scope_recall": round(len(scope & set(truth["affected_lots"])) / len(truth["affected_lots"]), 3) if truth["affected_lots"] else float(not scope),
        "evidence_valid": float(not any(f["critical"] for f in failures)),
        "steps": result.get("budget", {}).get("steps"),
    }
    score["solved"] = score["cause_match"] == 1 and score["lot_f1"] >= 0.9 and score["evidence_valid"] == 1
    score["reward"] = round(0.4 * score["cause_match"] + 0.3 * score["lot_f1"] + 0.3 * score["evidence_valid"], 3)
    return score
