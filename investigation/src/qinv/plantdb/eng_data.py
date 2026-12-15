"""Simulated engineering (PLM) data for the three assembly plants: parts, BOM revisions per variant, engineering
changes (ECOs), drawings with title blocks and tolerances, specifications, work instructions, PFMEA rows and SOPs.

It stands in for what a PLM system such as Teamcenter would hold, so the engineering tools have something real-shaped
to work on. Everything here is invented for the demo: no company's drawings, part numbers or documents are used.

Each plant has one implemented ECO that lands the day before the hidden fault. It is a believable competing cause
(a bolt coating, a floor-panel steel grade, a hose supplier) that the change-point test has to rule out. Each plant
also has one open ECO whose documents are not yet updated, so impact analysis and design review have real gaps to find.
"""
from __future__ import annotations

# part tuple: (part no, rev, name, station, supplier, cost in rupees, qty, special characteristic, drawing, spec)
# special characteristic: "CC" critical (safety / legal), "SC" significant (fit / function), "" none


def _parts(rows):
    out = {}
    for pn, rev, name, station, supplier, cost, qty, sc, dwg, spec in rows:
        out[f"{pn}/{rev}"] = {"pn": pn, "rev": rev, "name": name, "station": station, "supplier": supplier, "cost": cost,
                              "qty": qty, "sc": sc, "drawing": dwg, "spec": spec}
    return out


def _swap(base, *pairs):
    m = dict(pairs)
    return [m.get(k, k) for k in base if m.get(k, k)]


# ---------------------------------------------------------------- tractor
_TR_PARTS = _parts([
    ("TC-1001", "C", "Transmission case casting", "machining", "Foundry A", 18500, 1, "SC", "D-TC-1001", "Mating face flat within 40 µm"),
    ("RA-2001", "B", "Rear axle housing", "castings", "Foundry A", 14200, 1, "", "D-RA-2001", ""),
    ("GS-3010", "D", "Gear set, 8 forward 2 reverse", "gears", "Gear supplier G1", 22500, 1, "SC", "D-GS-3010", "Press fit 38–46 kN"),
    ("BR-3102", "A", "Bearing 6310", "gears", "Bearing supplier B1", 950, 4, "", "", ""),
    ("SY-3201", "A", "Shift selector assembly", "trans", "In-house", 4800, 1, "", "D-SY-3201", ""),
    ("FD-4001", "B", "Final drive assembly", "raxle", "In-house", 16800, 2, "SC", "D-FD-4001", "Backlash 0.15–0.30 mm"),
    ("BK-4101", "A", "Oil-immersed brake disc pack", "raxle", "Brake supplier K1", 6200, 2, "CC", "D-BK-4101", "Brake balance within 10%"),
    ("BL-5012", "C", "Joint bolt M16×1.5×110, 10.9, zinc phosphate", "axle", "Fastener supplier F1", 85, 12, "SC", "D-BL-5012", "300 N·m ±15, torque and angle recorded"),
    ("BL-5012", "D", "Joint bolt M16×1.5×110, 10.9, zinc flake", "axle", "Fastener supplier F2", 92, 12, "SC", "D-BL-5012", "300 N·m ±15, torque and angle recorded"),
    ("SE-5020", "A", "Joint sealant bead, anaerobic", "axle", "Chemicals C1", 120, 1, "", "", "3 mm bead, unbroken"),
    ("EN-6001", "B", "3-cylinder diesel engine, 45 hp", "engine", "Engine supplier E1", 165000, 1, "", "", ""),
    ("EN-6002", "A", "4-cylinder diesel engine, 55 hp", "engine", "Engine supplier E1", 198000, 1, "", "", ""),
    ("CB-6101", "A", "Coupling bolt M14×1.5×90", "split", "Fastener supplier F1", 60, 10, "SC", "", "220 N·m ±10"),
    ("FA-7001", "C", "Front axle, 2WD", "faxle", "Axle supplier X1", 21000, 1, "", "D-FA-7001", "Toe-in 2–6 mm"),
    ("FA-7002", "A", "Front axle, 4WD", "faxle", "Axle supplier X1", 46000, 1, "", "D-FA-7002", "Toe-in 2–6 mm"),
    ("FA-7002", "B", "Front axle, 4WD, new steering cylinder", "faxle", "Axle supplier X2", 47500, 1, "", "D-FA-7002", "Toe-in 2–6 mm"),
    ("HL-8001", "B", "Hydraulic lift and 3-point linkage", "hyd", "In-house", 38000, 1, "SC", "D-HL-8001", "Relief 180–200 bar"),
    ("TK-9001", "A", "Fuel tank 60 L", "tank", "Plastics P1", 5200, 1, "", "", ""),
    ("WH-9101", "D", "Main wiring harness", "tank", "Harness supplier W1", 7400, 1, "", "", "Every circuit tested"),
    ("BN-9201", "B", "Bonnet, fenders and grille set", "sheet", "Sheet metal S1", 12800, 1, "", "D-BN-9201", ""),
    ("RP-9301", "A", "ROPS frame", "cabin", "Fabricator R1", 15500, 1, "CC", "D-RP-9301", "Mounting bolts 400 N·m ±20"),
    ("WN-9401", "A", "Wheel nut M18×1.5", "wheels", "Fastener supplier F1", 40, 20, "CC", "", "450 N·m ±25"),
    ("OL-9501", "A", "Transmission oil, 28 L", "fill", "Lubricants L1", 5600, 1, "", "", "27.5–28.5 L"),
])
_TR_2WD = ["TC-1001/C", "RA-2001/B", "GS-3010/D", "BR-3102/A", "SY-3201/A", "FD-4001/B", "BK-4101/A", "BL-5012/C", "SE-5020/A", "EN-6001/B",
           "CB-6101/A", "FA-7001/C", "HL-8001/B", "TK-9001/A", "WH-9101/D", "BN-9201/B", "RP-9301/A", "WN-9401/A", "OL-9501/A"]
