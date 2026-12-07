"""The tablet plant as an agent sees it: its tools, its brief, and the reference solver.

Each tool takes the run of the plant and returns (source, result). The source is the name
an agent uses when it cites that record as evidence. A record is shown only when its step
was finished at the time of the notification. Nothing here reads the answer except
order_test, which asks the laboratory about one batch.
"""
from __future__ import annotations

from sim.core import clock

from .. import toolkit
from ..toolkit import MAX_LOTS, TEXT_LIST, ToolError, answer, tool
from ..verify import FREE_PULLS, WEIGHTS
from . import tablets as W

NAME, UNIT, HOLD = "tablets", ("batch", "batches"), "hold_batches"
GIVEN, LIMITS_DOC = "notification", "process_limits"          # known from the start; the page of rules and limits
NEUTRAL = {"notification", "process_limits", "batches"}       # always fair to cite: they neither earn nor cost
REJECT_STEPS = ["compression", "coating", "packing"]

_BATCH = {"type": "string", "description": "Batch number, for example B-0352"}
_RANGE = {"first": {**_BATCH, "description": "First batch of the range, for example B-0340"}, "last": {**_BATCH, "description": "Last batch of the range"}}
SCHEMAS = [
    tool("process_limits", "The rule, the validated ranges and the specification for each step."),
    tool("batches", f"A range of batches: when each started, its drug substance lot, where it stands now, and where it was sent. At most {MAX_LOTS} batches a call.", _RANGE, ("first", "last")),
    tool("station_records", f"What one step recorded for a range of batches. qc is the laboratory's release testing. At most {MAX_LOTS} batches a call.",
         {"station": {"type": "string", "enum": W.STATIONS}, **_RANGE}, ("station", "first", "last")),
    tool("reject_counts", f"Tablets rejected at one step, by reason, for a range of batches of {W.QTY:,}. At most {MAX_LOTS} batches a call.",
         {"station": {"type": "string", "enum": REJECT_STEPS}, **_RANGE}, ("station", "first", "last")),
    tool("equipment_log", "Breakdowns and planned jobs on process equipment and laboratory instruments."),
    tool("tooling_log", "Punch sets returned from the press, with the tablets each had made and what inspection found."),
    tool("calibration_log", "Every balance and instrument: when it was last calibrated and what was found."),
    tool("materials_log", "Drug substance lots received, with the supplier's results and whether each lot was released."),
    tool("order_test", "Order a laboratory test on retained samples of one batch. Tests cost money and time.",
         {"test": {"type": "string", "enum": list(W.TESTS)}, "batch": _BATCH}, ("test", "batch")),
    tool("submit_report", "Hand in the report. This closes the investigation.",
         {"cause": {"type": "string", "enum": list(W.CAUSES)},
          "evidence": {**TEXT_LIST, "description": "The record sources that show the cause"},
          "hold_batches": {**TEXT_LIST, "description": 'Batches the fault affected. A batch number, or a range such as "B-0348 to B-0353"'},
          "actions": {**TEXT_LIST, "description": "Corrective and preventive actions, by name"}}, ("cause", "evidence", "hold_batches", "actions")),
]
BY_NAME = {s["name"]: s for s in SCHEMAS}


def _range(scn, first, last, step=None):
    """The batches asked for. With a step, only those that had finished it when the notification came."""
    chosen, note = toolkit.span(scn["world"]["lots"], first, last, W.num, UNIT)
    if step:
        chosen = [b for b in chosen if b["t"][step] <= scn["world"]["now"]]
        note = note or (None if chosen else "None of these batches has finished that step yet.")
    return chosen, note


def process_limits(scn):
    return "process_limits", {"rows": W.PROCESS_LIMITS}


def batches(scn, first, last):
    chosen, note = _range(scn, first, last)
    return "batches", answer([{"batch": b["lot"], "started": clock(b["start"]), "drug_substance_lot": b["api_lot"], "status": b["status"],
                               "sent_to": b["shipped_to"], "sent_at": clock(b["t"]["dispatch"]) if b["shipped_to"] else None} for b in chosen], note)


