"""Virtual tractor assembly plant: castings to dispatch, 20 stations.

The flow follows a typical tractor line: transmission and rear axle castings are machined and built
into the transmission and axle; the tractor is "split" built (engine bolted to the transmission, the
engine and axle forming the frame), then front axle and steering, hydraulic lift and 3-point linkage,
paint, tank and wiring, sheet metal, platform or cabin, wheels, fluids, an end-of-line run test and PDI.
Everything is simulated; no company's data is used.

The hidden fault: at night the nutrunner that bolts the transmission to the rear axle loses its torque
calibration after a controller restart. It reports its target torque while the real torque is low. The
dial-wrench torque audit is done on day shift only, so the night's tractors pass and leak oil in the field.
"""
from __future__ import annotations

from datetime import timedelta

from . import line
from .core import at
from .line import station as st

PLANT, NAME, PRODUCT = "tractor", "Virtual tractor assembly plant", "45–55 hp tractors, 2WD and 4WD"
UNIT, ITEM, LOT_PREFIX, SERIAL = "batch", "tractor", "T", "Chassis"
BATCH = 12
BATCH_GAP = timedelta(minutes=50)
REGIONS = ["North dealers", "Central dealers", "Export"]
ORDERS = [REGIONS[0]] * 3 + [REGIONS[1]] * 2 + [REGIONS[2]]
FAULT_NAME = "nutrunner_calibration"
FAULT_FROM, FAULT_TO = at(1, 22, 30), at(2, 3, 40)
MOMENTS = [(at(1, 10, 0), "Normal shift", False), (at(2, 2, 30), "Hidden fault", True), (at(5, 11, 0), "Customer rejection", False)]
ESCAPE_COST = {"Field service visits": 520, "Joint reseal and oil": 380, "Transport and downtime claims": 300, "Warranty admin": 120}
COMPLAINT_FROM = "North dealers"
COMPLAINT = "{n} tractors from batch {lot} leak transmission oil at the rear axle joint within the first 50 hours"
CAPA_ID, CLAIM_ID = "CAPA-2026-061", "WC-4118"
EXAMPLE_RUN = {"cause": "low_joint_torque", "cited": ["complaint", "torque_trace", "nutrunner_alarm", "audit_gap", "teardown"],
               "actions": ["lock_out_on_cal_fault", "audit_night_tractors"], "pulls": 8, "tests": 1}