_TR_4WD = _swap(_TR_2WD, ("EN-6001/B", "EN-6002/A"), ("FA-7001/C", "FA-7002/A"))

TRACTOR = {
    "product": "Tractor", "parts": _TR_PARTS,
    "variants": {
        "TR45-2WD": {"name": "45 hp, 2WD", "release": "B", "revs": {"A": _TR_2WD, "B": _swap(_TR_2WD, ("BL-5012/C", "BL-5012/D"))}},
        "TR55-4WD": {"name": "55 hp, 4WD", "release": "B", "revs": {"A": _TR_4WD, "B": _swap(_TR_4WD, ("BL-5012/C", "BL-5012/D")),
                                                                   "C": _swap(_TR_4WD, ("BL-5012/C", "BL-5012/D"), ("FA-7002/A", "FA-7002/B"))}},
    },
    "ecos": [
        {"id": "ECO-TR-118", "title": "Joint bolts: zinc-flake coating from a second supplier", "status": "implemented", "effective": "2026-01-05T06:00:00",
         "station": "axle", "changes": [["BL-5012/C", "BL-5012/D"]], "variants": {"TR45-2WD": ["A", "B"], "TR55-4WD": ["A", "B"]},
         "reason": "Second source for the joint bolts; zinc flake resists corrosion better.",
         "risk": "A new coating changes thread friction, so the same torque can give a different clamp load.",
         "updated": ["D-BL-5012", "PPAP-F2", "WI-AX-05"], "approvals": {"Design": "Approved", "Quality": "Approved", "Manufacturing": "Approved"}},
        {"id": "ECO-TR-121", "title": "4WD front axle: new steering cylinder from a second axle supplier", "status": "open", "effective": None,
         "station": "faxle", "changes": [["FA-7002/A", "FA-7002/B"]], "variants": {"TR55-4WD": ["B", "C"]},
         "reason": "Tighter turning radius requested by dealers.",
         "risk": "Toe-in and steering stops must be re-set; the 4WD axle drawing and the work instruction still show the old cylinder.",
         "updated": [], "approvals": {"Design": "Approved", "Quality": "Pending", "Manufacturing": "Pending"}},
    ],
    "drawings": [
        {"no": "D-TC-1001", "pn": "TC-1001", "rev": "C", "title": "Transmission case, machined", "material": "Grey iron FG 260", "scale": "1:4",
         "drawn": "R. Mehta", "checked": "A. Rao", "approved": "S. Iyer", "date": "2025-08-12",
         "dims": [{"id": "1", "feature": "Mating face flatness", "nominal": 0, "lo": None, "hi": 40, "unit": "µm", "sc": "SC", "tag": "FaceFlatness", "gdt": "⏥ 0.04 | A"},
                  {"id": "2", "feature": "Input shaft bore Ø120 H7", "nominal": 120.0, "lo": 120.0, "hi": 120.035, "unit": "mm", "sc": "SC", "gdt": "⌭ 0.02, ⟂ 0.03 | A"},
                  {"id": "3", "feature": "Joint bolt hole pitch circle Ø420", "nominal": 420.0, "lo": 419.9, "hi": 420.1, "unit": "mm", "sc": ""},
                  {"id": "4", "feature": "12 × Ø17 joint bolt holes, position", "nominal": 17.0, "lo": 17.0, "hi": 17.2, "unit": "mm", "sc": "", "gdt": "⌖ Ø0.2 | A | B"},
                  {"id": "5", "feature": "Top cover face, surface finish", "nominal": 0, "lo": None, "hi": 3.2, "unit": "Ra µm", "sc": "", "gdt": "Ra 3.2"}],
         "notes": ["Porosity class 2 on sealing faces", "Remove all burrs", "Casting weight as cast 89–91 kg; finished mass 84.0 kg (CAD)"]},
        {"no": "D-BN-9201", "pn": "BN-9201", "rev": "B", "title": "Bonnet outer, pressed", "material": "CRCA 1.2 mm", "scale": "1:5",
         "drawn": "P. Nair", "checked": "A. Rao", "approved": "S. Iyer", "date": "2025-05-08",
         "dims": [{"id": "1", "feature": "Sheet thickness", "nominal": 1.2, "lo": 1.14, "hi": 1.26, "unit": "mm", "sc": ""},
                  {"id": "2", "feature": "Outer profile", "nominal": 0, "lo": None, "hi": 0.5, "unit": "mm", "sc": "", "gdt": "⌓ 0.5 | A | B"},
                  {"id": "3", "feature": "Blank size 1450 × 1100", "nominal": 1450, "lo": 1447, "hi": 1453, "unit": "mm", "sc": ""}],
         "notes": ["Flat-pattern area 1.12 m² (CAD)", "Trim allowance 10 mm all round"]},
        {"no": "D-BL-5012", "pn": "BL-5012", "rev": "D", "title": "Hexagon flange bolt M16×1.5×110, 10.9", "material": "Alloy steel 10.9, zinc flake", "scale": "2:1",
         "drawn": "R. Mehta", "checked": "", "approved": "S. Iyer", "date": "2025-12-18",
         "dims": [{"id": "1", "feature": "Length", "nominal": 110, "lo": 109.5, "hi": 110.5, "unit": "mm", "sc": ""},
                  {"id": "2", "feature": "Thread friction coefficient", "nominal": 0.14, "lo": 0.12, "hi": 0.18, "unit": "µ", "sc": "SC"},
                  {"id": "3", "feature": "Coating thickness", "nominal": 10, "lo": 8, "hi": 14, "unit": "µm", "sc": ""}],
         "notes": ["Thread M16×1.5-6g", "Coating to the second supplier's spec"]},
        {"no": "D-AX-5000", "pn": "", "rev": "B", "title": "Transmission to rear axle joint, assembly", "material": "", "scale": "1:5",
         "drawn": "K. Singh", "checked": "A. Rao", "approved": "S. Iyer", "date": "2024-11-02",
         "dims": [{"id": "1", "feature": "Joint bolt torque, 12 bolts, cross pattern", "nominal": 300, "lo": 290, "hi": 310, "unit": "N·m", "sc": "SC", "tag": "NR07.ActualTorque"}],
         "notes": ["Apply sealant bead before joining", "Tighten in cross pattern, two passes"]},
        {"no": "D-FA-7002", "pn": "FA-7002", "rev": "A", "title": "Front axle 4WD, assembly", "material": "", "scale": "1:5",
         "drawn": "P. Nair", "checked": "A. Rao", "approved": "S. Iyer", "date": "2025-03-20",
         "dims": [{"id": "1", "feature": "Toe-in", "nominal": 4, "lo": 2, "hi": 6, "unit": "mm", "sc": "", "tag": "ToeIn"},
                  {"id": "2", "feature": "Steering stop angle", "nominal": 52, "lo": 50, "hi": 54, "unit": "°", "sc": ""}],
         "notes": ["Steering cylinder 50 mm bore"]},
        {"no": "D-RP-9301", "pn": "RP-9301", "rev": "A", "title": "ROPS frame, welded", "material": "Structural steel S355", "scale": "1:10",
         "drawn": "K. Singh", "checked": "A. Rao", "approved": "", "date": "2024-06-14",
         "dims": [{"id": "1", "feature": "Mounting bolt torque", "nominal": 400, "lo": 380, "hi": 420, "unit": "N·m", "sc": "CC"},
                  {"id": "2", "feature": "Mounting hole position", "nominal": 610, "lo": None, "hi": None, "unit": "mm", "sc": "CC"}],
         "notes": ["Tested to the roll-over standard", "Do not weld or drill after test"]},
    ],
    "docs": [
        {"id": "SPEC-TQ-01", "type": "Specification", "title": "Torque specification, tractor line", "rev": "7", "station": "axle", "refs": ["BL-5012", "CB-6101", "RP-9301", "WN-9401"],
         "text": "Transmission to rear axle joint: 12 bolts BL-5012, 300 N·m ±15 with torque and angle monitoring; angle window 40–70° after 150 N·m snug. "
                 "Engine to transmission coupling: 10 bolts CB-6101, 220 N·m ±10. ROPS mounting: 400 N·m ±20, critical. Wheel nuts: 450 N·m ±25, critical, re-check after 50 hours. "
                 "Every joint torque is recorded against the chassis number."},
        {"id": "SOP-NR-01", "type": "SOP", "title": "Nutrunner restart and calibration check", "rev": "2", "station": "axle", "refs": ["BL-5012"],
         "text": "After any controller restart or transducer fault, run the calibration check on the master joint before the next tractor. "
                 "If the check fails, lock the tool out and call maintenance. The line leader signs the restart log. Night shift follows the same rule."},
        {"id": "WI-AX-05", "type": "Work instruction", "title": "Transmission to rear axle joint", "rev": "4", "station": "axle", "refs": ["BL-5012", "SE-5020"],
         "text": "Apply a 3 mm sealant bead on the axle face. Join the transmission to the axle on the dowels. Run in all 12 bolts by hand. "
                 "Tighten with nutrunner NR-07 in cross pattern; the tool records torque and angle. Green light: move on. Red light: call the team leader."},
        {"id": "PFMEA-TR", "type": "PFMEA", "title": "Process FMEA, tractor line", "rev": "9", "station": "axle", "refs": ["BL-5012", "TC-1001", "HL-8001"],
         "text": "Axle joint: failure mode joint bolts under-torqued; effect oil leak, joint loosens; cause nutrunner out of calibration; control day-shift dial-wrench audit; "
                 "S8 O2 D7. Machining: mating face not flat; cause fixture chip; control in-machine probe; S7 O2 D3. Hydraulics: low lift pressure; cause relief valve setting; S6 O2 D3."},
        {"id": "PPAP-F2", "type": "PPAP", "title": "PPAP approval, joint bolts from supplier F2", "rev": "1", "station": "axle", "refs": ["BL-5012"],
         "text": "Part BL-5012 rev D from Fastener supplier F2 approved on 4 Jan 2026. Torque-tension test: clamp load at 300 N·m within 3% of the rev C bolt. "
                 "Friction coefficient measured 0.13–0.15."},
        {"id": "WI-FA-02", "type": "Work instruction", "title": "Front axle and steering", "rev": "3", "station": "faxle", "refs": ["FA-7001", "FA-7002"],
         "text": "Fit the front axle on the pivot pin. Connect the steering cylinder. Set toe-in to 2–6 mm on the gauge. Set steering stops to 50–54°."},
    ],
    "wi": {"axle": {"id": "WI-AX-05", "rev": "4", "bom_rev": "B"}, "faxle": {"id": "WI-FA-02", "rev": "3", "bom_rev": "A"}, "split": {"id": "WI-SP-03", "rev": "2", "bom_rev": "A"}},
    "safety": {"axle": "Check the nutrunner shows calibration OK on its screen; keep hands clear of the reaction arm.",
               "split": "Use the hoist on the engine lifting eyes only; nobody under a lifted engine.",
               "cabin": "Two people to lift the ROPS frame with the hoist.", "wheels": "Chock the tractor before fitting wheels.",
               "hyd": "Release hydraulic pressure before opening any line."},
    "capa": {"axle": "If the nutrunner restarted or showed a calibration fault, run the master-joint check before the next tractor (SOP-NR-01). The tool locks out until it passes."},
    "approvals": {"Design": "Approved", "Quality": "Approved", "Manufacturing": "Pending"},
}

