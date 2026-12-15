"""Virtual car assembly plant: every station from coil to vehicle yard.

The stations follow the usual five shops of a car plant: stamping (coil straightening, blanking,
a 4-stage press, panel sequencing), body welding (underbody, framing with about 4,000 spot welds,
more than 500 added robot welds, closures, body check), paint (cleaning and rust-proof e-coat,
sealing, middle and top coats, a 150 °C oven, paint inspection), assembly (doors off, wiring,
powertrain marriage, bumpers and tyres, glass, seats and doors back on), then a 1,500-point
inspection and the vehicle yard. Everything is simulated; no company's data is used.

The hidden fault: at night the tip dresser on robot R-14 in the added-welding cell jams. The robot keeps
welding with worn tips, so rear-floor welds come out undersize. The ultrasonic weld check samples one
body per day shift, so the night's bodies pass.
"""
from __future__ import annotations

from datetime import timedelta

from . import line
from .core import at
from .line import station as st

PLANT, NAME, PRODUCT = "car", "Virtual car assembly plant", "Compact cars, two body colours"
UNIT, ITEM, LOT_PREFIX, SERIAL = "batch", "car", "B", "VIN"
BATCH = 40
BATCH_GAP = timedelta(minutes=45)
DRESS_LIMIT = 250
REGIONS = ["Region North", "Region West", "Region South"]
ORDERS = [REGIONS[0]] * 3 + [REGIONS[1]] * 2 + [REGIONS[2]]
FAULT_NAME = "tip_dresser_jam"
FAULT_FROM, FAULT_TO = at(1, 22, 40), at(2, 3, 10)
MOMENTS = [(at(1, 10, 0), "Normal shift", False), (at(2, 2, 30), "Hidden fault", True), (at(5, 11, 0), "Customer rejection", False)]
ESCAPE_COST = {"Dealer inspection campaign": 900, "Weld repair at dealers": 1300, "Transport and courtesy cars": 420, "Warranty admin": 180}
COMPLAINT_FROM = "Region North dealers"
COMPLAINT = "{n} cars from batch {lot} creak from the rear floor; a dealer found separated spot welds"
CAPA_ID, CLAIM_ID = "CAPA-2026-052", "WC-3107"
EXAMPLE_RUN = {"cause": "worn_tips", "cited": ["complaint", "dress_count", "dresser_alarm", "ut_gap", "teardown"],
               "actions": ["stop_robot_on_dress_fault", "check_night_bodies"], "pulls": 9, "tests": 1}

