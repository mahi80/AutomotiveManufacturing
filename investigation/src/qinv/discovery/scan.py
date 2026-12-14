"""Discovery scan: profile a plant's extracts so we never need a client data model.

Finds fill rates, distinct values (notification types, code groups), Z fields, and how often the
standard joins actually hit. Output goes into plants/<plant>/config.yaml as a proposal for the
quality engineer to approve.
"""
from __future__ import annotations

from ..query.sandbox import Staging


def _rows(db: Staging, sql: str) -> list[dict]:
    """Discovery is our own reviewed code reading table metadata, so it uses the connection directly;
    agent-generated queries always go through Staging.run and the AST validator."""
    cur = db.con.execute(sql)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def profile_table(db: Staging, table: str, top: int = 10) -> dict:
    cols = [r["column_name"] for r in _rows(db, 
        f"select column_name from information_schema.columns where table_name = '{table}'")]
    n = _rows(db, f"select count(*) as n from {table}")[0]["n"]
    out = {"table": table, "rows": n, "columns": {}}
    for c in cols:
        stats = _rows(db, f'select count(distinct "{c}") as d, sum(case when "{c}" is null then 1 else 0 end) as nulls from {table}')[0]
        out["columns"][c] = {"distinct": stats["d"], "fill_rate": round(1 - (stats["nulls"] or 0) / n, 3) if n else 0,
                             "z_field": c.upper().startswith(("ZZ", "Z_", "YY"))}
        if stats["d"] and stats["d"] <= top:
            out["columns"][c]["values"] = [r[c] for r in _rows(db, f'select distinct "{c}" from {table}')]
    return out


def join_hit_rate(db: Staging, left: str, right: str, on: list[tuple[str, str]]) -> float:
    cond = " and ".join(f'l."{a}" = r."{b}"' for a, b in on)
    r = _rows(db, f"select count(*) as n, count(r.\"{on[0][1]}\") as hit from {left} l left join {right} r on {cond}")[0]
    return round(r["hit"] / r["n"], 3) if r["n"] else 0.0
