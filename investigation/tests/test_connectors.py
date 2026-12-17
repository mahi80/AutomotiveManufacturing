"""Connectors make real calls: here against local stand-ins (a ServiceNow-shaped API, an SAP-style OData v2 service,
a REST API, a SQLite database and a real OPC UA server with history). Private addresses are refused unless allowed."""
import asyncio
import socket
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest
import uvicorn
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from qinv.connectors.core import ConnectorError, check_url, seal, store, unseal
from qinv.plantdb import _tenant, ensure


def _free() -> int:
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def _mock() -> FastAPI:
    m = FastAPI()
    made = []

    @m.get("/api/now/table/{t}")
    def sn_get(t: str, request: Request):
        if request.headers.get("authorization", "").startswith("Basic") is False:
            return {"result": []}
        return {"result": [{"number": f"{t.upper()[:3]}0001", "short_description": "Oil leak at axle joint", "sys_id": "abc"}]}

    @m.post("/api/now/table/{t}")
    async def sn_post(t: str, request: Request):
        made.append(await request.json())
        return {"result": {"number": "PRB0040123", "sys_id": "s1"}}

    @m.get("/odata/")
    def svc():
        return {"d": {"EntitySets": ["A_ProductionOrder_2", "A_ProductionOrderComponent_2"]}}

    @m.get("/odata/A_ProductionOrder_2")
    def orders():
        return {"d": {"results": [{"__metadata": {"uri": "x"}, "ManufacturingOrder": "1000123", "Material": "TR-50HP", "Batch": "T-0652", "to_Items": {"__deferred": {}}}]}}

    @m.get("/rest/results")
    def results():
        return {"data": [{"sample": "S-1", "test": "Hardness", "value": 38.2}]}
    m.state.made = made
    return m


@pytest.fixture(scope="module")
def mock(monkeypatch_module=None):
    import os
    os.environ["ALLOW_PRIVATE_CONNECTORS"] = "1"
    port = _free()
    app = _mock()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=srv.run, daemon=True); th.start()
    while not srv.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}", app
    srv.should_exit = True
    os.environ.pop("ALLOW_PRIVATE_CONNECTORS", None)


def _client():
    from qinv.connectors.api import router
    from qinv.plantdb.api import router as plant_router
    app = FastAPI(); app.include_router(router); app.include_router(plant_router)

    @app.middleware("http")
    async def ws(request, call_next):
        tok = _tenant.set("acme")
        try:
            return await call_next(request)
        finally:
            _tenant.reset(tok)
    return TestClient(app)


def test_private_addresses_refused(monkeypatch):
    monkeypatch.delenv("ALLOW_PRIVATE_CONNECTORS", raising=False)
    for u in ("http://127.0.0.1:8000", "http://169.254.169.254/latest/meta-data", "http://10.0.0.5/api", "ftp://example.com"):
        with pytest.raises(ConnectorError):
            check_url(u)
    assert unseal(seal({"password": "x"})) == {"password": "x"}


