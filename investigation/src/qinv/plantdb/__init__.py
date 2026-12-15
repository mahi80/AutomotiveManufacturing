"""The demo plant database: one schema per plant with SAP-, Ignition-, MES-, lab- and OEE-shaped tables.

PLANT_DB_URL points at PostgreSQL (for example the external URL of a Render database). Without it, the same
tables are built in a local SQLite file, so the demo works before a database is connected. Seed data comes from
the twin's simulators (twin/sim, python -m sim.plantdb), so the database and the 3D twin agree.

Plant data is only ever read inside read-only transactions. The app keeps its own small schema (qi_app) for
the station connections people save and for mock ServiceNow records.
"""
from __future__ import annotations

import gzip
import json
import logging
import os
import re
import threading
import time
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine

log = logging.getLogger("qinv.plantdb")
PLANTS = ["steel", "car", "tractor", "backhoe", "moulding", "fasteners", "tablets"]
SEED_DIR = Path(__file__).resolve().parent / "seed"
SEED_VERSION = "2026-12-15.4"
TS_COLS = {"ts", "budat", "erdat", "wadat", "gstrp", "shift_start", "active_ts", "clear_ts", "start_ts", "created_at"}
SAFE = re.compile(r"^[a-z_][a-z0-9_]*$")

_engine: Engine | None = None
_state = {"ready": False, "error": None, "backend": None, "seeded": None}
_lock = threading.Lock()


def schema(plant: str) -> str:
    assert plant in PLANTS
    return f"qi_{plant}"


def engine() -> Engine:
    global _engine
    if _engine is not None:
        return _engine
    url = os.environ.get("PLANT_DB_URL", "").strip()
    if url:
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://"):]
        _engine = create_engine(url, pool_pre_ping=True, pool_size=3, max_overflow=2, pool_recycle=300)
        _state["backend"] = "postgresql"
    else:
        folder = Path(os.environ.get("PLANT_DB_DIR", "/tmp/qi_plantdb"))
        folder.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(f"sqlite:///{folder / 'main.db'}", connect_args={"check_same_thread": False})

        @event.listens_for(_engine, "connect")
        def _attach(dbapi, _):  # one attached file per schema, so qi_steel.sap_afru works in both databases
            for s in [*(f"qi_{p}" for p in PLANTS), "qi_app"]:
                dbapi.execute(f"ATTACH DATABASE '{folder / (s + '.db')}' AS {s}")
        _state["backend"] = "sqlite (demo fallback)"
    return _engine


def pg() -> bool:
    return engine().dialect.name == "postgresql"


NUM_COLS = {"lo", "hi", "value"}


def _coltype(col: str, values: list) -> str:
    if col in NUM_COLS:
        return "DOUBLE PRECISION" if pg() else "REAL"
    if col in TS_COLS:
        return "TIMESTAMP" if pg() else "TEXT"
    vs = [v for v in values if v is not None]
    if vs and all(isinstance(v, bool) for v in vs):
        return "BOOLEAN"
    if vs and all(isinstance(v, int) and not isinstance(v, bool) for v in vs):
        return "BIGINT" if pg() else "INTEGER"
    if vs and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vs):
        return "DOUBLE PRECISION" if pg() else "REAL"
    return "TEXT"


def _seed_plant(conn, plant: str, data: dict[str, list[dict]]) -> None:
    s = schema(plant)
    if pg():
        conn.execute(text(f"DROP SCHEMA IF EXISTS {s} CASCADE"))
        conn.execute(text(f"CREATE SCHEMA {s}"))
    else:
        for (name,) in conn.execute(text(f"SELECT name FROM {s}.sqlite_master WHERE type='table'")).all():
            conn.execute(text(f"DROP TABLE IF EXISTS {s}.{name}"))
    for table, rows in data.items():
        assert SAFE.match(table)
        cols: list[str] = []
        for r in rows:
            for c in r:
                if c not in cols:
                    cols.append(c)
        if not cols:
            continue
        ddl = ", ".join(f"{c} {_coltype(c, [r.get(c) for r in rows])}" for c in cols)
        conn.execute(text(f"CREATE TABLE {s}.{table} ({ddl})"))
        ins = text(f"INSERT INTO {s}.{table} ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)})")
        batch = []
        for r in rows:
            row = {c: r.get(c) for c in cols}
            if pg():
                for c in cols:
                    if c in TS_COLS and isinstance(row[c], str):
                        row[c] = datetime.fromisoformat(row[c])
            batch.append(row)
        for i in range(0, len(batch), 1000):
            conn.execute(ins, batch[i:i + 1000])
    conn.execute(text(f"CREATE TABLE {s}.qi_meta (version TEXT, seeded_at TEXT)"))
    conn.execute(text(f"INSERT INTO {s}.qi_meta VALUES (:v, :t)"), {"v": SEED_VERSION, "t": datetime.utcnow().isoformat(timespec="seconds")})


