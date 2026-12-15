"""Virtual backhoe loader plant: plate to dispatch, 21 stations.

The flow follows a typical backhoe loader plant: plates are cut and robot-welded into the main frame,
loader arms and buckets, backhoe boom and dipper; the kingpost is machined; parts are shot-blasted and
painted; then axles, engine and transmission, hydraulic pump and valve, hoses, cylinders, loader and
backhoe mounting, cab, wheels, fluids, a function test and PDI. Everything is simulated; no company's data is used.

The hidden fault: at night the die on hose crimper CP-02 is swapped and its size check is skipped. Hoses
are crimped oversize, so fittings hold the test pressure but can blow off under shock loads. The hose
pull test samples day shift only, so the night's machines pass.
"""
from __future__ import annotations

from datetime import timedelta

from . import line
from .core import at
from .line import station as st

PLANT, NAME, PRODUCT = "backhoe", "Virtual backhoe loader plant", "Backhoe loaders, 75–90 hp"
UNIT, ITEM, LOT_PREFIX, SERIAL = "batch", "machine", "L", "Machine"
BATCH = 6
BATCH_GAP = timedelta(minutes=55)
REGIONS = ["North dealers", "West dealers", "Export"]
ORDERS = [REGIONS[0]] * 3 + [REGIONS[1]] * 2 + [REGIONS[2]]
FAULT_NAME = "crimp_die"
FAULT_FROM, FAULT_TO = at(1, 22, 20), at(2, 3, 50)
MOMENTS = [(at(1, 10, 0), "Normal shift", False), (at(2, 2, 30), "Hidden fault", True), (at(5, 11, 0), "Customer rejection", False)]
ESCAPE_COST = {"Field hose replacement": 420, "Machine downtime claims": 900, "Oil clean-up": 160, "Warranty admin": 90}
COMPLAINT_FROM = "North dealers"
COMPLAINT = "{n} machines from batch {lot} had a backhoe hose blow off its fitting within 100 hours"
CAPA_ID, CLAIM_ID = "CAPA-2026-074", "WC-5203"
EXAMPLE_RUN = {"cause": "oversize_crimp", "cited": ["complaint", "crimp_trace", "die_change_log", "pull_gap", "burst_test"],
               "actions": ["die_size_interlock", "pull_test_night_hoses"], "pulls": 8, "tests": 1}