R = {"Label mismatch": 50, "Damaged": 30, "Short": 20}
STATIONS = line.timeline([
    # stamping
    st("coil", "Coil straightening", "Stamping", "coil", "MES · press shop", [("Coils", "More than a dozen steel grades per car"), ("Line", "Uncoiler, straightener, washer")],
       "Check flatness on the first metre of every coil", ("Coil set left in the strip", "Panels spring back", "Straightener rolls worn", "Flatness gauge", 4, 3, 3),
       rate=0.003, scrap=0.6, value=3000, reasons={"Edge damage": 55, "Oil stain": 45}, measure=("flatness_i", "Flatness", "Strip flatness", "I-units", 4.0, 0.6, None, 8.0), key=True),
    st("blank", "Blanking and punching", "Stamping", "blank", "MES · press shop", [("Operation", "Cut and punch blanks in one stroke"), ("Offcuts", "Reused for small parts or returned to the mill")],
       "Burr height under 0.1 mm on the first blank of each die", ("Burr on a blank edge", "Split during forming", "Dull blanking die", "First-blank burr check", 4, 3, 3),
       rate=0.004, scrap=0.8, value=2500, reasons={"Burr": 60, "Mis-pitch": 40}, measure=("burr_mm", "BurrHeight", "Burr height", "mm", 0.05, 0.01, None, 0.1, 2)),
    st("press", "Tandem press, 4 stages", "Stamping", "press", "MES · press · Ignition", [("Stages", "Draw, trim, flange and pierce, restrike"), ("Force", "About 1,600 t, 3 s per stroke"), ("Die change", "Under 10 minutes")],
       "Check the first panel after every die change", ("Split or wrinkle in a panel", "Scrapped panel or visible defect", "Die wear or lubrication", "First-panel check and light tunnel", 5, 3, 3),
       rate=0.006, scrap=0.6, value=9000, rework=1500, reasons={"Split": 44, "Wrinkle": 36, "Dent": 20}, measure=("tonnage_t", "PressForce", "Draw force", "t", 1600, 18, 1540, 1660, 0), key=True),
    st("sort", "Panel sequencing", "Stamping", "rack", "MES · logistics", [("Sequence", "Panels ordered for mixed-model welding"), ("Buffer", "About 4 hours of panels")],
       "Scan every rack against the build sequence", ("Wrong panel in sequence", "Line stop at welding", "Manual rack moves", "Rack scan", 3, 2, 2),
       rate=0.002, reasons={"Wrong rack": 70, "Damaged rack": 30}, check="Rack scanned"),
    # body
    st("under", "Underbody welding", "Body", "weldcell", "MES · body shop", [("Parts", "Front floor, rear floor, side members"), ("Welds", "About 1,200 spot welds")],
       "Weld current within the schedule for every weld", ("Missing underbody weld", "Weak floor", "Robot fault", "Weld count per body", 7, 2, 3),
       rate=0.004, scrap=0.05, value=120000, rework=5000, reasons={"Spatter": 60, "Missing weld": 40}, measure=("current_ka", "WeldCurrent", "Weld current", "kA", 9.8, 0.15, 9.2, 10.4)),
    st("body", "Body framing", "Body", "framing", "MES · body shop", [("Welds", "About 4,000 spot welds join floor, sides and roof"), ("Robots", "Main framing line"), ("Geometry check", "Laser gauge on every body")],
       "Laser-gauge every body after framing", ("Body geometry out of tolerance", "Door and panel gaps", "Jig wear", "Laser gauge on every body", 6, 2, 2),
       rate=0.005, scrap=0.05, value=250000, rework=6000, reasons={"Gap out of tolerance": 50, "Missing weld": 30, "Spatter": 20}, measure=("gap_mm", "DoorGap", "Door gap", "mm", 4.0, 0.12, 3.5, 4.5, 2), key=True),
    st("respot", "Added robot welding", "Body", "respot", "Ignition · weld controllers", [("Welds", "More than 500 extra welds by robots"), ("Electrode tips", f"Dressed at least every {DRESS_LIMIT} welds")],
       f"Dress electrode tips at least every {DRESS_LIMIT} welds", ("Undersize spot welds", "Weld separation and body noise in the field", "Tip dresser jam while the robot keeps welding", "Ultrasonic check on one body per day shift", 9, 2, 7),
       rate=0.004, scrap=0.02, value=250000, rework=5000, reasons={"Spatter": 55, "Burn-through": 45}, key=True),
    st("closures", "Doors, hood and trunk", "Body", "closures", "MES · body shop", [("Fit", "Doors hung slightly high: glass weight pulls them into place later"), ("Hinges", "Torque recorded")],
       "Record hinge-bolt torque on every door", ("Door misaligned", "Wind noise, water leak", "Fixture wear", "Gap and flush gauge", 5, 3, 3),
       rate=0.006, rework=2500, reasons={"Flush out": 50, "Hinge torque redo": 50}, measure=("flush_mm", "DoorFlush", "Door flush", "mm", 0.0, 0.25, -0.8, 0.8, 2)),
    st("biw", "Body check", "Body", "gauge", "QMS · body shop", [("Checks", "Weld count, geometry, surface"), ("Light tunnel", "Every body")],
       "Light-tunnel every body before paint", ("Surface dent missed", "Visible defect after paint", "Handling", "Light tunnel", 4, 3, 3),
       rate=0.008, rework=1800, reasons={"Dent": 55, "Sealer missing": 45}, check="Light tunnel passed"),
    # paint
    st("pretreat", "Cleaning and e-coat", "Paint", "dip", "MES · paint · Ignition", [("Steps", "Degrease, phosphate, rust-proof electro-coat bath"), ("E-coat", "About 20 µm")],
       "E-coat bath voltage and temperature in range", ("Thin e-coat", "Corrosion in the field", "Bath out of range", "Bath tags, film checks", 7, 2, 4),
       rate=0.004, rework=6000, reasons={"Dirt": 60, "Thin film": 40}, measure=("ecoat_um", "ECoatFilm", "E-coat film", "µm", 21, 1.2, 17, None)),
    st("seal", "Sealing", "Paint", "seal", "MES · paint", [("Sealer", "Seams for water, rust and noise"), ("Work", "Robots plus people")],
       "Bead width checked on the first body of each shift", ("Sealer bead missing", "Water leak", "Nozzle blocked", "Bead camera", 6, 3, 4),
       rate=0.006, rework=3000, reasons={"Bead gap": 60, "Excess sealer": 40}, measure=("bead_mm", "BeadWidth", "Sealer bead width", "mm", 6.0, 0.3, 5.0, 7.0)),
    st("paint", "Middle and top coat", "Paint", "booth", "MES · paint", [("Layers", "Middle coat, base colour, clear coat"), ("Robots", "Electrostatic bells, colour changed per car")],
       "Measure film thickness on one body per hour", ("Paint defect", "Visible defect, repaint", "Dirt or film build", "Light tunnel and film check", 4, 5, 3),
       rate=0.03, rework=8000, reasons={"Dirt": 52, "Run": 28, "Thin film": 20}, measure=("film_um", "FilmThickness", "Total film", "µm", 110, 3, 95, None, 0), key=True),
    st("oven", "Paint oven", "Paint", "oven", "Ignition · oven", [("Cure", "150 °C for 20 minutes"), ("Zones", "Five, each logged")],
       "Hold 150 °C for 20 minutes in every zone", ("Under-cured paint", "Soft paint, poor gloss", "Burner fault", "Oven tags", 5, 2, 3),
       rate=0.002, rework=8000, reasons={"Gloss low": 100}, measure=("oven_c", "CureTemp", "Cure temperature", "°C", 150, 1.5, 145, 160)),
    st("paintinsp", "Paint inspection", "Paint", "tunnel", "QMS · paint", [("Check", "Look at the reflection and feel by hand"), ("Light", "Bright tunnel")],
       "Every body inspected in the light tunnel", ("Paint flaw missed", "Customer finds it", "Inspector fatigue", "Second-look station", 4, 3, 4),
       rate=0.02, rework=4000, reasons={"Dirt": 50, "Colour mismatch": 20, "Orange peel": 30}, check="Passed in tunnel"),
    # assembly
    st("doors", "Doors off", "Assembly", "manual", "MES · assembly", [("Why", "Room to work inside the car"), ("Doors", "Fitted with glass on their own line")],
       "Each door tagged to its body's VIN", ("Door refitted to the wrong car", "Colour mismatch", "Tag lost", "VIN tag scan", 5, 2, 2),
       rate=0.002, reasons={"Tag mismatch": 100}, check="Doors tagged"),
    st("trim", "Wiring and headliner", "Assembly", "manual", "MES · assembly", [("Fit", "Wiring harness, headliner, dashboard"), ("Connectors", "Every one pushed and clicked")],
       "Connector seat checked by the line tester", ("Connector not seated", "Electrical fault", "Hidden connector", "Circuit tester", 6, 4, 3),
       rate=0.02, rework=3000, reasons={"Connector not seated": 60, "Trim clip missing": 40}, check="Circuits tested"),
    st("chassis", "Engine, axles and brakes", "Assembly", "marriage", "MES · assembly · torque tools", [("Marriage", "Engine or EV battery raised into the body"), ("Torque", "Every safety bolt recorded")],
       "Record torque for every safety-critical bolt", ("Loose safety bolt", "Safety risk", "Tool error", "Torque record on every bolt", 9, 1, 2),
       rate=0.01, rework=3000, reasons={"Torque redo": 70, "Hose clip": 30}, measure=("torque_nm", "SubframeTorque", "Subframe bolt torque", "N·m", 110, 2.5, 100, 120, 0), key=True),
    st("wheels", "Bumpers and tyres", "Assembly", "wheels", "MES · assembly", [("Fit", "Bumpers, wheels, tyres"), ("Wheel nuts", "Five-spindle nutrunner")],
       "Wheel-nut torque recorded for every wheel", ("Loose wheel nut", "Safety risk", "Nutrunner fault", "Torque record", 9, 1, 2),
       rate=0.004, rework=1000, reasons={"Torque redo": 100}, check="Torque complete"),
    st("assembly", "Glass, seats, doors back on", "Assembly", "hoist", "MES · assembly", [("Fit", "Windscreen, rear glass, seats, doors"), ("Glass", "Urethane bead by robot")],
       "Urethane bead checked by camera on every windscreen", ("Glass bead gap", "Water leak", "Nozzle blocked", "Bead camera", 6, 2, 3),
       rate=0.02, rework=3000, reasons={"Bead gap": 40, "Seat bolt redo": 30, "Door gap": 30}, check="Bead camera passed", key=True),
    st("inspect", "1,500-point inspection", "Inspection", "test", "QMS · inspection", [("Checks", "About 1,500 points: parts, lights, gauges, leaks, alignment, brakes, water, road test"), ("Ultrasonic weld check", "One body per day shift")],
       "Ultrasonic weld check on one body per day shift", ("Defect not detected", "Defect reaches the customer", "Sampling misses a fault window", "Daily audit", 7, 2, 6),
       rate=0.012, rework=4000, reasons={"Water leak": 40, "Wind noise": 32, "Alignment": 28}, key=True),
    st("ship", "Vehicle yard", "Shipping", "yard", "ERP · shipments", [("Shipping", "Car carriers by region, daily"), ("Yard", "Room for one day's output")],
       "Scan every VIN at loading", ("Car sent to the wrong region", "Delay", "Manual yard moves", "VIN scan at loading", 3, 2, 3), rate=0.0, rework=0, key=True),
], hours=7.31)  # puts added welding 5 h before inspection, as the story was written

