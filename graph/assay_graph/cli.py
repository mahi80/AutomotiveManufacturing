"""Command line for the plant graph.

    python -m assay_graph build --plant tablets --task 8 --out tablets-0008.ttl
    python -m assay_graph build --plant tablets --task 8 --lot B-0360 --out examples/tablets-0008-B-0360.ttl
    python -m assay_graph check --plant tablets --task 8
    python -m assay_graph trace --plant tablets --task 8 --lot B-0360
    python -m assay_graph contain --plant tablets --task 8
    python -m assay_graph gate --tasks 11
    python -m assay_graph ontology
"""
from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from datetime import timedelta
from pathlib import Path

from rdflib import Graph
from rdflib.namespace import OWL, RDF

from assay_env import tasks

from . import ONTOLOGY, PLANT, ask, build, check, plants


def table(rows: list[dict], columns: list[str]) -> str:
    if not rows:
        return "  (nothing)"
    text = [[_show(r.get(c)) for c in columns] for r in rows]
    width = [max(len(c), *(len(t[i]) for t in text)) for i, c in enumerate(columns)]
    line = lambda cells: "  " + "  ".join(cell.ljust(w) for cell, w in zip(cells, width)).rstrip()
    return "\n".join([line(columns), line(["-" * w for w in width]), *map(line, text)])


def _show(value) -> str:
    if value is None:
        return ""
    if hasattr(value, "strftime"):
        return f"{value:%Y-%m-%d %H:%M}"
    if isinstance(value, bool):
        return "yes" if value else ""
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def _graph(args) -> Graph:
    return build.extract(args.plant, args.task)


def _lot(g: Graph, args) -> str:
    """The lot asked for, or the lot the notification is about."""
    if args.lot:
        return args.lot
    notice = next(g.subjects(RDF.type, PLANT.Notification))
    return check.name(g, g.value(notice, PLANT.aboutLot))


def cmd_build(args) -> int:
    g = _graph(args)
    if args.lot:
        g = build.about(g, args.lot)
    text = build.turtle(g)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"{len(g)} triples written to {args.out}")
    else:
        print(text)
    return 0


def cmd_check(args) -> int:
    g = _graph(args)
    started = time.time()
    gate = check.structure(g)
    print(f"{args.plant}: {len(g)} triples")
    print(f"Data-quality gate: {'passed' if not gate else f'{len(gate)} findings'} ({time.time() - started:.1f} s)")
    for f in gate[:args.limit]:
        print("  " + f.line())
    found = check.rules(g)
    print(f"Plant rules: {len(found)} records break a rule")
    for shape, n in Counter(f.shape for f in found).most_common():
        print(f"  {n:4}  {next(f.rule for f in found if f.shape == shape)}")
    print()
    for f in found[:args.limit]:
        print("  " + f.line())
    if len(found) > args.limit:
        print(f"  ... and {len(found) - args.limit} more. Give --limit to see them.")
    return 1 if gate else 0


def cmd_trace(args) -> int:
    g = _graph(args)
    lot = _lot(g, args)
    print(f"{ask.question('trace')}\nLot {lot}\n")
    print(table(ask.ask(g, "trace", lotId=lot), ["step", "at", "equipment", "parameter", "value", "unit", "text", "low", "high", "outside"]))
    print(f"\n{ask.question('inputs')}\n")
    print(table(ask.ask(g, "inputs", lotId=lot), ["input", "material", "supplier", "received"]))
    return 0


def cmd_contain(args) -> int:
    g = _graph(args)
    lot = _lot(g, args)
    print(f"Lot {lot}\n\n{ask.question('events_near')}\n")
    print(table(ask.ask(g, "events_near", lotId=lot, window=timedelta(hours=args.hours)), ["step", "equipment", "stepAt", "kind", "what", "from", "to", "open"]))
    print(f"\n{ask.question('same_conditions')}\n")
    print(table(ask.ask(g, "same_conditions", lotId=lot), ["lot", "step", "at", "status", "sentTo", "sentAt"]))
    shared = ask.ask(g, "same_asset", lotId=lot)
    print(f"\n{ask.question('same_asset')}\n")
    print(table([{"asset": a, "name": next(r["assetName"] for r in shared if r["asset"] == a), "lots": n} for a, n in Counter(r["asset"] for r in shared).items()], ["asset", "name", "lots"]))
    runs = ask.ask(g, "same_tool_run", lotId=lot)
    print(f"\n{ask.question('same_tool_run')}\n")
    rows = []
    for tool in dict.fromkeys(r["tool"] for r in runs):
        own = [r for r in runs if r["tool"] == tool]
        rows.append({"tool": own[0]["toolName"], "step": own[0]["step"], "lots": len(own), "first": own[0]["lot"], "last": own[-1]["lot"], "sent out": sum(1 for r in own if r.get("sentTo")),
                     "changed after": own[0].get("changedAfter"), "usage then": own[0].get("usageAtChange")})
    print(table(rows, ["tool", "step", "lots", "first", "last", "sent out", "changed after", "usage then"]))
    return 0


