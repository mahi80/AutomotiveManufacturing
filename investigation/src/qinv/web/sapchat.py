"""Ask SAP: plain-English questions over SAP (PP, MM, QM, SD, PM, CO) and MES data.

Ported from the team's own SAP semantic-layer prototype. Runs on simulated data for an example
stainless-steel plant, built into an in-memory SQLite database at first use. Every name in the data
is generic: no real customer, supplier or plant appears.

Flow per question: pick the query pattern (Claude if a key is set, else keywords), run it against the
SAP and MES tables, then write a short business answer (Claude if a key is set, else a plain summary).
"""
from __future__ import annotations

import json
import os
import random
import re
import sqlite3
import threading
import time
from datetime import datetime, timedelta

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .nucleus import _allow

router = APIRouter()

# ------------------------------------------------------------------ simulated SAP + MES data
PLANTS = ["PLANT-1", "PLANT-2"]
GRADES = ["304", "304L", "316", "316L", "409", "430", "201", "202", "2205", "321"]
EQUIPMENT = [("EAF-01", "Electric Arc Furnace 1", "EAF"), ("EAF-02", "Electric Arc Furnace 2", "EAF"), ("AOD-01", "AOD Converter 1", "AOD"),
             ("AOD-02", "AOD Converter 2", "AOD"), ("LRF-01", "Ladle Refining Furnace 1", "LRF"), ("LRF-02", "Ladle Refining Furnace 2", "LRF"),
             ("CCM-01", "Continuous Caster 1", "CC"), ("CCM-02", "Continuous Caster 2", "CC"), ("HRM-MAIN", "Hot Rolling Mill", "HRM"),
             ("CRM-01", "Cold Rolling Mill 1", "CRM"), ("CRM-02", "Cold Rolling Mill 2", "CRM"), ("APL-01", "Annealing Pickling Line 1", "PL"),
             ("APL-02", "Annealing Pickling Line 2", "PL"), ("FINISH-01", "Finishing Line 1", "FS"), ("SLIT-01", "Slitting Line 1", "FS")]
CUSTOMERS = [("C-1001", "Auto OEM A", "Pune"), ("C-1002", "Auto OEM B", "Gurgaon"), ("C-1003", "EPC contractor C", "Mumbai"),
             ("C-1004", "Two-wheeler OEM D", "Pune"), ("C-1005", "Boiler maker E", "Pune"), ("C-1006", "Appliance maker F", "Mumbai"),
             ("C-1007", "HVAC maker G", "Mumbai"), ("C-1008", "Cooling systems H", "Mumbai"), ("C-1009", "Electricals maker I", "Noida"),
             ("C-1010", "Tractor OEM J", "Mumbai")]
VENDORS = [("V-1001", "Steel supplier 1", "Jamshedpur"), ("V-1002", "Steel supplier 2", "Cuttack"), ("V-1003", "Packaging supplier 3", "Nashik"),
           ("V-1004", "Steel supplier 4", "New Delhi"), ("V-1005", "Steel supplier 5", "Bellary"), ("V-1006", "Alloy supplier 6", "Hyderabad"),
           ("V-1007", "Ferro-alloy supplier 7", "Bhubaneswar"), ("V-1008", "Ferro-alloy supplier 8", "Balasore")]
COST_CENTERS = [("CC-MELT", "Meltshop"), ("CC-CAST", "Casting"), ("CC-HROLL", "Hot Rolling"), ("CC-CROLL", "Cold Rolling"),
                ("CC-APL", "Annealing & Pickling"), ("CC-FINISH", "Finishing"), ("CC-QC", "Quality Control"), ("CC-MAINT", "Maintenance"),
                ("CC-UTIL", "Utilities"), ("CC-ADMIN", "Administration")]