def station_records(scn, station, first, last):
    if station not in W.STATIONS:
        raise ToolError(f"Unknown station {station!r}. The stations are: {', '.join(W.STATIONS)}.")
    chosen, note = _range(scn, first, last, station)
    row = {
        "dispensing": lambda b: {"drug_substance_lot": b["api_lot"], "api_kg": b["api_kg"], "balance": "BAL-02", "balance_check": b["balance_check"]},
        "granulation": lambda b: {"equipment": "RMG-1", "binder_kg": b["binder_kg"], "kneading_s": b["kneading_s"]},
        "drying": lambda b: {"equipment": "FBD-1", "inlet_c": b["inlet_c"], "drying_min": b["drying_min"], "lod_pct": b["lod_pct"]},
        "blending": lambda b: {"equipment": "BL-1", "blend_min": b["blend_min"], "lubrication_min": b["lubrication_min"], "blend_yield_pct": b["blend_yield_pct"]},
        "compression": lambda b: {"press": "TP-2", "punch_set": b["punch_set"], "punch_set_tablets_m": b["punch_set_tablets_m"], "press_rpm": b["press_rpm"], "main_force_kn": b["main_force_kn"],
                                  "avg_weight_mg": b["avg_weight_mg"], "hardness_n": b["hardness_n"], "friability_pct": b["friability_pct"]},
        "coating": lambda b: {"equipment": "AC-1", "weight_gain_pct": b["weight_gain_pct"]},
        "qc": lambda b: {"instrument": "HPLC-03", "sst_rsd_pct": b["sst_rsd_pct"], "assay_pct": b["assay_pct"], "cu_av": b["cu_av"], "dissolution_pct": b["dissolution_pct"],
                         "result": "Out of specification" if b["oos"] else "Pass"},
    }[station]
    return station, answer([{"batch": b["lot"], "at": clock(b["t"][station]), **row(b)} for b in chosen], note)


def reject_counts(scn, station, first, last):
    if station not in REJECT_STEPS:
        raise ToolError(f"Unknown station {station!r}. Rejects are counted at: {', '.join(REJECT_STEPS)}.")
    chosen, note = _range(scn, first, last, station)
    return "rejects", answer([{"batch": b["lot"], "rejected": b["rejects"][station]} for b in chosen], note)


def equipment_log(scn):
    return "equipment", {"rows": [{**e, "from": clock(e["from"]), "to": clock(e["to"])} for e in scn["world"]["maintenance"]]}


def tooling_log(scn):
    return "tooling", {"rows": [{"tool": c["tool"], "press": c["press"], "returned_at": clock(c["returned_at"]), "before_batch": c["before_lot"],
                                 "tablets_m": c["tablets_m"], "inspection": c["inspection"]} for c in scn["tooling"]]}


def calibration_log(scn):
    return "calibration", {"rows": scn["calibration"]}


def materials_log(scn):
    return "materials", {"rows": scn["materials"]}


def order_test(scn, test, batch):
    if test not in W.TESTS:
        raise ToolError(f"Unknown test {test!r}. The tests are: {', '.join(W.TESTS)}.")
    batch = W.name(W.num(batch))
    found = next((b for b in scn["world"]["lots"] if b["lot"] == batch), None)
    if found is None or found["t"]["compression"] > scn["world"]["now"]:
        raise ToolError(f"No retained tablets for {batch}.")
    return f"test:{test}", W.lab(scn, test, batch)


RUN = {f.__name__: f for f in (process_limits, batches, station_records, reject_counts, equipment_log, tooling_log, calibration_log, materials_log, order_test)}


