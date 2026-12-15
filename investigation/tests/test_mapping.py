"""Pulled rows become the plant's own records, and the live investigation then works on them; syncs repeat it."""
import os

from fastapi import FastAPI
from fastapi.testclient import TestClient

from qinv.plantdb import _tenant, ensure


def _client():
    from qinv.connectors.api import router as c_router
    from qinv.connectors.mapping import router as m_router
    from qinv.plantdb.builder import router as b_router
    from qinv.plantdb.investigate import router as i_router
    app = FastAPI()
    for r in (c_router, m_router, b_router, i_router):
        app.include_router(r)

    @app.middleware("http")
    async def ws(request, call_next):
        tok = _tenant.set("acme-map")
        try:
            return await call_next(request)
        finally:
            _tenant.reset(tok)
    return TestClient(app)


def test_parse_ts():
    from qinv.connectors.mapping import parse_ts
    assert parse_ts("/Date(1767600000000)/") == "2026-01-05T08:00:00"
    assert parse_ts("2026-01-05T22:40:00Z") == "2026-01-05T22:40:00"
    assert parse_ts("05.01.2026 22:40:00") == "2026-01-05T22:40:00"
    assert parse_ts("") is None


def test_real_records_drive_the_investigation(tmp_path):
    os.environ["ALLOW_PRIVATE_CONNECTORS"] = "1"
    assert ensure()["ready"]
    c = _client()
    t = c.get("/api/plant-templates/tractor").json()
    st = [{"from_id": s["id"], "name": s["name"], "shop": s["shop"], "kind": s["kind"]} for s in t["stations"]]
    pid = c.post("/api/plants", json={"name": "Real data line", "template": "tractor", "stations": st}).json()["id"]
    # the "plant's MES database": a complaint, passes, torque readings with no batch, one alarm
    import sqlite3
    db = tmp_path / "mes.db"
    con = sqlite3.connect(db)
    con.executescript("""
      CREATE TABLE complaints (number TEXT, batch TEXT, dealer TEXT, opened TEXT, short_description TEXT);
      INSERT INTO complaints VALUES ('QN-9001', 'R-1002', 'West dealers', '2026-01-10 09:00:00', 'Oil seep at the axle joint on two tractors');
      CREATE TABLE passes (batch TEXT, operation TEXT, time TEXT);
      INSERT INTO passes VALUES ('R-1001', 'Transmission to rear axle joint', '2026-01-08 20:00:00'), ('R-1002', 'Transmission to rear axle joint', '2026-01-08 23:00:00'),
                                ('R-1003', 'Transmission to rear axle joint', '2026-01-09 08:00:00');
      CREATE TABLE torque (tag TEXT, value REAL, time TEXT);
      INSERT INTO torque VALUES ('NR07/ActualTorque', 301, '2026-01-08 20:10:00'), ('NR07/ActualTorque', 262, '2026-01-08 23:10:00'), ('NR07/ActualTorque', 299, '2026-01-09 08:10:00');
    """)
    con.commit(); con.close()
    conn = c.post(f"/api/plant/{pid}/connectors", json={"type": "sql", "name": "MES db", "values": {"url": f"sqlite:///{db}"}}).json()["id"]
    ctx = c.get(f"/api/plant/{pid}/map-context").json()
    nr07 = next(x["tag_path"] for x in ctx["tags"] if x["tag_path"].endswith("NR07.ActualTorque"))

    def pull_apply(item, target, extra=None):
        pulled = c.post(f"/api/plant/{pid}/connectors/{conn}/pull", json={"item": item}).json()
        cols = list(c.post(f"/api/plant/{pid}/connectors/{conn}/preview", json={"item": item}).json()["columns"])
        fields = c.post(f"/api/plant/{pid}/map/suggest", json={"target": target, "columns": cols}).json()["fields"]
        spec = {"target": target, "fields": fields, "mode": "replace", **(extra or {})}
        return fields, c.post(f"/api/plant/{pid}/map/apply", json={"batch": pulled["batch"], "spec": spec}).json()

    f, r = pull_apply("main.complaints", "complaints")
    assert f == {"qmnum": "number", "charg": "batch", "kunnr": "dealer", "erdat": "opened", "qmtxt": "short_description"} and r["written"] == 1
    f, r = pull_apply("main.passes", "passes")
    assert r["written"] == 3
    f, r = pull_apply("main.torque", "readings", {"tags": {"NR07/ActualTorque": {"tag_path": nr07}}})
    assert r["written"] == 3 and r["batches_found"] == 3
    inv = c.post(f"/api/plant/{pid}/investigate").json()
    found = [s for s in inv["steps"] if s["verdict"] == "found"]
    assert inv["steps"][0]["text"].startswith("West dealers") and found and "262" in found[0]["text"] and "R-1002" in found[0]["text"]
    # a sync maps only rows newer than the last run
    spec = {"target": "readings", "fields": {"tag_path": "tag", "value": "value", "ts": "time"}, "tags": {"NR07/ActualTorque": {"tag_path": nr07}}}
    s = c.post(f"/api/plant/{pid}/syncs", json={"connector_id": conn, "item": "main.torque", "spec": spec, "every_min": 15}).json()
    assert s["first_run"]["ok"] and s["first_run"]["written"] == 3
    again = c.post(f"/api/plant/{pid}/syncs/{s['id']}/run").json()
    assert again["ok"] and again["written"] == 0 and again["skipped"] == 3
    con = sqlite3.connect(db); con.execute("INSERT INTO torque VALUES ('NR07/ActualTorque', 300, '2026-01-09 09:00:00')"); con.commit(); con.close()
    assert c.post(f"/api/plant/{pid}/syncs/{s['id']}/run").json()["written"] == 1
    # demo plants never take real records
    assert c.post("/api/plant/tractor/syncs", json={"connector_id": conn, "item": "main.torque", "spec": spec}).status_code in (400, 404)
    os.environ.pop("ALLOW_PRIVATE_CONNECTORS", None)
