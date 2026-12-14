"""Read-only execution against the staging store, with a row limit and a timeout."""
from __future__ import annotations

import threading

import duckdb

from .validator import validate_sql


class Staging:
    """Staging store (DuckDB here; Postgres in a hosted pilot). Opened read-only for agents."""

    def __init__(self, path: str = ":memory:", con: duckdb.DuckDBPyConnection | None = None):
        self.con = con or duckdb.connect(path)

    def tables(self) -> set[str]:
        return {r[0] for r in self.con.execute("select table_name from information_schema.tables").fetchall()}

    def run(self, sql: str, max_rows: int = 5000, timeout_s: float = 20.0) -> list[dict]:
        safe = validate_sql(sql, self.tables(), max_rows=max_rows)
        timer = threading.Timer(timeout_s, self.con.interrupt)
        timer.start()
        try:
            cur = self.con.execute(safe)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]
        finally:
            timer.cancel()
