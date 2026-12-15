"""Cases: opened from a complaint with D1–D8 drafted from the run, closed only after a passed effectiveness check.
Replay: the investigator scored against an answer key, sample or uploaded."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from qinv.plantdb import _tenant, ensure


def _client(ws="casews"):
    from qinv.plantdb.cases import router
    app = FastAPI(); app.include_router(router)

    @app.middleware("http")
    async def w(request, call_next):
        tok = _tenant.set(ws)
        try:
            return await call_next(request)
        finally:
            _tenant.reset(tok)
    return TestClient(app)


def test_case_flow():
    assert ensure()["ready"]
    c = _client()
    comp = c.get("/api/plant/tractor/complaints").json()["complaints"][0]
    case = c.post("/api/plant/tractor/cases", json={"complaint": comp["qmnum"]}).json()
    assert case["status"] == "root_cause" and case["number"].startswith("CASE-") and "NR07" in case["d"]["D4"] and case["d"]["D5"]
    cid = case["id"]
    r = c.post(f"/api/plant/tractor/cases/{cid}", json={"status": "closed"})
    assert r.status_code == 400 and "effectiveness" in r.json()["detail"]
    eff = c.post(f"/api/plant/tractor/cases/{cid}/effectiveness").json()["effectiveness"]
    assert eff["passed"] and eff["outside"] == 0 and eff["readings"] >= 5
    done = c.post(f"/api/plant/tractor/cases/{cid}", json={"status": "closed", "note": "Lock-out live on NR-07"}).json()
    assert done["status"] == "closed" and done["d"]["D8"] and [e["kind"] for e in done["events"]][:1] == ["created"]
    assert c.get("/api/plant/tractor/cases").json()["cases"][0]["id"] == cid
    assert _client("other").get("/api/plant/tractor/cases").json()["cases"] == []


def test_replay():
    c = _client()
    for p in ("tractor", "steel", "car"):
        r = c.post(f"/api/plant/{p}/replay", data={"mode": "rules"}).json()
        assert r["summary"]["cases"] == 1 and r["results"][0]["cause_ok"] and r["results"][0]["recall"] == 1.0, (p, r)
    key = c.get("/api/plant/tractor/replay/sample-key").content.decode()
    wrong = key.replace(",axle,", ",paint,")
    r = c.post("/api/plant/tractor/replay", data={"mode": "rules"}, files={"file": ("key.csv", wrong.encode())}).json()
    assert r["summary"]["cause_accuracy"] == 0 and not r["summary"]["meets_target"]
    assert len(c.get("/api/plant/tractor/replays").json()["replays"]) == 2
