"""Team: the first person in becomes admin, colleagues join as members, invitations win over domains, viewers only
read, sign-offs need the matching role, a name and a reason, and changes are logged."""
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.middleware.sessions import SessionMiddleware

from qinv.plantdb import TenantScope, ensure
from qinv.plantdb.team import Guard, on_sign_in


def _app():
    from qinv.plantdb.engineering import router as eng
    from qinv.plantdb.eng_import import router as imp
    from qinv.plantdb.team import router as team
    app = FastAPI()
    for r in (eng, imp, team):
        app.include_router(r)

    @app.get("/test-login")
    def login(request: Request, email: str):
        request.session["user"] = {"email": email, "name": email.split("@")[0]}
        on_sign_in(email)
        return {"ok": True}
    app.add_middleware(Guard)
    app.add_middleware(TenantScope)
    app.add_middleware(SessionMiddleware, secret_key="t")
    return app


def test_roles_invites_signoffs():
    assert ensure()["ready"]
    app = _app()
    a, b, c = TestClient(app), TestClient(app), TestClient(app)
    a.get("/test-login", params={"email": "anita@zentra-motors.com"})
    b.get("/test-login", params={"email": "bala@zentra-motors.com"})
    me_a, me_b = a.get("/api/team").json(), b.get("/api/team").json()
    assert "admin" in me_a["me"]["roles"] and me_b["me"]["roles"] == ["member"] and me_a["workspace"] == "zentra-motors"
    item = {"item": "REL:TR45-2WD:B", "role": "Quality", "reason": "Released after review", "signed_name": "Bala K"}
    assert b.post("/api/plant/tractor/eng/approve", json=item).status_code == 403
    assert b.post("/api/team/invite", json={"email": "x@y.com"}).status_code == 403
    assert a.post("/api/plant/tractor/eng/approve", json={**item, "reason": ""}).status_code == 400
    ok = a.post("/api/plant/tractor/eng/approve", json={**item, "signed_name": "Anita Rao"}).json()
    assert ok["approvals"]["Quality"].startswith("Approved by Anita Rao") and "Released after review" in ok["approvals"]["Quality"]
    # an invited supplier engineer joins this workspace as a viewer
    inv = a.post("/api/team/invite", json={"email": "chen@supplier-x.com", "roles": ["viewer"]}).json()
    assert inv["ok"]
    c.get("/test-login", params={"email": "chen@supplier-x.com"})
    assert c.get("/api/team").json()["workspace"] == "zentra-motors"
    assert c.get("/api/plant/tractor/eng/summary").status_code == 200
    assert c.post("/api/plant/tractor/eng/search", json={"q": "torque"}).status_code == 200
    assert c.post("/api/plant/tractor/eng/import", data={"kind": "weights"}, files={"file": ("w.csv", b"part no,kg\nX,1\n")}).status_code == 403
    assert a.post("/api/team/member", json={"email": "anita@zentra-motors.com", "roles": ["member"]}).status_code == 400   # last admin stays
    acts = a.get("/api/team").json()["activity"]
    assert any(x["path"].endswith("/eng/approve") and x["status"] == 200 for x in acts)
    assert any(x["email"] == "chen@supplier-x.com" and x["status"] == 403 for x in acts)
