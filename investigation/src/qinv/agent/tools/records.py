"""Typed, read-only tools. Each returns rows plus the record ids it read, so findings can cite them.

They run fixed, reviewed SQL over the canonical staging tables that the SAP pack and plant config
fill. Open questions go through query_records (ontology / SPARQL path) instead.
"""
from __future__ import annotations

from ...query.sandbox import Staging


def resolve_case(db: Staging, complaint_id: str) -> dict:
    rows = db.run(f"select * from complaints where complaint_id = '{_q(complaint_id)}'")
    if not rows:
        raise KeyError(complaint_id)
    return rows[0]


def trace_genealogy(db: Staging, batch_id: str, direction: str = "backward", depth: int = 6) -> list[dict]:
    """backward: the inputs a batch was made from; forward: what a batch went into."""
    a, b = ("child_batch", "parent_batch") if direction == "backward" else ("parent_batch", "child_batch")
    sql = f"""
    with recursive walk(batch_id, level, via_order, source_record) as (
      select {b}, 1, via_order, source_record from batch_edges where {a} = '{_q(batch_id)}'
      union all
      select e.{b}, w.level + 1, e.via_order, e.source_record
      from batch_edges e join walk w on e.{a} = w.batch_id where w.level < {int(depth)}
    ) select * from walk"""
    return db.run(sql)


def get_process_window(db: Staging, batch_id: str) -> list[dict]:
    """Each station the batch passed, with any signal outside its limit during that step."""
    return db.run(f"""
      select p.station, p.machine_id, p.start_ts, p.end_ts, p.source_record as step_record,
             s.signal, s.value, s.limit_lo, s.limit_hi, s.ts, s.source_record as signal_record
      from process_steps p
      left join process_signals s
        on s.machine_id = p.machine_id and s.ts between p.start_ts and p.end_ts
       and (s.value < s.limit_lo or s.value > s.limit_hi)
      where p.batch_id = '{_q(batch_id)}' order by p.start_ts""")


def compare_lots(db: Staging, station: str, failing: list[str]) -> dict:
    """Share of failing vs other lots with a limit breach at one station."""
    ids = ",".join(f"'{_q(b)}'" for b in failing) or "''"
    rows = db.run(f"""
      with breach as (
        select distinct p.batch_id from process_steps p join process_signals s
          on s.machine_id = p.machine_id and s.ts between p.start_ts and p.end_ts
         and (s.value < s.limit_lo or s.value > s.limit_hi)
        where p.station = '{_q(station)}')
      select (p.batch_id in ({ids})) as failing, count(distinct p.batch_id) as lots,
             count(distinct b.batch_id) as breached
      from process_steps p left join breach b on b.batch_id = p.batch_id
      where p.station = '{_q(station)}' group by 1""")
    out = {"failing": {"lots": 0, "breached": 0}, "control": {"lots": 0, "breached": 0}}
    for r in rows:
        out["failing" if r["failing"] else "control"] = {"lots": r["lots"], "breached": r["breached"]}
    return out


def compute_scope(db: Staging, station: str) -> list[dict]:
    """Every lot that shares the confirmed condition, and where it is now."""
    return db.run(f"""
      select distinct p.batch_id, sh.customer_id, sh.delivery_id,
             case when sh.delivery_id is null then 'in plant' else 'shipped' end as status
      from process_steps p join process_signals s
        on s.machine_id = p.machine_id and s.ts between p.start_ts and p.end_ts
       and (s.value < s.limit_lo or s.value > s.limit_hi)
      left join shipments sh on sh.batch_id = p.batch_id
      where p.station = '{_q(station)}' order by p.batch_id""")


def find_similar_cases(db: Staging, symptom: str) -> list[dict]:
    word = _q(symptom.split()[0].lower()) if symptom else ""
    return db.run(f"select * from closed_cases where lower(symptom) like '%{word}%'")


def fetch_field(db: Staging, record_type: str, record_id: str, field: str):
    """Used by the evidence checker: re-reads one field of one source record."""
    rows = db.run(f"select {field} from {record_type} where source_record = '{_q(record_id)}'")
    if not rows:
        raise KeyError(record_id)
    return rows[0][field]


def _q(s: str) -> str:
    return str(s).replace("'", "''")


def incoming_decisions(db: Staging, batches: list[str]) -> list[dict]:
    """Goods-receipt inspection decisions (QALS/QAVE) for input batches."""
    ids = ",".join(f"'{_q(b)}'" for b in batches) or "''"
    return db.run(f"select * from incoming_inspections where batch_id in ({ids})")


def compute_scope_material(db: Staging, parent_batch: str) -> list[dict]:
    """Every lot made from one input batch, and where it is now."""
    return db.run(f"""
      select e.child_batch as batch_id, sh.customer_id, sh.delivery_id,
             case when sh.delivery_id is null then 'in plant' else 'shipped' end as status
      from batch_edges e left join shipments sh on sh.batch_id = e.child_batch
      where e.parent_batch = '{_q(parent_batch)}' order by 1""")
