"""The tools an agent has: pull records, order lab tests, hand in the report.

Each function takes the run of the plant and returns (source, result). The source is the
name an agent uses when it cites that record as evidence. Nothing here reads the truth
except order_test, which asks the laboratory about one lot.
"""
from __future__ import annotations

from sim.core import clock

from . import plant

MAX_LOTS = 40
KEY = {"inspection": "inspect"}                      # the simulator's name for a station


class ToolError(Exception):
    """A call the plant cannot answer. The message goes back to the agent."""


def _tool(name, description, properties=None, required=()):
    return {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties or {}, "required": list(required), "additionalProperties": False}}


_LOT = {"type": "string", "description": "Lot number, for example L-0412"}
_RANGE = {"first": {**_LOT, "description": "First lot of the range, for example L-0400"}, "last": {**_LOT, "description": "Last lot of the range"}}
_LIST = {"type": "array", "items": {"type": "string"}}
SCHEMAS = [
    _tool("control_plan", "The rule and the limits for each station."),
    _tool("lots", f"Where a range of lots came from and went: customer, wire coil, heat, when plated, when shipped. At most {MAX_LOTS} lots a call.", _RANGE, ("first", "last")),
    _tool("station_records", f"What one station recorded for a range of lots. At most {MAX_LOTS} lots a call.",
          {"station": {"type": "string", "enum": plant.STATIONS}, **_RANGE}, ("station", "first", "last")),
    _tool("reject_counts", f"Parts rejected at one station, by reason, for a range of lots of {plant.QTY:,} bolts. At most {MAX_LOTS} lots a call.",
          {"station": {"type": "string", "enum": ["wire"] + plant.STATIONS}, **_RANGE}, ("station", "first", "last")),
    _tool("maintenance_log", "Breakdowns and planned jobs on every machine."),
    _tool("tooling_log", "Die changes at heading and thread rolling, with the die's life when it was changed."),
    _tool("calibration_log", "Every gauge and whether it is inside its calibration date."),
    _tool("chemistry_log", "The plating bath check made each shift."),
    _tool("incoming_inspection", "Wire coils received: supplier, heat and the checks made at receipt."),
    _tool("order_test", "Order a laboratory test on retained bolts from one lot. Tests cost money and time.",
          {"test": {"type": "string", "enum": list(plant.TESTS)}, "lot": _LOT}, ("test", "lot")),
    _tool("submit_report", "Hand in the report. This closes the investigation.",
          {"cause": {"type": "string", "enum": list(plant.CAUSES)},
           "evidence": {**_LIST, "description": "The record sources that show the cause"},
           "hold_lots": {**_LIST, "description": 'Lots to hold or recall. A lot number, or a range such as "L-0409 to L-0416"'},
           "actions": {**_LIST, "description": "Corrective actions, by name"}}, ("cause", "evidence", "hold_lots", "actions")),
]
BY_NAME = {s["name"]: s for s in SCHEMAS}


def _range(scn, first, last):
    a, b = sorted((plant.num(first), plant.num(last)))
    lots = scn["world"]["lots"]
    if a < 0:
        raise ToolError(f"Give lot numbers such as {lots[0]['lot']}.")
    chosen = [l for l in lots if a <= plant.num(l["lot"]) <= b]
    if not chosen:
        raise ToolError(f"No lots in that range. Lots run from {lots[0]['lot']} to {lots[-1]['lot']}.")
    if len(chosen) > MAX_LOTS:
        return chosen[:MAX_LOTS], f"Only the first {MAX_LOTS} lots are shown. Ask again from {chosen[MAX_LOTS]['lot']} for the rest."
    return chosen, None


def _answer(rows, note=None):
    return {"rows": rows, "note": note} if note else {"rows": rows}


def control_plan(scn):
    return "control_plan", {"rows": plant.CONTROL_PLAN}