COST_ELEMENTS = ["410000", "420000", "430000", "440000", "450000", "460000", "470000", "480000"]
MATERIALS = [("MAT-304-HR", "SS 304 HR Coil 1250mm", "ROH"), ("MAT-304L-HR", "SS 304L HR Coil 1250mm", "ROH"), ("MAT-316-HR", "SS 316 HR Coil 1500mm", "ROH"),
             ("MAT-316L-HR", "SS 316L HR Coil 1500mm", "ROH"), ("MAT-430-HR", "SS 430 HR Coil 1250mm", "ROH"), ("MAT-409-HR", "SS 409 HR Strip 1000mm", "ROH"),
             ("MAT-201-HR", "SS 201 HR Coil 1250mm", "ROH"), ("MAT-2205-HR", "SS 2205 HR Plate", "ROH"), ("MAT-NICKEL", "Nickel Cathode 99.9%", "ROH"),
             ("MAT-FECR-HC", "Ferrochrome HC 60%", "ROH"), ("MAT-FECR-LC", "Ferrochrome LC 70%", "ROH"), ("MAT-FEMN", "Ferromanganese 75%", "ROH"),
             ("MAT-SCRAP-304", "SS Scrap 304", "ROH"), ("MAT-LIME", "Calcined Lime", "ROH"), ("MAT-DOLOMITE", "Calcined Dolomite", "ROH")]

SCHEMA = """
CREATE TABLE mes_production_line (line_id TEXT PRIMARY KEY, line_name TEXT, plant_code TEXT, line_type TEXT, status TEXT);
CREATE TABLE mes_equipment_master (equip_id TEXT PRIMARY KEY, equip_name TEXT, facility_type TEXT, location_code TEXT, line_id TEXT, capacity_tons_hr REAL, status TEXT, oee_pct REAL);
CREATE TABLE mes_heat_tracking (heat_id TEXT PRIMARY KEY, furnace_id TEXT, charge_time TEXT, tap_time TEXT, tap_weight_tons REAL, steel_grade_target TEXT, steel_grade_actual TEXT, operator_id TEXT, shift_id TEXT, process_route TEXT);
CREATE TABLE mes_downtime_log (equip_id TEXT, start_time TEXT, end_time TEXT, downtime_category TEXT, downtime_reason TEXT, impact_tons_lost REAL, shift_id TEXT);
CREATE TABLE sap_mm_mara (matnr TEXT PRIMARY KEY, mtart TEXT, matkl TEXT, meins TEXT);
CREATE TABLE sap_mm_makt (matnr TEXT, spras TEXT, maktx TEXT);
CREATE TABLE sap_mm_marc (matnr TEXT, werks TEXT, eisbe REAL, plifz INTEGER);
CREATE TABLE sap_mm_mard (matnr TEXT, werks TEXT, lgort TEXT, labst REAL, insme REAL, speme REAL);
CREATE TABLE sap_mm_mbew (matnr TEXT, bwkey TEXT, verpr REAL, salk3 REAL, lbkum REAL);
CREATE TABLE sap_mm_lfa1 (lifnr TEXT PRIMARY KEY, name1 TEXT, ort01 TEXT);
CREATE TABLE sap_mm_ekko (ebeln TEXT PRIMARY KEY, lifnr TEXT, bedat TEXT, waerk TEXT);
CREATE TABLE sap_mm_ekpo (ebeln TEXT, ebelp TEXT, matnr TEXT, menge REAL, netpr REAL, werks TEXT);
CREATE TABLE sap_pp_afko (aufnr TEXT PRIMARY KEY, gamng REAL, gstrp TEXT, gltrp TEXT, gruzi TEXT, plnbez TEXT, heat_id TEXT, werks TEXT, status_text TEXT);
CREATE TABLE sap_pp_afru (rueck TEXT, aufnr TEXT, lmnga REAL, xmnga REAL, budat TEXT);
CREATE TABLE sap_sd_kna1 (kunnr TEXT PRIMARY KEY, name1 TEXT, ort01 TEXT);
CREATE TABLE sap_sd_vbak (vbeln TEXT PRIMARY KEY, erdat TEXT, kunnr TEXT, netwr REAL, waerk TEXT);
CREATE TABLE sap_sd_vbap (vbeln TEXT, posnr TEXT, matnr TEXT, kwmeng REAL, netwr REAL, werks TEXT);
CREATE TABLE sap_sd_likp (vbeln TEXT PRIMARY KEY, erdat TEXT, wadat_ist TEXT, kunnr TEXT);
CREATE TABLE sap_sd_lips (vbeln TEXT, matnr TEXT, lfimg REAL, charg TEXT, vgbel TEXT, werks TEXT);
CREATE TABLE sap_qm_qals (prueflos TEXT PRIMARY KEY, matnr TEXT, werk TEXT, heat_id TEXT, stat TEXT, erdat TEXT);
CREATE TABLE sap_qm_qave (prueflos TEXT, vdatum TEXT, vcode TEXT, vtext TEXT);
CREATE TABLE sap_pm_equi (equnr TEXT PRIMARY KEY, eqart TEXT, swerk TEXT, kostl TEXT, mes_equip_id TEXT);
CREATE TABLE sap_pm_eqkt (equnr TEXT, spras TEXT, eqktx TEXT);
CREATE TABLE sap_pm_aufk (aufnr TEXT PRIMARY KEY, gstrp TEXT, gltrp TEXT, equnr TEXT, ktext TEXT, priok TEXT, stat TEXT);
CREATE TABLE sap_co_csks (kostl TEXT PRIMARY KEY, ktext TEXT);
CREATE TABLE sap_co_cost (kostl TEXT, kstar TEXT, wrttp TEXT, h1 REAL);
"""


