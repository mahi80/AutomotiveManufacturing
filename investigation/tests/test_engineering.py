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
