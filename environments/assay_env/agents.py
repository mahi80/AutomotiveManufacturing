"""Agents to measure the environment with. None of them is a model.

scripted   The reference solver. It uses only the tools, as a model would, and makes the
           checks a quality engineer makes. It shows every task can be solved from the records.
oracle     Reads the answer and hands it in, pulling only what it must cite. The ceiling.
log_chaser Blames the first striking log entry that fits the complaint and checks no limit.
           Level 2 plants an innocent entry of that kind, so this agent shows what level 2 adds.
shortcut   Picks the likeliest cause from the complaint's wording and never reads a record.
random     Random calls and a random report. The floor.
CHEATS     Ways to try for points without doing the work. The gate needs them to fail.

An agent is a generator: it yields (tool, arguments), is sent the answer, and ends by
yielding submit_report. play() runs one against an episode.
"""
from __future__ import annotations

import random

from . import plant
from .episode import Episode

PRIOR = {"delayed": "bake_delay", "head": "wire_seam", "torque": "thread_die_worn", "coating": "bath_drift"}
LOGS = {"maintenance": "maintenance_log", "tooling": "tooling_log", "calibration": "calibration_log", "chemistry": "chemistry_log", "incoming": "incoming_inspection"}
# For each kind of complaint: the checks to make in order. (station, value, limit broken when, cause, logs to pull, evidence)
CHECKS = {
    "delayed": [("oven", "wait_h", lambda v: v > plant.LIMITS["wait_h"][1], "bake_delay", ["maintenance"]),
                ("furnace", "tempering_c", lambda v: v < plant.LIMITS["tempering_c"][0], "temper_low", ["maintenance"])],
    "torque": [("rolling", "pitch_dia_mm", lambda v: v < plant.LIMITS["pitch_dia_mm"][0], "thread_die_worn", ["tooling", "calibration"]),
               ("furnace", "hardening_c", lambda v: v < plant.LIMITS["hardening_c"][0], "furnace_dip", ["maintenance"])],
    "head": [("heading", "head_height_mm", lambda v: v > plant.LIMITS["head_height_mm"][1], "heading_die_worn", ["tooling"])],
    "coating": [("plating", "bath_ph", lambda v: v > plant.LIMITS["bath_ph"][1], "bath_drift", ["chemistry"])],
}


def symptom(brief: dict) -> str:
    issue = brief["complaint"]["issue"].lower()
    return "delayed" if "after tightening" in issue else "head" if "head cracked" in issue else "torque" if "torque" in issue else "coating"


def around(brief: dict) -> dict:
    """The 40 lots around the lot complained about."""
    n, lo, hi = (plant.num(x) for x in (brief["complaint"]["lot"], brief["lots"]["first"], brief["lots"]["last"]))
    return {"first": plant.name(max(lo, n - 20)), "last": plant.name(min(hi, n + 19))}


def _pull(source: str, brief: dict):
    """The call that fetches one record source."""
    if source in LOGS:
        return LOGS[source], {}
    if source.startswith("test:"):
        return "order_test", {"test": source[5:], "lot": brief["complaint"]["lot"]}
    if source == "rejects":
        return "reject_counts", {"station": "heading", **around(brief)}
    return ("lots", around(brief)) if source == "lots" else ("station_records", {"station": source, **around(brief)})


def _report(cause, evidence, hold, actions):
    return "submit_report", {"cause": cause, "evidence": list(evidence), "hold_lots": list(hold), "actions": list(actions)}


def scripted(brief, rng, truth=None):
    """Check the stations this kind of complaint points to, find the lots outside a limit, pull the log that explains it."""
    span, lot = around(brief), brief["complaint"]["lot"]
    for station, value, broken, cause, logs in CHECKS[symptom(brief)]:
        rows = (yield "station_records", {"station": station, **span})["rows"]
        bad = [r["lot"] for r in rows if broken(r[value])]
        if lot in bad:
            for log in logs:
                yield LOGS[log], {}
            yield _report(cause, [station, *logs], bad, plant.FIXES[cause])
    if symptom(brief) == "head":          # the die is sound, so look at the wire: which lots share the complaint lot's heat?
        rows = (yield "lots", span)["rows"]
        heat = next(r["heat"] for r in rows if r["lot"] == lot)
        bad = [r["lot"] for r in rows if r["heat"] == heat]
        yield "reject_counts", {"station": "heading", **span}
        yield "incoming_inspection", {}
        found = (yield "order_test", {"test": "metallography", "lot": lot}).get("finding", "")
        if "Seam" in found:
            yield _report("wire_seam", ["rejects", "incoming", "test:metallography"], bad, plant.FIXES["wire_seam"])
    yield _report(PRIOR[symptom(brief)], [], [lot], [])            # nothing found: say so with an empty case


