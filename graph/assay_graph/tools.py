"""The graph as tools for an agent: the plant's rules checked, and the questions in queries/, in rows small enough to read.

Two things make an answer usable by an agent that pays for every word it reads. Lots that share an
answer are given as runs ("L-0354 to L-0418") and not one row each. And every row says which of the
plant's records it rests on, as (kind, key): ("step", "granulation"), ("event", "Breakdown"),
("instrument", "BAL-02"). Whoever offers these tools turns that into its own name for the record.
"""
from __future__ import annotations

import hashlib
import re
from datetime import timedelta

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS

from . import PLANT as P, ask as questions, check

WINDOW = 40          # a question about one value, lot by lot, shows this many lots around the lot asked about
HOURS = 12           # how far back events_near looks when it is not told

# The questions in queries/, and what each must be given. For where_used the lot is the bought-in lot, coil or heat.
QUESTIONS = {"trace": ("lot",), "inputs": ("lot",), "where_used": ("lot",), "events_near": ("lot",), "same_conditions": ("lot",), "same_asset": ("lot",),
             "same_tool_run": ("lot",), "trend": ("parameter", "lot"), "rejects": ("step", "lot"), "hierarchy": ()}


def ident(g: Graph, node) -> str | None:
    return None if node is None else str(g.value(node, DCTERMS.identifier) or node)


def record(g: Graph, node) -> tuple[str, str | None]:
    """Which of the plant's records a node is.

    ("step", step)         a step carried out on a lot, or a value recorded at it
    ("rejects", step)      a reject count
    ("event", kind)        an entry in a log: Breakdown, Planned work, Tool change, Service, Change of settings
    ("instrument", id)     an instrument's calibration
    ("tool", id)           a tool
    ("sample", equipment)  a value recorded on the equipment itself, between lots
    ("received", material) a value recorded on a bought-in lot
    ("lot", material)      a lot: what it is, where it came from and where it went
    """
    kinds = set(g.objects(node, RDF.type))
    if P.Observation in kinds:
        kind, key = record(g, g.value(node, P.about))
        return {"equipment": ("sample", key), "lot": ("received", key)}.get(kind, (kind, key))
    if P.SegmentResponse in kinds:
        return "step", ident(g, g.value(node, P.ofSegment))
    if P.RejectCount in kinds:
        return "rejects", ident(g, g.value(node, P.rejectedAt))
    if P.Event in kinds:
        return "event", str(g.value(node, P.eventKind))
    if P.Instrument in kinds:
        return "instrument", ident(g, node)
    if P.Tool in kinds:
        return "tool", ident(g, node)
    if P.MaterialLot in kinds:
        return "lot", ident(g, g.value(node, P.ofMaterial))
    if (node, P.partOf, None) in g:
        return "equipment", ident(g, node)
    return "other", None


def number(lot: str) -> tuple[str, int]:
    """A lot number as (letters, number). Sorting by it gives the order the lots were made in."""
    m = re.match(r"^(.*?)(\d+)$", lot)
    return (m.group(1), int(m.group(2))) if m else (lot, -1)


def runs(lots) -> list[str]:
    """Lot numbers as runs of neighbours: ["L-0354 to L-0418", "L-0421"]."""
    out: list[list[str]] = []
    for lot in sorted(set(lots), key=number):
        letters, n = number(lot)
        if out and n >= 0 and number(out[-1][-1]) == (letters, n - 1):
            out[-1].append(lot)
        else:
            out.append([lot])
    return [run[0] if len(run) == 1 else f"{run[0]} to {run[-1]}" for run in out]