# ---------------------------------------------------------------- car
_CAR_PARTS = _parts([
    ("FP-2201", "B", "Rear floor panel, DX54 0.8 mm", "press", "Steel service centre S1", 1450, 1, "SC", "D-FP-2201", ""),
    ("FP-2201", "C", "Rear floor panel, HSLA 0.9 mm", "press", "Steel service centre S2", 1620, 1, "SC", "D-FP-2201", ""),
    ("SP-2310", "A", "Side panel outer, LH and RH", "press", "Steel service centre S1", 3200, 2, "", "D-SP-2310", ""),
    ("UB-3001", "D", "Underbody sub-assembly", "under", "In-house", 9800, 1, "SC", "D-UB-3001", "Weld current 9.2–10.4 kA"),
    ("WS-3101", "B", "Weld schedule, rear floor (robot R-14)", "respot", "In-house", 0, 1, "SC", "D-WS-3101", "Nugget ≥4.5 mm; tip dress every 250 welds"),
    ("DR-4001", "C", "Front door assembly, LH and RH", "closures", "In-house", 6400, 2, "", "D-DR-4001", "Gap 3.5–4.5 mm, flush ±0.8 mm"),
    ("SL-5101", "A", "Seam sealer, PVC", "seal", "Chemicals C2", 380, 1, "", "", "Bead 5–7 mm"),
    ("HN-6101", "E", "Main wiring harness", "trim", "Harness supplier W2", 9200, 1, "", "", ""),
    ("EN-7001", "B", "1.2 L petrol engine and gearbox", "chassis", "Powertrain supplier P1", 142000, 1, "", "", ""),
    ("SF-7101", "A", "Front subframe bolts M12", "chassis", "Fastener supplier F3", 55, 4, "CC", "", "110 N·m ±10"),
    ("BK-7201", "B", "Brake line set", "chassis", "Brake supplier K2", 2400, 1, "CC", "", "Leak test 180 bar"),
    ("BP-8001", "A", "Front bumper with clips", "wheels", "Plastics P2", 4100, 1, "", "D-BP-8001", ""),
    ("BP-8001", "B", "Front bumper, new clip design", "wheels", "Plastics P2", 4050, 1, "", "D-BP-8001", ""),
    ("WN-8101", "A", "Wheel nut M12×1.5", "wheels", "Fastener supplier F3", 22, 16, "CC", "", "110 N·m ±10"),
    ("WG-8201", "C", "Windscreen with urethane bead", "assembly", "Glass supplier GL1", 7800, 1, "SC", "", "Bead 10 mm, cure 30 min"),
    ("ST-8301", "B", "Front seats with airbags", "assembly", "Seat supplier T1", 18500, 2, "CC", "", "Seat bolts 45 N·m ±4"),
])
_CAR_BASE = ["FP-2201/B", "SP-2310/A", "UB-3001/D", "WS-3101/B", "DR-4001/C", "SL-5101/A", "HN-6101/E", "EN-7001/B", "SF-7101/A",
             "BK-7201/B", "BP-8001/A", "WN-8101/A", "WG-8201/C", "ST-8301/B"]

