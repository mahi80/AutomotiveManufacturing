"""The fastener plant. Records are read through the agent environment's tools, so the graph holds what an agent can see and no more."""
from __future__ import annotations

from datetime import timedelta

from ..model import Description, Equipment, Event, Instrument, Lot, Material, Notice, Parameter as P, Records, Sample, Segment, Step, Tool, limits_page, when
from ..reading import ask, episode, ranges

DIE_LIFE = 90.0          # per cent of rated life. The control plan's rule for heading and rolling: "Change the die at 90% of rated life"

DESCRIPTION = Description(
    plant="fasteners", site="Virtual fastener plant", product="bolts",
    equipment=(
        Equipment("production", "Bolt production", "Area"),
        Equipment("line-1", "Bolt line 1", "ProductionLine", "production"),
        Equipment("H-3", "Header H-3", "WorkCell", "line-1"),
        Equipment("R-2", "Roller R-2", "WorkCell", "line-1"),
        Equipment("F-1", "Furnace F-1", "WorkCell", "line-1"),
        Equipment("P-1", "Plating P-1", "WorkCell", "line-1"),
        Equipment("O-2", "Oven O-2", "WorkCell", "line-1"),
        Equipment("INSP-1", "Final inspection", "WorkCell", "line-1"),
        Equipment("stores", "Stores", "Area"),
        Equipment("wire-store", "Wire store", "StorageZone", "stores"),
        Equipment("dispatch", "Dispatch", "StorageZone", "stores"),
    ),
    segments=(
        Segment("wire", "Wire receipt", "wire-store"),
        Segment("heading", "Cold heading", "H-3", (
            P("head_height_mm", "Head height", "mm"),
            P("die_life_pct", "Heading die life used", "%", limits=(None, DIE_LIFE)))),
        Segment("rolling", "Thread rolling", "R-2", (
            P("pitch_dia_mm", "Pitch diameter", "mm"),
            P("die_life_pct", "Rolling die life used", "%", limits=(None, DIE_LIFE)),
            P("thread_gauge", "Thread gauge", kind="check", expected="go"))),
        Segment("furnace", "Heat treatment", "F-1", (
            P("hardening_c", "Hardening temperature", "Cel", "setting"),
            P("soak_min", "Soak time", "min", "setting"),
            P("quench_oil_c", "Quench oil temperature", "Cel"),
            P("tempering_c", "Tempering temperature", "Cel", "setting"),
            P("hardness_hrc", "Hardness after tempering", "{HRC}"))),
        Segment("plating", "Plating", "P-1", (
            P("current_a", "Plating current", "A"),
            P("coating_um", "Coating thickness", "um"),
            P("bath_ph", "Bath pH", "[pH]"),
            P("zinc_g_l", "Zinc in the bath", "g/L", "check"),
            P("note", "Note on the bath sample", kind="check"))),
        Segment("oven", "Baking", "O-2", (
            P("wait_h", "Wait between plating and baking", "h"),
            P("bake_c", "Baking temperature", "Cel"),
            P("bake_h", "Baking time", "h", "setting"))),
        Segment("inspection", "Final inspection", "INSP-1", (
            P("hardness_hrc", "Hardness", "{HRC}", "test"),
            P("tensile_mpa", "Tensile strength", "MPa", "test"),
            P("thread_gauge", "Thread gauge", kind="check", expected="go"),
            P("result", "Result", kind="test", expected="Pass"))),
        Segment("dispatch", "Dispatch", "dispatch"),
    ),
    materials=(
        Material("bolts", "M10 bolts, grade 10.9"),
        Material("wire", "Wire coil, alloy steel for grade 10.9", (
            P("certificate", "Mill certificate", kind="check", expected="Checked"),
            P("surface_check", "Surface check", kind="check"),
            P("result", "Incoming result", kind="check", expected="Released"),
            P("note", "Note at incoming inspection", kind="check"))),
        Material("heat", "Steel heat, alloy steel for grade 10.9"),
    ),
    waits=(("plating", "oven", 4.0),),       # the control plan's rule for the oven: "Start baking within 4 hours of plating"
)