def _build() -> sqlite3.Connection:
    rnd = random.Random(42)
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    ins = lambda t, *v: db.execute(f"INSERT INTO {t} VALUES ({','.join('?' * len(v))})", v)
    base = datetime.now() - timedelta(days=90)
    d = lambda x: x.date().isoformat()
    for lid, nm, lt in [("LINE-EAF", "EAF Meltshop", "MELT"), ("LINE-CC", "Continuous Casting", "CAST"), ("LINE-HRM", "Hot Rolling", "HRM"),
                        ("LINE-CRM", "Cold Rolling", "CRM"), ("LINE-APL", "Annealing/Pickling", "APL"), ("LINE-FIN", "Finishing", "FINISH")]:
        ins("mes_production_line", lid, nm, "PLANT-1", lt, "ACTIVE")
    lm = {"EAF": "LINE-EAF", "AOD": "LINE-EAF", "LRF": "LINE-EAF", "CC": "LINE-CC", "HRM": "LINE-HRM", "CRM": "LINE-CRM", "PL": "LINE-APL", "FS": "LINE-FIN"}
    for eid, en, ft in EQUIPMENT:
        ins("mes_equipment_master", eid, en, ft, "PLANT-1", lm[ft], round(rnd.uniform(30, 150), 2), "ACTIVE", round(rnd.uniform(75, 95), 2))
    heats = []
    for i in range(200):
        hid = f"H-2025-{4000 + i:05d}"; heats.append(hid); g = rnd.choice(GRADES); t = base + timedelta(hours=i * 10 + rnd.randint(0, 5))
        ins("mes_heat_tracking", hid, rnd.choice(["EAF-01", "EAF-02"]), t.isoformat(" ", "minutes"), (t + timedelta(hours=rnd.randint(2, 5))).isoformat(" ", "minutes"),
            round(rnd.uniform(120, 160), 2), g, g, f"OP-{rnd.randint(1, 20):03d}", rnd.choice("ABC"), "EAF-AOD-LRF-CC")
    for mid, desc, mt in MATERIALS:
        ins("sap_mm_mara", mid, mt, "STEEL", "TON"); ins("sap_mm_makt", mid, "EN", desc)
        for p in PLANTS:
            sf, st, pr = round(rnd.uniform(20, 150), 3), round(rnd.uniform(5, 200), 3), round(rnd.uniform(50000, 250000), 2)
            ins("sap_mm_marc", mid, p, sf, rnd.randint(5, 30)); ins("sap_mm_mard", mid, p, "0001", st, round(rnd.uniform(0, 20), 3), round(rnd.uniform(0, 10), 3))
            ins("sap_mm_mbew", mid, p, round(pr * .98, 2), round(pr * st, 2), st)
    for i, hid in enumerate(heats):
        au = f"PO-2025-{i + 1:05d}"; mat = rnd.choice(MATERIALS[:8]); pl = rnd.choice(PLANTS)
        s = base + timedelta(days=i // 3); f2 = s + timedelta(days=rnd.randint(2, 7))
        act = f2 + timedelta(days=rnd.randint(-2, 5)) if rnd.random() > .3 else None
        st = "REL" if not act else rnd.choice(["REL", "CNF", "TECO", "DLV"]); q = round(rnd.uniform(100, 180), 3)
        ins("sap_pp_afko", au, q, d(s), d(f2), d(act) if act else None, mat[0], hid, pl, st)
        if act and rnd.random() > .3:
            y = round(q * rnd.uniform(.85, .99), 3); ins("sap_pp_afru", f"RU-{i + 1:06d}", au, y, round(q - y, 3), d(act))
    for c in CUSTOMERS: ins("sap_sd_kna1", *c)
    for i in range(60):
        vb = str(5000000 + i); cu = rnd.choice(CUSTOMERS); mat = rnd.choice(MATERIALS[:8]); od = base + timedelta(days=rnd.randint(0, 80))
        qt = round(rnd.uniform(10, 50), 3); pr = round(qt * rnd.uniform(55000, 85000), 2)
        ins("sap_sd_vbak", vb, d(od), cu[0], pr, "INR"); ins("sap_sd_vbap", vb, "000010", mat[0], qt, pr, rnd.choice(PLANTS))
        if rnd.random() > .2:
            dn = str(8000000 + i); gi = od + timedelta(days=rnd.randint(5, 20))
            ins("sap_sd_likp", dn, d(od), d(gi), cu[0]); ins("sap_sd_lips", dn, mat[0], qt, rnd.choice(heats), vb, rnd.choice(PLANTS))
    for i, hid in enumerate(heats):
        lot = f"QM-{i + 1:06d}"; dc = rnd.choice("AAAAR"); t = base + timedelta(days=i // 3, hours=rnd.randint(0, 12))
        ins("sap_qm_qals", lot, rnd.choice(MATERIALS[:8])[0], rnd.choice(PLANTS), hid, "CLOSE", d(t)); ins("sap_qm_qave", lot, d(t), dc, "Accepted" if dc == "A" else "Rejected")
    for eid, en, ft in EQUIPMENT:
        seq = f"EQ-{eid}"; ins("sap_pm_equi", seq, ft, "PLANT-1", "CC-MAINT", eid); ins("sap_pm_eqkt", seq, "EN", en)
        for j in range(rnd.randint(1, 3)):
            sd = base + timedelta(days=rnd.randint(0, 60))
            ins("sap_pm_aufk", f"MO-{eid}-{j + 1:02d}", d(sd), d(sd + timedelta(days=rnd.randint(1, 14))), seq, f"PM on {en}", rnd.choice("12233"), rnd.choice(["CRTD", "REL", "REL", "TECO"]))
        for j in range(rnd.randint(2, 6)):
            sd = base + timedelta(days=rnd.randint(0, 85), hours=rnd.randint(0, 23)); dur = rnd.randint(15, 480)
            ins("mes_downtime_log", eid, sd.isoformat(" ", "minutes"), (sd + timedelta(minutes=dur)).isoformat(" ", "minutes"), rnd.choice(["Mechanical", "Electrical", "Process", "Planned"]),
                rnd.choice(["Bearing failure", "Motor trip", "Roll change", "Planned PM", "Sensor fault"]), round(rnd.uniform(5, 50), 1), rnd.choice("ABC"))
    for c in COST_CENTERS:
        ins("sap_co_csks", *c)
        for ce in COST_ELEMENTS:
            actual = sum(rnd.uniform(500000, 5000000) for _ in range(6)); ins("sap_co_cost", c[0], ce, "04", round(actual, 2)); ins("sap_co_cost", c[0], ce, "01", round(actual * rnd.uniform(.9, 1.1), 2))
    for v in VENDORS: ins("sap_mm_lfa1", *v)
    for i in range(40):
        po = f"PO-{4500000 + i}"; ins("sap_mm_ekko", po, rnd.choice(VENDORS)[0], d(base + timedelta(days=rnd.randint(0, 80))), "INR")
        ins("sap_mm_ekpo", po, "00010", rnd.choice(MATERIALS)[0], round(rnd.uniform(10, 200), 3), round(rnd.uniform(40000, 200000), 2), rnd.choice(PLANTS))
    db.commit()
    return db


_db: sqlite3.Connection | None = None
_lock = threading.Lock()


def db() -> sqlite3.Connection:
    global _db
    with _lock:
        if _db is None:
            _db = _build()
    return _db


AGE = "CAST(julianday('now') - julianday({}) AS INTEGER)"

# ------------------------------------------------------------------ query patterns
T = [
    dict(name="Production orders behind schedule", kw=["production order", "behind schedule", "open order", "running late", "late order"], dom=["Production Planning", "Materials Management"], intent="COMPARISON", conf=.94,
         sql=f"""SELECT a.aufnr AS order_number, m.maktx AS material, a.gstrp AS planned_start, a.gltrp AS planned_finish, a.werks AS plant, a.status_text AS status,
                 CASE WHEN a.gruzi IS NULL AND a.gltrp < date('now') THEN {AGE.format('a.gltrp')} ELSE 0 END AS days_overdue
                 FROM sap_pp_afko a LEFT JOIN sap_mm_makt m ON a.plnbez = m.matnr AND m.spras = 'EN'
                 WHERE a.status_text NOT IN ('TECO', 'DLV') ORDER BY days_overdue DESC LIMIT 20"""),
    dict(name="Raw materials below safety stock", kw=["raw material", "below safety", "safety stock", "reorder", "shortage"], dom=["Materials Management"], intent="COMPARISON", conf=.91,
         sql="""SELECT m.matnr AS material, mk.maktx AS description, d.werks AS plant, d.labst AS unrestricted_stock, c.eisbe AS safety_stock,
                ROUND(d.labst - c.eisbe, 1) AS shortfall, ROUND(b.verpr) AS moving_avg_price
                FROM sap_mm_mara m JOIN sap_mm_marc c ON m.matnr = c.matnr JOIN sap_mm_mard d ON m.matnr = d.matnr AND c.werks = d.werks
                LEFT JOIN sap_mm_makt mk ON m.matnr = mk.matnr LEFT JOIN sap_mm_mbew b ON m.matnr = b.matnr AND d.werks = b.bwkey
                WHERE m.mtart = 'ROH' AND d.labst < c.eisbe ORDER BY shortfall ASC LIMIT 15"""),
    dict(name="Top customers by order value", kw=["top customer", "customer order", "order value", "customer revenue", "best customer"], dom=["Sales & Distribution"], intent="AGGREGATION", conf=.93,
         sql="""SELECT k.kunnr AS customer, k.name1 AS customer_name, k.ort01 AS city, COUNT(DISTINCT v.vbeln) AS orders, ROUND(SUM(v.netwr)) AS order_value_inr
                FROM sap_sd_vbak v JOIN sap_sd_kna1 k ON v.kunnr = k.kunnr GROUP BY k.kunnr ORDER BY order_value_inr DESC LIMIT 10"""),
    dict(name="Open maintenance orders by priority", kw=["maintenance order", "priority", "overdue maintenance", "equipment maintenance", "pm order"], dom=["Plant Maintenance"], intent="LOOKUP", conf=.93,
         sql=f"""SELECT a.aufnr AS order_number, a.ktext AS description, a.priok AS priority, a.gstrp AS planned_start, a.gltrp AS planned_finish, a.stat AS status,
                 ek.eqktx AS equipment, {AGE.format('a.gltrp')} AS days_since_due
                 FROM sap_pm_aufk a LEFT JOIN sap_pm_eqkt ek ON a.equnr = ek.equnr WHERE a.stat <> 'TECO' ORDER BY a.priok, days_since_due DESC LIMIT 15"""),
    dict(name="Supplier spend", kw=["vendor", "supplier", "spend", "purchase order", "procurement"], dom=["Materials Management"], intent="AGGREGATION", conf=.90,
         sql="""SELECT l.lifnr AS supplier, l.name1 AS supplier_name, COUNT(DISTINCT h.ebeln) AS purchase_orders, ROUND(SUM(p.netpr * p.menge)) AS spend_inr, COUNT(DISTINCT p.matnr) AS materials
                FROM sap_mm_ekko h JOIN sap_mm_ekpo p ON h.ebeln = p.ebeln JOIN sap_mm_lfa1 l ON h.lifnr = l.lifnr GROUP BY l.lifnr ORDER BY spend_inr DESC LIMIT 10"""),
    dict(name="Actual vs planned cost by cost centre", kw=["actual vs planned", "cost center", "cost centre", "budget", "variance"], dom=["Cost Controlling"], intent="COMPARISON", conf=.89,
         sql="""SELECT c.ktext AS cost_centre, c.kostl AS code,
                ROUND(SUM(CASE WHEN x.wrttp = '04' THEN x.h1 END)) AS actual_h1_inr, ROUND(SUM(CASE WHEN x.wrttp = '01' THEN x.h1 END)) AS planned_h1_inr,
                ROUND(SUM(CASE WHEN x.wrttp = '04' THEN x.h1 ELSE -x.h1 END)) AS variance_inr
                FROM sap_co_csks c JOIN sap_co_cost x ON x.kostl = c.kostl GROUP BY c.kostl ORDER BY variance_inr DESC LIMIT 10"""),
    dict(name="Yield vs scrap by production order", kw=["yield", "scrap", "confirmation", "scrap ratio", "wastage"], dom=["Production Planning"], intent="AGGREGATION", conf=.91,
         sql="""SELECT a.aufnr AS order_number, a.plnbez AS material, a.werks AS plant, SUM(r.lmnga) AS yield_t, SUM(r.xmnga) AS scrap_t,
                ROUND(SUM(r.xmnga) * 100.0 / (SUM(r.lmnga) + SUM(r.xmnga)), 2) AS scrap_pct
                FROM sap_pp_afko a JOIN sap_pp_afru r ON a.aufnr = r.aufnr GROUP BY a.aufnr ORDER BY scrap_pct DESC LIMIT 15"""),
    dict(name="Grade 304 heats linked to SAP orders", kw=["cost per ton", "heat cost", "grade 304", "304", "per heat"], dom=["Production Planning", "MES", "Cost Controlling"], intent="AGGREGATION", conf=.92,
         sql="""SELECT h.heat_id, h.steel_grade_actual AS grade, h.tap_weight_tons, a.aufnr AS sap_order, a.gamng AS planned_qty_t, a.status_text AS order_status, a.werks AS plant
                FROM mes_heat_tracking h JOIN sap_pp_afko a ON h.heat_id = a.heat_id WHERE h.steel_grade_actual LIKE '304%' ORDER BY h.tap_time DESC LIMIT 15"""),
    dict(name="Inspection lots with heat data", kw=["quality inspection", "failed inspection", "rejected", "reject", "inspection lot", "quality"], dom=["Quality Management", "MES"], intent="LOOKUP", conf=.93,
         sql="""SELECT q.prueflos AS inspection_lot, q.heat_id, q.matnr AS material, q.werk AS plant, d.vtext AS decision, d.vdatum AS decision_date,
                h.steel_grade_actual AS mes_grade, h.tap_weight_tons AS mes_tap_weight
                FROM sap_qm_qals q LEFT JOIN sap_qm_qave d ON q.prueflos = d.prueflos LEFT JOIN mes_heat_tracking h ON q.heat_id = h.heat_id
                ORDER BY (d.vcode = 'R') DESC, d.vdatum DESC LIMIT 20"""),
    dict(name="Equipment with open maintenance and last downtime", kw=["downtime", "equipment downtime", "breakdown", "sap pm mes", "equipment overdue"], dom=["Plant Maintenance", "MES"], intent="COMPARISON", conf=.91,
         sql="""SELECT ek.eqktx AS equipment, e.mes_equip_id AS mes_id, a.aufnr AS maintenance_order, a.priok AS priority, a.stat AS order_status,
                (SELECT dl.start_time FROM mes_downtime_log dl WHERE dl.equip_id = e.mes_equip_id ORDER BY dl.start_time DESC LIMIT 1) AS last_downtime,
                (SELECT dl.downtime_reason FROM mes_downtime_log dl WHERE dl.equip_id = e.mes_equip_id ORDER BY dl.start_time DESC LIMIT 1) AS reason,
                (SELECT ROUND(SUM(dl.impact_tons_lost)) FROM mes_downtime_log dl WHERE dl.equip_id = e.mes_equip_id) AS tons_lost_90d
                FROM sap_pm_equi e JOIN sap_pm_eqkt ek ON e.equnr = ek.equnr JOIN sap_pm_aufk a ON e.equnr = a.equnr
                WHERE a.stat <> 'TECO' ORDER BY a.priok, tons_lost_90d DESC LIMIT 15"""),
    dict(name="Trace sales orders back to the heat", kw=["trace", "traceability", "source heat", "order to heat", "which heat", "sales order"], dom=["Sales & Distribution", "Production Planning", "MES"], intent="TRACEABILITY", conf=.95,
         sql="""SELECT v.vbeln AS sales_order, k.name1 AS customer, vi.matnr AS material, vi.kwmeng AS qty_t, li.vbeln AS delivery, li.charg AS heat_batch,
                a.aufnr AS production_order, h.steel_grade_actual AS grade, h.tap_time
                FROM sap_sd_vbak v JOIN sap_sd_kna1 k ON v.kunnr = k.kunnr JOIN sap_sd_vbap vi ON v.vbeln = vi.vbeln
                JOIN sap_sd_lips li ON vi.vbeln = li.vgbel LEFT JOIN sap_pp_afko a ON li.charg = a.heat_id LEFT JOIN mes_heat_tracking h ON li.charg = h.heat_id
                ORDER BY v.erdat DESC LIMIT 10"""),
    dict(name="Rejection rate by customer", kw=["rejection rate", "customer quality", "rejection by customer", "quality rate", "complaint"], dom=["Quality Management", "Sales & Distribution"], intent="AGGREGATION", conf=.90,
         sql="""SELECT k.name1 AS customer, COUNT(DISTINCT q.prueflos) AS lots, COUNT(DISTINCT CASE WHEN d.vcode = 'R' THEN q.prueflos END) AS rejected,
                ROUND(COUNT(DISTINCT CASE WHEN d.vcode = 'R' THEN q.prueflos END) * 100.0 / COUNT(DISTINCT q.prueflos), 1) AS rejection_pct
                FROM sap_qm_qals q JOIN sap_qm_qave d ON q.prueflos = d.prueflos JOIN sap_sd_lips li ON q.heat_id = li.charg
                JOIN sap_sd_vbak v ON li.vgbel = v.vbeln JOIN sap_sd_kna1 k ON v.kunnr = k.kunnr GROUP BY k.kunnr ORDER BY rejection_pct DESC LIMIT 10"""),
    dict(name="Inventory by value", kw=["inventory", "stock", "warehouse", "storage"], dom=["Materials Management"], intent="LOOKUP", conf=.92,
         sql="""SELECT m.matnr AS material, mk.maktx AS description, d.werks AS plant, d.labst AS unrestricted, d.insme AS in_inspection, d.speme AS blocked, ROUND(b.salk3) AS stock_value_inr
                FROM sap_mm_mara m JOIN sap_mm_mard d ON m.matnr = d.matnr LEFT JOIN sap_mm_makt mk ON m.matnr = mk.matnr LEFT JOIN sap_mm_mbew b ON m.matnr = b.matnr AND d.werks = b.bwkey
                ORDER BY b.salk3 DESC LIMIT 20"""),
    dict(name="Planned vs actual finish, with MES heat", kw=["schedule", "planned vs actual", "order delay", "finish date", "delay"], dom=["Production Planning", "MES"], intent="COMPARISON", conf=.92,
         sql="""SELECT a.aufnr AS order_number, a.plnbez AS material, a.werks AS plant, a.gltrp AS planned_finish, a.gruzi AS actual_finish, h.heat_id, h.steel_grade_actual AS grade,
                CAST(julianday(a.gruzi) - julianday(a.gltrp) AS INTEGER) AS delay_days
                FROM sap_pp_afko a LEFT JOIN mes_heat_tracking h ON a.heat_id = h.heat_id WHERE a.gruzi IS NOT NULL ORDER BY delay_days DESC LIMIT 15"""),
]
SAMPLES = ["Which production orders are behind schedule?", "Which raw materials are below safety stock?", "Trace our latest sales orders back to the heat",
           "What is the rejection rate by customer?", "Actual vs planned cost by cost centre", "Which equipment has open maintenance and recent downtime?"]
MODULES = {"Production Planning": "PP", "Materials Management": "MM", "Quality Management": "QM", "Sales & Distribution": "SD", "Plant Maintenance": "PM", "Cost Controlling": "CO", "MES": "MES"}


def match(q: str) -> int | None:
    q = q.lower(); best, score = None, 0
    for i, t in enumerate(T):
        s = sum(len(k) for k in t["kw"] if k in q)
        if s > score: best, score = i, s
    return best


def run(i: int) -> tuple[list[str], list[list]]:
    cur = db().execute(T[i]["sql"])
    cols = [c[0] for c in cur.description]
    return cols, [list(r) for r in cur.fetchall()]


# ------------------------------------------------------------------ Claude (optional)
def _model() -> str:
    return os.environ.get("NUCLEUS_MODEL") or os.environ.get("ANTHROPIC_MODEL") or "claude-sonnet-5-5"


async def _claude(system: str, user: str, max_tokens: int) -> str | None:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.post("https://api.anthropic.com/v1/messages", headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                             json={"model": _model(), "max_tokens": max_tokens, "system": system, "messages": [{"role": "user", "content": user}]})
        if r.status_code != 200:
            return None
        return "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text").strip() or None
    except Exception:
        return None


PICK = """You choose the query pattern for a plain-English question about a stainless-steel plant's SAP (PP, MM, QM, SD, PM, CO) and MES data.
Patterns (id: name [domains]):
{patterns}
Reply with JSON only: {{"id": <number or null>, "why": "<one short sentence>"}}. Use null when no pattern answers the question."""
WRITE = """You answer a plant manager's question from SAP and MES query results for an example stainless-steel plant (simulated data).
Say it is the steel plant's data where natural. Lead with the direct answer in one or two sentences, then call out the key numbers, outliers and what to look at next. 3 to 5 sentences, plain text, no markdown tables.
Use only the rows given. Quote IDs (order, heat, lot, customer) from the rows. Amounts are INR; write ₹ with Indian digit grouping. Never invent data."""


async def pick(q: str) -> tuple[int | None, str, bool]:
    pats = "\n".join(f"{i}: {t['name']} [{', '.join(t['dom'])}]" for i, t in enumerate(T))
    out = await _claude(PICK.format(patterns=pats), q, 150)
    if out:
        m = re.search(r"\{.*\}", out, re.S)
        try:
            j = json.loads(m.group(0)) if m else {}
            i = j.get("id")
            if i is None or (isinstance(i, int) and 0 <= i < len(T)):
                return i, str(j.get("why", ""))[:200], True
        except (ValueError, AttributeError):
            pass
    i = match(q)
    return i, "Matched on keywords.", False


def plain(t: dict, cols: list[str], rows: list[list]) -> str:
    if not rows:
        return f"No rows matched for “{t['name']}”."
    first = ", ".join(f"{c.replace('_', ' ')} {v}" for c, v in list(zip(cols, rows[0]))[:4])
    return f"Steel plant · {t['name']}: {len(rows)} rows from {', '.join(t['dom'])}. Top row: {first}."


class Ask(BaseModel):
    q: str = Field(min_length=2, max_length=400)


@router.get("/api/sapchat")
def samples():
    return {"samples": SAMPLES, "patterns": [t["name"] for t in T], "modules": sorted(set(MODULES[d] for t in T for d in t["dom"]))}


@router.post("/api/sapchat")
async def ask(body: Ask, request: Request):
    who = request.client.host if request.client else "?"
    if not _allow(who):
        raise HTTPException(429, "Too many questions. Try again in a while.")
    t0 = time.perf_counter()
    i, why, ai1 = await pick(body.q)
    t1 = time.perf_counter()
    if i is None:
        return {"answer": "That question is outside this steel plant demo's SAP data. Try production orders, stock, quality lots, customers, suppliers, costs or maintenance.",
                "samples": SAMPLES, "columns": [], "rows": [], "trace": []}
    t = T[i]
    cols, rows = run(i)
    t2 = time.perf_counter()
    preview = "\n".join([" | ".join(cols)] + [" | ".join(str(v) for v in r) for r in rows[:15]])
    answer = await _claude(WRITE, f"Question: {body.q}\nPattern: {t['name']}\nDomains: {', '.join(t['dom'])}\nRows ({len(rows)}):\n{preview}", 400)
    ai2 = answer is not None
    answer = answer or plain(t, cols, rows)
    t3 = time.perf_counter()
    ms = lambda a, b: round((b - a) * 1000)
    mods = [MODULES[d] for d in t["dom"]]
    trace = [
        {"step": "Understood the question", "detail": f"{t['intent'].title()} question" + (" · read by Claude" if ai1 else " · keyword match"), "ms": ms(t0, t1)},
        {"step": "Mapped to business terms", "detail": ", ".join(t["dom"]), "ms": 0},
        {"step": "Chose a query pattern", "detail": f"{t['name']} · confidence {t['conf']:.2f}", "ms": 0},
        {"step": "Read SAP and MES", "detail": f"{' + '.join(mods)} · {len(rows)} rows", "ms": ms(t1, t2)},
        {"step": "Joined across systems", "detail": "heat ID links SAP orders, lots and deliveries to MES" if "MES" in mods else "within SAP", "ms": 0},
        {"step": "Wrote the answer", "detail": "Claude, from the rows only" if ai2 else "plain summary (no AI key)", "ms": ms(t2, t3)},
        {"step": "Kept the evidence", "detail": "table below is the source of every number", "ms": 0},
    ]
    return {"answer": answer, "pattern": t["name"], "why": why, "modules": mods, "columns": cols, "rows": rows[:20], "row_count": len(rows), "trace": trace}
