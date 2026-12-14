"""Raw SAP-shaped tables + Ignition history -> the canonical staging tables the agent reads.

Driven by the plant config (work centres, notification types, decision codes, tag map), not by
plant-specific code. Every canonical row keeps a source_record pointing back to its SAP or Ignition record.
"""
from __future__ import annotations

import duckdb

PLANT_CONFIG = {
    "complaint_types": ["Q1"],
    "work_centres": {"HEAD01": ("heading", "HDR-1"), "HT01": ("furnace", "FUR-1"), "PLAT01": ("plating", "PLT-1"),
                     "BAKE01": ("oven", "OVN-1"), "FINS01": ("inspect", "INS-1")},
    "deviation_codes": {"A2": "Accepted with deviation: surface seams on coil", "R": "Rejected"},
    "tags": {"[default]Fasteners/Oven01": ("OVN-1", {"Temp_C": (190, 210)}),
             "[default]Fasteners/Furnace01": ("FUR-1", {"Temp_C": (860, 900)}),
             "[default]Fasteners/Plating01": ("PLT-1", {"BathTemp_C": (50, 60)})},
}


def build_staging(con: duckdb.DuckDBPyConnection, cfg: dict = PLANT_CONFIG) -> None:
    x = con.execute
    types = ",".join(f"'{t}'" for t in cfg["complaint_types"])
    x(f"""create table complaints as
        select QMNUM as complaint_id, CHARG as batch_id, KUNUM as customer_id, QMTXT as symptom,
               ERDAT as created_on, 'QMEL:' || QMNUM as source_record
        from QMEL where QMART in ({types}) and QMSTAT = 'OPEN'""")
    x("""create table closed_cases as
        select q.QMNUM as case_id, q.QMTXT as symptom, r.URCOD as cause_code, r.URTXT as cause_text,
               'QMUR:' || r.QMNUM || '/' || r.URNUM as source_record
        from QMEL q join QMUR r using (QMNUM) where q.QMSTAT = 'CLOSED'""")
    wc = " union all ".join(f"select '{k}' as ARBPL, '{s}' as station, '{m}' as machine_id"
                            for k, (s, m) in cfg["work_centres"].items())
    x(f"""create table process_steps as
        select p.CHARG as batch_id, w.station, w.machine_id,
               (r.ISDD + r.ISDZ) as start_ts, (r.IEDD + r.IEDZ) as end_ts, 'AFRU:' || r.RUECK as source_record
        from AFRU r join AFPO p using (AUFNR) join ({wc}) w using (ARBPL)""")
    x("""create table batch_edges as
        select m.CHARG as parent_batch, p.CHARG as child_batch, m.AUFNR as via_order,
               'MSEG:' || m.MBLNR || '/' || m.ZEILE as source_record
        from MSEG m join AFPO p on p.AUFNR = m.AUFNR where m.BWART = '261'""")
    x("""create table shipments as
        select l.CHARG as batch_id, l.VBELN as delivery_id, k.KUNNR as customer_id,
               'LIPS:' || l.VBELN || '/' || l.POSNR as source_record
        from LIPS l join LIKP k using (VBELN)""")
    dev = " union all ".join(f"select '{c}' as VCODE, '{t}' as meaning" for c, t in cfg["deviation_codes"].items())
    x(f"""create table incoming_inspections as
        select q.CHARG as batch_id, v.VCODE as decision, d.meaning, (d.meaning is not null) as deviation,
               'QAVE:' || v.PRUEFLOS as source_record
        from QALS q join QAVE v using (PRUEFLOS) left join ({dev}) d using (VCODE)""")
    tag = " union all ".join(f"select '{folder}' as folder, '{m}' as machine_id, '{sig}' as signal, {lo} as limit_lo, {hi} as limit_hi"
                             for folder, (m, sigs) in cfg["tags"].items() for sig, (lo, hi) in sigs.items())
    x(f"""create table process_signals as
        select t.machine_id, h.t_stamp as ts, t.signal, h.floatvalue as value, t.limit_lo, t.limit_hi,
               'ignition:' || h.tagpath || '@' || strftime(h.t_stamp, '%Y-%m-%dT%H:%M') as source_record
        from ignition_history h join ({tag}) t on h.tagpath = t.folder || '/' || t.signal""")


def demo_staging():
    from ..query.sandbox import Staging
    from .plant import build_raw
    db = Staging()
    build_raw(db.con)
    build_staging(db.con)
    return db
