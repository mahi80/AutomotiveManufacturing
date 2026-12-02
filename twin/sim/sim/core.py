"""Shared pieces for the virtual plants: clocks, sampling, yield maths and the run scorer."""
from __future__ import annotations

import math
from datetime import datetime, timedelta

DAY1 = datetime(2026, 1, 5)          # a Monday


def at(day: int, hour: int, minute: int = 0) -> datetime:
    return DAY1 + timedelta(days=day - 1, hours=hour, minutes=minute)


def clock(t: datetime) -> str:
    day = (t.date() - DAY1.date()).days + 1
    return f"Day {day} {t:%H:%M}".replace("Day -", "Day −")


def span(hours: float) -> str:
    """6.75 -> '6 h 45'"""
    m = round(hours * 60)
    return f"{m // 60} h {m % 60:02d}"


def hours_between(a: datetime, b: datetime) -> float:
    return (b - a).total_seconds() / 3600


def split(rng, n: int, weights: dict[str, float]) -> dict[str, int]:
    """Share n rejects between reasons."""
    out = dict.fromkeys(weights, 0)
    if n and weights:
        for name in rng.choices(list(weights), weights=list(weights.values()), k=n):
            out[name] += 1
    return out


def pareto(counts: dict[str, int]) -> list[dict]:
    total = sum(counts.values())
    rows = sorted(((n, name) for name, n in counts.items() if n), reverse=True)
    return [{"name": name, "pct": round(100 * n / total)} for n, name in rows] if total else []


def window_stats(units: list[dict], t: datetime, hours: int = 24) -> dict:
    """Yield, scrap and cost of poor quality over the hours before t.

    A unit is one lot at one station:
    {"t", "qty", "rejects": {reason: n}, "scrap": n, "value": rupees lost per scrapped part, "rework": rupees per reworked part}
    """
    inside = [u for u in units if t - timedelta(hours=hours) < u["t"] <= t]
    qty = sum(u["qty"] for u in inside)
    if not qty:
        return {"fpy": None, "scrap": None, "copq": 0, "pareto": [], "rejects": 0, "scrapped": 0}
    rejects, scrap, cost, counts = 0, 0, 0.0, {}
    for u in inside:
        r = sum(u["rejects"].values())
        rejects, scrap = rejects + r, scrap + u["scrap"]
        cost += u["scrap"] * u["value"] + (r - u["scrap"]) * u["rework"]
        for name, n in u["rejects"].items():
            counts[name] = counts.get(name, 0) + n
    return {"fpy": round(100 * (1 - rejects / qty), 1), "scrap": round(100 * scrap / qty, 1),
            "copq": round(cost / 1000 * 24 / hours), "pareto": pareto(counts), "rejects": rejects, "scrapped": scrap}


def runs(ids: list[str]) -> list[str]:
    """['L-0409', 'L-0410', 'L-0412'] -> ['L-0409 to L-0410', 'L-0412']"""
    out: list[str] = []
    first = last = None
    for i in sorted(ids, key=lambda s: int(s.split("-")[1])):
        if last is not None and int(i.split("-")[1]) == int(last.split("-")[1]) + 1:
            last = i
            continue
        if first is not None:
            out.append(first if first == last else f"{first} to {last}")
        first = last = i
    if first is not None:
        out.append(first if first == last else f"{first} to {last}")
    return out


def trend(title: str, unit: str, points: list[tuple[str, float, bool]], lo: float | None = None, hi: float | None = None) -> dict:
    return {"title": title, "unit": unit, "lo": lo, "hi": hi,
            "points": [{"x": x, "y": round(y, 3), "bad": bool(bad)} for x, y, bad in points]}


def score_run(truth: dict, run: dict) -> dict:
    """Score one investigation against what the simulator knows.

    truth: {"cause", "affected", "at_customer", "fixes", "supporting"}
    run:   {"cause", "cited", "held", "actions", "pulls", "tests"}

    Root cause 40 · evidence 15 · containment 20 · corrective action 15 · efficiency 10.
    Containment loses 3.5 for each affected lot left at a customer and 1 for each lot held needlessly.
    Efficiency loses 1 for every 3 record pulls beyond 6, and 2 for every test ordered.
    """
    affected, held = set(truth["affected"]), set(run["held"])
    missed = affected - held
    good = [c for c in run["cited"] if c in truth["supporting"]]
    root = 40 if run["cause"] == truth["cause"] else 0
    points = {
        "root": root,
        "evidence": round(15 * len(good) / len(run["cited"])) if run["cited"] and root else 0,
        "containment": max(0, round(20 * len(affected & held) / len(affected)
                                    - 3.5 * len(missed & set(truth["at_customer"])) - len(held - affected))),
        "action": round(15 * len(set(run["actions"]) & set(truth["fixes"])) / len(truth["fixes"])),
        "efficiency": max(0, 10 - max(0, math.ceil((run["pulls"] - 6) / 3)) - 2 * run["tests"]),
    }
    return {**points, "total": sum(points.values()), "missed": sorted(missed),
            "weak": [c for c in run["cited"] if c not in good]}


def tri(f) -> list:
    """One value for each of the three moments."""
    return [f(0), f(1), f(2)]
