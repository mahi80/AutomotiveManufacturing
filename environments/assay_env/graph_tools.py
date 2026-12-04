"""The plant graph as two more tools for an agent: graph_check and graph_ask.

Off unless an episode is started with graph=True. The graph is built from the task's records as the
plain tools show them, so it tells an agent nothing those tools would not. What it saves is the
reading: the rules are already checked, and the lots that share an answer are already found.

The graph lives in graph/ beside this package and needs rdflib and pySHACL. The rest of the
environment needs nothing installed, which is why this module is loaded only when asked for.
"""
from __future__ import annotations

import re
import sys
from datetime import datetime
from functools import lru_cache

from sim.core import clock

from . import REPO, toolkit

NAMES = ("graph_check", "graph_ask")


class Unavailable(RuntimeError):
    """The graph package or what it needs is not installed. The message says what to do."""

ROWS = 40                                   # most rows in one answer
ISO = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?")


def _package():
    """The graph package. It sits beside this one in the repository."""
    folder = str(REPO / "graph")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    try:
        from assay_graph import model, plants, tools
    except ImportError as missing:
        raise Unavailable(f"The graph tools need rdflib and pySHACL ({missing}). Install them with: pip install -r graph/requirements.txt") from None
    return model, plants, tools


@lru_cache(maxsize=4)
def desk(task):
    """The task's graph, ready to be asked. Built once for a task, from what the plain tools show."""
    model, plants, tools = _package()
    module = plants.get(task.plant)
    return tools.Desk(model.graph(module.DESCRIPTION, module.read(task)))


def schemas(kit) -> list[dict]:
    """The two tools, in the plant's own word for a lot."""
    _, _, tools = _package()
    one, many = kit.UNIT
    lot = {"type": "string", "description": f"{one.capitalize()} number"}
    return [
        toolkit.tool("graph_check", f"Every record that breaks one of the plant's rules, from the plant graph. {many.capitalize()} that break a rule the same way are given as runs. "
                                    f"Give a {one} to see only its own findings, one row each.", {one: lot}),
        toolkit.tool("graph_ask", "One question to the plant graph: " + ", ".join(tools.QUESTIONS) + ". The instruction says what each answers and needs.",
                     {"question": {"type": "string", "enum": list(tools.QUESTIONS)}, one: lot,
                      "parameter": {"type": "string", "description": "A recorded value, named step.value as graph_check shows it. For trend"},
                      "step": {"type": "string", "description": "A step, by its name among the record sources. For rejects"},
                      "hours": {"type": "integer", "description": f"How far back events_near looks. {tools.HOURS} when left out"}}, ("question",)),
    ]


def instruction(kit) -> str:
    """What an agent is told about the graph tools, after the plant's own brief."""
    one, many = kit.UNIT
    return f"""
The plant graph
  The same records are also held as one linked graph, and two more tools read it. A call to either counts as one record pull.
  Each row names its source: the record source it rests on, which is the name to cite as evidence.

  graph_check   every record that breaks one of the plant's rules: a value outside its limits, a check without the answer
                the plant requires, a tool run past its life, an instrument out of calibration, a step started too late.
                {many.capitalize()} that break a rule the same way are given as runs. Give a {one} to see only its own, one row each.
                The findings come in no order that means anything, and not every one has to do with the complaint.
  graph_ask     one question:
    trace            what happened to a {one} at each step, each value against its limits. Give {one}.
    inputs           what went into a {one}, back to what was bought in. Give {one}.
    where_used       which {many} were made from a bought-in lot. Give its number as {one}.
    events_near      what happened to the equipment a {one} ran on, while it ran or in the 12 hours before. Give {one}, and hours to look further back.
    same_conditions  which {many} went through the same step on the same equipment while the same breakdown or planned work was open. Give {one}.
    same_asset       which {many} were made with the same tool or measured with the same instrument, where the records name it. Give {one}.
    same_tool_run    which {many} ran between the same two changes of a tool, where the records do not name the tool. Give {one}.
    trend            how one value moved from {one} to {one}, for the {ROWS} {many} around the one you give. Give parameter, named step.value as graph_check shows it, and {one}.
    rejects          how many pieces a step rejected on each {one}, for the {ROWS} {many} around the one you give. Give step and {one}.
    hierarchy        the plant's equipment, from the enterprise down.
"""


def source(kit, kind: str, key) -> str | None:
    """The environment's name for the record a row rests on, or None when it is not one an agent cites."""
    if kind == "step":
        return key if key in kit.W.STATIONS else None
    named = kit.GRAPH.get(kind)
    return named.get(key) if isinstance(named, dict) else named


def run(kit, task, name: str, args: dict) -> tuple[set, dict]:
    """One call. Returns (the record sources the answer showed, the answer)."""
    one, many = kit.UNIT
    in_plant_words = lambda text: re.sub(r"\blots\b", many, re.sub(r"\blot\b", one, text))
    try:
        if name == "graph_check":
            rows = desk(task).check(args.get(one))
        else:
            rows = desk(task).ask(args["question"], lot=args.get(one), parameter=args.get("parameter"), step=args.get("step"), hours=args.get("hours"))
    except ValueError as problem:
        raise toolkit.ToolError(in_plant_words(str(problem))) from None
    note = None
    if not rows:
        note = "Nothing found." if name == "graph_ask" else f"No record of this {one} breaks a rule." if args.get(one) else "No record breaks a rule."
    elif len(rows) > ROWS:
        rows, note = rows[:ROWS], f"Only the first {ROWS} rows are shown."
    shown = [_row(kit, row) for row in rows]
    return {row["source"] for row in shown if "source" in row}, toolkit.answer(shown, note)


def _row(kit, row: dict) -> dict:
    one, many = kit.UNIT
    out = {}
    for key, value in row.items():
        if key == "record":
            named = source(kit, *value)
            if named:
                out["source"] = named
        else:
            out[{"lot": one, "lots": many}.get(key, key)] = _plain(value)
    return out


def _plain(value):
    """Times as the plant writes them, in a value or inside a sentence."""
    if isinstance(value, datetime):
        return clock(value)
    if isinstance(value, str):
        return ISO.sub(lambda m: clock(datetime.fromisoformat(m.group())), value)
    return value