CAR = {
    "product": "Compact car", "parts": _CAR_PARTS,
    "variants": {
        "CX-STD": {"name": "1.2 petrol, standard", "release": "B", "revs": {"A": _CAR_BASE, "B": _swap(_CAR_BASE, ("FP-2201/B", "FP-2201/C"))}},
        "CX-TOP": {"name": "1.2 petrol, top trim", "release": "B", "revs": {"A": _CAR_BASE, "B": _swap(_CAR_BASE, ("FP-2201/B", "FP-2201/C")),
                                                                         "C": _swap(_CAR_BASE, ("FP-2201/B", "FP-2201/C"), ("BP-8001/A", "BP-8001/B"))}},
    },
    "ecos": [
        {"id": "ECO-CX-204", "title": "Rear floor panel: HSLA 0.9 mm steel in place of DX54 0.8 mm", "status": "implemented", "effective": "2026-01-05T06:00:00",
         "station": "respot", "changes": [["FP-2201/B", "FP-2201/C"]], "variants": {"CX-STD": ["A", "B"], "CX-TOP": ["A", "B"]},
         "reason": "Stiffer rear floor for the top-trim battery tray.",
         "risk": "Thicker, stronger steel needs a new weld schedule; undersize nuggets are possible if the schedule is not updated.",
         "updated": ["D-FP-2201", "D-WS-3101", "WI-RS-07", "PPAP-S2"], "approvals": {"Design": "Approved", "Quality": "Approved", "Manufacturing": "Approved"}},
        {"id": "ECO-CX-207", "title": "Front bumper: new clip design", "status": "open", "effective": None,
         "station": "wheels", "changes": [["BP-8001/A", "BP-8001/B"]], "variants": {"CX-TOP": ["B", "C"]},
         "reason": "Dealers report clips breaking when the bumper is removed for repairs.",
         "risk": "Fit and flush at the headlamp change; the bumper drawing and work instruction still show the old clips.",
         "updated": [], "approvals": {"Design": "Approved", "Quality": "Pending", "Manufacturing": "Pending"}},
    ],
    "drawings": [
        {"no": "D-FP-2201", "pn": "FP-2201", "rev": "C", "title": "Rear floor panel", "material": "HSLA 340, 0.9 mm", "scale": "1:5",
         "drawn": "M. Das", "checked": "V. Kapoor", "approved": "N. Shah", "date": "2025-12-10",
         "dims": [{"id": "1", "feature": "Sheet thickness", "nominal": 0.9, "lo": 0.86, "hi": 0.94, "unit": "mm", "sc": "SC"},
                  {"id": "2", "feature": "Flange width at weld line", "nominal": 16, "lo": 15, "hi": 17, "unit": "mm", "sc": "SC"}],
         "notes": ["Weld schedule per D-WS-3101 rev B"]},
        {"no": "D-WS-3101", "pn": "WS-3101", "rev": "B", "title": "Weld schedule, rear floor spot welds", "material": "", "scale": "—",
         "drawn": "M. Das", "checked": "V. Kapoor", "approved": "N. Shah", "date": "2025-12-12",
         "dims": [{"id": "1", "feature": "Nugget diameter", "nominal": 5.2, "lo": 4.5, "hi": None, "unit": "mm", "sc": "SC"},
                  {"id": "2", "feature": "Welds between tip dresses", "nominal": 200, "lo": None, "hi": 250, "unit": "welds", "sc": "SC", "tag": "R14.WeldsSinceDress"},
                  {"id": "3", "feature": "Weld current", "nominal": 9.8, "lo": 9.4, "hi": 10.4, "unit": "kA", "sc": "", "tag": "WeldCurrent"}],
         "notes": ["58 welds per floor", "Ultrasonic check: 1 car per hour"]},
        {"no": "D-DR-4001", "pn": "DR-4001", "rev": "C", "title": "Front door, assembly", "material": "", "scale": "1:5",
         "drawn": "R. Jain", "checked": "", "approved": "N. Shah", "date": "2025-02-02",
         "dims": [{"id": "1", "feature": "Door gap", "nominal": 4, "lo": 3.5, "hi": 4.5, "unit": "mm", "sc": "SC", "tag": "DoorGap"},
                  {"id": "2", "feature": "Door flush", "nominal": 0, "lo": -0.8, "hi": 0.8, "unit": "mm", "sc": "", "tag": "DoorFlush"}],
         "notes": []},
        {"no": "D-BP-8001", "pn": "BP-8001", "rev": "A", "title": "Front bumper", "material": "PP-EPDM T20", "scale": "1:5",
         "drawn": "R. Jain", "checked": "V. Kapoor", "approved": "N. Shah", "date": "2024-09-30",
         "dims": [{"id": "1", "feature": "Gap to headlamp", "nominal": 3, "lo": 2, "hi": 4, "unit": "mm", "sc": ""},
                  {"id": "2", "feature": "Clip pull-out force", "nominal": 120, "lo": None, "hi": None, "unit": "N", "sc": ""}],
         "notes": ["10 clips, old design"]},
    ],
    "docs": [
        {"id": "SPEC-WS-01", "type": "Specification", "title": "Spot weld quality, body shop", "rev": "5", "station": "respot", "refs": ["WS-3101", "FP-2201"],
         "text": "Rear floor spot welds on HSLA 0.9 mm: nugget at least 4.5 mm, chisel test 1 car per shift, ultrasonic 1 car per hour. "
                 "Electrode tips are dressed every 250 welds at most; the robot must stop if the dresser does not confirm a dress."},
        {"id": "WI-RS-07", "type": "Work instruction", "title": "Added robot welding cell, rear floor", "rev": "6", "station": "respot", "refs": ["WS-3101", "FP-2201"],
         "text": "Load the body; robots R-12 to R-16 add the rear-floor welds. Watch the tip-dress counter on the HMI. If the dresser alarm shows, stop the cell and call maintenance."},
        {"id": "PFMEA-BODY", "type": "PFMEA", "title": "Process FMEA, body shop", "rev": "11", "station": "respot", "refs": ["WS-3101"],
         "text": "Added welding: failure mode undersize nugget; effect floor creak, weld separation; cause worn electrode tips; control ultrasonic check day shift; S8 O2 D6. "
                 "Framing: door gap out; cause fixture wear; control gauge every car; S5 O3 D2."},
        {"id": "PPAP-S2", "type": "PPAP", "title": "PPAP approval, rear floor panel HSLA from S2", "rev": "1", "station": "press", "refs": ["FP-2201"],
         "text": "FP-2201 rev C approved 3 Jan 2026. Weld trial on 40 floors with schedule D-WS-3101 rev B: all nuggets 5.0–5.8 mm, chisel tests passed."},
        {"id": "SPEC-TQ-CX", "type": "Specification", "title": "Torque specification, car assembly", "rev": "3", "station": "chassis", "refs": ["SF-7101", "WN-8101", "ST-8301"],
         "text": "Subframe bolts 110 N·m ±10, critical. Wheel nuts 110 N·m ±10, critical. Seat bolts 45 N·m ±4, critical, airbag connector clicked and checked."},
        {"id": "WI-BP-04", "type": "Work instruction", "title": "Bumpers and tyres", "rev": "2", "station": "wheels", "refs": ["BP-8001", "WN-8101"],
         "text": "Fit the front bumper on 10 clips, old design. Check the gap to the headlamp 2–4 mm. Fit wheels, tighten nuts in star pattern to 110 N·m."},
    ],
    "wi": {"respot": {"id": "WI-RS-07", "rev": "6", "bom_rev": "B"}, "wheels": {"id": "WI-BP-04", "rev": "2", "bom_rev": "A"}, "chassis": {"id": "WI-CH-09", "rev": "4", "bom_rev": "A"}},
    "safety": {"respot": "Enter the cell only with the gate key in your pocket; robots stop when the gate opens.",
               "chassis": "Nobody under the raised body during marriage.", "assembly": "Airbag parts: no static, connector last.",
               "wheels": "Use the wheel gun with its reaction bar."},
    "capa": {"respot": "If the tip dresser alarms or the counter passes 250 welds, the cell stops (interlock). Ultrasonic check one car per hour on every shift."},
    "approvals": {"Design": "Approved", "Quality": "Approved", "Manufacturing": "Approved"},
}

