"""Only the VERITAS site, its assistant and Ask SAP are open without sign-in; the rest of the app stays behind it."""
import veritas_site
from qinv.web.auth import OPEN_PATHS


def test_only_the_site_is_public():
    assert all(p in OPEN_PATHS for p in veritas_site.PUBLIC_PATHS)
    assert not any(p in ("/", "/api", "/api/", "/classic", "/twin", "/twin/") for p in OPEN_PATHS)


def test_insight_summary_stays_private():
    assert "/api/insight/event" in OPEN_PATHS
    assert not any("/api/insight".startswith(p) for p in OPEN_PATHS)   # the summary needs sign-in


def test_lead_list_stays_private():
    assert "/api/lead/new" in OPEN_PATHS
    assert not any("/api/leads".startswith(p) for p in OPEN_PATHS)   # contact details: team only


def test_with_sign_in_on_leads_go_in_but_do_not_come_out(monkeypatch):
    """The real sign-in guard in front of the VERITAS module, as on the hosted site, whatever order tests run in."""
    monkeypatch.setenv("LEADS_DB_FILE", "/tmp/leads_auth_test.db"); monkeypatch.delenv("PLANT_DB_URL", raising=False)
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from starlette.middleware.sessions import SessionMiddleware
    from qinv.web.auth import RequireLogin
    app = FastAPI(); veritas_site.mount(app)
    app.add_middleware(RequireLogin); app.add_middleware(SessionMiddleware, secret_key="t")
    c = TestClient(app)
    assert c.post("/api/lead/new", json={"name": "Asha", "company": "Example Co", "contact": "asha@example.com"}).status_code == 200
    assert c.get("/veritas/").status_code == 200
    for path in ("/api/leads", "/api/insight"):
        r = c.get(path, follow_redirects=False)
        assert r.status_code in (302, 303, 307, 401, 403), (path, r.status_code)
