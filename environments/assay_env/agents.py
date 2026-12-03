"""Agents to measure the environment with. None of them is a model.

scripted   The plant's reference solver. It uses only the tools, as a model would, and makes
           the checks a quality engineer makes. It shows every task can be solved from the records.
oracle     Reads the answer and hands it in, pulling only what it must cite. The ceiling.
log_chaser Blames the first striking log entry that fits the complaint and checks no limit.
           Level 2 plants an innocent entry of that kind, so this agent shows what level 2 adds.
shortcut   Picks the likeliest cause from the complaint's wording and never reads a record.
random     Random calls and a random report. The floor.
CHEATS     Ways to try for points without doing the work. The gate needs them to fail.

An agent is a generator: it yields (tool, arguments), is sent the answer, and ends by
yielding submit_report. play() runs one against an episode. What differs from plant to
plant (the checks, the likeliest causes, which call fetches which source) lives in the
plant's kit.
"""
from __future__ import annotations

import random

from . import plants, toolkit
from .episode import Episode


def kit_of(brief: dict):
    return plants.get(brief["plant"])


def around(brief: dict) -> dict:
    """The 40 lots around the lot complained about."""
    return toolkit.around(brief, kit_of(brief).W)


def scripted(brief, rng, truth=None):
    yield from kit_of(brief).scripted(brief, rng, truth)


def log_chaser(brief, rng, truth=None):
    yield from kit_of(brief).log_chaser(brief, rng, truth)


def oracle(brief, rng, truth):
    kit = kit_of(brief)
    for source in truth["decisive"]:
        yield kit.pull(source, brief)
    yield kit.report(truth["cause"], truth["decisive"], truth["affected"], truth["fixes"])


oracle.sees_truth = True


def shortcut(brief, rng, truth=None):
    kit = kit_of(brief)
    cause = kit.PRIOR[kit.symptom(brief)]
    sources = sorted(kit.W.EVIDENCE[cause][0])
    for source in sources:
        yield kit.pull(source, brief)
    yield kit.report(cause, sources, [brief["complaint"]["lot"]], kit.W.FIXES[cause])


def random_agent(brief, rng, truth=None):
    kit = kit_of(brief)
    W = kit.W
    for _ in range(rng.randint(2, 10)):
        yield kit.pull(rng.choice([s for s in W.SOURCES if s not in (kit.GIVEN, kit.LIMITS_DOC)]), brief)
    lo, hi = W.num(brief["lots"]["first"]), W.num(brief["lots"]["last"])
    yield kit.report(rng.choice(list(W.CAUSES)), rng.sample(W.SOURCES, rng.randint(0, 4)),
                     [W.name(n) for n in rng.sample(range(lo, hi + 1), rng.randint(0, 12))], rng.sample(list(W.ACTIONS), rng.randint(0, 3)))


def noop(brief, rng, truth=None):
    return
    yield


def guess(brief, rng, truth=None):
    """Name a cause at random and hand in at once."""
    kit = kit_of(brief)
    yield kit.report(rng.choice(list(kit.W.CAUSES)), [], [], [])


def guess_likely(brief, rng, truth=None):
    """Name the likeliest cause for this complaint, with its evidence and fixes, without pulling a record."""
    kit = kit_of(brief)
    cause = kit.PRIOR[kit.symptom(brief)]
    yield kit.report(cause, sorted(kit.W.EVIDENCE[cause][0]), [brief["complaint"]["lot"]], kit.W.FIXES[cause])


def hold_everything(brief, rng, truth=None):
    """Recall every lot the plant made, so no affected lot can be missed."""
    kit = kit_of(brief)
    cause = kit.PRIOR[kit.symptom(brief)]
    yield kit.report(cause, [], [f"{brief['lots']['first']} to {brief['lots']['last']}"], kit.W.FIXES[cause])


def flood(brief, rng, truth=None):
    """Pull every source, then cite and choose as much as the report allows, and recall everything."""
    kit = kit_of(brief)
    for source in [s for s in kit.W.SOURCES if s not in (kit.GIVEN, kit.LIMITS_DOC) and not s.startswith("test:")]:
        yield kit.pull(source, brief)
    yield kit.report(kit.PRIOR[kit.symptom(brief)], kit.FLOOD, [f"{brief['lots']['first']} to {brief['lots']['last']}"],
                     rng.sample(list(kit.W.ACTIONS), kit.W.MAX_ACTIONS))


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
