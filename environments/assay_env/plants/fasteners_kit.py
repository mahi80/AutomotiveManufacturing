"""The fastener plant as an agent sees it: its tools, its brief, and the reference solver.

Each tool takes the run of the plant and returns (source, result). The source is the name
an agent uses when it cites that record as evidence. Nothing here reads the answer except
order_test, which asks the laboratory about one lot.
"""
from __future__ import annotations

from sim.core import clock

from .. import toolkit
from ..toolkit import MAX_LOTS, TEXT_LIST, ToolError, answer, tool
from ..verify import FREE_PULLS, WEIGHTS
from . import fasteners as W

NAME, UNIT, HOLD = "fasteners", ("lot", "lots"), "hold_lots"
GIVEN, LIMITS_DOC = "complaint", "control_plan"           # known from the start; the page of rules and limits
NEUTRAL = {"complaint", "control_plan", "lots"}           # always fair to cite: they neither earn nor cost
KEY = {"inspection": "inspect"}                            # the simulator's name for a station

_LOT = {"type": "string", "description": "Lot number, for example L-0412"}
_RANGE = {"first": {**_LOT, "description": "First lot of the range, for example L-0400"}, "last": {**_LOT, "description": "Last lot of the range"}}
SCHEMAS = [
    tool("control_plan", "The rule and the limits for each station."),
    tool("lots", f"Where a range of lots came from and went: customer, wire coil, heat, when plated, when shipped. At most {MAX_LOTS} lots a call.", _RANGE, ("first", "last")),
    tool("station_records", f"What one station recorded for a range of lots. At most {MAX_LOTS} lots a call.",
         {"station": {"type": "string", "enum": W.STATIONS}, **_RANGE}, ("station", "first", "last")),
    tool("reject_counts", f"Parts rejected at one station, by reason, for a range of lots of {W.QTY:,} bolts. At most {MAX_LOTS} lots a call.",
         {"station": {"type": "string", "enum": ["wire"] + W.STATIONS}, **_RANGE}, ("station", "first", "last")),
    tool("maintenance_log", "Breakdowns and planned jobs on every machine."),
    tool("tooling_log", "Die changes at heading and thread rolling, with the die's life when it was changed."),
    tool("calibration_log", "Every gauge and whether it is inside its calibration date."),
    tool("chemistry_log", "The plating bath check made each shift."),
    tool("incoming_inspection", "Wire coils received: supplier, heat and the checks made at receipt."),
    tool("order_test", "Order a laboratory test on retained bolts from one lot. Tests cost money and time.",
         {"test": {"type": "string", "enum": list(W.TESTS)}, "lot": _LOT}, ("test", "lot")),
    tool("submit_report", "Hand in the report. This closes the investigation.",
         {"cause": {"type": "string", "enum": list(W.CAUSES)},
          "evidence": {**TEXT_LIST, "description": "The record sources that show the cause"},
          "hold_lots": {**TEXT_LIST, "description": 'Lots to hold or recall. A lot number, or a range such as "L-0409 to L-0416"'},
          "actions": {**TEXT_LIST, "description": "Corrective actions, by name"}}, ("cause", "evidence", "hold_lots", "actions")),
]
BY_NAME = {s["name"]: s for s in SCHEMAS}


def _range(scn, first, last, step=None):
    """The lots asked for. With a step, only those that had reached it when the complaint came: a record cannot be older than its step."""
    chosen, note = toolkit.span(scn["world"]["lots"], first, last, W.num, UNIT)
    if step:
        chosen = [l for l in chosen if l["t"][KEY.get(step, step)] <= scn["world"]["now"]]
        note = note or (None if chosen else "None of these lots has reached that station yet.")
    return chosen, note


def control_plan(scn):
    return "control_plan", {"rows": W.CONTROL_PLAN}


def lots(scn, first, last):
    chosen, note = _range(scn, first, last)
    now = scn["world"]["now"]
    return "lots", answer([{"lot": l["lot"], "made_for": l["order"], "coil": l["coil"], "heat": l["heat"],
                            "plated_at": clock(l["t"]["plating"]) if l["t"]["plating"] <= now else None,
                            "shipped_to": l["shipped_to"], "shipped_at": clock(l["t"]["dispatch"]) if l["shipped_to"] else None} for l in chosen], note)