ASSETS = {"Final inspection": "INSP-1", "Header H-3": "H-3", "Plating P-1": "P-1", "Oven O-2": "O-2", "Furnace F-1": "F-1", "Roller R-2": "R-2"}   # the maintenance log's names
USED_AT = {"Cold heading": ["heading"], "Thread rolling and final inspection": ["rolling", "inspection"], "Heat treatment and final inspection": ["furnace", "inspection"],
           "Plating": ["plating"], "Final inspection": ["inspection"], "Heat treatment": ["furnace"]}                                          # the calibration log's names
TOOL = {"heading": ("heading-die", "H-3"), "rolling": ("rolling-dies", "R-2")}
KIND = {"Planned": "Planned work", "Breakdown": "Breakdown"}
STEPS = ["heading", "rolling", "furnace", "plating", "oven", "inspection"]
NAMED = {"lot", "at", "machine", "gauge", "plated_at", "bake_start"}       # fields that name things or times and are not values


def read(task) -> Records:
    """One task of the agent environment, read through its tools."""
    ep = episode(task)
    spans, note = ranges(ep), ep.brief["complaint"]
    as_of = when(note["received"])
    limits, rules = limits_page(ask(ep, "control_plan"), step="station")

    lots = {}
    for first, last in spans:
        for row in ask(ep, "lots", first=first, last=last):
            lots[row["lot"]] = Lot(row["lot"], "bolts", made_for=row["made_for"], derived_from=[row["coil"]],
                                   shipped=(row["shipped_to"], when(row["shipped_at"])) if row["shipped_to"] else None)
        for step in STEPS:
            for row in ask(ep, "station_records", station=step, first=first, last=last):
                lot = lots[row["lot"]]
                started = when(row["bake_start"]) if step == "oven" else None          # the oven's record is written when baking starts
                lot.steps[step] = Step(started or when(row["at"]), {k: v for k, v in row.items() if k not in NAMED}, started=started,
                                       assets=[row["gauge"]] if row.get("gauge") else [], consumed=lot.derived_from if step == "heading" else [])
        for step in ["wire", *STEPS]:
            for row in ask(ep, "reject_counts", station=step, first=first, last=last):
                lots[row["lot"]].rejects[step] = row["rejected"]

    coils = [Lot(row["coil"], "wire", supplier=row["supplier"], received=when(row["received"]), derived_from=[row["heat"]],
                 values={k: row[k] for k in ("certificate", "surface_check", "result", "note")}) for row in ask(ep, "incoming_inspection")]
    heats = [Lot(heat, "heat", supplier=coils[0].supplier) for heat in sorted({c.derived_from[0] for c in coils})]

    events = [Event(KIND[row["kind"]], when(row["to"]), row["event"], equipment=ASSETS[row["asset"]], started=when(row["from"])) for row in ask(ep, "maintenance_log")]
    tools = {}
    for row in ask(ep, "tooling_log"):
        key, on = TOOL[row["station"]]
        tools[key] = Tool(key, row["tool"], on, DIE_LIFE, "%")
        events.append(Event("Tool change", when(row["changed_at"]), f"{row['tool']} changed before lot {row['before_lot']}", equipment=on, asset=key, usage=row["life_at_change_pct"]))
    instruments = [Instrument(row["gauge"], row["what"], USED_AT[row["used_at"]], as_of + timedelta(days=row["due_in_days"]), interval_days=row["interval_days"])
                   for row in ask(ep, "calibration_log")]
    samples = [Sample("P-1", "plating", when(row["at"]), {k: row[k] for k in ("bath_ph", "zinc_g_l", "note")}) for row in ask(ep, "chemistry_log")]

    parties = {name: "Customer" for lot in lots.values() for name in (lot.made_for, lot.shipped and lot.shipped[0]) if name}
    parties |= {c.supplier: "Supplier" for c in coils}
    parties.setdefault(note["customer"], "Customer")
    return Records(name=task.id, as_of=as_of, lots=heats + coils + list(lots.values()), limits=limits, rules=rules, tools=list(tools.values()), instruments=instruments,
                   events=events, samples=samples, parties=parties, notice=Notice(note.get("kind") or "Customer complaint", note["customer"], note["lot"], as_of, note["issue"]))