STATIONS = line.timeline([
    st("castings", "Castings receiving", "Machining", "rack", "ERP · incoming", [("Parts", "Transmission case, axle housings, centre housing"), ("Check", "Porosity sample per heat")],
       "Release a casting lot only after its porosity check", ("Porous casting", "Oil seep", "Foundry", "X-ray sample per heat", 6, 2, 4), rate=0.004, scrap=0.5, value=18000,
       reasons={"Porosity": 60, "Mould shift": 40}, check="Lot released", key=True),
    st("machining", "Transmission case machining", "Machining", "machining", "MES · machining · Ignition", [("Cell", "Two horizontal machining centres"), ("Faces", "Mating faces milled flat")],
       "Probe the mating-face flatness on every case", ("Mating face not flat", "Oil leak at the joint", "Fixture chip", "In-machine probe", 7, 2, 3), rate=0.006, scrap=0.6, value=22000,
       reasons={"Bore oversize": 50, "Face flatness": 50}, measure=("flat_um", "FaceFlatness", "Mating-face flatness", "µm", 18, 4, None, 40, 0), key=True),
    st("gears", "Gears and shafts", "Transmission", "manual", "MES · transmission", [("Parts", "Gear sets, shafts, synchronisers"), ("Press fits", "Force recorded")],
       "Press-fit force inside its window", ("Bearing press-fit loose", "Noise, wear", "Worn press tool", "Force monitoring", 6, 2, 3), rate=0.004, rework=2500,
       reasons={"Press force": 70, "Wrong part": 30}, measure=("press_kn", "PressFit", "Bearing press force", "kN", 42, 1.5, 38, 46, 1)),
    st("trans", "Transmission assembly", "Transmission", "manual", "MES · transmission", [("Gearbox", "8 forward, 2 reverse"), ("Test", "Shift check on a rig")],
       "Shift test on every gearbox", ("Hard shift", "Driver complaint", "Selector setting", "Shift rig", 5, 3, 3), rate=0.008, rework=3000,
       reasons={"Hard shift": 60, "Noise": 40}, check="Shift test passed"),
    st("raxle", "Rear axle assembly", "Transmission", "manual", "MES · axle", [("Parts", "Bull gears, final drives, brakes"), ("Brakes", "Oil-immersed discs")],
       "Backlash measured on every final drive", ("Backlash out", "Noise, wear", "Shim error", "Backlash gauge", 5, 2, 3), rate=0.005, rework=3000,
       reasons={"Backlash": 70, "Seal cut": 30}, measure=("backlash_mm", "Backlash", "Final-drive backlash", "mm", 0.22, 0.03, 0.15, 0.30, 2)),
    st("axle", "Transmission to rear axle joint", "Tractor build", "torque", "Ignition · nutrunner NR-07", [("Bolts", "12 bolts, 300 N·m"), ("Tool", "Nutrunner NR-07 with torque and angle")],
       "Joint bolts at 285–315 N·m, every tractor recorded", ("Joint bolts under-torqued", "Oil leak, joint loosens", "Nutrunner out of calibration", "Day-shift dial-wrench audit", 8, 2, 7),
       rate=0.004, rework=2500, reasons={"Re-torque": 60, "Thread damage": 40}, key=True),
    st("engine", "Engine dressing", "Tractor build", "manual", "MES · engine", [("Fit", "Alternator, starter, radiator brackets"), ("Engine", "3-cylinder diesel")],
       "Engine serial married to the chassis number", ("Wrong engine variant", "Wrong power", "Picking", "Serial scan", 5, 2, 2), rate=0.003, reasons={"Variant": 100}, check="Serial married"),
    st("split", "Engine to transmission coupling", "Tractor build", "hoist", "MES · build", [("Build", "Engine bolted to the transmission: the tractor has no separate frame"), ("Torque", "Recorded")],
       "Coupling bolts recorded for every tractor", ("Coupling misaligned", "Clutch judder", "Hoist positioning", "Alignment pins", 6, 2, 3), rate=0.004, rework=3000,
       reasons={"Alignment": 60, "Torque redo": 40}, measure=("couple_nm", "CouplingTorque", "Coupling bolt torque", "N·m", 220, 3, 210, 230, 0), key=True),
    st("faxle", "Front axle and steering", "Tractor build", "manual", "MES · build", [("Fit", "Front axle (2WD or 4WD), power steering"), ("Toe-in", "Set on the line")],
       "Toe-in set to 2–6 mm", ("Toe-in wrong", "Tyre wear", "Setting error", "Toe gauge", 4, 3, 3), rate=0.006, reasons={"Toe-in": 100},
       measure=("toe_mm", "ToeIn", "Toe-in", "mm", 4, 0.7, 2, 6)),
    st("hyd", "Hydraulic lift and linkage", "Tractor build", "hydraulic", "MES · build", [("Fit", "Lift, 3-point linkage, control valve"), ("Lift", "About 1,800 kg")],
       "Lift pressure checked on every tractor", ("Low lift pressure", "Implement drops", "Relief valve setting", "Pressure check", 6, 2, 3), rate=0.006, rework=2500,
       reasons={"Relief setting": 60, "Leak": 40}, measure=("lift_bar", "LiftPressure", "Lift relief pressure", "bar", 190, 3, 180, 200, 0)),
    st("paint", "Chassis painting", "Paint", "booth", "MES · paint", [("Paint", "Primer and top coat on the assembled chassis"), ("Masking", "Shafts and seals")],
       "Film thickness on one tractor per hour", ("Thin paint", "Rust", "Gun setting", "Film gauge", 4, 3, 3), rate=0.02, rework=4000,
       reasons={"Run": 40, "Thin film": 35, "Overspray": 25}, measure=("film_um", "FilmThickness", "Paint film", "µm", 80, 4, 65, None, 0)),
    st("oven", "Paint oven", "Paint", "oven", "Ignition · oven", [("Cure", "80 °C low-bake, 30 minutes")],
       "Hold 80 °C for 30 minutes", ("Paint not cured", "Soft paint", "Burner fault", "Oven tags", 4, 2, 3), rate=0.002, reasons={"Soft paint": 100},
       measure=("oven_c", "OvenTemp", "Oven temperature", "°C", 80, 1.5, 75, 90)),
    st("tank", "Fuel tank and wiring", "Final assembly", "manual", "MES · final", [("Fit", "Fuel tank, harness, battery, lights")],
       "Circuit test on every harness", ("Connector loose", "Electrical fault", "Hidden connector", "Circuit tester", 5, 3, 3), rate=0.012, reasons={"Connector": 70, "Clip": 30}, check="Circuits tested"),
    st("sheet", "Bonnet, fenders and grille", "Final assembly", "manual", "MES · final", [("Fit", "Bonnet, fenders, grille, decals")],
       "Gap and flush checked by template", ("Panel misfit", "Looks poor", "Bracket position", "Template", 3, 3, 2), rate=0.01, reasons={"Gap": 60, "Scratch": 40}, check="Fit checked"),
    st("cabin", "Platform, ROPS or cabin", "Final assembly", "cab", "MES · final", [("Fit", "Operator platform, roll-over frame or cabin, seat")],
       "ROPS bolts torqued and recorded", ("ROPS bolt loose", "Safety risk", "Tool error", "Torque record", 9, 1, 2), rate=0.004, reasons={"Torque redo": 100}, check="Torque recorded", key=True),
    st("wheels", "Wheels and tyres", "Final assembly", "wheels", "MES · final", [("Fit", "Front and rear wheels"), ("Nuts", "Torque recorded")],
       "Wheel-nut torque recorded for every wheel", ("Loose wheel nut", "Safety risk", "Nutrunner fault", "Torque record", 9, 1, 2), rate=0.003, reasons={"Torque redo": 100}, check="Torque complete"),
    st("fill", "Fluid fill", "Final assembly", "fill", "MES · final", [("Fluids", "Transmission oil, coolant, diesel"), ("Fill", "Metered by machine")],
       "Fill volumes recorded for every tractor", ("Under-filled oil", "Wear", "Meter fault", "Fill record", 6, 2, 3), rate=0.003, reasons={"Volume": 100},
       measure=("oil_l", "TransOilFill", "Transmission oil fill", "L", 28, 0.2, 27.5, 28.5)),
    st("eol", "End-of-line run test", "Test", "dyno", "QMS · test", [("Run", "Engine, gears, PTO, hydraulics, brakes on rollers"), ("Torque audit", "Dial wrench on one tractor per day shift")],
       "Torque audit on one tractor per day shift", ("Defect not detected", "Defect reaches the customer", "Sampling misses a fault window", "Daily audit", 7, 2, 6),
       rate=0.012, rework=3500, reasons={"Oil seep": 40, "PTO noise": 30, "Brake balance": 30}, key=True),
    st("pdi", "Final inspection and PDI", "Test", "test", "QMS · inspection", [("Check", "Walk-round, leaks, paint, documents")],
       "Every tractor signed off", ("Leak missed", "Customer finds it", "Too short to seep", "Walk-round", 6, 3, 5), rate=0.006, reasons={"Paint touch-up": 60, "Leak": 40}, check="Signed off"),
    st("dispatch", "Dispatch yard", "Shipping", "yard", "ERP · shipments", [("Shipping", "Trucks to dealers, containers for export")],
       "Scan every chassis at loading", ("Wrong tractor shipped", "Delay", "Manual moves", "Chassis scan", 3, 2, 3), rate=0.0, rework=0, key=True),
], hours=9.0)

