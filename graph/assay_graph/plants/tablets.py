"""The tablet plant. Records are read through the agent environment's tools, so the graph holds what an agent can see and no more."""
from __future__ import annotations

from datetime import timedelta

from ..model import Description, Equipment, Event, Instrument, Lot, Material, Notice, Parameter as P, Records, Segment, Step, Tool, limits_page, when
from ..reading import ask, episode, ranges

DESCRIPTION = Description(
    plant="tablets", site="Virtual tablet plant", product="tablets",
    equipment=(
        Equipment("production", "Solid dose production", "Area"),
        Equipment("line-1", "Tablet line 1", "ProcessCell", "production"),
        Equipment("BOOTH-1", "Dispensing booth", "Unit", "line-1"),
        Equipment("RMG-1", "Granulator RMG-1", "Unit", "line-1"),
        Equipment("FBD-1", "Dryer FBD-1", "Unit", "line-1"),
        Equipment("BL-1", "Blender BL-1", "Unit", "line-1"),
        Equipment("TP-2", "Tablet press TP-2", "Unit", "line-1"),
        Equipment("AC-1", "Coater AC-1", "Unit", "line-1"),
        Equipment("packing", "Packing", "ProductionLine", "production"),
        Equipment("BP-1", "Blister line BP-1", "WorkCell", "packing"),
        Equipment("quality", "Quality control", "Area"),
        Equipment("laboratory", "Quality control laboratory", "WorkCenter", "quality"),
        Equipment("HPLC-03", "Chromatograph HPLC-03", "WorkUnit", "laboratory"),
        Equipment("stores", "Stores", "Area"),
        Equipment("materials-store", "Materials store", "StorageZone", "stores"),
        Equipment("warehouse", "Finished goods warehouse", "StorageZone", "stores"),
    ),
    segments=(
        Segment("materials", "Receipt of drug substance", "materials-store"),
        Segment("dispensing", "Dispensing", "BOOTH-1", (
            P("api_kg", "Drug substance weighed", "kg"),
            P("balance_check", "Balance checked with weights before use", kind="check", expected="Done"))),
        Segment("granulation", "Wet granulation", "RMG-1", (
            P("binder_kg", "Binder solution added", "kg"),
            P("kneading_s", "Kneading time", "s"))),
        Segment("drying", "Fluid bed drying", "FBD-1", (
            P("inlet_c", "Inlet air temperature", "Cel", "setting"),
            P("drying_min", "Drying time", "min"),
            P("lod_pct", "Loss on drying", "%"))),
        Segment("blending", "Blending and lubrication", "BL-1", (
            P("blend_min", "Blending time", "min"),
            P("lubrication_min", "Lubrication time", "min"),
            P("blend_yield_pct", "Blend yield", "%"))),
        Segment("compression", "Compression", "TP-2", (
            P("punch_set_tablets_m", "Tablets made on the punch set", "10*6{tablets}"),
            P("press_rpm", "Press speed", "{rev}/min"),
            P("main_force_kn", "Main compression force", "kN"),
            P("avg_weight_mg", "Average tablet weight", "mg"),
            P("hardness_n", "Tablet hardness", "N"),
            P("friability_pct", "Friability", "%"))),
        Segment("coating", "Film coating", "AC-1", (
            P("weight_gain_pct", "Coating weight gain", "%"),)),
        Segment("packing", "Blister packing", "BP-1"),
        Segment("qc", "Release testing", "HPLC-03", (
            P("sst_rsd_pct", "System suitability, relative standard deviation", "%", "check"),
            P("assay_pct", "Assay, of label claim", "%", "test"),
            P("cu_av", "Content uniformity, acceptance value", "1", "test"),
            P("dissolution_pct", "Dissolved at 30 minutes", "%", "test"),
            P("result", "Result", kind="test", expected="Pass"))),
        Segment("release", "Release and distribution", "warehouse"),
    ),
    materials=(
        Material("tablets", "Metformin 500 mg film-coated tablets"),
        Material("drug-substance", "Metformin hydrochloride", (
            P("assay_pct", "Assay on the supplier's certificate", "%", "test"),
            P("loss_on_drying_pct", "Loss on drying on the supplier's certificate", "%", "test"),
            P("result", "Incoming result", kind="check", expected="Released"))),
    ),
)

ASSETS = {"Dryer FBD-1": "FBD-1", "Blister line BP-1": "BP-1", "Granulator RMG-1": "RMG-1", "Coater AC-1": "AC-1", "Blender BL-1": "BL-1",
          "Chromatograph HPLC-03": "HPLC-03", "Tablet press TP-2": "TP-2", "Dispensing booth": "BOOTH-1"}        # the equipment log's names
