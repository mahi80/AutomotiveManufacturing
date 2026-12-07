"""From a plant's description and one set of its records to a graph.

A plant module supplies two things: a Description (what never changes: equipment, steps,
what each step records) and a function that reads one set of Records (what happened).
graph() writes both into RDF in the terms of ontology/plant.ttl. Nothing here knows which
plant it is writing.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS, XSD

from sim.core import DAY1

from . import ID, PLANT

# ---------- what a plant module declares ----------


@dataclass(frozen=True)
class Equipment:
    key: str                      # the plant's own tag, such as RMG-1
    label: str
    level: str                    # a class of the ontology: Area, ProcessCell, ProductionLine, StorageZone, WorkCenter, Unit, WorkCell, StorageUnit
    parent: str | None = None     # key of the element one level up; None means the site


@dataclass(frozen=True)
class Parameter:
    key: str                      # the name the records use, such as kneading_s
    label: str
    unit: str | None = None       # UCUM code; None for a check recorded in words
    kind: str = "measurement"     # setting, measurement, test or check
    expected: str | None = None   # for a check in words, the answer that must be recorded
    limits: tuple | None = None   # (low, high) when the plant's documents state them outside its limits table


@dataclass(frozen=True)
class Segment:
    key: str
    label: str
    equipment: str                                   # key of the equipment the step is done on
    parameters: tuple[Parameter, ...] = ()


@dataclass(frozen=True)
class Material:
    key: str
    label: str
    parameters: tuple[Parameter, ...] = ()           # what is recorded about a lot of it, such as a certificate check


@dataclass(frozen=True)
class Description:
    plant: str
    site: str
    product: str                                     # key of the material the plant makes
    equipment: tuple[Equipment, ...]
    segments: tuple[Segment, ...]                    # in the order the product goes through them
    materials: tuple[Material, ...]
    waits: tuple[tuple[str, str, float], ...] = ()   # (from step, to step, hours allowed between them)
    enterprise: str = "Simulated enterprise"


# ---------- what a plant module reads from one set of records ----------


@dataclass
class Step:
    at: datetime
    values: dict = field(default_factory=dict)       # parameter key -> number or text
    started: datetime | None = None
    equipment: str | None = None                     # only when the record names equipment other than the step's own
    assets: list = field(default_factory=list)       # keys of tools and instruments the record names
    consumed: list = field(default_factory=list)     # lot ids that went in


@dataclass
class Lot:
    id: str
    material: str
    steps: dict = field(default_factory=dict)        # segment key -> Step
    rejects: dict = field(default_factory=dict)      # segment key -> {reason: count}
    values: dict = field(default_factory=dict)       # recorded about the lot itself: parameter key -> number or text
    derived_from: list = field(default_factory=list)
    status: str | None = None
    made_for: str | None = None
    supplier: str | None = None
    received: datetime | None = None
    shipped: tuple | None = None                     # (party, when)


@dataclass
class Tool:
    key: str
    label: str
    on: str                                          # equipment key
    limit: float | None = None
    unit: str | None = None


@dataclass
class Instrument:
    key: str
    label: str
    used_in: list
    due: datetime
    interval_days: int | None = None
    last: datetime | None = None
    as_found: str | None = None
    on: str | None = None


@dataclass
class Event:
    kind: str                                        # Breakdown, Planned work, Tool change, Service, Change of settings
    at: datetime
    description: str
    equipment: str | None = None
    asset: str | None = None
    started: datetime | None = None
    usage: float | None = None
    finding: str | None = None
    approved: bool | None = None
    by: str | None = None


@dataclass
class Sample:
    """Values recorded on equipment and not on a lot, such as a bath sample."""
    equipment: str
    segment: str
    at: datetime
    values: dict


@dataclass
class Notice:
    kind: str
    party: str
    lot: str
    at: datetime
    issue: str


@dataclass
class Records:
    name: str                                        # names the extract: a task id, or the plant's story
    as_of: datetime
    lots: list
    limits: dict = field(default_factory=dict)       # segment key -> {parameter key: (low, high)}
    received_to: dict = field(default_factory=dict)  # material key -> {parameter key: (low, high)}: the specification a bought-in lot is released against
    rules: dict = field(default_factory=dict)        # segment key -> the plant's rule in words
    tools: list = field(default_factory=list)
    instruments: list = field(default_factory=list)
    events: list = field(default_factory=list)
    samples: list = field(default_factory=list)
    parties: dict = field(default_factory=dict)      # name -> kind
    notice: Notice | None = None


# ---------- reading the plant's clock ----------

CLOCK = re.compile(r"Day (−|-)?(\d+) (\d\d):(\d\d)$")


def when(text: str) -> datetime:
    """The simulators print time as "Day 3 14:05", with day 1 the first Monday. This reads it back."""
    found = CLOCK.match(text)
    if not found:
        raise ValueError(f"Not a plant clock time: {text!r}")
    sign, day, hour, minute = found.groups()
    return DAY1 + timedelta(days=(-int(day) if sign else int(day)) - 1, hours=int(hour), minutes=int(minute))


def limits_page(rows: list[dict], step: str = "step") -> tuple[dict, dict]:
    """A plant's page of rules and limits, as (limits, rules) keyed by step.

    The page writes a limit as name: [low, high], name_min: low or name_max: high.
    """
    limits, rules = {}, {}
    for row in rows:
        rules[row[step]] = row.get("rule")
        own = limits.setdefault(row[step], {})
        for name, value in row.get("limits", {}).items():
            if isinstance(value, (list, tuple)):
                own[name] = (value[0], value[1])
            elif name.endswith("_max"):
                own[name[:-4]] = (None, value)
            elif name.endswith("_min"):
                own[name[:-4]] = (value, None)
            else:
                raise ValueError(f"Cannot read the limit {name}: {value!r}")
    return limits, rules


# ---------- writing the graph ----------


def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._]+", "-", text.strip()).strip("-.")


def literal(value):
    if isinstance(value, (URIRef, Literal)):
        return value
    if isinstance(value, bool):
        return Literal(value)
    if isinstance(value, int):
        return Literal(value, datatype=XSD.integer)
    if isinstance(value, (float, Decimal)):
        return Literal(Decimal(str(value)), datatype=XSD.decimal)
    if isinstance(value, datetime):
        return Literal(value.isoformat(), datatype=XSD.dateTime)
    return Literal(str(value))


def number(value) -> Literal:
    return Literal(Decimal(str(value)), datatype=XSD.decimal)


class Writer:
    """Adds nodes to one extract's graph. Every node gets a type, a label and an identifier."""

    def __init__(self, name: str):
        self.g = Graph()
        self.ns = Namespace(f"{ID}{slug(name)}/")
        for prefix, namespace in (("plant", PLANT), ("dcterms", DCTERMS), ("d", self.ns)):
            self.g.bind(prefix, namespace)

    def iri(self, kind: str, key: str) -> URIRef:
        return self.ns[f"{kind}_{slug(key)}"]

    def add(self, kind: str, key: str, cls: str, label: str | None = None, **props) -> URIRef:
        node = self.iri(kind, key)
        self.g.add((node, RDF.type, PLANT[cls]))
        self.g.add((node, DCTERMS.identifier, Literal(key)))
        if label:
            self.g.add((node, RDFS.label, Literal(label)))
        self.set(node, **props)
        return node

    def set(self, node: URIRef, **props) -> None:
        for name, value in props.items():
            for one in (value if isinstance(value, (list, tuple, set)) else [value]):
                if one is not None:
                    self.g.add((node, PLANT[name], literal(one)))