def test_http_connectors(mock, monkeypatch):
    # This local stand-in deliberately exercises the explicitly enabled mock write-back path.
    monkeypatch.setenv("SERVICENOW_WRITEBACK_ENABLED", "1")
    monkeypatch.setenv("AUTH_MODE", "off")
    base, app = mock
    assert ensure()["ready"]
    c = _client()
    # ServiceNow: test, save, browse, preview, and a CAPA problem raised in the client's instance
    v = {"instance": base, "auth": "basic", "username": "admin", "password": "pw"}
    import qinv.connectors.types as T
    orig = T.check_url
    T.check_url = lambda u, schemes=("https", "http"): u.rstrip("/")   # the mock speaks http
    try:
        assert c.post("/api/plant/tractor/connectors/test", json={"type": "servicenow", "values": v}).json()["ok"]
        sn = c.post("/api/plant/tractor/connectors", json={"type": "servicenow", "name": "SN dev", "values": v}).json()
        assert sn["values"]["password"] == "••••••"
        rows = c.post(f"/api/plant/tractor/connectors/{sn['id']}/preview", json={"item": "problem"}).json()
        assert rows["rows"][0]["short_description"].startswith("Oil leak")
        r = c.post("/api/servicenow/raise", json={"plant": "tractor", "short_description": "CAPA-2026-061: under-torqued joint", "description": "d", "lot": "T-0652"}).json()
        assert r["mode"] == "live" and r["number"] == "PRB0040123" and app.state.made[-1]["category"] == "Quality"
    finally:
        T.check_url = orig
    # OData (SAP-style v2) and REST
    od = c.post("/api/plant/tractor/connectors", json={"type": "odata", "values": {"service_url": f"{base}/odata", "auth": "none"}}).json()
    sets = c.get(f"/api/plant/tractor/connectors/{od['id']}/browse").json()["items"]
    assert [s["id"] for s in sets][0] == "A_ProductionOrder_2"
    pulled = c.post(f"/api/plant/tractor/connectors/{od['id']}/pull", json={"item": "A_ProductionOrder_2"}).json()
    assert pulled["stored"] == 1
    sample = c.get(f"/api/plant/tractor/raw/{pulled['batch']}").json()["rows"]
    assert sample[0]["Batch"] == "T-0652" and "__metadata" not in sample[0]
    rs = c.post("/api/plant/tractor/connectors", json={"type": "rest", "values": {"base_url": f"{base}/rest", "auth": "none", "paths": "/results"}}).json()
    assert c.post(f"/api/plant/tractor/connectors/{rs['id']}/preview", json={"item": "/results"}).json()["rows"][0]["test"] == "Hardness"
    assert len(c.get("/api/plant/tractor/connectors").json()["connectors"]) == 3


def test_sql_connector(mock, tmp_path):
    import sqlite3
    db = tmp_path / "mes.db"
    con = sqlite3.connect(db); con.execute("CREATE TABLE torque (batch TEXT, nm REAL)"); con.execute("INSERT INTO torque VALUES ('T-0652', 268.0)"); con.commit(); con.close()
    c = _client()
    s = c.post("/api/plant/tractor/connectors", json={"type": "sql", "values": {"url": f"sqlite:///{db}"}}).json()
    assert "main.torque" in [i["id"] for i in c.get(f"/api/plant/tractor/connectors/{s['id']}/browse").json()["items"]]
    assert c.post(f"/api/plant/tractor/connectors/{s['id']}/preview", json={"item": "main.torque"}).json()["rows"][0]["nm"] == 268.0
    assert c.post(f"/api/plant/tractor/connectors/{s['id']}/preview", json={"item": "torque; DROP TABLE torque"}).status_code == 502


def test_opcua_connector(mock):
    from asyncua import Server, ua
    from qinv.connectors.types import TYPES
    port = _free()

    async def run():
        srv = Server()
        await srv.init()
        srv.set_endpoint(f"opc.tcp://127.0.0.1:{port}/plant")
        srv.set_security_policy([ua.SecurityPolicyType.NoSecurity])
        idx = await srv.register_namespace("urn:plant")
        line = await srv.nodes.objects.add_object(idx, "Tractor line 1")
        nr = await line.add_object(idx, "NR-07")
        tq = await nr.add_variable(idx, "ActualTorque", 300.0)
        async with srv:
            cfg = {"endpoint": f"opc.tcp://127.0.0.1:{port}/plant", "security": "none"}
            assert "Connected" in await TYPES["opcua"].test(cfg, {})
            items = await TYPES["opcua"].browse(cfg, {})
            node = next(i for i in items if i["label"].endswith("NR-07/ActualTorque"))
            await tq.write_value(268.5)
            data = await TYPES["opcua"].fetch(cfg, {}, node["id"], 10)
            assert data["rows"][0]["value"] == 268.5
    asyncio.run(run())
