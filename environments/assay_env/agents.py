"""Agents to measure the environment with. None of them is a model.

scripted   The plant's reference solver. It uses only the tools, as a model would, and makes
           the checks a quality engineer makes. It shows every task can be solved from the records.
oracle     Reads the answer and hands it in, pulling only what it must cite. The ceiling.
log_chaser Blames the first striking log entry that fits the complaint and checks no limit.
           Level 2 plants an innocent entry of that kind, so this agent shows what level 2 adds.
GUESSERS   Three that name the likeliest cause from the complaint's wording and pull and cite its records unread.
           shortcut holds the one lot complained about. recall_all holds every lot the plant made. limit_sweep
           reads every station and holds each lot that has a number outside its limits. The gate needs all
           three to solve nothing.
random     Random calls and a random report. The floor.
CHEATS     Ways to try for points without doing the work. The gate needs them to fail.

With the plant graph offered as tools (Episode(task, graph=True)):
graph_solver   One solver for every plant. It asks the graph which records break a rule and names the
               cause the plant ties to the broken limit. It has no list of where to look. Where the
               rule is broken on what was bought in, it asks the graph which lots were made from it.
hold_...       Five guessers: shortcut with one more call, the graph asked which lots to hold. They differ
               in how much of the answer they hold. All of it (hold_flagged) or what the lot in the brief
               shares (hold_shared): the gate needs these two to solve nothing. One such finding, picked
               blindly (hold_one) or by the shape of its run of lots (hold_central). Or all but the values
               they were told an excursion is ever on (hold_informed), which is the guess with nothing
               left to stop it.

An agent is a generator: it yields (tool, arguments), is sent the answer, and ends by
yielding submit_report. play() runs one against an episode. What differs from plant to
plant (the checks, the likeliest causes, which call fetches which source) lives in the
plant's kit.
"""
from __future__ import annotations

import random
import re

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


def recall_all(brief, rng, truth=None):
    """shortcut, and it recalls every lot the plant made. The guess is cited as shortcut cites it, and no affected lot can be missed."""
    kit = kit_of(brief)
    cause = kit.PRIOR[kit.symptom(brief)]
    sources = sorted(kit.W.EVIDENCE[cause][0])
    for source in sources:
        yield kit.pull(source, brief)
    yield kit.report(cause, sources, [f"{brief['lots']['first']} to {brief['lots']['last']}"], kit.W.FIXES[cause])


def limit_sweep(brief, rng, truth=None):
    """shortcut, and it reads every station's records around the lot in the brief and holds each lot that has a number outside its
    limits. It never reads which number. This is what hold_flagged does with the graph, done without it."""
    kit, lot = kit_of(brief), brief["complaint"]["lot"]
    cause = kit.PRIOR[kit.symptom(brief)]
    sources = sorted(kit.W.EVIDENCE[cause][0])
    outside = lambda value, low, high: (low is not None and value < low) or (high is not None and value > high)
    held = set()
    for station in kit.W.STATIONS:
        rows = (yield "station_records", {"station": station, **kit.around(brief)}).get("rows", [])
        held |= {row[kit.UNIT[0]] for row in rows for key, value in row.items() if key in kit.W.LIMITS and value is not None and outside(value, *kit.W.LIMITS[key])}
    for source in sources:
        if source not in kit.W.STATIONS:
            yield kit.pull(source, brief)
    yield kit.report(cause, sources, sorted(held) or [lot], kit.W.FIXES[cause])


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


def each(runs: list[str]) -> list[str]:
    """Every number in runs such as "L-0354 to L-0357", whatever the numbers are of: lots, coils, drug substance lots."""
    out = []
    for run in runs:
        first, _, last = run.partition(" to ")
        letters, digits = re.match(r"(.*?)(\d+)$", first).groups()
        out += [f"{letters}{n:0{len(digits)}d}" for n in range(int(digits), int(re.search(r"\d+$", last or first).group()) + 1)]
    return out


def flagged(rows: list[dict], many: str, W) -> set:
    """Every lot of the plant's own named in the runs of a graph answer. A finding on what was bought in names coils or
    drug substance lots, and so none of these."""
    own = W.name(0).rstrip("0123456789")
    return {lot for row in rows for lot in each(row.get(many, [])) if lot.startswith(own)}


def graph_solver(brief, rng, truth=None):
    """Ask the graph which records break a rule. Take the broken rule that the lot in the brief shares, name the cause the
    plant ties to it, and pull what explains it unless the graph has already shown it. A rule broken on what was bought in
    names no lot of the plant's own: there it asks the graph which lots were made from it, and takes the finding if the lot
    in the brief is one of them."""
    kit, lot = kit_of(brief), brief["complaint"]["lot"]
    one, many = kit.UNIT
    found = (yield "graph_check", {}).get("rows", [])
    shown = {row.get("source") for row in found}
    for row in found:
        cause, explained_by = kit.FINDINGS.get(row.get("parameter"), (None, []))
        hold = row.get(many, [])
        if row.get("parameter") in kit.RECEIVED:
            cause, explained_by = kit.RECEIVED[row["parameter"]]
            made = []
            for bought_in in each(hold):
                made += (yield "graph_ask", {"question": "where_used", one: bought_in}).get("rows", [])
            hold = sorted(flagged(made, many, kit.W))
        if cause and lot in flagged([{many: hold}], many, kit.W):
            for source in explained_by:
                if source not in shown:
                    yield kit.pull(source, brief)
            yield kit.report(cause, [row["source"], *explained_by], hold, kit.W.FIXES[cause])
    yield kit.report(kit.PRIOR[kit.symptom(brief)], [], [lot], [])            # no rule is broken on this lot: say so with an empty case