FAULT = {
    "station": "axle", "field": "joint_nm", "tag": "NR07.ActualTorque", "label": "Joint bolt torque (NR-07)", "unit": "N·m", "dp": 0,
    "normal": (300, 4), "bad": (262, 5), "drift": -2, "limit": (285, 315), "latent": 0.2,
    "alarm": ("Nutrunner NR-07", "Transducer calibration fault after restart"),
    "check": {"station": "eol", "by": "axle", "field": "audit_nm", "tag": "TorqueAudit", "label": "Dial-wrench torque audit", "unit": "N·m",
              "normal": (299, 3), "bad": (262, 5), "min": 285, "from": 6, "to": 22, "dp": 0},
    "cause": "low_joint_torque", "fixes": ["lock_out_on_cal_fault", "audit_night_tractors", "torque_angle_window"],
    "supporting": ["complaint", "torque_trace", "nutrunner_alarm", "audit_gap", "teardown"],
    "root_cause": "Transmission-to-axle bolts under-torqued: nutrunner NR-07 lost its calibration at night after a restart and kept running; the torque audit is day shift only.",
    "fmea_short": "Under-torqued joint bolts",
}
ARCHIVE = {
    "id": "WC-3902", "lot": "T-0412", "title": "Hydraulic lift drops under load",
    "detail": "From the archive. Central dealers: the lift lowered a plough slowly while parked, 3 weeks after delivery.",
    "cause": "Relief valves from one supplier lot were set low; the lift pressure check used a gauge that was out of calibration that week.",
    "stops": [
        {"station": "castings", "when": "2 months ago", "note": "Castings released"},
        {"station": "hyd", "when": "+1 day", "note": "Relief valve from lot RV-22, set low", "flag": "bad"},
        {"station": "eol", "when": "+1 day", "note": "Lift test passed on an out-of-calibration gauge", "flag": "bad"},
        {"station": "dispatch", "when": "+2 days", "note": "Shipped to Central dealers"},
    ],
}