# ---------------------------------------------------------------- backhoe
_BH_PARTS = _parts([
    ("MF-1001", "C", "Main frame weldment", "frame", "In-house", 68000, 1, "SC", "D-MF-1001", "Weld current 290–330 A"),
    ("LA-1101", "B", "Loader arm weldment", "loader", "In-house", 42000, 1, "SC", "D-LA-1101", "Bore alignment ≤0.6 mm"),
    ("BD-1201", "B", "Backhoe boom and dipper", "boom", "In-house", 51000, 1, "SC", "", ""),
    ("KP-1301", "A", "Kingpost casting, machined", "kingpost", "Foundry A", 23500, 1, "SC", "D-KP-1301", "Bore 70.00–70.05 mm"),
    ("AX-2001", "B", "Front and rear axles", "axles", "Axle supplier X1", 145000, 1, "", "", ""),
    ("PT-2101", "C", "Engine and transmission, 76 hp", "power", "Engine supplier E1", 310000, 1, "", "", ""),
    ("PM-2201", "B", "Hydraulic gear pump and main valve", "pump", "Hydraulics supplier H1", 98000, 1, "SC", "", "Relief 205–215 bar"),
    ("HS-2301", "B", "Boom hose set with crimped fittings, 1/2 in", "hose", "Hose supplier H1", 8600, 1, "CC", "D-HS-2301", "Crimp diameter 25.40–25.60 mm"),
    ("HS-2301", "C", "Boom hose set, second hose supplier", "hose", "Hose supplier H2", 8100, 1, "CC", "D-HS-2301", "Crimp diameter 25.40–25.60 mm"),
    ("FT-2311", "A", "Hose fitting and ferrule, 1/2 in", "hose", "Fittings supplier T2", 210, 14, "CC", "", "Matched to hose make"),
    ("CY-2401", "B", "Boom, dipper and bucket cylinders", "cyl", "Hydraulics supplier H1", 64000, 1, "SC", "", ""),
    ("PN-2501", "A", "Loader pins and bushes", "lmount", "In-house", 9800, 1, "", "", "Grease every pin"),
    ("ST-2601", "A", "Stabiliser legs", "bmount", "In-house", 22000, 2, "", "", ""),
    ("CB-2701", "C", "ROPS / FOPS cab", "cab", "Cab supplier C1", 132000, 1, "CC", "", "Mounts 300 N·m ±15"),
    ("BT-2801", "A", "Loader bucket with teeth", "lmount", "In-house", 26000, 1, "", "D-BT-2801", ""),
    ("BT-2801", "B", "Loader bucket, new bolt-on teeth", "lmount", "In-house", 27500, 1, "", "D-BT-2801", ""),
    ("WN-2901", "A", "Wheel nut M22×1.5", "wheels", "Fastener supplier F1", 65, 20, "CC", "", "650 N·m ±30"),
    ("HO-3001", "A", "Hydraulic oil, 120 L", "fill", "Lubricants L1", 24000, 1, "", "", "Cleanliness ≤ code 18"),
])
_BH_BASE = ["MF-1001/C", "LA-1101/B", "BD-1201/B", "KP-1301/A", "AX-2001/B", "PT-2101/C", "PM-2201/B", "HS-2301/B", "FT-2311/A", "CY-2401/B",
            "PN-2501/A", "ST-2601/A", "CB-2701/C", "BT-2801/A", "WN-2901/A", "HO-3001/A"]