STATIONS = line.timeline([
    st("plates", "Plate cutting", "Fabrication", "blank", "MES · fabrication", [("Cut", "Plasma and laser, plates up to 40 mm"), ("Nesting", "Parts nested per batch")],
       "First part of each nest checked against the drawing", ("Part out of size", "Fit-up gaps at welding", "Torch wear", "First-part check", 5, 3, 3),
       rate=0.004, scrap=0.7, value=6000, reasons={"Bevel": 50, "Size": 50}, check="First part checked", key=True),
    st("frame", "Main frame welding", "Fabrication", "weldcell", "MES · fabrication · Ignition", [("Robots", "Two-robot cell on a positioner"), ("Weld", "About 60 m of weld per frame")],
       "Weld current and wire speed inside the procedure", ("Lack of fusion", "Frame crack", "Parameter drift", "Weld parameter log and dye check", 8, 2, 4),
       rate=0.005, scrap=0.05, value=90000, rework=6000, reasons={"Porosity": 55, "Undercut": 45}, measure=("weld_a", "WeldCurrent", "Weld current", "A", 310, 6, 290, 330, 0), key=True),
    st("loader", "Loader arm and bucket welding", "Fabrication", "weldcell", "MES · fabrication", [("Parts", "Loader arms, bucket, cross tube")],
       "Bore alignment checked after welding", ("Pin bores misaligned", "Bushing wear", "Distortion", "Bore gauge", 6, 3, 3),
       rate=0.006, scrap=0.05, value=40000, rework=4000, reasons={"Distortion": 60, "Porosity": 40}, measure=("bore_mm", "BoreAlign", "Bore misalignment", "mm", 0.3, 0.08, None, 0.6, 2)),
    st("boom", "Backhoe boom and dipper welding", "Fabrication", "weldcell", "MES · fabrication", [("Parts", "Boom, dipper, bucket"), ("Robots", "Long-reach cell")],
       "Ultrasonic test on the boom's root welds", ("Boom weld crack", "Boom failure", "Root fusion", "Ultrasonic test", 9, 2, 3),
       rate=0.005, scrap=0.05, value=60000, rework=5000, reasons={"Root fusion": 50, "Undercut": 50}, check="UT passed"),
    st("kingpost", "Kingpost machining", "Fabrication", "machining", "MES · machining", [("Part", "Kingpost and swing frame"), ("Bores", "Line-bored after welding")],
       "Bore diameter probed on every kingpost", ("Bore oversize", "Swing play", "Tool wear", "In-machine probe", 6, 2, 3),
       rate=0.004, scrap=0.4, value=30000, reasons={"Bore size": 100}, measure=("kp_bore_mm", "KingpostBore", "Kingpost bore", "mm", 70.02, 0.01, 70.0, 70.05, 2)),
    st("blast", "Shot blasting", "Paint", "booth", "MES · paint", [("Finish", "Sa 2.5 clean steel"), ("Profile", "50–75 µm")],
       "Surface profile measured on the first part each shift", ("Poor surface prep", "Paint flaking", "Worn shot", "Profile gauge", 5, 2, 3),
       rate=0.003, reasons={"Re-blast": 100}, measure=("profile_um", "Profile", "Surface profile", "µm", 62, 5, 50, 75, 0)),
    st("paint", "Primer and top coat", "Paint", "booth", "MES · paint", [("Paint", "Zinc primer and yellow top coat"), ("Booth", "Down-draught")],
       "Film thickness on one part per hour", ("Thin paint", "Rust", "Gun setting", "Film gauge", 4, 3, 3),
       rate=0.02, rework=5000, reasons={"Run": 40, "Thin film": 35, "Dirt": 25}, measure=("film_um", "FilmThickness", "Paint film", "µm", 120, 6, 100, None, 0)),
    st("oven", "Paint oven", "Paint", "oven", "Ignition · oven", [("Cure", "80 °C, 40 minutes")],
       "Hold 80 °C for 40 minutes", ("Paint not cured", "Soft paint", "Burner fault", "Oven tags", 4, 2, 3), rate=0.002, reasons={"Soft paint": 100},
       measure=("oven_c", "OvenTemp", "Oven temperature", "°C", 80, 1.5, 75, 90)),
    st("axles", "Front and rear axles", "Assembly", "manual", "MES · assembly", [("Fit", "4WD front axle, rear axle with brakes")],
       "Axle mounting bolts torqued and recorded", ("Loose axle bolt", "Safety risk", "Tool error", "Torque record", 9, 1, 2),
       rate=0.004, reasons={"Torque redo": 100}, check="Torque recorded", key=True),
    st("power", "Engine and transmission", "Assembly", "hoist", "MES · assembly", [("Fit", "Diesel engine, powershift transmission, cooling pack")],
       "Engine serial married to the machine number", ("Wrong engine variant", "Wrong power", "Picking", "Serial scan", 5, 2, 2),
       rate=0.004, rework=3000, reasons={"Alignment": 60, "Variant": 40}, check="Serial married"),
    st("pump", "Hydraulic pump and main valve", "Assembly", "hydraulic", "MES · assembly", [("Fit", "Gear pump, loader valve, backhoe valve"), ("Pressure", "Relief set to 210 bar")],
       "Relief valve set and recorded", ("Relief set wrong", "Weak or burst system", "Setting error", "Pressure record", 7, 2, 3),
       rate=0.004, reasons={"Relief setting": 100}, measure=("relief_bar", "ReliefPressure", "Main relief", "bar", 210, 2, 205, 215, 0)),
    st("hose", "Hose crimping and routing", "Assembly", "hose", "Ignition · crimper CP-02", [("Hoses", "About 60 per machine"), ("Crimp", "Diameter set by die, checked at each die change")],
       "Crimp diameter 25.40–25.60 mm, checked after every die change", ("Oversize crimp", "Hose blows off its fitting", "Wrong die or skipped size check", "Day-shift pull test", 9, 2, 7),
       rate=0.004, scrap=0.2, value=1200, rework=800, reasons={"Re-crimp": 60, "Routing": 40}, key=True),
    st("cyl", "Cylinders", "Assembly", "hydraulic", "MES · assembly", [("Fit", "Loader, backhoe and stabiliser cylinders")],
       "Pin retainers checked on every cylinder", ("Pin retainer missing", "Pin walks out", "Missed clip", "Checklist", 7, 2, 3),
       rate=0.004, reasons={"Retainer": 100}, check="Retainers checked"),
    st("lmount", "Loader arm mounting", "Assembly", "hoist", "MES · assembly", [("Fit", "Loader arms and bucket on the frame")],
       "Pin greasing recorded", ("Dry pin", "Bushing wear", "Missed grease", "Checklist", 4, 3, 3), rate=0.003, reasons={"Grease": 100}, check="Greased"),
    st("bmount", "Backhoe and stabilisers", "Assembly", "hoist", "MES · assembly", [("Fit", "Kingpost, boom, dipper, stabiliser legs")],
       "Swing stops set and recorded", ("Swing stop wrong", "Boom hits the machine", "Setting error", "Swing check", 6, 2, 3),
       rate=0.004, reasons={"Swing stop": 100}, check="Swing checked", key=True),
    st("cab", "Cab and electrics", "Assembly", "cab", "MES · assembly", [("Fit", "ROPS/FOPS cab, joysticks, harness, lights")],
       "ROPS bolts torqued; circuit test", ("ROPS bolt loose", "Safety risk", "Tool error", "Torque record", 9, 1, 2),
       rate=0.008, reasons={"Connector": 60, "Torque redo": 40}, check="Circuits tested"),
    st("wheels", "Wheels and tyres", "Assembly", "wheels", "MES · assembly", [("Fit", "Front and rear wheels")],
       "Wheel-nut torque recorded", ("Loose wheel nut", "Safety risk", "Nutrunner fault", "Torque record", 9, 1, 2), rate=0.003, reasons={"Torque redo": 100}, check="Torque complete"),
    st("fill", "Fluid fill and flush", "Assembly", "fill", "MES · assembly", [("Fluids", "Hydraulic oil, engine oil, coolant, diesel"), ("Flush", "Hydraulic circuit flushed through filters")],
       "Oil cleanliness ISO 18/16/13 or better after flushing", ("Dirty hydraulic oil", "Pump wear", "Flush too short", "Particle counter", 6, 2, 3),
       rate=0.004, reasons={"Re-flush": 100}, measure=("iso_code", "OilClean", "Oil cleanliness (ISO 4406, 4 µm code)", "code", 17, 0.6, None, 18, 0)),
    st("eol", "Function test", "Test", "dyno", "QMS · test", [("Test", "Pressures, cycle times, brakes, steering, lights"), ("Hose pull test", "One hose per day shift")],
       "Hose pull test on one hose per day shift", ("Defect not detected", "Defect reaches the customer", "Sampling misses a fault window", "Daily pull test", 7, 2, 6),
       rate=0.012, rework=3000, reasons={"Leak": 50, "Slow cycle": 30, "Brake": 20}, key=True),
    st("pdi", "Final inspection and PDI", "Test", "test", "QMS · inspection", [("Check", "Walk-round, leaks, paint, decals, documents")],
       "Every machine signed off", ("Leak missed", "Customer finds it", "Too short to show", "Walk-round", 6, 3, 5), rate=0.006, reasons={"Touch-up": 60, "Leak": 40}, check="Signed off"),
    st("dispatch", "Dispatch yard", "Shipping", "yard", "ERP · shipments", [("Shipping", "Low-bed trucks to dealers, containers for export")],
       "Scan every machine at loading", ("Wrong machine shipped", "Delay", "Manual moves", "Machine scan", 3, 2, 3), rate=0.0, rework=0, key=True),
], hours=9.0)