def instruction(brief: dict) -> str:
    """The brief as the text a model reads."""
    c, limits = brief["complaint"], brief["limits"]
    listed = lambda items: "\n".join(f"  {k}: {v}" for k, v in items.items())
    return f"""You are the quality assurance investigator at a plant that makes {W.PRODUCT}, in batches of {W.QTY:,}.

A notification has come in.
  {c['kind']} from {c['customer']}, batch {c['lot']}, received {c['received']}.
  {c['issue']}.

Find the cause in the plant's records, decide which batches are affected, and choose the corrective and preventive actions. Then hand in one report with submit_report.

The process
  dispensing, wet granulation, drying, blending and lubrication, compression, film coating, packing, then release testing by quality control and release by quality assurance.
  Three batches are made a day, numbered in order, {brief['lots']['first']} to {brief['lots']['last']}. A record exists only for a step that is finished. Times are written as "Day 2 14:35".

The report
  cause         one cause from the list below.
  evidence      at most {limits['evidence']} record sources: the record that shows the fault, and the log that explains why it happened.
                Cite only sources you pulled, and only those that show the cause, not everything you looked at.
  hold_batches  every batch the fault affected: the batches made or tested outside a validated range or rule because of it, or made from
                the material that carried it, whether in process, under test, in the warehouse or already sent to a depot.
                A plant's records also show deviations that have nothing to do with the notification. A batch is not held for one of those.
  actions       at most {limits['actions']} corrective and preventive actions that would stop this cause from happening again or from reaching the market.

Scoring, out of 100
  Root cause {WEIGHTS['root']}, evidence {WEIGHTS['evidence']}, containment {WEIGHTS['containment']}, corrective action {WEIGHTS['action']}, efficiency {WEIGHTS['efficiency']}.
  The right cause earns its points only as far as your evidence shows it.
  An affected batch left with a depot costs most. A batch held for no reason costs a little, and so does each wrong action.
  The first {FREE_PULLS} record pulls are free, then every 3 cost a point. Each laboratory test costs 2 points.

Limits
  {limits['calls']} tool calls. A query returns at most {limits['lots_per_call']} batches.

Causes
{listed(W.CAUSES)}

Corrective and preventive actions
{listed(W.ACTIONS)}

Record sources, for evidence
  {', '.join(W.SOURCES)}

Laboratory tests
{listed(W.TESTS)}
"""


# ---- What the built-in agents need to know about this plant ----

PRIOR = {"dissolution": "over_lubrication", "assay": "balance_drift", "capping": "worn_punches"}       # likeliest cause for each kind of notification
LOGS = {"equipment": "equipment_log", "tooling": "tooling_log", "calibration": "calibration_log", "materials": "materials_log"}
FLOOD = ["equipment", "tooling", "calibration", "blending", "compression"]                             # what a report cites when it cites blindly
over, under = (lambda key: lambda v: v > W.LIMITS[key][1]), (lambda key: lambda v: v < W.LIMITS[key][0])
# For each kind of notification: the checks to make in order. (station, value, limit broken when, cause, log to pull)
CHECKS = {
    "dissolution": [("granulation", "kneading_s", over("kneading_s"), "over_granulation", "equipment"),
                    ("granulation", "binder_kg", over("binder_kg"), "excess_binder", "equipment"),
                    ("blending", "lubrication_min", over("lubrication_min"), "over_lubrication", "equipment"),
                    ("compression", "hardness_n", over("hardness_n"), "high_hardness", "equipment")],
    "assay": [("qc", "sst_rsd_pct", over("sst_rsd_pct"), "lab_error", "equipment"),
              ("dispensing", "balance_check", lambda v: v == "Not done", "balance_drift", "calibration"),
              ("blending", "blend_min", under("blend_min"), "short_blending", "equipment")],
    "capping": [("drying", "lod_pct", under("lod_pct"), "over_drying", "equipment"),
                ("compression", "punch_set_tablets_m", over("punch_set_tablets_m"), "worn_punches", "tooling"),
                ("compression", "press_rpm", over("press_rpm"), "press_speed_high", "equipment")],
}

# With the plant graph. Which cause a broken limit on a value means, and the log that explains it: the table above, by value and not by notification.
FINDINGS = {f"{station}.{value}": (cause, [log]) for checks in CHECKS.values() for station, value, _, cause, log in checks}
# The same for a finding on what was bought in. It names no batch: the batches to hold are those made from it, and the record to cite with it is theirs.
RECEIVED = {f"drug-substance.{value}": ("api_out_of_specification", ["qc"]) for value in W.API_SPEC}
# The record source behind each kind of thing the graph holds. A step's records are cited by the step's own name.
GRAPH = {"event": {"Breakdown": "equipment", "Planned work": "equipment", "Tool change": "tooling"}, "instrument": "calibration", "tool": "tooling",
         "received": "materials", "rejects": "rejects", "lot": "batches"}
UNRELATED = {f"{e.station}.{e.value}" for e in W.EXCURSIONS}       # the values a run's unrelated excursion can be on. Only hold_informed is told
NO_RULE = set()                                  # faults that break none of the plant's own rules: every one of this plant's breaks one


def symptom(brief: dict) -> str:
    issue = brief["complaint"]["issue"].lower()
    return "dissolution" if "dissolution" in issue else "assay" if "assay" in issue else "capping"