def lots(scn, first, last):
    chosen, note = _range(scn, first, last)
    return "lots", _answer([{"lot": l["lot"], "made_for": l["order"], "coil": l["coil"], "heat": l["heat"], "plated_at": clock(l["t"]["plating"]),
                             "shipped_to": l["shipped_to"], "shipped_at": clock(l["t"]["dispatch"]) if l["shipped_to"] else None} for l in chosen], note)


def station_records(scn, station, first, last):
    if station not in plant.STATIONS:
        raise ToolError(f"Unknown station {station!r}. The stations are: {', '.join(plant.STATIONS)}.")
    chosen, note = _range(scn, first, last)
    row = {
        "heading": lambda l: {"at": clock(l["t"]["heading"]), "machine": "H-3", "head_height_mm": l["head_height_mm"], "die_life_pct": l["heading_die_pct"]},
        "rolling": lambda l: {"at": clock(l["t"]["rolling"]), "machine": "R-2", "pitch_dia_mm": l["pitch_dia_mm"], "die_life_pct": l["rolling_die_pct"], "thread_gauge": "go"},
        "furnace": lambda l: {"at": clock(l["t"]["furnace"]), "hardening_c": l["furnace_c"], "soak_min": 45, "tempering_c": l["temper_c"], "hardness_hrc": l["hardness_hrc"]},
        "plating": lambda l: {"at": clock(l["t"]["plating"]), "coating_um": l["coating_um"], "bath_ph": l["bath_ph"]},
        "oven": lambda l: {"plated_at": clock(l["t"]["plating"]), "bake_start": clock(l["t"]["oven"]), "wait_h": l["wait_h"], "bake_c": 200, "bake_h": 4},
        "inspection": lambda l: {"at": clock(l["t"]["inspect"]), "hardness_hrc": l["hardness_hrc"], "tensile_mpa": l["tensile_mpa"], "thread_gauge": "go", "gauge": "TG-2", "result": "Pass"},
    }[station]
    return station, _answer([{"lot": l["lot"], **row(l)} for l in chosen], note)


def reject_counts(scn, station, first, last):
    if station != "wire" and station not in plant.STATIONS:
        raise ToolError(f"Unknown station {station!r}. The stations are: wire, {', '.join(plant.STATIONS)}.")
    chosen, note = _range(scn, first, last)
    return "rejects", _answer([{"lot": l["lot"], "rejected": l["rejects"][KEY.get(station, station)]} for l in chosen], note)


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
    if test not in plant.TESTS:
        raise ToolError(f"Unknown test {test!r}. The tests are: {', '.join(plant.TESTS)}.")
    lot = plant.name(plant.num(lot))
    if not any(l["lot"] == lot for l in scn["world"]["lots"]):
        raise ToolError(f"No retained bolts for {lot}.")
    return f"test:{test}", plant.lab(scn, test, lot)


RUN = {f.__name__: f for f in (control_plan, lots, station_records, reject_counts, maintenance_log, tooling_log, calibration_log,
                               chemistry_log, incoming_inspection, order_test)}


def check(name: str, args: dict) -> None:
    """Refuse a call whose arguments do not fit the tool."""
    if name not in BY_NAME:
        raise ToolError(f"Unknown tool {name!r}. The tools are: {', '.join(BY_NAME)}.")
    spec = BY_NAME[name]["parameters"]
    extra, missing = sorted(set(args) - set(spec["properties"])), [k for k in spec["required"] if k not in args]
    if extra or missing:
        raise ToolError(f"{name} takes: {', '.join(spec['properties']) or 'nothing'}." + (f" Missing: {', '.join(missing)}." if missing else "")
                        + (f" Not known: {', '.join(extra)}." if extra else ""))
    for key, value in args.items():
        want = spec["properties"][key]["type"]
        if (want == "string" and not isinstance(value, str)) or (want == "array" and not (isinstance(value, list) and all(isinstance(v, str) for v in value))):
            raise ToolError(f"{key} must be {'text' if want == 'string' else 'a list of text values'}.")
