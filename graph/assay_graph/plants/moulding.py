"""The moulding plant. It is not in the agent environment yet, so its records come from the twin's own export, which leaves out the hidden cause."""
from __future__ import annotations

from sim import moulding as sim

from ..model import Description, Equipment, Event, Lot, Material, Notice, Parameter as P, Records, Segment, Step, Tool, when

SERVICE_EVERY = 50_000.0       # shots. The tool room's rule: "Service a mould every 50,000 shots"

DESCRIPTION = Description(
    plant="moulding", site="Virtual moulding plant", product="covers",
    equipment=(
        Equipment("production", "Moulding hall", "Area"),
        Equipment("line-1", "Cover line", "ProductionLine", "production"),
        Equipment("D-2", "Dryer D-2", "WorkCell", "line-1"),
        Equipment("IM-4", "Moulding press IM-4", "WorkCell", "line-1"),
        Equipment("C-1", "Camera C-1", "WorkCell", "line-1"),
        Equipment("A-2", "Clip fitting station A-2", "WorkCell", "line-1"),
        Equipment("INSP-1", "Final inspection", "WorkCell", "line-1"),
        Equipment("stores", "Stores", "Area"),
        Equipment("resin-store", "Resin store", "StorageZone", "stores"),
        Equipment("dispatch", "Dispatch", "StorageZone", "stores"),
        Equipment("maintenance", "Maintenance", "Area"),
        Equipment("toolroom", "Tool room", "WorkCenter", "maintenance"),
    ),
    segments=(
        Segment("resin", "Resin receipt", "resin-store"),
        Segment("dryer", "Drying", "D-2", (
            P("hopper_c", "Hopper temperature", "Cel", "setting"),
            P("residence_h", "Time in the dryer", "h", limits=(2.0, None)),          # station facts: "80 °C for at least 2 hours"
            P("regrind_pct", "Regrind in the mix", "%", limits=(None, 20.0)))),      # station facts: "Regrind limit: 20% of the mix"
        Segment("press", "Moulding", "IM-4", (
            P("shots", "Shots", "{shots}"),
            P("peak_pressure_bar", "Peak injection pressure", "bar"),
            P("speed_mm_s", "Injection speed", "mm/s", "setting"),
            P("hold_bar", "Hold pressure", "bar", "setting"))),
        Segment("camera", "Camera check", "C-1", (
            P("checked", "Covers checked", "{covers}"),
            P("rejected", "Covers rejected", "{covers}"),
            P("rejects_pct", "Share of covers rejected", "%", limits=(None, sim.REJECT_LIMIT)),   # the camera's rule: "Stop the press when rejects pass 3% in a lot"
            *(P(f"cavity_{n}", f"Rejects from cavity {n}", "{covers}") for n in range(1, sim.CAVITIES + 1)))),
        Segment("assembly", "Clip fitting", "A-2", (
            P("low_force_alarms", "Low push-in force alarms", "{covers}"),
            P("passed_on_retry", "Passed on the retry", "{covers}"),
            P("scrapped", "Scrapped at clip fitting", "{covers}"))),
        Segment("inspect", "Final inspection", "INSP-1", (
            P("weight_g", "Cover weight", "g", "test", limits=(84.0, 87.0)),          # station facts: "Weight limits: 84.0 to 87.0 g"
            P("fit", "Fit on the checking fixture", kind="test", expected="OK"),
            P("result", "Result", kind="test", expected="Pass"))),
        Segment("dispatch", "Dispatch", "dispatch"),
    ),
    materials=(
        Material("covers", "Fuse-box covers"),
        Material("resin", "Polypropylene with 20% talc, black", (P("melt_flow", "Melt flow on receipt", "g/(10.min)", "test"),)),
    ),
)

SUPPLIER = "Compounder S-11"          # from the resin store's facts
MOULD = Tool("T-118", "Mould T-118, 4 cavities, hot runner", "IM-4", SERVICE_EVERY, "{shots}")


def read(seed: int = 7) -> Records:
    """The run the twin shows."""
    r = sim.records(sim.simulate(seed=seed))
    lots = []
    for row in r["lots"]:
        started, ended, camera = when(row["started"]), when(row["ended"]), row["camera"]
        lot = Lot(row["lot"], "covers", made_for=row["order"], derived_from=[row["resin"]],
                  shipped=(row["dispatch"]["to"], when(row["dispatch"]["at"])) if row["dispatch"] else None)
        lot.steps["dryer"] = Step(started, dict(row["dryer"]), consumed=[row["resin"]])
        lot.steps["press"] = Step(ended, dict(row["press"]), started=started, assets=[MOULD.key])
        cavities = {f"cavity_{name.split()[-1]}": count for name, count in camera["by_cavity"].items()}
        lot.steps["camera"] = Step(ended, {"checked": camera["checked"], "rejected": camera["rejected"],
                                           "rejects_pct": round(100 * camera["rejected"] / camera["checked"], 4), **cavities})
        lot.steps["assembly"] = Step(ended, dict(row["assembly"]))
        if row["inspect"]:
            lot.steps["inspect"] = Step(when(row["inspect"]["at"]), {k: v for k, v in row["inspect"].items() if k != "at"})
        lot.rejects["camera"] = camera["by_defect"]
        lots.append(lot)
    resins = [Lot(row["lot"], "resin", supplier=SUPPLIER, received=when(row["received"]), values={"melt_flow": row["melt_flow"]}) for row in r["resins"]]
    events = [Event("Service", when(row["at"]), row["entry"], asset=MOULD.key, usage=row["shots"]) for row in r["service_log"]]
    events += [Event("Change of settings", when(row["at"]), row["change"], equipment="IM-4", by=row["by"], approved=row["approved"]) for row in r["setting_changes"]]
    note = r["complaints"][0]
    parties = {name: "Customer" for lot in lots for name in (lot.made_for, lot.shipped and lot.shipped[0]) if name} | {SUPPLIER: "Supplier"}
    return Records(name=f"moulding-story-{seed}", as_of=when(r["now"]), lots=resins + lots, rules={s["id"]: s["rule"] for s in sim.STATIONS if s["id"] != "toolroom"},
                   tools=[MOULD], events=events, parties=parties, notice=Notice("Customer complaint", note["customer"], note["lot"], when(note["received"]), note["issue"]))