def cmd_gate(args) -> int:
    """The data-quality gate over tasks of each plant, each with a different fault, and over the moulding plant's run."""
    rows, failed = [], 0
    for plant in ([args.plant] if args.plant else plants.NAMES):
        sources = [None] if plant not in build.IN_ENVIRONMENT else [t.number for t in tasks.one_of_each(plant)[:args.tasks]]
        for source in sources:
            started = time.time()
            description, records = build.records(plant, source)
            g = build.model.graph(description, records)
            findings = check.structure(g)
            failed += bool(findings)
            rows.append({"extract": records.name, "triples": len(g), "findings": len(findings), "seconds": round(time.time() - started, 1),
                         "first finding": findings[0].message if findings else ""})
            print(f"  {records.name}: {'passed' if not findings else f'{len(findings)} findings'}", file=sys.stderr)
    print(table(rows, ["extract", "triples", "findings", "seconds", "first finding"]))
    print(f"\n{len(rows) - failed} of {len(rows)} extracts passed the data-quality gate.")
    return 1 if failed else 0


def cmd_ontology(args) -> int:
    g = Graph().parse(ONTOLOGY)
    kinds = {"classes": OWL.Class, "relations": OWL.ObjectProperty, "properties": OWL.DatatypeProperty}
    print(", ".join(f"{len(set(g.subjects(RDF.type, t)))} {name}" for name, t in kinds.items()))
    mapped = sorted((str(s).split("#")[1], str(o)) for s, o in g.subject_objects(PLANT.isa95))
    print(table([{"term": s, "ISA-95": o} for s, o in mapped], ["term", "ISA-95"]))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m assay_graph", description="The plant graph: build it, check it, ask it.")
    sub = parser.add_subparsers(dest="command", required=True)

    def source(p):
        p.add_argument("--plant", choices=plants.NAMES, required=True)
        p.add_argument("--task", type=int, default=None, help="task number in the agent environment (fasteners, tablets). Left out: task 0, or the moulding plant's one run")

    p = sub.add_parser("build", help="write one extract as Turtle"); source(p); p.add_argument("--out")
    p.add_argument("--lot", help="write only this lot's story: its inputs, steps, values, tools, events and where it went"); p.set_defaults(run=cmd_build)
    p = sub.add_parser("check", help="run the data-quality gate and the plant's rules"); source(p); p.add_argument("--limit", type=int, default=30); p.set_defaults(run=cmd_check)
    p = sub.add_parser("trace", help="follow one lot back through its steps and inputs"); source(p); p.add_argument("--lot"); p.set_defaults(run=cmd_trace)
    p = sub.add_parser("contain", help="events on the lot's equipment, and the lots that share its conditions, tools and instruments"); source(p); p.add_argument("--lot")
    p.add_argument("--hours", type=float, default=12, help="how long after an event ended a step still counts as near it"); p.set_defaults(run=cmd_contain)
    p = sub.add_parser("gate", help="the data-quality gate over many extracts"); p.add_argument("--plant", choices=plants.NAMES)
    p.add_argument("--tasks", type=int, default=2, help="how many tasks of each plant in the agent environment, each with a different fault. 11 covers every fault")
    p.set_defaults(run=cmd_gate)
    p = sub.add_parser("ontology", help="what the ontology holds and how it maps to ISA-95"); p.set_defaults(run=cmd_ontology)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except ValueError as problem:
        print(f"Cannot do that: {problem}", file=sys.stderr)
        return 2