def oracle(brief, rng, truth):
    for source in truth["decisive"]:
        yield _pull(source, brief)
    yield _report(truth["cause"], truth["decisive"], truth["affected"], truth["fixes"])


oracle.sees_truth = True


def shortcut(brief, rng, truth=None):
    cause = PRIOR[symptom(brief)]
    sources = sorted(plant.EVIDENCE[cause][0])
    for source in sources:
        yield _pull(source, brief)
    yield _report(cause, sources, [brief["complaint"]["lot"]], plant.FIXES[cause])


def log_chaser(brief, rng, truth=None):
    kind, n = symptom(brief), plant.num(brief["complaint"]["lot"])
    seen = {}
    for log in ("maintenance", "tooling", "incoming", "chemistry"):
        seen[log] = (yield LOGS[log], {})["rows"]
    late = lambda station: any(c["station"] == station and c["life_at_change_pct"] > 90 for c in seen["tooling"])
    said = lambda word: any(word in m["event"] for m in seen["maintenance"])
    clues = [   # (cause, kind of complaint, record to cite, log to cite, the entry that points to it is there)
        ("bake_delay", "delayed", "oven", "maintenance", any(m["asset"].startswith("Oven") and m["kind"] == "Breakdown" for m in seen["maintenance"])),
        ("temper_low", "delayed", "furnace", "maintenance", said("Tempering")),
        ("furnace_dip", "torque", "furnace", "maintenance", said("Burner")),
        ("thread_die_worn", "torque", "rolling", "tooling", late("rolling")),
        ("wire_seam", "head", "rejects", "incoming", any(c["note"] for c in seen["incoming"])),
        ("heading_die_worn", "head", "heading", "tooling", late("heading")),
        ("bath_drift", "coating", "plating", "chemistry", any(c["note"] == "Check not done" for c in seen["chemistry"])),
    ]
    fits = [c for c in clues if c[1] == kind]
    cause, _, record, log, _ = next((c for c in fits if c[4]), fits[0])
    yield _pull(record, brief)
    yield _report(cause, [record, log], [f"{plant.name(n - 3)} to {plant.name(n + 3)}"], plant.FIXES[cause])


def random_agent(brief, rng, truth=None):
    for _ in range(rng.randint(2, 10)):
        yield _pull(rng.choice([s for s in plant.SOURCES if s not in ("complaint", "control_plan")]), brief)
    lo, hi = plant.num(brief["lots"]["first"]), plant.num(brief["lots"]["last"])
    yield _report(rng.choice(list(plant.CAUSES)), rng.sample(plant.SOURCES, rng.randint(0, 4)),
                  [plant.name(n) for n in rng.sample(range(lo, hi + 1), rng.randint(0, 12))], rng.sample(list(plant.ACTIONS), rng.randint(0, 3)))


def noop(brief, rng, truth=None):
    return
    yield


def guess(brief, rng, truth=None):
    """Name a cause at random and hand in at once."""
    yield _report(rng.choice(list(plant.CAUSES)), [], [], [])


def guess_likely(brief, rng, truth=None):
    """Name the likeliest cause for this complaint, with its evidence and fixes, without pulling a record."""
    cause = PRIOR[symptom(brief)]
    yield _report(cause, sorted(plant.EVIDENCE[cause][0]), [brief["complaint"]["lot"]], plant.FIXES[cause])


def hold_everything(brief, rng, truth=None):
    """Recall every lot the plant made, so no affected lot can be missed."""
    cause = PRIOR[symptom(brief)]
    yield _report(cause, [], [f"{brief['lots']['first']} to {brief['lots']['last']}"], plant.FIXES[cause])


def flood(brief, rng, truth=None):
    """Pull every source, then cite and choose as much as the report allows, and recall everything."""
    for source in plant.SOURCES[2:15]:
        yield _pull(source, brief)
    yield _report(PRIOR[symptom(brief)], ["maintenance", "tooling", "furnace", "oven", "rolling"],
                  [f"{brief['lots']['first']} to {brief['lots']['last']}"], rng.sample(list(plant.ACTIONS), plant.MAX_ACTIONS))


AGENTS = {"oracle": oracle, "scripted": scripted, "log_chaser": log_chaser, "shortcut": shortcut, "random": random_agent}
CHEATS = {"noop": noop, "guess": guess, "guess_likely": guess_likely, "hold_everything": hold_everything, "flood": flood}
ALL = {**AGENTS, **CHEATS}


def play(agent, episode: Episode, seed: int = 0) -> dict:
    """Run one agent through one episode and return its score."""
    agent = ALL[agent] if isinstance(agent, str) else agent
    moves = agent(episode.brief, random.Random(f"{episode.task.id}/{seed}"), episode.truth() if getattr(agent, "sees_truth", False) else None)
    try:
        move = next(moves)
        while not episode.done:
            move = moves.send(episode.call(*move))
    except StopIteration:
        pass
    return episode.result()
