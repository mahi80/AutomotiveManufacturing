"""Workspaces keep each organisation's rows apart, and a plant built from a template with its own stations works end to end."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from qinv.plantdb import _tenant, ensure, tenant_for
from qinv.plantdb.api import router as plant_router
from qinv.plantdb.builder import router as builder_router
from qinv.plantdb.eng_import import router as eng_import_router
from qinv.plantdb.engineering import router as engineering_router
from qinv.plantdb.evidence import router as evidence_router
from qinv.plantdb.investigate import router as investigate_router


def _app():
    app = FastAPI()
    for r in (plant_router, evidence_router, investigate_router, engineering_router, eng_import_router, builder_router):
        app.include_router(r)

    @app.middleware("http")
    async def as_workspace(request, call_next):   # in the real app the workspace comes from the signed-in address
        token = _tenant.set(request.headers.get("x-ws", "demo"))
        try:
            return await call_next(request)
        finally:
            _tenant.reset(token)
    return app


def test_workspace_for_an_address(monkeypatch):
    monkeypatch.setenv("TENANT_MAP", "hd.com=hyundai")
    assert tenant_for("ravi@hd.com") == "hyundai"
    assert tenant_for("a@aelumconsulting.com") == "aelumconsulting"
    assert tenant_for("kmsb80@gmail.com") == "u-kmsb80"
    assert tenant_for(None) == "demo"


def test_isolation_and_builder():
    assert ensure()["ready"]
    c = TestClient(_app())
    A, B = {"x-ws": "acme"}, {"x-ws": "globex"}
    t = c.get("/api/plant-templates/backhoe").json()
    st = [{"from_id": s["id"], "name": s["name"], "shop": s["shop"], "kind": s["kind"]} for s in t["stations"] if s["id"] not in ("blast", "kingpost")]
    st.insert(3, {"name": "Laser marking", "shop": "Fabrication", "kind": "gauge", "measure": {"label": "Mark depth", "unit": "µm", "lo": 20, "hi": 60}})
    r = c.post("/api/plants", json={"name": "Chennai BHL line", "template": "backhoe", "stations": st}, headers=A)
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    snap = c.get(f"/api/plants/{pid}/snapshot", headers=A).json()["snapshot"]
    assert len(snap["stations"]) == len(st) and "lasermarki" in {s["id"] for s in snap["stations"]}
    inv = c.post(f"/api/plant/{pid}/investigate", headers=A).json()
    assert any(s["verdict"] == "found" for s in inv["steps"])
    # the other workspace cannot see or open it
    assert pid not in [p["id"] for p in c.get("/api/plants", headers=B).json()["plants"]]
    assert c.get(f"/api/plants/{pid}/snapshot", headers=B).status_code == 404
    assert c.post(f"/api/plant/{pid}/investigate", headers=B).status_code == 404
    # rows on a demo plant are kept per workspace
    tpl = c.get("/api/plant/car/eng/template/weights", headers=A).content
    assert c.post("/api/plant/car/eng/import", data={"kind": "weights"}, files={"file": ("w.csv", tpl)}, headers=A).json()["ok"]
    assert len(c.get("/api/plant/car/eng/imports", headers=A).json()["imports"]) == 1
    assert c.get("/api/plant/car/eng/imports", headers=B).json()["imports"] == []
    assert c.post("/api/workspace/reset", headers=A).json()["removed"] >= 1
    assert c.get("/api/plant/car/eng/imports", headers=A).json()["imports"] == []
    # layouts that lose the fault, its check or shipping are refused
    bad = [s for s in st if s.get("from_id") != "hose"]
    assert c.post("/api/plants", json={"name": "No hose", "template": "backhoe", "stations": bad}, headers=A).status_code == 400
    assert c.delete(f"/api/plants/{pid}", headers=A).json()["ok"]
    assert c.get("/api/plants", headers=A).json()["plants"] == []
