"""Engineering tools: change-point rules the ECO out, the wastage check, drawing checks and the release gate."""
from fastapi.testclient import TestClient

from qinv.plantdb import ensure
from qinv.web.app import app


def test_engineering_tools():
    assert ensure()["ready"]
    c = TestClient(app)
    for p, eco in [("tractor", "ECO-TR-118"), ("car", "ECO-CX-204"), ("backhoe", "ECO-BL-311")]:
        r = c.get(f"/api/plant/{p}/eng/eco/{eco}").json()
        assert r["change_point"]["verdict"] == "ruled_out"
        assert c.get(f"/api/plant/{p}/eng/wastage").json()["items"]
        assert any(d["check"]["status"] == "fail" for d in c.get(f"/api/plant/{p}/eng/drawings").json()["drawings"])
        inv = c.post(f"/api/plant/{p}/investigate").json()
        assert any(s["system"] == "PLM engineering change" and s["verdict"] == "clear" for s in inv["steps"])
    w = {i["pn"]: i["verdict"] for i in c.get("/api/plant/tractor/eng/wastage").json()["items"]}
    assert w == {"TC-1001": "overstated", "GS-3010": "understated", "BN-9201": "overstated"}
    a = c.post("/api/plant/tractor/eng/assembly", json={"variant": "TR45-2WD", "rev": "B", "station": "axle", "capa": True}).json()
    assert any(s["kind"] == "capa" for s in a["steps"]) and "300" in " ".join(s["text"] for s in a["steps"])
    assert c.get("/api/plant/tractor/eng/review?variant=TR55-4WD&rev=C").json()["verdict"] == "Not ready"
    assert c.get("/api/plant/steel/eng/summary").status_code == 404


def test_import_plant_files():
    assert ensure()["ready"]
    c = TestClient(app)
    for k in ["bom", "eco", "control", "weights", "spec"]:
        t = c.get(f"/api/plant/backhoe/eng/template/{k}").content
        r = c.post("/api/plant/backhoe/eng/import", data={"kind": k}, files={"file": (f"{k}.{'txt' if k == 'spec' else 'csv'}", t)}).json()
        assert r["ok"], r
    s = c.get("/api/plant/backhoe/eng/summary").json()
    assert "TR50-2WD" in [v["id"] for v in s["variants"]] and len(s["imported"]) == 5
    assert c.get("/api/plant/backhoe/eng/eco/ECO-TR-130").json()["change_point"]["tested"]
    assert any(i["pn"] == "AX-7700" and i["verdict"] == "justified" for i in c.get("/api/plant/backhoe/eng/wastage").json()["items"])
    w = c.post("/api/plant/backhoe/eng/wastage/check", json={"pn": "AX-7700", "density": 7.2, "net_kg": 45.5, "bom_gross_kg": 60, "price_kg": 120, "volume": 1000,
                                                              "features": [{"feature": "Flange", "gdt": "⏥ 0.05", "rule": "flat_cast_face", "qty": 1100}]}).json()
    assert w["verdict"] == "overstated" and w["impact_inr"] > 0
    assert not c.post("/api/plant/backhoe/eng/import", data={"kind": "bom"}, files={"file": ("x.csv", b"a,b\n1,2\n")}).json()["ok"]
    for imp in c.get("/api/plant/backhoe/eng/imports").json()["imports"]:
        c.delete(f"/api/plant/backhoe/eng/imports/{imp['id']}")
    assert not c.get("/api/plant/backhoe/eng/summary").json()["imported"]