USED_AT = {"Dispensing": ["dispensing"], "Compression": ["compression"], "Drying": ["drying"], "Quality control": ["qc"]}   # the calibration log's names
INSTALLED = {"BAL-02": "BOOTH-1", "HPLC-03": "HPLC-03"}
KIND = {"Planned": "Planned work", "Breakdown": "Breakdown"}
STEPS = ["dispensing", "granulation", "drying", "blending", "compression", "coating", "qc"]
NAMED = {"batch", "at", "equipment", "press", "instrument", "balance", "punch_set", "drug_substance_lot"}     # fields that name things and are not values


def read(task) -> Records:
    """One task of the agent environment, read through its tools."""
    ep = episode(task)
    spans, note = ranges(ep), ep.brief["complaint"]
    as_of = when(note["received"])
    limits, rules = limits_page(ask(ep, "process_limits"))
    received_to = {"drug-substance": limits.pop("materials", {})}          # the page's row for receipt is the specification of what is received
    punch_life = limits["compression"]["punch_set_tablets_m"][1]            # a punch set's life is the same limit, seen from the tool's side

    lots, punch_sets = {}, set()
    for first, last in spans:
        for row in ask(ep, "batches", first=first, last=last):
            lots[row["batch"]] = Lot(row["batch"], "tablets", status=row["status"], derived_from=[row["drug_substance_lot"]],
                                     shipped=(row["sent_to"], when(row["sent_at"])) if row["sent_to"] else None)
        for step in STEPS:
            for row in ask(ep, "station_records", station=step, first=first, last=last):
                assets = [row[k] for k in ("balance", "punch_set", "instrument") if row.get(k)]
                punch_sets.update(row[k] for k in ("punch_set",) if row.get(k))
                lots[row["batch"]].steps[step] = Step(when(row["at"]), {k: v for k, v in row.items() if k not in NAMED}, assets=assets,
                                                     consumed=[row["drug_substance_lot"]] if step == "dispensing" else [])
        for step in ("compression", "coating", "packing"):
            for row in ask(ep, "reject_counts", station=step, first=first, last=last):
                lots[row["batch"]].rejects[step] = row["rejected"]

    supplied = [Lot(row["lot"], "drug-substance", supplier=row["supplier"],
                    values={"assay_pct": row["assay_pct"], "loss_on_drying_pct": row["loss_on_drying_pct"], "result": row["result"]}) for row in ask(ep, "materials_log")]
    known = {lot.id for lot in supplied}
    supplied += [Lot(x, "drug-substance") for x in sorted({y for lot in lots.values() for y in lot.derived_from} - known)]

    events = [Event(KIND[row["kind"]], when(row["to"]), row["event"], equipment=ASSETS[row["asset"]], started=when(row["from"])) for row in ask(ep, "equipment_log")]
    tools = {}
    for row in ask(ep, "tooling_log"):
        key = row["tool"].replace("Punch set ", "")
        tools[key] = Tool(key, row["tool"], row["press"], punch_life, "10*6{tablets}")
        events.append(Event("Tool change", when(row["returned_at"]), f"{row['tool']} returned to the tool store before batch {row['before_batch']}",
                            equipment=row["press"], asset=key, usage=row["tablets_m"], finding=row["inspection"]))
    for key in sorted(punch_sets - set(tools)):
        tools[key] = Tool(key, f"Punch set {key}", "TP-2", punch_life, "10*6{tablets}")
    instruments = [Instrument(row["instrument"], row["what"], USED_AT[row["used_at"]], as_of + timedelta(days=row["due_in_days"]),
                              interval_days=row["calibrated_days_ago"] + row["due_in_days"], last=as_of - timedelta(days=row["calibrated_days_ago"]),
                              as_found=row["as_found"], on=INSTALLED.get(row["instrument"])) for row in ask(ep, "calibration_log")]

    parties = {lot.shipped[0]: "Depot" for lot in lots.values() if lot.shipped}
    parties |= {lot.supplier: "Supplier" for lot in supplied if lot.supplier}
    parties.setdefault(note["customer"], "Laboratory" if "laboratory" in note["customer"].lower() else "Depot")
    return Records(name=task.id, as_of=as_of, lots=supplied + list(lots.values()), limits=limits, received_to=received_to, rules=rules, tools=list(tools.values()),
                   instruments=instruments, events=events, parties=parties, notice=Notice(note["kind"], note["customer"], note["lot"], as_of, note["issue"]))
