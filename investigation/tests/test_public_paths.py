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
    for k, v in {"AUTH_MODE": "google", "SESSION_SECRET": "t", "GOOGLE_CLIENT_ID": "t", "GOOGLE_CLIENT_SECRET": "t", "SYNC_SCHEDULER": "0", "LEADS_DB_FILE": "/tmp/leads_auth_test.db"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("PLANT_DB_URL", raising=False)
    from fastapi.testclient import TestClient
    from qinv.web.app import app
    c = TestClient(app)
    ok = c.post("/api/lead/new", json={"name": "Asha", "company": "Example Co", "contact": "asha@example.com"})
    assert ok.status_code == 200
    for path in ("/api/leads", "/api/insight"):
        r = c.get(path, follow_redirects=False)
        assert r.status_code in (302, 303, 307, 401, 403), (path, r.status_code)