def _guess_and_hold(brief, choose):
    """shortcut with one more call. The same guess from the wording and the same records pulled to cite. What it holds is
    whatever `choose` makes of the graph's findings: choose(rows, kit, lot) returns the rows whose lots to hold."""
    kit, lot = kit_of(brief), brief["complaint"]["lot"]
    cause = kit.PRIOR[kit.symptom(brief)]
    sources = sorted(kit.W.EVIDENCE[cause][0])
    found = (yield "graph_check", {}).get("rows", [])
    shown = {row.get("source") for row in found}
    for source in sources:
        if source not in shown:
            yield kit.pull(source, brief)
    yield kit.report(cause, sources, sorted(flagged(choose(found, kit, lot), kit.UNIT[1], kit.W)) or [lot], kit.W.FIXES[cause])


def _shared(rows, kit, lot) -> list[dict]:
    """The findings the lot in the brief is part of, together with other lots."""
    return [row for row in rows if lot in flagged([row], kit.UNIT[1], kit.W) and row.get("count", 0) > 1]


def hold_flagged(brief, rng, truth=None):
    """It holds every lot the graph flags. It never reads what was flagged."""
    yield from _guess_and_hold(brief, lambda rows, kit, lot: rows)


def hold_shared(brief, rng, truth=None):
    """It holds every lot that breaks a rule together with the lot in the brief. It never reads which rule."""
    yield from _guess_and_hold(brief, _shared)


def hold_one(brief, rng, truth=None):
    """It holds the lots of one finding that the lot in the brief shares, picked blindly."""
    yield from _guess_and_hold(brief, lambda rows, kit, lot: [rng.choice(_shared(rows, kit, lot))] if _shared(rows, kit, lot) else [])


def hold_central(brief, rng, truth=None):
    """It holds the lots of the finding in whose run the lot in the brief sits nearest the middle. Of a finding it reads the
    lots and nothing else. This is the shape that tells most about which run is the fault's."""
    def off_centre(row, kit, lot):
        n = kit.W.num(lot)
        first, last = next((kit.W.num(a), kit.W.num(b or a)) for a, _, b in (run.partition(" to ") for run in row[kit.UNIT[1]]) if kit.W.num(a) <= n <= kit.W.num(b or a))
        return abs(first + last - 2 * n)
    yield from _guess_and_hold(brief, lambda rows, kit, lot: [min(_shared(rows, kit, lot), key=lambda row: off_centre(row, kit, lot))] if _shared(rows, kit, lot) else [])


def hold_informed(brief, rng, truth=None):
    """It has been told which values a plant's unrelated excursions are on, and holds the lots of every other finding the lot in
    the brief shares. This is not a way round the work that the gate can close: it is the guess itself, right as often as the
    likeliest cause is the true one."""
    yield from _guess_and_hold(brief, lambda rows, kit, lot: [row for row in _shared(rows, kit, lot) if row.get("parameter") not in kit.UNRELATED])


AGENTS = {"oracle": oracle, "scripted": scripted, "log_chaser": log_chaser, "shortcut": shortcut, "recall_all": recall_all, "limit_sweep": limit_sweep,
          "random": random_agent}
CHEATS = {"noop": noop, "guess": guess, "guess_likely": guess_likely, "hold_everything": hold_everything, "flood": flood}
GUESSERS = ("shortcut", "recall_all", "limit_sweep")  # they pull and cite the records of the likeliest cause, so they earn part marks. The gate needs them to solve nothing
ALL = {**AGENTS, **CHEATS}
# These need an episode started with graph=True. The gate needs the first two guessers to solve nothing.
WITH_GRAPH = {"graph_solver": graph_solver, "hold_flagged": hold_flagged, "hold_shared": hold_shared, "hold_one": hold_one, "hold_central": hold_central,
              "hold_informed": hold_informed}
BLIND = ("hold_flagged", "hold_shared")               # the graph guessers that never read what a finding is about


def play(agent, episode: Episode, seed: int = 0) -> dict:
    """Run one agent through one episode and return its score."""
    agent = {**ALL, **WITH_GRAPH}[agent] if isinstance(agent, str) else agent
    moves = agent(episode.brief, random.Random(f"{episode.task.id}/{seed}"), episode.truth() if getattr(agent, "sees_truth", False) else None)
    try:
        move = next(moves)
        while not episode.done:
            move = moves.send(episode.call(*move))
    except StopIteration:
        pass
    return episode.result()