def around(brief: dict) -> dict:
    return toolkit.around(brief, W)


def pull(source: str, brief: dict):
    """The call that fetches one record source."""
    if source in LOGS:
        return LOGS[source], {}
    if source.startswith("test:"):
        return "order_test", {"test": source[5:], "batch": brief["complaint"]["lot"]}
    if source == "rejects":
        return "reject_counts", {"station": "compression", **around(brief)}
    return ("batches", around(brief)) if source == "batches" else ("station_records", {"station": source, **around(brief)})


def report(cause, evidence, hold, actions):
    return "submit_report", {"cause": cause, "evidence": list(evidence), HOLD: list(hold), "actions": list(actions)}


def scripted(brief, rng, truth=None):
    """Check the steps this kind of notification points to, find the batches outside a limit, pull the log that explains it.
    Where no limit is broken on a batch that is low in assay, look at the drug substance it was made from."""
    span, batch, kind = around(brief), brief["complaint"]["lot"], symptom(brief)
    records = {}                                  # a step's records are pulled once, however many of its values are checked
    for station, value, broken, cause, log in CHECKS[kind]:
        if station not in records:
            records[station] = (yield "station_records", {"station": station, **span})["rows"]
        bad = [r["batch"] for r in records[station] if broken(r[value])]
        if batch in bad:
            yield LOGS[log], {}
            yield report(cause, [station, log], bad, W.FIXES[cause])
    if kind == "assay":                   # the laboratory, the balance and the blend are sound: was the batch's drug substance lot inside its specification?
        rows = (yield "batches", span)["rows"]
        made_from = next(r["drug_substance_lot"] for r in rows if r["batch"] == batch)
        received = next(m for m in (yield "materials_log", {})["rows"] if m["lot"] == made_from)
        if any(W.outside(received[value], limits) for value, limits in W.API_SPEC.items()):
            bad = [r["batch"] for r in rows if r["drug_substance_lot"] == made_from]
            yield report("api_out_of_specification", ["materials", "qc"], bad, W.FIXES["api_out_of_specification"])
    yield report(PRIOR[kind], [], [batch], [])                    # nothing found: say so with an empty case


def log_chaser(brief, rng, truth=None):
    """Blame the first striking log entry that fits the notification, and check no limit."""
    kind, n = symptom(brief), W.num(brief["complaint"]["lot"])
    seen = {}
    for log in ("equipment", "tooling", "calibration", "materials"):
        seen[log] = (yield LOGS[log], {})["rows"]
    said = lambda asset, word: any(asset in e["asset"] and word in e["event"] for e in seen["equipment"])
    clues = [   # (cause, kind of notification, record to cite, log to cite, the entry that points to it is there)
        ("over_granulation", "dissolution", "granulation", "equipment", said("RMG-1", "imer")),
        ("excess_binder", "dissolution", "granulation", "equipment", said("RMG-1", "Binder")),
        ("over_lubrication", "dissolution", "blending", "equipment", said("BL-1", "ecipe") or said("BL-1", "imer")),
        ("high_hardness", "dissolution", "compression", "equipment", said("TP-2", "orce")),
        ("short_blending", "assay", "blending", "equipment", any("BL-1" in e["asset"] and e["kind"] == "Breakdown" for e in seen["equipment"])),
        ("lab_error", "assay", "qc", "equipment", said("HPLC-03", "seal")),
        ("balance_drift", "assay", "dispensing", "calibration", any("tolerance. Adjusted" in c["as_found"] for c in seen["calibration"])),
        ("api_out_of_specification", "assay", "qc", "materials", any(m["assay_pct"] < 98 for m in seen["materials"])),      # a lot that stands out from the rest
        ("over_drying", "capping", "drying", "equipment", said("FBD-1", "probe")),
        ("worn_punches", "capping", "compression", "tooling", any(c["tablets_m"] > 15 for c in seen["tooling"])),
        ("press_speed_high", "capping", "compression", "equipment", said("TP-2", "Speed")),
    ]
    fits = [c for c in clues if c[1] == kind]
    cause, _, record, log, _ = next((c for c in fits if c[4]), fits[0])
    yield pull(record, brief)
    yield report(cause, [record, log], [f"{W.name(n - 2)} to {W.name(n + 2)}"], W.FIXES[cause])
