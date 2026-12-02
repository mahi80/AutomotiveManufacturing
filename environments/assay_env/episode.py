"""One investigation: the brief an agent is given, the calls it makes, and the record of what it did."""
from __future__ import annotations

import re

from . import plant, tools
from .tasks import Task
from .verify import FREE_PULLS, WEIGHTS, verify

MAX_CALLS = 40


class Episode:
    """An agent reads `instruction`, makes calls with `call`, and ends with submit_report.

    The plant and its hidden fault live inside this object. An agent under test must reach
    them only through call(): run it in another process, or behind a service, when the
    agent can execute code.
    """

    def __init__(self, task: Task, max_calls: int = MAX_CALLS):
        self.task, self.max_calls = task, max_calls
        self._scn = plant.build(task.seed, task.fault, task.level)
        self.calls = self.pulls = self.tests = 0
        self.sources = {"complaint"}
        self.steps: list[dict] = []
        self.report, self.done = None, False

    @property
    def brief(self) -> dict:
        """Everything an agent is told at the start, as data."""
        lots = self._scn["world"]["lots"]
        return {"task": self.task.id, "plant": plant.PLANT, "product": plant.PRODUCT, "complaint": dict(self._scn["complaint"]),
                "lots": {"first": lots[0]["lot"], "last": lots[-1]["lot"], "size": plant.QTY},
                "causes": plant.CAUSES, "actions": plant.ACTIONS, "sources": plant.SOURCES, "tests": plant.TESTS,
                "limits": {"calls": self.max_calls, "lots_per_call": tools.MAX_LOTS, "evidence": plant.MAX_EVIDENCE, "actions": plant.MAX_ACTIONS}}

    @property
    def instruction(self) -> str:
        """The same brief, as the text a model reads."""
        b, c = self.brief, self._scn["complaint"]
        listed = lambda items: "\n".join(f"  {k}: {v}" for k, v in items.items())
        return f"""You are the quality engineer at a plant that makes {plant.PRODUCT}, in lots of {plant.QTY:,}.

A customer has complained.
  {c['customer']}, lot {c['lot']}, received {c['received']}.
  {c['issue']}.

Find the cause in the plant's records, decide which lots to hold, and choose the corrective actions. Then hand in one report with submit_report.

The line
  wire store, cold heading, thread rolling, heat treatment (harden, then temper), zinc plating, baking, final inspection, dispatch.
  Lots are numbered in the order they were made, {b['lots']['first']} to {b['lots']['last']}. Times are written as "Day 2 14:35".

The report
  cause      one cause from the list below.
  evidence   at most {plant.MAX_EVIDENCE} record sources: the record that shows the fault, and the log that explains why it happened.
             Cite only sources you pulled, and only those that show the cause, not everything you looked at.
  hold_lots  every lot the fault affected: the lots made outside a control-plan limit because of it, in the store or already at a customer.
  actions    at most {plant.MAX_ACTIONS} corrective actions that would stop this cause from happening again or from reaching a customer.

Scoring, out of 100
  Root cause {WEIGHTS['root']}, evidence {WEIGHTS['evidence']}, containment {WEIGHTS['containment']}, corrective action {WEIGHTS['action']}, efficiency {WEIGHTS['efficiency']}.
  The right cause earns its points only as far as your evidence shows it.
  An affected lot left at a customer costs most. A lot held for no reason costs a little, and so does each wrong action.
  The first {FREE_PULLS} record pulls are free, then every 3 cost a point. Each laboratory test costs 2 points.

Limits
  {self.max_calls} tool calls. A query returns at most {tools.MAX_LOTS} lots.

Causes
{listed(plant.CAUSES)}

Corrective actions
{listed(plant.ACTIONS)}

Record sources, for evidence
  {', '.join(plant.SOURCES)}

Laboratory tests
{listed(plant.TESTS)}
"""

    @property
    def tools(self) -> list[dict]:
        return tools.SCHEMAS

    def call(self, name: str, args: dict | None = None) -> dict:
        """Make one tool call and get what the plant answers. A mistake comes back as {"error": ...}."""
        if self.done:
            return {"error": "The investigation is closed."}
        args = args if isinstance(args, dict) else {}
        self.calls += 1
        try:
            tools.check(name, args)
            if name == "submit_report":
                out = self._submit(args)
            else:
                source, out = tools.RUN[name](self._scn, **args)
                self.sources.add(source)
                self.tests += name == "order_test"
                self.pulls += name != "order_test"
        except tools.ToolError as error:
            out = {"error": str(error)}
        if not self.done and self.calls >= self.max_calls:
            self.done = True
            out = {**out, "closed": "No tool calls left. The investigation is closed without a report."}
        self.steps.append({"n": self.calls, "tool": name, "args": args, "result": out})
        return out

    def _submit(self, args: dict) -> dict:
        lots = self._scn["world"]["lots"]
        known = {l["lot"] for l in lots}
        if args["cause"] not in plant.CAUSES:
            raise tools.ToolError(f"Unknown cause {args['cause']!r}. The causes are: {', '.join(plant.CAUSES)}.")
        for key, allowed, most in (("evidence", plant.SOURCES, plant.MAX_EVIDENCE), ("actions", plant.ACTIONS, plant.MAX_ACTIONS)):
            unknown = [v for v in args[key] if v not in allowed]
            if unknown:
                raise tools.ToolError(f"Not known in {key}: {', '.join(unknown)}. Choose from: {', '.join(allowed)}.")
            if len(set(args[key])) > most:
                raise tools.ToolError(f"Give at most {most} in {key}.")
        held = set()
        for item in args["hold_lots"]:
            numbers = [int(n) for n in re.findall(r"\d+", item)]
            if len(numbers) not in (1, 2) or max(numbers) - min(numbers) > 400:
                raise tools.ToolError(f'Cannot read {item!r}. Give a lot number, or a range such as "L-0409 to L-0416".')
            held |= {plant.name(n) for n in range(min(numbers), max(numbers) + 1)}
        if held - known:
            raise tools.ToolError(f"{sorted(held - known)[0]} is not a lot of this plant. Lots run from {lots[0]['lot']} to {lots[-1]['lot']}.")
        self.report = {"cause": args["cause"], "evidence": list(dict.fromkeys(args["evidence"])), "hold_lots": sorted(held), "actions": list(dict.fromkeys(args["actions"]))}
        self.done = True
        return {"received": True, "note": "Report received. The investigation is closed."}

    def result(self) -> dict:
        """The score. Kept away from the agent: it is for the trainer and the log."""
        return verify(self._scn["truth"], self.report, {"pulls": self.pulls, "tests": self.tests, "sources": self.sources})

    def truth(self) -> dict:
        """The planted fault. For the oracle and for tests, never for an agent under test."""
        return self._scn["truth"]

    def transcript(self, agent: str) -> dict:
        """The whole run as one record: what was asked, every call and answer, the report and its score."""
        return {"task": self.task.public(), "agent": agent, "instruction": self.instruction, "steps": self.steps, "report": self.report,
                "used": {"calls": self.calls, "pulls": self.pulls, "tests": self.tests}, "score": self.result()}