class Desk:
    """One extract, ready to be asked. Answers are lists of rows; each row has a "record"."""

    def __init__(self, g: Graph, findings: list | None = None):
        """findings: what the plant's rules found on this graph, when that is already worked out."""
        self.g = g
        self._findings = findings
        self.lots = {str(g.value(lot, DCTERMS.identifier)) for lot in g.subjects(RDF.type, P.MaterialLot)}
        self.extract = str(next((g.value(node, DCTERMS.identifier) for node in g.subjects(RDF.type, P.Extract)), ""))

    # ---- the rules ----

    @property
    def findings(self) -> list:
        if self._findings is None:
            self._findings = check.rules(self.g)
        return self._findings

    def check(self, lot: str | None = None) -> list[dict]:
        """Records that break one of the plant's rules.

        With a lot: that lot's own, one row each. Without: one row for each rule and value, with the lots it
        was broken on as runs, and one row for each finding that is not about a lot.

        Violations come before warnings and findings on lots before the rest. Beyond that the order means nothing
        and differs from extract to extract, so where a finding stands in the answer says nothing about it.
        """
        g = self.g
        if lot is not None:
            self._known(lot)
            own = sorted((f for f in self.findings if f.lot == lot), key=lambda f: (f.severity != "Violation", self._shuffled(f.shape, f.node)))
            return [{"rule": f.rule, "severity": f.severity, "lot": f.lot, "step": f.step, **self._parameter(f), "what": f.detail or f.message,
                     "record": record(g, URIRef(f.node))} for f in own]
        groups: dict = {}
        for f in self.findings:
            node = URIRef(f.node)
            key = (f.shape, record(g, node), g.value(node, P.ofParameter)) if f.lot else (f.shape, f.node)
            groups.setdefault(key, []).append(f)
        rows = []
        for _, members in sorted(groups.items(), key=lambda item: self._shuffled(*item[0])):
            first = members[0]
            row = {"rule": first.rule, "severity": first.severity, "step": first.step, **self._parameter(first)}
            if first.lot:
                row |= {"what": self._summary(members), "lots": runs(f.lot for f in members), "count": len({f.lot for f in members})}
            else:
                row["what"] = first.detail or first.message
            rows.append({k: v for k, v in row.items() if v is not None} | {"record": record(g, URIRef(first.node))})
        return sorted(rows, key=lambda r: (r["severity"] != "Violation", "lots" not in r))

    def _shuffled(self, *parts) -> str:
        """A sort key that is fixed for one extract and unrelated to what the parts say."""
        return hashlib.sha256("|".join(map(str, (self.extract, *parts))).encode()).hexdigest()

    def _parameter(self, f) -> dict:
        spec = self.g.value(URIRef(f.node), P.ofParameter)
        return {"parameter": ident(self.g, spec)} if spec is not None else {}

    def _summary(self, members) -> str:
        """One line for a rule broken the same way on several lots: the range of what was recorded, and the limit."""
        g, details = self.g, [f.detail or f.message for f in members]
        if len(set(details)) == 1:
            return details[0]
        nodes = [URIRef(f.node) for f in members]
        values, spec = [g.value(n, P.value) for n in nodes], g.value(nodes[0], P.ofParameter)
        if spec is None or any(v is None for v in values):
            return members[0].message
        low, high = min(map(float, values)), max(map(float, values))
        return f"{g.value(spec, RDFS.label)}: {low:g} to {high:g} {g.value(spec, P.unit) or ''}, limit {details[0].partition(', limit ')[2]}"

    # ---- the questions ----

    def ask(self, question: str, lot: str | None = None, parameter: str | None = None, step: str | None = None, hours: int | None = None) -> list[dict]:
        if question not in QUESTIONS:
            raise ValueError(f"Unknown question {question!r}. The questions are: {', '.join(QUESTIONS)}.")
        given = {"lot": lot, "parameter": parameter, "step": step}
        missing = [need for need in QUESTIONS[question] if not given[need]]
        if missing:
            raise ValueError(f"{question} needs: {', '.join(QUESTIONS[question])}. Missing: {', '.join(missing)}.")
        if lot is not None:
            self._known(lot)
        if hours is not None and not 0 <= hours <= 24 * 30:
            raise ValueError("Give hours between 0 and 720.")
        return getattr(self, f"_{question}")(lot=lot, parameter=parameter, step=step, hours=HOURS if hours is None else hours)

    def _known(self, lot: str) -> None:
        if lot not in self.lots:
            raise ValueError(f"There is no lot {lot} in the records.")

    def _rows(self, name: str, **given) -> list[dict]:
        return questions.ask(self.g, name, **given)

    def _trace(self, lot, **_) -> list[dict]:
        keep = ("step", "at", "equipment", "parameter", "value", "unit", "text", "low", "high", "outside")
        return [{k: r[k] for k in keep if k in r} | {"record": ("step", r["stepId"])} for r in self._rows("trace", lotId=lot)]

    def _inputs(self, lot, **_) -> list[dict]:
        return [r | {"record": ("lot", None)} for r in self._rows("inputs", lotId=lot)]

    def _where_used(self, lot, **_) -> list[dict]:
        return self._grouped(self._rows("where_used", inputId=lot), ("material",), lambda rows: ("lot", None))

    def _events_near(self, lot, hours, **_) -> list[dict]:
        return [r | {"record": ("event", r["kind"])} for r in self._rows("events_near", lotId=lot, window=timedelta(hours=hours))]

    def _same_conditions(self, lot, **_) -> list[dict]:
        return self._grouped(self._rows("same_conditions", lotId=lot), ("step", "equipment", "kind", "what"), lambda rows: ("event", rows[0]["kind"]))

    def _same_asset(self, lot, **_) -> list[dict]:
        return self._grouped(self._rows("same_asset", lotId=lot), ("asset", "assetName", "step"), lambda rows: ("lot", None))

    def _same_tool_run(self, lot, **_) -> list[dict]:
        # The answer rests on the tooling log only when it shows the change that ended the run.
        return self._grouped(self._rows("same_tool_run", lotId=lot), ("tool", "toolName", "step", "changedAfter", "usageAtChange"),
                             lambda rows: ("event", "Tool change") if "changedAfter" in rows[0] else ("lot", None))

    def _trend(self, lot, parameter, **_) -> list[dict]:
        rows = self._rows("trend", parameterId=parameter)
        if not rows:
            known = sorted(str(self.g.value(s, DCTERMS.identifier)) for s in self.g.subjects(P.forSegment, None))
            raise ValueError(f"No numbers are recorded for {parameter!r}. Values are named step.value, such as {known[0]}: graph_check and trace show the names.")
        outside = lambda r: ("low" in r and r["value"] < r["low"]) or ("high" in r and r["value"] > r["high"])
        return [{k: v for k, v in r.items() if k != "stepId"} | {"outside": outside(r), "record": ("step", r["stepId"])} for r in self._around(rows, lot)]

    def _rejects(self, lot, step, **_) -> list[dict]:
        rows = self._rows("rejects", stepId=step)
        if not rows:
            steps = sorted({str(self.g.value(s, DCTERMS.identifier)) for s in self.g.objects(None, P.rejectedAt)})
            raise ValueError(f"No rejects are recorded at {step!r}. Rejects are counted at: {', '.join(steps)}.")
        by_lot: dict = {}
        for r in rows:
            by_lot.setdefault(r["lot"], {})[r["reason"]] = r["count"]
        return [{"lot": r["lot"], "rejected": by_lot[r["lot"]], "record": ("rejects", step)} for r in self._around([{"lot": name} for name in by_lot], lot)]

    def _hierarchy(self, **_) -> list[dict]:
        return [r | {"record": ("other", None)} for r in self._rows("hierarchy")]

    def _around(self, rows: list[dict], lot: str) -> list[dict]:
        """The rows of the WINDOW lots around one lot, in the order the lots were made."""
        ordered = sorted(rows, key=lambda r: number(r["lot"]))
        at = next((i for i, r in enumerate(ordered) if number(r["lot"]) >= number(lot)), len(ordered))
        start = max(0, min(at - WINDOW // 2, len(ordered) - WINDOW))
        return ordered[start:start + WINDOW]

    def _grouped(self, rows: list[dict], by: tuple, rests_on) -> list[dict]:
        """One row for each group of lots that share the columns in `by`, with the lots as runs."""
        groups: dict = {}
        for r in rows:
            groups.setdefault(tuple(r.get(k) for k in by), []).append(r)
        out = []
        for key, members in groups.items():
            lots = {r["lot"] for r in members}
            row = {k: v for k, v in zip(by, key) if v is not None} | {"lots": runs(lots), "count": len(lots)}
            if any("status" in r for r in members):
                row["status"] = _count(r.get("status") for r in {r["lot"]: r for r in members}.values())
            sent = {r["lot"] for r in members if r.get("sentTo")}
            if sent:
                row["sent_out"] = len(sent)
            out.append(row | {"record": rests_on(members)})
        return out


def _count(values) -> dict:
    out: dict = {}
    for v in values:
        if v is not None:
            out[v] = out.get(v, 0) + 1
    return out