FAULT = {
    "station": "respot", "field": "since_dress", "tag": "R14.WeldsSinceDress", "label": "Welds since tip dress (R-14)", "unit": "welds", "dp": 0,
    "normal": (190, 20), "bad": (1400, 300), "drift": 600, "limit": (None, DRESS_LIMIT), "latent": 0.12,
    "alarm": ("Robot R-14 tip dresser", "Dresser jammed, cutter not turning"),
    "check": {"station": "inspect", "by": "respot", "field": "nugget_mm", "tag": "WeldNugget", "label": "Ultrasonic nugget size", "unit": "mm",
              "normal": (5.4, 0.2), "bad": (3.6, 0.25), "min": 4.5, "from": 6, "to": 22},
    "cause": "worn_tips", "fixes": ["stop_robot_on_dress_fault", "check_night_bodies", "dress_count_alarm"],
    "supporting": ["complaint", "dress_count", "dresser_alarm", "ut_gap", "teardown"],
    "root_cause": "Undersize rear-floor welds: robot R-14's tip dresser jammed at night and the robot kept welding with worn tips; the ultrasonic check samples day shift only.",
    "fmea_short": "Undersize welds",
}
ARCHIVE = {
    "id": "WC-2210", "lot": "B-0412", "title": "Water leak at the windscreen",
    "detail": "From the archive. Region West dealers: water on the front carpet after rain, 2 months after delivery.",
    "cause": "The sealer robot's nozzle was partly blocked; the water test booth's spray bar had two blocked jets that week.",
    "stops": [
        {"station": "coil", "when": "3 months ago", "note": "Coil lot checked"},
        {"station": "press", "when": "+1 day", "note": "Panels in tolerance"},
        {"station": "body", "when": "+1 day", "note": "Framed, geometry OK"},
        {"station": "seal", "when": "+1 day", "note": "Sealer bead thin on the cowl", "flag": "bad"},
        {"station": "assembly", "when": "+2 days", "note": "Windscreen fitted"},
        {"station": "inspect", "when": "+2 days", "note": "Water test passed with two blocked jets", "flag": "bad"},
        {"station": "ship", "when": "+3 days", "note": "Shipped to Region West"},
    ],
}