BACKHOE = {
    "product": "Backhoe loader", "parts": _BH_PARTS,
    "variants": {
        "BL-76": {"name": "76 hp, standard dipper", "release": "B", "revs": {"A": _BH_BASE, "B": _swap(_BH_BASE, ("HS-2301/B", "HS-2301/C")),
                                                                         "C": _swap(_BH_BASE, ("HS-2301/B", "HS-2301/C"), ("BT-2801/A", "BT-2801/B"))}},
        "BL-76X": {"name": "76 hp, extending dipper", "release": "B", "revs": {"A": _BH_BASE, "B": _swap(_BH_BASE, ("HS-2301/B", "HS-2301/C"))}},
    },
    "ecos": [
        {"id": "ECO-BL-311", "title": "Boom hoses from a second hose supplier", "status": "implemented", "effective": "2026-01-05T06:00:00",
         "station": "hose", "changes": [["HS-2301/B", "HS-2301/C"]], "variants": {"BL-76": ["A", "B"], "BL-76X": ["A", "B"]},
         "reason": "Second source for boom hoses after supply delays.",
         "risk": "Hose and ferrule must be a matched pair; a different hose outer diameter needs a different crimp die and crimp diameter.",
         "updated": ["D-HS-2301", "PPAP-H2", "WI-HC-03"], "approvals": {"Design": "Approved", "Quality": "Approved", "Manufacturing": "Approved"}},
        {"id": "ECO-BL-315", "title": "Loader bucket: bolt-on teeth", "status": "open", "effective": None,
         "station": "lmount", "changes": [["BT-2801/A", "BT-2801/B"]], "variants": {"BL-76": ["B", "C"]},
         "reason": "Customers want to change teeth on site without welding.",
         "risk": "Teeth bolts are a new torque joint; no torque spec and no work instruction step yet.",
         "updated": [], "approvals": {"Design": "Approved", "Quality": "Pending", "Manufacturing": "Pending"}},
    ],
    "drawings": [
        {"no": "D-HS-2301", "pn": "HS-2301", "rev": "C", "title": "Boom hose set, crimped", "material": "2-wire braid hose, 1/2 in", "scale": "1:2",
         "drawn": "A. Khan", "checked": "D. Bose", "approved": "L. Menon", "date": "2025-12-15",
         "dims": [{"id": "1", "feature": "Crimp diameter", "nominal": 25.5, "lo": 25.4, "hi": 25.6, "unit": "mm", "sc": "CC", "tag": "CP02.CrimpDiameter"},
                  {"id": "2", "feature": "Hose length, boom", "nominal": 1850, "lo": 1840, "hi": 1860, "unit": "mm", "sc": ""},
                  {"id": "3", "feature": "Pull-off test", "nominal": 0, "lo": 18, "hi": None, "unit": "kN", "sc": "CC"}],
         "notes": ["Use die 25.5 for supplier H2 hose", "Crimp diameter checked after every die change"]},
        {"no": "D-KP-1301", "pn": "KP-1301", "rev": "A", "title": "Kingpost, machined", "material": "Cast steel GS-52", "scale": "1:3",
         "drawn": "A. Khan", "checked": "D. Bose", "approved": "L. Menon", "date": "2024-04-04",
         "dims": [{"id": "1", "feature": "Swing pin bore", "nominal": 70.0, "lo": 70.0, "hi": 70.05, "unit": "mm", "sc": "SC", "tag": "KingpostBore"},
                  {"id": "2", "feature": "Bore centre distance", "nominal": 480, "lo": 479.8, "hi": 480.2, "unit": "mm", "sc": ""}],
         "notes": []},
        {"no": "D-LA-1101", "pn": "LA-1101", "rev": "A", "title": "Loader arm weldment", "material": "S355", "scale": "1:10",
         "drawn": "S. Roy", "checked": "D. Bose", "approved": "L. Menon", "date": "2023-10-10",
         "dims": [{"id": "1", "feature": "Pin bore alignment", "nominal": 0, "lo": None, "hi": 0.5, "unit": "mm", "sc": "SC", "tag": "BoreAlign"},
                  {"id": "2", "feature": "Fillet weld size", "nominal": 8, "lo": None, "hi": None, "unit": "mm", "sc": "SC"}],
         "notes": ["Weld to the plant welding standard"]},
        {"no": "D-BT-2801", "pn": "BT-2801", "rev": "A", "title": "Loader bucket", "material": "Hardox-type wear plate", "scale": "1:10",
         "drawn": "S. Roy", "checked": "", "approved": "", "date": "2023-06-01",
         "dims": [{"id": "1", "feature": "Bucket width", "nominal": 2180, "lo": 2170, "hi": 2190, "unit": "mm", "sc": ""}],
         "notes": ["Welded teeth"]},
    ],
    "docs": [
        {"id": "SPEC-HC-01", "type": "Specification", "title": "Hose crimping specification", "rev": "4", "station": "hose", "refs": ["HS-2301", "FT-2311"],
         "text": "1/2 in 2-wire hose: crimp diameter 25.40–25.60 mm with die 25.5. Measure the first crimp after every die change and one per 20 after. "
                 "Hose and ferrule must be from the matched pair list; supplier H2 hose uses ferrule FT-2311 rev A. Pull-off test 18 kN minimum, one per shift."},
        {"id": "WI-HC-03", "type": "Work instruction", "title": "Hose crimping and routing", "rev": "5", "station": "hose", "refs": ["HS-2301", "FT-2311"],
         "text": "Cut hose to length. Fit the ferrule and fitting. Select die 25.5 on crimper CP-02 and crimp. Measure the first crimp after any die change with the calliper; "
                 "enter it on the HMI. Route hoses through the clamps; no twist."},
        {"id": "PFMEA-BH", "type": "PFMEA", "title": "Process FMEA, backhoe line", "rev": "6", "station": "hose", "refs": ["HS-2301", "KP-1301"],
         "text": "Hose crimping: failure mode under-crimp; effect hose blows off under pressure; cause wrong die after die change, size check skipped; "
                 "control first-crimp measurement and pressure test at end of line; S9 O2 D6. Kingpost: bore oversize; cause tool wear; control bore gauge; S7 O2 D3."},
        {"id": "PPAP-H2", "type": "PPAP", "title": "PPAP approval, boom hoses from supplier H2", "rev": "1", "station": "hose", "refs": ["HS-2301"],
         "text": "HS-2301 rev C approved 3 Jan 2026. 30 assemblies crimped with die 25.5: diameters 25.46–25.55 mm; pull-off 21–24 kN; impulse test passed."},
        {"id": "SPEC-TQ-BH", "type": "Specification", "title": "Torque specification, backhoe line", "rev": "2", "station": "wheels", "refs": ["WN-2901", "CB-2701"],
         "text": "Wheel nuts 650 N·m ±30, critical, re-check after 10 hours. Cab mounts 300 N·m ±15, critical. Loader pin retaining bolts 210 N·m ±10."},
        {"id": "WI-LM-02", "type": "Work instruction", "title": "Loader arm mounting", "rev": "3", "station": "lmount", "refs": ["PN-2501", "BT-2801"],
         "text": "Lift the loader arm with the hoist, fit pins and bushes, grease every pin. Fit the bucket on its pins; teeth are welded on."},
    ],
    "wi": {"hose": {"id": "WI-HC-03", "rev": "5", "bom_rev": "B"}, "lmount": {"id": "WI-LM-02", "rev": "3", "bom_rev": "A"}, "cab": {"id": "WI-CB-01", "rev": "2", "bom_rev": "A"}},
    "safety": {"hose": "Keep fingers out of the crimper die; two-hand start only.", "lmount": "Nobody under the loader arm while it hangs on the hoist.",
               "cab": "Two people and the hoist for the cab.", "wheels": "Chock the machine; use the torque multiplier with its reaction arm."},
    "capa": {"hose": "After every die change, crimp a test piece and measure it; the crimper stays locked until the reading is entered and inside 25.40–25.60 mm."},
    "approvals": {"Design": "Approved", "Quality": "Pending", "Manufacturing": "Approved"},
}