FAULT = {
    "station": "hose", "field": "crimp_mm", "tag": "CP02.CrimpDiameter", "label": "Crimp diameter (CP-02)", "unit": "mm", "dp": 2,
    "normal": (25.50, 0.03), "bad": (25.78, 0.04), "drift": 0.01, "limit": (25.40, 25.60), "latent": 0.35,
    "alarm": ("Crimper CP-02", "Die changed, size check skipped"),
    "check": {"station": "eol", "by": "hose", "field": "pull_kn", "tag": "HosePull", "label": "Hose pull test", "unit": "kN",
              "normal": (18.5, 0.6), "bad": (9.5, 1.0), "min": 14, "from": 6, "to": 22},
    "cause": "oversize_crimp", "fixes": ["die_size_interlock", "pull_test_night_hoses", "crimp_tag_alarm"],
    "supporting": ["complaint", "crimp_trace", "die_change_log", "pull_gap", "burst_test"],
    "root_cause": "Oversize hose crimps: crimper CP-02's die was changed at night without the size check, and the pull test samples day shift only.",
    "fmea_short": "Oversize crimps",
}
ARCHIVE = {
    "id": "WC-4410", "lot": "L-0412", "title": "Boom crack near the kingpost",
    "detail": "From the archive. West dealers: a crack at the boom root after 900 hours of trenching.",
    "cause": "The long-reach robot's wire feed slipped on one shift; the ultrasonic test was done on the next part, not the slipped one.",
    "stops": [
        {"station": "plates", "when": "8 months ago", "note": "Plates cut to size"},
        {"station": "boom", "when": "+1 day", "note": "Wire feed slipped on the root pass", "flag": "bad"},
        {"station": "eol", "when": "+3 days", "note": "Function test passed"},
        {"station": "dispatch", "when": "+4 days", "note": "Shipped to West dealers"},
    ],
}


