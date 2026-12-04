"""One investigation: the brief an agent is given, the calls it makes, and the record of what it did."""
from __future__ import annotations

import re

from . import plants, toolkit
from .tasks import Task
from .verify import verify

MAX_CALLS = 40


class Episode:
    """An agent reads `instruction`, makes calls with `call`, and ends with submit_report.

    The plant and its hidden fault live inside this object. An agent under test must reach
    them only through call(): run it in another process, or behind a service, when the
    agent can execute code.

    graph=True adds two tools that read the plant graph (graph_tools.py). Nothing else changes.
    """

    def __init__(self, task: Task, max_calls: int = MAX_CALLS, graph: bool = False):
        self.task, self.max_calls, self.graph = task, max_calls, graph
        self.kit = plants.get(task.plant)
        self._schemas = self.kit.SCHEMAS
        if graph:
            from . import graph_tools
            self._graph = graph_tools
            self._schemas = [*self.kit.SCHEMAS[:-1], *graph_tools.schemas(self.kit), self.kit.SCHEMAS[-1]]       # the report stays last
        self._by_name = {s["name"]: s for s in self._schemas}
        self._scn = self.kit.W.build(task.seed, task.fault, task.level)
        self.calls = self.pulls = self.tests = 0
        self.sources = {self.kit.GIVEN}
        self.steps: list[dict] = []
        self.report, self.done = None, False

    @property
    def brief(self) -> dict:
        """Everything an agent is told at the start, as data. "lots" are batches in a plant that makes batches."""
        W, lots = self.kit.W, self._scn["world"]["lots"]
        return {"task": self.task.id, "plant": W.PLANT, "product": W.PRODUCT, "complaint": dict(self._scn["complaint"]),
                "lots": {"first": lots[0]["lot"], "last": lots[-1]["lot"], "size": W.QTY},
                "causes": W.CAUSES, "actions": W.ACTIONS, "sources": W.SOURCES, "tests": W.TESTS,
                "limits": {"calls": self.max_calls, "lots_per_call": toolkit.MAX_LOTS, "evidence": W.MAX_EVIDENCE, "actions": W.MAX_ACTIONS},
                **({"graph": list(self._graph.NAMES)} if self.graph else {})}

    @property
    def instruction(self) -> str:
        """The same brief, as the text a model reads."""
        return self.kit.instruction(self.brief) + (self._graph.instruction(self.kit) if self.graph else "")

    @property
    def tools(self) -> list[dict]:
        return self._schemas

    def call(self, name: str, args: dict | None = None) -> dict:
        """Make one tool call and get what the plant answers. A mistake comes back as {"error": ...}."""
        if self.done:
            return {"error": "The investigation is closed."}
        args = args if isinstance(args, dict) else {}
        self.calls += 1
        try:
            toolkit.check(self._by_name, name, args)
            if name == "submit_report":
                out = self._submit(args)
            elif self.graph and name in self._graph.NAMES:
                shown, out = self._graph.run(self.kit, self.task, name, args)
                self.sources |= shown
                self.pulls += 1
            else:
                source, out = self.kit.RUN[name](self._scn, **args)
                self.sources.add(source)
                self.tests += name == "order_test"
                self.pulls += name != "order_test"
        except toolkit.ToolError as error:
            out = {"error": str(error)}
        if not self.done and self.calls >= self.max_calls:
            self.done = True
            out = {**out, "closed": "No tool calls left. The investigation is closed without a report."}
        self.steps.append({"n": self.calls, "tool": name, "args": args, "result": out})
        return out

    def _submit(self, args: dict) -> dict:
        W, lots, (one, many) = self.kit.W, self._scn["world"]["lots"], self.kit.UNIT
        known, first = {l["lot"] for l in lots}, lots[0]["lot"]
        if args["cause"] not in W.CAUSES:
            raise toolkit.ToolError(f"Unknown cause {args['cause']!r}. The causes are: {', '.join(W.CAUSES)}.")
        for key, allowed, most in (("evidence", W.SOURCES, W.MAX_EVIDENCE), ("actions", W.ACTIONS, W.MAX_ACTIONS)):
            unknown = [v for v in args[key] if v not in allowed]
            if unknown:
                raise toolkit.ToolError(f"Not known in {key}: {', '.join(unknown)}. Choose from: {', '.join(allowed)}.")
            if len(set(args[key])) > most:
                raise toolkit.ToolError(f"Give at most {most} in {key}.")
        held = set()
        for item in args[self.kit.HOLD]:
            numbers = [int(n) for n in re.findall(r"\d+", item)]
            if len(numbers) not in (1, 2) or max(numbers) - min(numbers) > 400:
                raise toolkit.ToolError(f'Cannot read {item!r}. Give a {one} number, or a range such as "{first} to {W.name(W.num(first) + 7)}".')
            held |= {W.name(n) for n in range(min(numbers), max(numbers) + 1)}
        if held - known:
            raise toolkit.ToolError(f"{sorted(held - known)[0]} is not a {one} of this plant. {many.capitalize()} run from {first} to {lots[-1]['lot']}.")
        self.report = {"cause": args["cause"], "evidence": list(dict.fromkeys(args["evidence"])), "hold_lots": sorted(held), "actions": list(dict.fromkeys(args["actions"]))}
        self.done = True
        return {"received": True, "note": "Report received. The investigation is closed."}

    def result(self) -> dict:
        """The score. Kept away from the agent: it is for the trainer and the log."""
        return verify(self._scn["truth"], self.report, {"pulls": self.pulls, "tests": self.tests, "sources": self.sources, "neutral": self.kit.NEUTRAL})

    def truth(self) -> dict:
        """The planted fault. For the oracle and for tests, never for an agent under test."""
        return self._scn["truth"]

    def transcript(self, agent: str) -> dict:
        """The whole run as one record: what was asked, every call and answer, the report and its score."""
        return {"task": self.task.public(), "agent": agent, **({"graph": True} if self.graph else {}), "instruction": self.instruction, "steps": self.steps,
                "report": self.report, "used": {"calls": self.calls, "pulls": self.pulls, "tests": self.tests}, "score": self.result()}