def graph(d: Description, r: Records) -> Graph:
    """One extract as a graph: the plant's description, then what happened."""
    w = Writer(r.name)
    segment = {s.key: s for s in d.segments}
    equipment = {e.key: e for e in d.equipment}

    # where work is done
    enterprise = w.add("equipment", "enterprise", "Enterprise", d.enterprise)
    site = w.add("equipment", "site", "Site", d.site, partOf=enterprise)
    for e in d.equipment:
        w.add("equipment", e.key, e.level, e.label, partOf=w.iri("equipment", e.parent) if e.parent else site)
    w.add("extract", r.name, "Extract", f"{d.site}, records as of {r.as_of:%Y-%m-%d %H:%M}", ofSite=site, asOf=r.as_of, simulated=True)

    # how the product is made, and what each step must hold to
    for m in d.materials:
        w.add("material", m.key, "MaterialDefinition", m.label)
        for p in m.parameters:
            w.add("parameter", f"{m.key}.{p.key}", "ParameterSpecification", p.label, forMaterial=w.iri("material", m.key), unit=p.unit,
                  parameterKind=p.kind, expectedText=p.expected, **_limits(r.received_to.get(m.key, {}).get(p.key) or p.limits))
    product = next(m.label for m in d.materials if m.key == d.product)
    definition = w.add("definition", d.product, "OperationsDefinition", f"How {product} is made", makes=w.iri("material", d.product))
    for n, s in enumerate(d.segments, start=1):
        w.add("segment", s.key, "OperationsSegment", s.label, partOfDefinition=definition, sequence=n, doneOn=w.iri("equipment", s.equipment), rule=r.rules.get(s.key))
        for p in s.parameters:
            w.add("parameter", f"{s.key}.{p.key}", "ParameterSpecification", p.label, forSegment=w.iri("segment", s.key), unit=p.unit,
                  parameterKind=p.kind, expectedText=p.expected, **_limits(r.limits.get(s.key, {}).get(p.key) or p.limits))
    for a, b, hours in d.waits:
        w.add("wait", f"{a}-to-{b}", "TimingRule", f"{segment[b].label} within {hours:g} hours of {segment[a].label.lower()}",
              fromSegment=w.iri("segment", a), toSegment=w.iri("segment", b))
        w.g.add((w.iri("wait", f"{a}-to-{b}"), PLANT.maxWait, Literal(f"PT{round(hours * 60)}M", datatype=XSD.dayTimeDuration)))

    # who is outside the line
    for name, kind in r.parties.items():
        w.add("party", name, "Party", name, partyKind=kind)

    # tools and instruments
    for t in r.tools:
        w.add("asset", t.key, "Tool", t.label, installedOn=w.iri("equipment", t.on), usageLimit=t.limit, usageUnit=t.unit)
    for i in r.instruments:
        w.add("asset", i.key, "Instrument", i.label, usedIn=[w.iri("segment", s) for s in i.used_in], calibrationDue=i.due,
              calibrationIntervalDays=i.interval_days, lastCalibrated=i.last, asFound=i.as_found, installedOn=w.iri("equipment", i.on) if i.on else None)

    # lots, and each step as it was carried out
    def observe(key, spec, about, value, at=None):
        node = w.add("observation", key, "Observation", ofParameter=w.iri("parameter", spec.key), about=about, at=at)
        if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
            w.set(node, value=number(value), valueUnit=spec.unit)
        else:
            w.set(node, text=str(value))

    specs = {(s.key, p.key): _Spec(f"{s.key}.{p.key}", p.unit) for s in d.segments for p in s.parameters}
    specs |= {(m.key, p.key): _Spec(f"{m.key}.{p.key}", p.unit) for m in d.materials for p in m.parameters}
    for lot in r.lots:
        node = w.add("lot", lot.id, "MaterialLot", lot.id, ofMaterial=w.iri("material", lot.material), status=lot.status, receivedAt=lot.received,
                     derivedFrom=[w.iri("lot", x) for x in lot.derived_from],
                     madeFor=w.iri("party", lot.made_for) if lot.made_for else None, suppliedBy=w.iri("party", lot.supplier) if lot.supplier else None)
        for key, value in lot.values.items():
            if value not in (None, ""):
                observe(f"{lot.id}.{key}", specs[(lot.material, key)], node, value)
        for name, step in lot.steps.items():
            done_on = step.equipment or segment[name].equipment
            if done_on not in equipment:
                raise KeyError(f"{d.plant}: step {name} names equipment {done_on!r}, which the description does not have")
            response = w.add("response", f"{lot.id}.{name}", "SegmentResponse", f"{segment[name].label}, {lot.id}", ofSegment=w.iri("segment", name), forLot=node,
                             onEquipment=w.iri("equipment", done_on), at=step.at, startedAt=step.started,
                             consumed=[w.iri("lot", x) for x in step.consumed], usedAsset=[w.iri("asset", x) for x in step.assets])
            for key, value in step.values.items():
                if value not in (None, ""):
                    observe(f"{lot.id}.{name}.{key}", specs[(name, key)], response, value)
        for name, reasons in lot.rejects.items():
            for reason, count in reasons.items():
                w.add("reject", f"{lot.id}.{name}.{reason}", "RejectCount", rejectedFrom=node, rejectedAt=w.iri("segment", name), reason=reason, count=int(count))
        if lot.shipped:
            party, sent = lot.shipped
            w.add("shipment", lot.id, "Shipment", f"{lot.id} to {party}", ofLot=node, toParty=w.iri("party", party), at=sent)

    # values recorded on equipment, events, and the notification
    for sample in r.samples:
        for key, value in sample.values.items():
            if value not in (None, ""):
                observe(f"{sample.equipment}.{sample.at:%Y%m%dT%H%M}.{key}", specs[(sample.segment, key)], w.iri("equipment", sample.equipment), value, at=sample.at)
    for n, e in enumerate(sorted(r.events, key=lambda e: (e.at, e.kind, e.description)), start=1):
        if e.equipment and e.equipment not in equipment:
            raise KeyError(f"{d.plant}: an event names equipment {e.equipment!r}, which the description does not have")
        w.add("event", f"{n:03d}", "Event", f"{e.kind}: {e.description}", eventKind=e.kind, description=e.description, at=e.at, startedAt=e.started,
              affects=w.iri("equipment", e.equipment) if e.equipment else None, ofAsset=w.iri("asset", e.asset) if e.asset else None,
              usageAtEvent=number(e.usage) if e.usage is not None else None, finding=e.finding, approved=e.approved, doneBy=e.by)
    if r.notice:
        w.add("notification", "1", "Notification", f"{r.notice.kind}, {r.notice.lot}", notificationKind=r.notice.kind, aboutLot=w.iri("lot", r.notice.lot),
              raisedBy=w.iri("party", r.notice.party), at=r.notice.at, issue=r.notice.issue)
    return w.g


@dataclass(frozen=True)
class _Spec:
    key: str
    unit: str | None


def _limits(pair) -> dict:
    low, high = pair if pair else (None, None)
    return {"lowerLimit": number(low) if low is not None else None, "upperLimit": number(high) if high is not None else None}