def story(c: dict) -> dict:
    held_text = f"Held {c['held']}. " + (f"{c['missed']} in export missed." if c["missed"] else "None missed.")
    return {
        "alert": f"Hoses crimped oversize on {c['n']} batches: CP-02's die was changed at {c['fail_at']} without the size check.",
        "live_tag": "Crimp oversize",
        "normal": "Steel plate becomes a frame, loader and backhoe, then a finished machine, across 21 stations. Tap a station to read its records, and drag to look around.",
        "fault": f"Crimper CP-02's die was changed at {c['fail_at']} and its size check was skipped. Crimps now read up to {c['worst']} mm against {c['limit']}. They hold test pressure, and the pull test is day shift only.",
        "found": f"North dealers report backhoe hoses blowing off their fittings on {c['cracked']} machines from batch {c['bad_lot']}.",
        "hidden": "Oversize crimps still hold test pressure, so the fault does not show here.",
        "cost_what": "field hose replacement, downtime claims and oil clean-up",
        "capa_table": "Batches with oversize crimps", "capa_title": f"Oversize hose crimps on {c['n']} batches",
        "root": f"CP-02's die was changed at {c['fail_at']} without the size check; crimps ran oversize until {c['fixed_at']}; the pull test is day shift only.",
        "action": "Interlock the crimper until the die size is verified. Pull-test one night hose per hour. Alarm on the crimp diameter tag.",
        "effect": "Review crimp diameters for every batch for 30 days.",
        "claim_title": "Hose blew off at the backhoe",
        "claim_cause": f"CP-02 crimped batch {c['bad_lot']} at {c['bad']:.2f} mm against {c['limit']}.",
        "trace_fault": f"Crimps at {c['bad']:.2f} mm. The window is {c['limit']}",
        "trace_check": "Passed. Night hoses get no pull test",
        "steps": [
            {"station": "dispatch", "system": "Complaint", "verdict": "clue", "chip": "Clue", "text": "North dealers: backhoe hoses blowing off their fittings within 100 hours."},
            {"station": "pump", "system": "MES", "verdict": "clear", "chip": "Ruled out", "text": "Main relief set to 210 bar on these machines: no over-pressure."},
            {"station": "plates", "system": "ERP", "verdict": "clear", "chip": "Ruled out", "text": "Hose and fitting lots from the usual supplier, no incoming findings."},
            {"station": "eol", "system": "QMS", "verdict": "clue", "chip": "Clue", "text": f"Batch {c['bad_lot']} hoses were crimped at {c['at']}: no pull test at night."},
            {"station": "hose", "system": "Ignition tag history", "verdict": "found", "chip": "Found", "text": f"CP-02 crimp diameter {c['bad']:.2f} mm on batch {c['bad_lot']}. The window is {c['limit']}."},
            {"station": "hose", "system": "Die change log", "verdict": "confirm", "chip": "Confirmed", "text": f"Die changed at {c['fail_at']}; size check not signed until {c['fixed_at']}."},
            {"station": "eol", "system": "Burst test ordered", "verdict": "confirm", "chip": "Confirmed", "text": f"Pull test on one returned hose: {c['check']} kN against 14 kN minimum. ₹8,000, 2 hours.", "keepTag": True},
            {"station": "dispatch", "system": "ERP", "verdict": "held", "chip": "Contained", "text": f"{c['n']} batches with oversize crimps. {held_text}", "keepTag": True},
        ],
        "score_cause": "Crimper die changed without the size check",
        "score_action": "Added the die interlock and night pull tests, but not the tag alarm",
        "test_name": "pull test (₹8,000, 2 hours)",
        "mark1": "with oversize crimps",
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