def station_records(scn, station, first, last):
    if station not in W.STATIONS:
        raise ToolError(f"Unknown station {station!r}. The stations are: {', '.join(W.STATIONS)}.")
    chosen, note = _range(scn, first, last, station)
    row = {
        "heading": lambda l: {"at": clock(l["t"]["heading"]), "machine": "H-3", "head_height_mm": l["head_height_mm"], "die_life_pct": l["heading_die_pct"]},
        "rolling": lambda l: {"at": clock(l["t"]["rolling"]), "machine": "R-2", "pitch_dia_mm": l["pitch_dia_mm"], "die_life_pct": l["rolling_die_pct"], "thread_gauge": "go"},
        "furnace": lambda l: {"at": clock(l["t"]["furnace"]), "hardening_c": l["furnace_c"], "soak_min": l["soak_min"], "tempering_c": l["temper_c"], "hardness_hrc": l["hardness_hrc"]},
        "plating": lambda l: {"at": clock(l["t"]["plating"]), "coating_um": l["coating_um"], "bath_ph": l["bath_ph"]},
        "oven": lambda l: {"plated_at": clock(l["t"]["plating"]), "bake_start": clock(l["t"]["oven"]), "wait_h": l["wait_h"], "bake_c": 200, "bake_h": 4},
        "inspection": lambda l: {"at": clock(l["t"]["inspect"]), "hardness_hrc": l["hardness_hrc"], "tensile_mpa": l["tensile_mpa"], "thread_gauge": "go", "gauge": "TG-2", "result": "Pass"},
    }[station]
    return station, answer([{"lot": l["lot"], **row(l)} for l in chosen], note)


def reject_counts(scn, station, first, last):
    if station != "wire" and station not in W.STATIONS:
        raise ToolError(f"Unknown station {station!r}. The stations are: wire, {', '.join(W.STATIONS)}.")
    chosen, note = _range(scn, first, last, station)
    return "rejects", answer([{"lot": l["lot"], "rejected": l["rejects"][KEY.get(station, station)]} for l in chosen], note)


def maintenance_log(scn):
    return "maintenance", {"rows": [{**m, "from": clock(m["from"]), "to": clock(m["to"])} for m in scn["world"]["maintenance"]]}


def tooling_log(scn):
    return "tooling", {"rows": [{"tool": c["tool"], "station": c["station"], "changed_at": clock(c["changed_at"]), "before_lot": c["before_lot"],
                                 "life_at_change_pct": c["life_at_change_pct"]} for c in scn["tooling"]]}


def calibration_log(scn):
    return "calibration", {"rows": scn["calibration"]}


def chemistry_log(scn):
    return "chemistry", {"rows": scn["chemistry"]}


def incoming_inspection(scn):
    used = {l["coil"] for l in scn["world"]["lots"]}
    return "incoming", {"rows": [{"coil": c["coil"], "heat": c["heat"], "supplier": "Wire mill S-02", "received": clock(c["received"]), "certificate": "Checked",
                                  "surface_check": "By eye", "result": "Released", "note": c.get("note", "")} for c in scn["world"]["coils"] if c["coil"] in used]}


def order_test(scn, test, lot):
    if test not in W.TESTS:
        raise ToolError(f"Unknown test {test!r}. The tests are: {', '.join(W.TESTS)}.")
    lot = W.name(W.num(lot))
    if not any(l["lot"] == lot for l in scn["world"]["lots"]):
        raise ToolError(f"No retained bolts for {lot}.")
    return f"test:{test}", W.lab(scn, test, lot)


RUN = {f.__name__: f for f in (control_plan, lots, station_records, reject_counts, maintenance_log, tooling_log, calibration_log,
                               chemistry_log, incoming_inspection, order_test)}


def instruction(brief: dict) -> str:
    """The brief as the text a model reads."""
    c, limits = brief["complaint"], brief["limits"]
    listed = lambda items: "\n".join(f"  {k}: {v}" for k, v in items.items())
    return f"""You are the quality engineer at a plant that makes {W.PRODUCT}, in lots of {W.QTY:,}.

A customer has complained.
  {c['customer']}, lot {c['lot']}, received {c['received']}.
  {c['issue']}.

Find the cause in the plant's records, decide which lots to hold, and choose the corrective actions. Then hand in one report with submit_report.

The line
  wire store, cold heading, thread rolling, heat treatment (harden, then temper), zinc plating, baking, final inspection, dispatch.
  Lots are numbered in the order they were made, {brief['lots']['first']} to {brief['lots']['last']}. Times are written as "Day 2 14:35".

The report
  cause      one cause from the list below.
  evidence   at most {limits['evidence']} record sources: the record that shows the fault, and the log that explains why it happened.
             Cite only sources you pulled, and only those that show the cause, not everything you looked at.
  hold_lots  every lot the fault affected: the lots made outside a control-plan limit because of it, in the store or already at a customer.
             A plant's records also show deviations that have nothing to do with the complaint. A lot is not held for one of those.
  actions    at most {limits['actions']} corrective actions that would stop this cause from happening again or from reaching a customer.

Scoring, out of 100
  Root cause {WEIGHTS['root']}, evidence {WEIGHTS['evidence']}, containment {WEIGHTS['containment']}, corrective action {WEIGHTS['action']}, efficiency {WEIGHTS['efficiency']}.
  The right cause earns its points only as far as your evidence shows it.
  An affected lot left at a customer costs most. A lot held for no reason costs a little, and so does each wrong action.
  The first {FREE_PULLS} record pulls are free, then every 3 cost a point. Each laboratory test costs 2 points.

Limits
  {limits['calls']} tool calls. A query returns at most {limits['lots_per_call']} lots.

Causes
{listed(W.CAUSES)}

Corrective actions
{listed(W.ACTIONS)}

Record sources, for evidence
  {', '.join(W.SOURCES)}

Laboratory tests
{listed(W.TESTS)}
"""