def story(c: dict) -> dict:
    held_text = f"Held {c['held']}. " + (f"{c['missed']} in export missed." if c["missed"] else "None missed.")
    return {
        "alert": f"Joint bolts under-torqued on {c['n']} batches: nutrunner NR-07 lost its calibration at {c['fail_at']} and kept running.",
        "live_tag": "NR-07 calibration fault",
        "normal": "Castings become a transmission and axle, then a whole tractor, across 20 stations. Tap a station to read its records, and drag to look around.",
        "fault": f"Nutrunner NR-07 lost its torque calibration at {c['fail_at']}. Its screen still shows 300 N·m, but the tag history reads as low as {c['worst']} N·m against {c['limit']}. The torque audit is day shift only.",
        "found": f"North dealers report transmission oil leaks at the rear axle joint on {c['cracked']} tractors from batch {c['bad_lot']}.",
        "hidden": "Low torque looks normal from outside, so the fault does not show here.",
        "cost_what": "field service visits, joint reseals, transport and downtime claims",
        "capa_table": "Batches with low joint torque", "capa_title": f"Under-torqued axle joint on {c['n']} batches",
        "root": f"NR-07 lost its calibration from {c['fail_at']} to {c['fixed_at']} after a controller restart; it kept running and reported target torque; the dial-wrench audit is day shift only.",
        "action": "Lock the nutrunner out on any calibration fault. Audit one night tractor per hour. Add a torque-and-angle window.",
        "effect": "Review joint torque for every batch for 30 days.",
        "claim_title": "Oil leak at the rear axle joint",
        "claim_cause": f"NR-07 torqued batch {c['bad_lot']} to {c['bad']:,.0f} N·m against {c['limit']}.",
        "trace_fault": f"Joint bolts at {c['bad']:,.0f} N·m. The window is {c['limit']}",
        "trace_check": "Passed. Night tractors get no torque audit",
        "steps": [
            {"station": "dispatch", "system": "Complaint", "verdict": "clue", "chip": "Clue", "text": "North dealers: oil leaking at the rear axle joint within 50 hours."},
            {"station": "machining", "system": "MES", "verdict": "clear", "chip": "Ruled out", "text": "Mating faces probed flat on these cases."},
            {"station": "castings", "system": "ERP", "verdict": "clear", "chip": "Ruled out", "text": "Casting heat had no porosity findings."},
            {"station": "eol", "system": "QMS", "verdict": "clue", "chip": "Clue", "text": f"Batch {c['bad_lot']} was built at {c['at']}: no torque audit at night."},
            {"station": "axle", "system": "Ignition tag history", "verdict": "found", "chip": "Found", "text": f"NR-07 actual torque {c['bad']:,.0f} N·m on batch {c['bad_lot']}. The window is {c['limit']}."},
            {"station": "axle", "system": "Tool alarm log", "verdict": "confirm", "chip": "Confirmed", "text": f"Calibration fault at {c['fail_at']}, cleared at {c['fixed_at']}. The tool never locked out."},
            {"station": "eol", "system": "Teardown ordered", "verdict": "confirm", "chip": "Confirmed", "text": f"Breakaway torque on one returned tractor: {c['check']} N·m. ₹25,000, half a day.", "keepTag": True},
            {"station": "dispatch", "system": "ERP", "verdict": "held", "chip": "Contained", "text": f"{c['n']} batches with low joint torque. {held_text}", "keepTag": True},
        ],
        "score_cause": "Nutrunner out of calibration, bolts under-torqued",
        "score_action": "Added the lock-out and night audits, but not the torque-angle window",
        "test_name": "teardown (₹25,000, half a day)",
        "mark1": "with low joint torque",
    }


import sys as _sys  # noqa: E402
_P = _sys.modules[__name__]


def simulate(seed: int = 5, fault: str | None = None, **kw) -> dict:
    return line.simulate(_P, seed, fault, **kw)


def records(world: dict, include_truth: bool = False) -> dict:
    return line.records(_P, world, include_truth)


def rule_breaches(world: dict) -> list[dict]:
    return line.rule_breaches(_P, world)


def snapshot(world: dict) -> dict:
    return line.snapshot(_P, world)


if __name__ == "__main__":
    w = simulate()
    snap = snapshot(w)
    print("Affected:", w["truth"]["affected"], "complaint", w["complaints"][0]["lot"] if w["complaints"] else None)
    print("Score:", sum(r["got"] for r in snap["agent"]["score"]))
    for s in snap["stations"]:
        print(f"{s['id']:9} {s['records'][1]['rows'][:1]}")
