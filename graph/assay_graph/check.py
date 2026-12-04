"""Run the SHACL shapes over a graph and say what they found, in rows a person can read."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import pyshacl
from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS, SH

from . import ONTOLOGY, PLANT, RULES, STRUCTURE


@lru_cache(maxsize=None)
def load(path) -> Graph:
    return Graph().parse(path)


@dataclass(frozen=True)
class Finding:
    shape: str            # the shape's local name, such as WithinLimits
    rule: str             # the shape's label: the rule in words
    severity: str         # Violation or Warning
    message: str
    focus: str            # identifier of the node the shape was checking
    subject: str          # identifier of the record that breaks the rule (the same as focus when the shape checks the record itself)
    lot: str | None = None
    step: str | None = None
    detail: str = ""
    node: str = ""        # the record itself: its name in the graph

    def line(self) -> str:
        where = " · ".join(x for x in (self.lot, self.step) if x)
        return f"{self.severity:9} {self.shape:20} {where:34} {self.detail or self.message}"


def run(data: Graph, shapes_path) -> list[Finding]:
    """Every result of one shapes file on one graph. The ontology is added so that a shape on a class also covers its subclasses."""
    shapes = load(shapes_path)
    _, report, _ = pyshacl.validate(data, shacl_graph=shapes, ont_graph=load(ONTOLOGY), inference="none", advanced=False, allow_warnings=True)
    found = []
    for result in report.subjects(RDF.type, SH.ValidationResult):
        shape = report.value(result, SH.sourceShape)
        owner = shape if isinstance(shape, URIRef) else next(shapes.subjects(SH.property, shape), shape)
        focus, value = report.value(result, SH.focusNode), report.value(result, SH.value)
        subject = value if isinstance(value, URIRef) and (value, RDF.type, None) in data else focus
        lot, step, detail = explain(data, subject)
        if (focus, RDF.type, PLANT.TimingRule) in data and subject != focus:
            detail = waited(data, focus, subject)
        found.append(Finding(shape=str(owner).split("#")[-1], rule=str(shapes.value(owner, RDFS.label) or ""),
                             severity=str(report.value(result, SH.resultSeverity)).split("#")[-1], message=str(report.value(result, SH.resultMessage) or ""),
                             focus=name(data, focus), subject=name(data, subject), lot=lot, step=step, detail=detail, node=str(subject)))
    return sorted(found, key=lambda f: (f.shape, f.lot or "", f.subject))


def structure(data: Graph) -> list[Finding]:
    """The data-quality gate. An empty list means the extract is well formed."""
    return run(data, STRUCTURE)


def rules(data: Graph) -> list[Finding]:
    """The plant's rules. Each finding is a record that breaks one."""
    return run(data, RULES)


def name(g: Graph, node) -> str:
    return str(g.value(node, DCTERMS.identifier) or node)


def explain(g: Graph, node) -> tuple[str | None, str | None, str]:
    """(lot, step, what was recorded) for a node a rule points at."""
    types = set(g.objects(node, RDF.type))
    label = lambda n: str(g.value(n, RDFS.label) or name(g, n))
    if PLANT.Observation in types:
        spec, about = g.value(node, PLANT.ofParameter), g.value(node, PLANT.about)
        lot, step, _ = explain(g, about)
        recorded = g.value(node, PLANT.value)
        if recorded is None:
            want = g.value(spec, PLANT.expectedText)
            return lot, step, f"{label(spec)}: recorded {g.value(node, PLANT.text)!s}" + (f", required {want}" if want else "")
        low, high, unit = g.value(spec, PLANT.lowerLimit), g.value(spec, PLANT.upperLimit), g.value(spec, PLANT.unit) or ""
        limits = f"{_n(low)} to {_n(high)}" if low is not None and high is not None else f"at least {_n(low)}" if low is not None else f"at most {_n(high)}"
        return lot, step, f"{label(spec)}: {_n(recorded)} {unit}, limit {limits}"
    if PLANT.SegmentResponse in types:
        return name(g, g.value(node, PLANT.forLot)), label(g.value(node, PLANT.ofSegment)), f"at {g.value(node, PLANT.at)}"
    if PLANT.MaterialLot in types:
        return name(g, node), None, ""
    if PLANT.Event in types:
        asset, used = g.value(node, PLANT.ofAsset), g.value(node, PLANT.usageAtEvent)
        what = f"{g.value(node, PLANT.eventKind)}: {g.value(node, PLANT.description)}"
        if asset is not None and used is not None:
            what += f" ({_n(used)} against a limit of {_n(g.value(asset, PLANT.usageLimit))} {g.value(asset, PLANT.usageUnit) or ''})"
        on = g.value(node, PLANT.affects)
        return None, label(on) if on is not None else None, what
    if PLANT.Instrument in types:
        return None, None, f"{name(g, node)}, {label(node)}: calibration due {g.value(node, PLANT.calibrationDue)}; as found: {g.value(node, PLANT.asFound) or 'not recorded'}"
    if types & {PLANT.WorkUnit, PLANT.Unit, PLANT.WorkCell, PLANT.StorageUnit, PLANT.WorkCenter}:
        return None, label(node), ""
    return None, None, label(node) if (node, RDFS.label, None) in g else ""


def waited(g: Graph, rule, response) -> str:
    """How long a step waited for the one before it, against a timing rule."""
    first, second, lot = g.value(rule, PLANT.fromSegment), g.value(rule, PLANT.toSegment), g.value(response, PLANT.forLot)
    ended = next(g.value(r, PLANT.at) for r in g.subjects(PLANT.forLot, lot) if (r, PLANT.ofSegment, first) in g)
    hours = lambda span: span.total_seconds() / 3600
    wait = hours(g.value(response, PLANT.startedAt).toPython() - ended.toPython())
    return f"{g.value(second, RDFS.label)} started {wait:.1f} h after {g.value(first, RDFS.label)} ended, limit {hours(g.value(rule, PLANT.maxWait).toPython()):g} h"


def _n(value) -> str:
    return f"{float(value):g}" if value is not None else ""