PACKS = {"tractor": TRACTOR, "car": CAR, "backhoe": BACKHOE}


# ---------------------------------------------------------------- material and wastage
# Typical stock allowances that a drawing's tolerances and GD&T call for. A plant sets these to its own machining
# allowance standard; the wastage check uses them to say how much material the drawing actually justifies.
ALLOWANCES = {
    "flat_cast_face": {"text": "Cast face with flatness ≤ 0.05 mm: rough and finish face-mill", "stock_mm": 3.0},
    "ra_cast_face": {"text": "Cast face to Ra 3.2: one face-mill pass", "stock_mm": 2.0},
    "bore_it7": {"text": "Cored bore to IT7 (H7) with cylindricity or perpendicularity: rough and finish bore", "stock_mm": 1.5},
    "bore_it6": {"text": "Bore to IT6: grinding stock", "stock_mm": 0.3},
    "gear_grind": {"text": "Gear flanks to profile grade 6: grinding stock", "stock_mm": 0.15},
    "forged_skin": {"text": "Forged surface turned to size (scale and decarburised skin)", "stock_mm": 2.5},
    "drilled": {"text": "Hole drilled from solid: whole hole volume", "stock_mm": None},
    "cad_removed": {"text": "Removed volume taken from CAD", "stock_mm": None},
}

