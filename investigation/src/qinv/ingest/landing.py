"""Land plant extracts untouched in staging, tagged with plant, source system and extract time.

Access order: plant-approved file exports first (Excel/CSV/SAP report output), read-only OData /
released CDS views later. Never direct HANA SQL: the HANA runtime licence and SAP Note 3255746
rule out third-party direct reads.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from ..query.sandbox import Staging


def land_file(db: Staging, path: str, table: str, plant_id: str, source_system: str = "SAP_EXPORT") -> int:
    p = Path(path)
    reader = {"csv": "read_csv_auto", "parquet": "read_parquet"}.get(p.suffix.lstrip(".").lower())
    if reader is None:
        raise ValueError(f"unsupported file type {p.suffix}; convert Excel to CSV at intake")
    ts = datetime.now(timezone.utc).isoformat()
    db.con.execute(f"""create or replace table raw_{table} as
        select *, '{plant_id}' as plant_id, '{source_system}' as source_system, '{ts}' as extract_ts
        from {reader}(?)""", [str(p)])
    return db.con.execute(f"select count(*) from raw_{table}").fetchone()[0]
