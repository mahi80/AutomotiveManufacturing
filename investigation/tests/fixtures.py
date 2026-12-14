"""A small simulated fastener plant with one hidden fault: the baking oven runs below its limit at
night, 8 lots pass through, all release tests pass, and one lot comes back as a complaint."""
from __future__ import annotations

from datetime import datetime, timedelta

from qinv.query.sandbox import Staging

STATIONS = [("heading", "HDR-1"), ("furnace", "FUR-1"), ("plating", "PLT-1"), ("oven", "OVN-1"), ("inspect", "INS-1")]
TRUTH = {"station": "oven", "affected_lots": [f"B{i:02d}" for i in range(5, 13)]}


def build() -> Staging:
    db = Staging()
    c = db.con
    c.execute("create table complaints(complaint_id varchar, batch_id varchar, customer_id varchar, symptom varchar, source_record varchar)")
    c.execute("create table batch_edges(parent_batch varchar, child_batch varchar, via_order varchar, source_record varchar)")
    c.execute("create table process_steps(batch_id varchar, station varchar, machine_id varchar, start_ts timestamp, end_ts timestamp, source_record varchar)")
    c.execute("create table process_signals(machine_id varchar, ts timestamp, signal varchar, value double, limit_lo double, limit_hi double, source_record varchar)")
    c.execute("create table shipments(batch_id varchar, delivery_id varchar, customer_id varchar, source_record varchar)")
    c.execute("create table closed_cases(case_id varchar, symptom varchar, cause_type varchar, cause_text varchar)")
    c.execute("create table incoming_inspections(batch_id varchar, decision varchar, meaning varchar, deviation boolean, source_record varchar)")
    c.execute("insert into incoming_inspections values ('W-COIL-7', 'A', null, false, 'QAVE:01000001')")
    t0 = datetime(2026, 12, 1, 8)
    for i in range(1, 15):
        b = f"B{i:02d}"
        c.execute("insert into batch_edges values ('W-COIL-7', ?, ?, ?)", [b, f"ORD{i:03d}", f"MSEG:{i}"])
        start = t0 + timedelta(hours=i)
        for k, (st, m) in enumerate(STATIONS):
            s = start + timedelta(minutes=30 * k)
            c.execute("insert into process_steps values (?,?,?,?,?,?)", [b, st, m, s, s + timedelta(minutes=25), f"STEP:{b}:{st}"])
        if i <= 10:
            c.execute("insert into shipments values (?,?,?,?)", [b, f"DLV{i:03d}", "CUST-A" if i % 2 else "CUST-B", f"LIPS:{i}"])
    for h in range(0, 30):                       # oven temperature every 10 minutes
        for m10 in range(6):
            ts = t0 + timedelta(hours=h, minutes=10 * m10)
            night = t0 + timedelta(hours=6, minutes=30) <= ts <= t0 + timedelta(hours=14)
            val = 168.0 if night else 200.0
            c.execute("insert into process_signals values ('OVN-1', ?, 'Temp_C', ?, 190, 210, ?)", [ts, val, f"SIG:OVN-1:{ts.isoformat()}"])
            c.execute("insert into process_signals values ('FUR-1', ?, 'Temp_C', 880, 860, 900, ?)", [ts, f"SIG:FUR-1:{ts.isoformat()}"])
    c.execute("insert into complaints values ('CMP-1', 'B07', 'CUST-A', 'cracked bolts after tightening', 'QMEL:300001')")
    c.execute("insert into closed_cases values ('OLD-9', 'cracked bolts', 'process', 'hydrogen embrittlement after late baking')")
    return db
