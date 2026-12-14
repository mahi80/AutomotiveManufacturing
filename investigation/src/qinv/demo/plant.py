"""A simulated fastener plant written as raw SAP-shaped tables plus Ignition tag history.

Everything is made up. Four customer complaints, each with a different truth:
  300001 cracked bolts      -> baking oven ran cold at night (process, 8 lots)
  300002 hardness too high  -> heat-treatment furnace ran hot (process, 4 lots)
  300003 thread damage      -> wire coil accepted with a deviation at goods receipt (material, 4 lots)
  300004 rattling noise     -> nothing in the records explains it (the system must say so, not guess)
"""
from __future__ import annotations

from datetime import datetime, timedelta

import duckdb

T0 = datetime(2026, 12, 1, 8, 0)
FG, WIRE = "M10-109", "WR-10B21"
STATIONS = [("HEAD01", 0), ("HT01", 30), ("PLAT01", 60), ("BAKE01", 90), ("FINS01", 120)]   # work centre, offset (min)
N_LOTS = 32
OVEN_FAULT = (T0 + timedelta(hours=6, minutes=30), T0 + timedelta(hours=14))
FURNACE_FAULT = (T0 + timedelta(hours=18), T0 + timedelta(hours=21, minutes=45))

TRUTH = {
    "300001": {"cause_type": "process", "station": "oven", "affected_lots": [f"B{i:02d}" for i in range(5, 13)]},
    "300002": {"cause_type": "process", "station": "furnace", "affected_lots": [f"B{i:02d}" for i in range(18, 22)]},
    "300003": {"cause_type": "material", "station": None, "affected_lots": [f"B{i:02d}" for i in range(24, 28)]},
    "300004": {"cause_type": None, "station": None, "affected_lots": []},
}


def coil_for(i: int) -> str:
    return "W-COIL-9" if 24 <= i <= 27 else ("W-COIL-7" if i < 24 else "W-COIL-8")


def build_raw(con: duckdb.DuckDBPyConnection) -> None:
    x = con.execute
    x("create table QMEL(QMNUM varchar, QMART varchar, QMTXT varchar, MATNR varchar, CHARG varchar, MAWERK varchar, KUNUM varchar, ERDAT date, QMSTAT varchar)")
    x("create table QMUR(QMNUM varchar, FENUM varchar, URNUM varchar, URGRP varchar, URCOD varchar, URTXT varchar)")
    x("create table AFPO(AUFNR varchar, POSNR varchar, MATNR varchar, CHARG varchar, PSMNG integer)")
    x("create table AFRU(RUECK varchar, AUFNR varchar, ARBPL varchar, ISDD date, ISDZ time, IEDD date, IEDZ time)")
    x("create table MSEG(MBLNR varchar, MJAHR varchar, ZEILE varchar, BWART varchar, MATNR varchar, WERKS varchar, CHARG varchar, AUFNR varchar, LIFNR varchar)")
    x("create table QALS(PRUEFLOS varchar, ART varchar, MATNR varchar, CHARG varchar, WERK varchar)")
    x("create table QAVE(PRUEFLOS varchar, VCODE varchar, VDATUM date)")
    x("create table LIKP(VBELN varchar, KUNNR varchar, WADAT_IST date)")
    x("create table LIPS(VBELN varchar, POSNR varchar, MATNR varchar, CHARG varchar, LFIMG integer)")
    x("create table ignition_history(tagpath varchar, t_stamp timestamp, floatvalue double)")

    # goods receipt + incoming inspection for three wire coils
    for n, (coil, code) in enumerate([("W-COIL-7", "A"), ("W-COIL-8", "A"), ("W-COIL-9", "A2")], 1):
        x("insert into MSEG values (?, '2026', '0001', '101', ?, '1000', ?, null, 'V-4410')", [f"50000{n}", WIRE, coil])
        x("insert into QALS values (?, '01', ?, ?, '1000')", [f"01000000{n}", WIRE, coil])
        x("insert into QAVE values (?, ?, DATE '2026-11-28')", [f"01000000{n}", code])

    rueck = 0
    for i in range(1, N_LOTS + 1):
        lot, order = f"B{i:02d}", f"10000{i:02d}"
        x("insert into AFPO values (?, '0001', ?, ?, 5000)", [order, FG, lot])
        x("insert into MSEG values (?, '2026', '0001', '261', ?, '1000', ?, ?, null)", [f"49000{i:02d}", WIRE, coil_for(i), order])
        start = T0 + timedelta(hours=i)
        for wc, off in STATIONS:
            s, e = start + timedelta(minutes=off), start + timedelta(minutes=off + 25)
            rueck += 1
            x("insert into AFRU values (?,?,?,?,?,?,?)", [f"{rueck:08d}", order, wc, s.date(), s.time(), e.date(), e.time()])
        if i <= 10 or 13 <= i <= 22 or 24 <= i <= 25:   # B11-B12, B23, B26-B32 still in the plant
            vbeln = f"80000{i:02d}"
            x("insert into LIKP values (?, ?, ?)", [vbeln, "C-100" if i % 2 else "C-200", (start + timedelta(days=1)).date()])
            x("insert into LIPS values (?, '000010', ?, ?, 5000)", [vbeln, FG, lot])

    for k in range(0, 40 * 6):                      # Ignition tag history every 10 minutes
        ts = T0 + timedelta(minutes=10 * k)
        oven = 168.0 if OVEN_FAULT[0] <= ts <= OVEN_FAULT[1] else 200.0
        furn = 918.0 if FURNACE_FAULT[0] <= ts <= FURNACE_FAULT[1] else 880.0
        x("insert into ignition_history values ('[default]Fasteners/Oven01/Temp_C', ?, ?)", [ts, oven])
        x("insert into ignition_history values ('[default]Fasteners/Furnace01/Temp_C', ?, ?)", [ts, furn])
        x("insert into ignition_history values ('[default]Fasteners/Plating01/BathTemp_C', ?, 55.0)", [ts])

    complaints = [
        ("300001", "B07", "C-100", "Cracked bolts found 1-2 days after tightening"),
        ("300002", "B19", "C-200", "Hardness above limit at customer incoming inspection"),
        ("300003", "B25", "C-100", "Thread damage, seams visible on thread flanks"),
        ("300004", "B30", "C-200", "Rattling noise reported in vehicle"),
    ]
    for qmnum, lot, cust, text in complaints:
        x("insert into QMEL values (?, 'Q1', ?, ?, ?, '1000', ?, DATE '2026-12-05', 'OPEN')", [qmnum, text, FG, lot, cust])
    x("insert into QMEL values ('299001', 'Q1', 'Cracked bolts after assembly', ?, 'A11', '1000', 'C-100', DATE '2026-06-02', 'CLOSED')", [FG])
    x("insert into QMUR values ('299001', '0001', '0001', 'ZCAUSE', 'P07', 'Baking started late after plating; hydrogen embrittlement')")