# ---- What the built-in agents need to know about this plant ----

PRIOR = {"delayed": "bake_delay", "head": "wire_seam", "torque": "thread_die_worn", "coating": "bath_drift"}     # likeliest cause for each kind of complaint
LOGS = {"maintenance": "maintenance_log", "tooling": "tooling_log", "calibration": "calibration_log", "chemistry": "chemistry_log", "incoming": "incoming_inspection"}
FLOOD = ["maintenance", "tooling", "furnace", "oven", "rolling"]                                                # what a report cites when it cites blindly
# For each kind of complaint: the checks to make in order. (station, value, limit broken when, cause, logs to pull)
CHECKS = {
    "delayed": [("oven", "wait_h", lambda v: v > W.LIMITS["wait_h"][1], "bake_delay", ["maintenance"]),
                ("furnace", "tempering_c", lambda v: v < W.LIMITS["tempering_c"][0], "temper_low", ["maintenance"])],
    "torque": [("rolling", "pitch_dia_mm", lambda v: v < W.LIMITS["pitch_dia_mm"][0], "thread_die_worn", ["tooling", "calibration"]),
               ("furnace", "hardening_c", lambda v: v < W.LIMITS["hardening_c"][0], "furnace_dip", ["maintenance"])],
    "head": [("heading", "head_height_mm", lambda v: v > W.LIMITS["head_height_mm"][1], "heading_die_worn", ["tooling"])],
    "coating": [("plating", "bath_ph", lambda v: v > W.LIMITS["bath_ph"][1], "bath_drift", ["chemistry"])],
}

# With the plant graph. Which cause a broken limit on a value means, and the logs that explain it: the table above, by value and not by complaint.
FINDINGS = {f"{station}.{value}": (cause, logs) for checks in CHECKS.values() for station, value, _, cause, logs in checks}
# The record source behind each kind of thing the graph holds. A step's records are cited by the step's own name.
GRAPH = {"event": {"Breakdown": "maintenance", "Planned work": "maintenance", "Tool change": "tooling"}, "instrument": "calibration", "tool": "tooling",
         "sample": "chemistry", "received": "incoming", "rejects": "rejects", "lot": "lots"}
UNRELATED = {f"{e.station}.{e.value}" for e in W.EXCURSIONS}       # the values a run's unrelated excursion can be on. Only hold_informed is told
NO_RULE = {"wire_seam"}                 # faults that break none of the plant's own rules: the seams came in with the wire


def symptom(brief: dict) -> str:
    issue = brief["complaint"]["issue"].lower()
    return "delayed" if "after tightening" in issue else "head" if "head cracked" in issue else "torque" if "torque" in issue else "coating"


def around(brief: dict) -> dict:
    return toolkit.around(brief, W)


def pull(source: str, brief: dict):
    """The call that fetches one record source."""
    if source in LOGS:
        return LOGS[source], {}
    if source.startswith("test:"):
        return "order_test", {"test": source[5:], "lot": brief["complaint"]["lot"]}
    if source == "rejects":
        return "reject_counts", {"station": "heading", **around(brief)}
    return ("lots", around(brief)) if source == "lots" else ("station_records", {"station": source, **around(brief)})


def report(cause, evidence, hold, actions):
    return "submit_report", {"cause": cause, "evidence": list(evidence), HOLD: list(hold), "actions": list(actions)}


def scripted(brief, rng, truth=None):
    """Check the stations this kind of complaint points to, find the lots outside a limit, pull the log that explains it."""
    span, lot = around(brief), brief["complaint"]["lot"]
    for station, value, broken, cause, logs in CHECKS[symptom(brief)]:
        rows = (yield "station_records", {"station": station, **span})["rows"]
        bad = [r["lot"] for r in rows if broken(r[value])]
        if lot in bad:
            for log in logs:
                yield LOGS[log], {}
            yield report(cause, [station, *logs], bad, W.FIXES[cause])
    if symptom(brief) == "head":          # the die is sound, so look at the wire: which lots share the complaint lot's heat?
        rows = (yield "lots", span)["rows"]
        heat = next(r["heat"] for r in rows if r["lot"] == lot)
        bad = [r["lot"] for r in rows if r["heat"] == heat]
        yield "reject_counts", {"station": "heading", **span}
        yield "incoming_inspection", {}
        found = (yield "order_test", {"test": "metallography", "lot": lot}).get("finding", "")
        if "Seam" in found:
            yield report("wire_seam", ["rejects", "incoming", "test:metallography"], bad, W.FIXES["wire_seam"])
    yield report(PRIOR[symptom(brief)], [], [lot], [])            # nothing found: say so with an empty case


def log_chaser(brief, rng, truth=None):
    """Blame the first striking log entry that fits the complaint, and check no limit."""
    kind, n = symptom(brief), W.num(brief["complaint"]["lot"])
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
    yield pull(record, brief)
    yield report(cause, [record, log], [f"{W.name(n - 3)} to {W.name(n + 3)}"], W.FIXES[cause])
