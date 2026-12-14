"""Run-time "GRPO-style" selection: sample K candidate queries, score each with a verifiable reward,
keep the best, and store winners in a good-query library.

This is best-of-K with group-relative scores at inference time; no model weights change here.
Real GRPO training (weights change) is phase 2: see train/grpo/.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean, pstdev
from typing import Callable

from ..query.sandbox import Staging
from ..query.validator import QueryRejected


@dataclass
class Candidate:
    sql: str
    reward: float = 0.0
    advantage: float = 0.0
    parts: dict = field(default_factory=dict)


def reward(sql: str, db: Staging, expected_columns: set[str]) -> tuple[float, dict]:
    """Verifiable reward: parses and passes the AST validator, executes, returns rows, has the needed columns."""
    parts = {"valid": 0.0, "executes": 0.0, "rows": 0.0, "columns": 0.0}
    try:
        rows = db.run(sql)
        parts["valid"] = parts["executes"] = 1.0
    except QueryRejected:
        return 0.0, parts
    except Exception:
        parts["valid"] = 1.0
        return 0.2, parts
    parts["rows"] = 1.0 if rows else 0.0
    cols = set(rows[0]) if rows else set()
    parts["columns"] = len(cols & expected_columns) / len(expected_columns) if expected_columns else 1.0
    w = {"valid": 0.2, "executes": 0.2, "rows": 0.2, "columns": 0.4}
    return round(sum(w[k] * v for k, v in parts.items()), 3), parts


def select_best(generate: Callable[[int, float], list[str]], db: Staging, expected_columns: set[str],
                k: int = 5, temperature: float = 0.7) -> Candidate:
    """generate(k, temperature) returns K candidate SQL strings (from any LLM)."""
    cands = [Candidate(sql) for sql in generate(k, temperature)]
    for c in cands:
        c.reward, c.parts = reward(c.sql, db, expected_columns)
    mu, sd = mean(c.reward for c in cands), pstdev(c.reward for c in cands) or 1.0
    for c in cands:
        c.advantage = round((c.reward - mu) / sd, 3)     # group-relative, as in GRPO
    return max(cands, key=lambda c: c.reward)


class QueryLibrary:
    """Winners with reward >= threshold, reused as hints for similar questions."""

    def __init__(self, threshold: float = 0.85):
        self.threshold, self.items = threshold, []

    def add(self, question: str, c: Candidate) -> bool:
        if c.reward >= self.threshold:
            self.items.append({"question": question, "sql": c.sql, "reward": c.reward})
            return True
        return False