def _version(conn, plant: str) -> str | None:
    try:
        return conn.execute(text(f"SELECT version FROM {schema(plant)}.qi_meta")).scalar()
    except Exception:
        return None


def ensure() -> dict:
    """Create and seed any plant schema that is missing or out of date. Safe to call repeatedly."""
    with _lock:
        if _state["ready"]:
            return _state
        t0 = time.time()
        try:
            eng = engine()
            for plant in PLANTS:
                with eng.connect() as c:
                    current = _version(c, plant)
                if current == SEED_VERSION:
                    continue
                with gzip.open(SEED_DIR / f"{plant}.json.gz", "rt", encoding="utf-8") as f:
                    data = json.load(f)
                with eng.begin() as c:
                    _seed_plant(c, plant, data)
                log.info("seeded %s", plant)
            with eng.begin() as c:
                if pg():
                    c.execute(text("CREATE SCHEMA IF NOT EXISTS qi_app"))
                ts = "TIMESTAMP" if pg() else "TEXT"
                c.execute(text(f"CREATE TABLE IF NOT EXISTS qi_app.connections (plant TEXT, station TEXT, source_type TEXT, endpoint TEXT, items TEXT, created_by TEXT, created_at {ts})"))
                c.execute(text(f"CREATE TABLE IF NOT EXISTS qi_app.uploads (id TEXT, plant TEXT, kind TEXT, filename TEXT, mime TEXT, size INTEGER, sha256 TEXT, station TEXT, lot TEXT, uploaded_by TEXT, uploaded_at {ts}, status TEXT, summary TEXT, content TEXT)"))
                c.execute(text(f"CREATE TABLE IF NOT EXISTS qi_app.audit_log (plant TEXT, standard TEXT, generated_by TEXT, generated_at {ts}, manifest_sha256 TEXT)"))
                c.execute(text(f"CREATE TABLE IF NOT EXISTS qi_app.sn_records (number TEXT, kind TEXT, plant TEXT, short_description TEXT, description TEXT, lot TEXT, station TEXT, created_by TEXT, created_at {ts}, mode TEXT)"))
            _state.update(ready=True, error=None, seeded=round(time.time() - t0, 1))
        except Exception as e:  # keep the site up; the panel shows the error
            log.exception("plant database not ready")
            _state.update(ready=False, error=f"{type(e).__name__}: {str(e)[:200]}")
        return _state


def start_background() -> None:
    threading.Thread(target=ensure, daemon=True).start()


def read(sql: str, params: dict | None = None, limit: int = 500) -> tuple[list[str], list[dict]]:
    """Run a SELECT inside a read-only transaction and return columns and rows."""
    if not re.match(r"^\s*(select|with)\b", sql, re.I) or ";" in sql.strip().rstrip(";"):
        raise ValueError("only single SELECT statements are allowed")
    eng = engine()
    with eng.connect() as c:
        if pg():
            c.execute(text("SET TRANSACTION READ ONLY"))
        res = c.execute(text(sql), params or {})
        cols = list(res.keys())
        rows = [dict(zip(cols, [v.isoformat(sep=" ", timespec="minutes") if isinstance(v, datetime) else v for v in r])) for r in res.fetchmany(limit)]
        c.rollback()
    return cols, rows


def write(sql: str, params: dict) -> None:
    """Writes go only to the app's own schema."""
    assert re.search(r"\bqi_app\.", sql), "writes are only allowed in qi_app"
    with engine().begin() as c:
        c.execute(text(sql), params)


def status() -> dict:
    out = {"backend": _state["backend"] or ("postgresql" if os.environ.get("PLANT_DB_URL") else "sqlite (demo fallback)"),
           "ready": _state["ready"], "error": _state["error"], "seed_version": SEED_VERSION, "plants": {}}
    if not _state["ready"]:
        return out
    for p in PLANTS:
        tables = {}
        for t in ("sap_afpo", "sap_afru", "sap_mseg", "sap_likp", "sap_qmel", "ign_tags", "ign_history", "ign_alarms", "mes_passes", "lab_results", "oee_shift", "downtime"):
            try:
                tables[t] = read(f"SELECT COUNT(*) AS n FROM {schema(p)}.{t}")[1][0]["n"]
            except Exception:
                tables[t] = None
        out["plants"][p] = tables
    return out