# Each item: what the BOM claims, what the drawing needs, and where the actual comes from.
# features: (feature, GD&T or tolerance on the drawing, allowance rule, area in cm² or volume in cm³)
TRACTOR["volume"] = 12000
TRACTOR["material"] = [
    {"pn": "TC-1001", "form": "Casting", "material": "Grey iron FG 260", "density": 7.2, "price_kg": 110, "scrap_kg": 22, "drawing": "D-TC-1001",
     "net_kg": 84.0, "bom_gross_kg": 96.0, "actual": {"station": "castings", "source": "SAP goods receipt, casting weighed per heat", "mean": 90.2, "sd": 0.5},
     "billed": "Foundry invoices per kg on the BOM weight",
     "features": [("Mating face", "⏥ 0.04 | A", "flat_cast_face", 1450), ("Top cover face", "Ra 3.2", "ra_cast_face", 600),
                  ("Input shaft bore Ø120 × 180", "H7, ⌭ 0.02, ⟂ 0.03", "bore_it7", 678.6), ("Output bore Ø90 × 150", "H7", "bore_it7", 424.1),
                  ("12 × Ø17 joint holes × 40", "⌖ Ø0.2 | A | B", "drilled", 108.9)]},
    {"pn": "GS-3010", "form": "Forging", "material": "Case-hardening steel 20MnCr5", "density": 7.85, "price_kg": 150, "scrap_kg": 35, "drawing": "D-GS-3010",
     "net_kg": 11.2, "bom_gross_kg": 13.0, "actual": {"station": "gears", "source": "SAP goods issue, forgings issued per gear set", "mean": 14.6, "sd": 0.3},
     "billed": "Forger invoices per piece; the BOM weight drives the standard cost and MRP",
     "features": [("Forged surfaces turned", "General tolerance ISO 2768-m", "forged_skin", 1800), ("Gear tooth flanks", "Profile grade 6, ground", "gear_grind", 2200),
                  ("Bearing bores", "Ø50 H6", "bore_it6", 300), ("Internal splines, broached", "DIN 5480", "cad_removed", 40)]},
    {"pn": "BN-9201", "form": "Sheet", "material": "CRCA 1.2 mm", "density": 7.85, "price_kg": 68, "scrap_kg": 30, "drawing": "D-BN-9201",
     "thickness_mm": 1.2, "blank_m2": 1.595, "flat_m2": 1.12, "bom_gross_kg": 16.5, "label": "bonnet outer panel",
     "actual": {"station": "sheet", "source": "SAP goods issue, coil weight used per 100 bonnets", "mean": 15.3, "sd": 0.15},
     "billed": "Coil bought per kg; the BOM weight drives coil ordering",
     "features": [("Outer profile", "⌓ 0.5 | A | B", "sheet_trim", None)]},
]
CAR["volume"] = 60000
CAR["material"] = [
    {"pn": "FP-2201", "form": "Sheet", "material": "HSLA 340, 0.9 mm", "density": 7.85, "price_kg": 82, "scrap_kg": 32, "drawing": "D-FP-2201",
     "thickness_mm": 0.9, "blank_m2": 2.145, "flat_m2": 1.48, "bom_gross_kg": 15.2, "label": "rear floor panel",
     "actual": {"station": "press", "source": "SAP goods issue, blanks used per batch", "mean": 15.35, "sd": 0.12},
     "billed": "Coil bought per kg", "features": [("Flange width at weld line", "15–17 mm", "sheet_trim", None)]},
]
BACKHOE["volume"] = 3000
BACKHOE["material"] = [
    {"pn": "KP-1301", "form": "Casting", "material": "Cast steel GS-52", "density": 7.85, "price_kg": 145, "scrap_kg": 24, "drawing": "D-KP-1301",
     "net_kg": 58.0, "bom_gross_kg": 70.0, "actual": {"station": "kingpost", "source": "SAP goods receipt, casting weighed per heat", "mean": 64.5, "sd": 0.8},
     "billed": "Foundry invoices per kg on the weighed casting",
     "features": [("Top and bottom faces", "Ra 3.2", "ra_cast_face", 900), ("Mounting faces", "⏥ 0.1", "flat_cast_face", 800),
                  ("Two swing pin bores Ø70 × 120", "70.00–70.05, ⌭ 0.02", "bore_it7", 527.8)]},
]