def story(c: dict) -> dict:
    held_text = f"Held {c['held']}. " + (f"{c['missed']} in Region South missed." if c["missed"] else "None missed.")
    return {
        "alert": f"Tips not dressed on {c['n']} batches: robot R-14 kept welding after its tip dresser jammed at {c['fail_at']}.",
        "live_tag": "Tip dresser jammed",
        "normal": "Coils become panels, welded bodies, painted bodies and finished cars across 21 stations. Tap a station to read its records, and drag to look around.",
        "fault": f"Robot R-14's tip dresser jammed at {c['fail_at']}. The robot kept welding, now {c['worst']} welds past its last dressing against a limit of {DRESS_LIMIT}. Rear-floor welds are coming out undersize, and night bodies get no ultrasonic check.",
        "found": f"Region North dealers report rear-floor creak on {c['cracked']} cars from batch {c['bad_lot']}; one dealer found separated spot welds.",
        "hidden": "Undersize welds look normal from outside, so the fault does not show here.",
        "cost_what": "a dealer campaign, weld repairs, transport and admin",
        "capa_table": "Batches welded with worn tips", "capa_title": f"Undersize rear-floor welds on {c['n']} batches",
        "root": f"Tip dresser on R-14 jammed from {c['fail_at']} to {c['fixed_at']}; the robot kept welding with worn tips; night bodies are not ultrasonically checked.",
        "action": "Stop the robot when a dress cycle fails. Ultrasonic-check one night body per hour. Alarm on dress count.",
        "effect": "Review dress counts for every batch for 30 days.",
        "claim_title": "Rear-floor creak, separated welds",
        "claim_cause": f"Robot R-14 welded batch {c['bad_lot']} at {c['bad']:,.0f} welds since tip dressing. The limit is {DRESS_LIMIT}.",
        "trace_fault": f"Robot R-14 at {c['bad']:,.0f} welds since tip dressing. The limit is {DRESS_LIMIT}",
        "trace_check": "Passed. Night bodies are not ultrasonically checked",
        "steps": [
            {"station": "ship", "system": "Complaint", "verdict": "clue", "chip": "Clue", "text": "Region North dealers: rear-floor creak; one dealer found separated spot welds."},
            {"station": "coil", "system": "ERP", "verdict": "clear", "chip": "Ruled out", "text": "Floor panel steel from the usual coil lot. No incoming issues."},
            {"station": "body", "system": "MES", "verdict": "clear", "chip": "Ruled out", "text": "Framing geometry normal, door gap in tolerance."},
            {"station": "inspect", "system": "QMS", "verdict": "clue", "chip": "Clue", "text": f"Batch {c['bad_lot']} was welded at {c['at']}: no ultrasonic check at night."},
            {"station": "respot", "system": "Ignition tag history", "verdict": "found", "chip": "Found", "text": f"Robot R-14 at {c['bad']:,.0f} welds since tip dressing. The limit is {DRESS_LIMIT}."},
            {"station": "respot", "system": "Robot alarm log", "verdict": "confirm", "chip": "Confirmed", "text": f"Tip dresser jammed at {c['fail_at']}, cleared at {c['fixed_at']}. The robot never stopped."},
            {"station": "inspect", "system": "Teardown ordered", "verdict": "confirm", "chip": "Confirmed", "text": f"Chisel test of one car: nuggets {c['check']} mm against 4.5 mm minimum. ₹60,000, 1 day.", "keepTag": True},
            {"station": "ship", "system": "ERP", "verdict": "held", "chip": "Contained", "text": f"{c['n']} batches welded with worn tips. {held_text}", "keepTag": True},
        ],
        "score_cause": "Worn electrode tips after a dresser jam",
        "score_action": "Added the robot stop and night checks, but not the dress-count alarm",
        "test_name": "teardown (₹60,000, 1 day)",
        "mark1": "welded with worn tips",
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
    print("Affected:", w["truth"]["affected"])
    print("Complaint:", w["complaints"][0]["lot"], w["complaints"][0]["issue"])
    print("Score:", sum(r["got"] for r in snap["agent"]["score"]))
    for s in snap["stations"]:
        print(f"{s['id']:9} fpy {s['fpy']} | {s['records'][1]['rows'][:1]}")
