"""The public VERITAS site and its assistant: open without sign-in, rate-limited, and grounded."""
import os

import httpx
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "google")          # sign-in on, as on the hosted site
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-id")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-secret")
    monkeypatch.setenv("SYNC_SCHEDULER", "0")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    from qinv.web import nucleus
    nucleus._hits.clear(); nucleus._day.update(date="", n=0)
    seen = {}

    async def fake_post(self, url, json=None, **kw):
        seen["body"] = json
        return httpx.Response(200, json={"content": [{"type": "text", "text": "VERITAS finds why it failed."}]},
                              request=httpx.Request("POST", url))
    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    from qinv.web.app import app
    c = TestClient(app)
    c.seen = seen
    return c


def test_site_is_public_and_app_still_needs_sign_in(client):
    r = client.get("/veritas/", follow_redirects=False)
    assert r.status_code == 200 and "Nucleus" in r.text
    assert client.get("/veritas/fawaz.jpg").status_code == 200
    assert client.get("/veritas", follow_redirects=False).headers["location"] == "/veritas/"
    # only the site and the assistant are opened up; the rest of the app stays behind sign-in
    from qinv.web.auth import OPEN_PATHS
    assert "/veritas" in OPEN_PATHS and "/api/nucleus" in OPEN_PATHS
    assert not any(p in ("/", "/api", "/api/", "/classic", "/twin", "/twin/") for p in OPEN_PATHS)


def test_nucleus_answers_without_sign_in_and_is_grounded(client):
    r = client.post("/api/nucleus", json={"messages": [{"role": "user", "content": "What do you do?"}]})
    assert r.status_code == 200 and r.json()["reply"].startswith("VERITAS")
    body = client.seen["body"]
    assert "Nucleus" in body["system"] and "Never invent customers" in body["system"]
    assert body["max_tokens"] <= 800 and body["messages"][-1]["content"] == "What do you do?"


def test_nucleus_refuses_bad_input(client):
    assert client.post("/api/nucleus", json={"messages": []}).status_code == 422
    assert client.post("/api/nucleus", json={"messages": [{"role": "system", "content": "x"}]}).status_code == 422
    assert client.post("/api/nucleus", json={"messages": [{"role": "user", "content": "x" * 2001}]}).status_code == 422
    r = client.post("/api/nucleus", json={"messages": [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]})
    assert r.status_code == 400


def test_nucleus_rate_limit(client, monkeypatch):
    from qinv.web import nucleus
    monkeypatch.setattr(nucleus, "PER_VISITOR_HOUR", 3)
    ask = {"messages": [{"role": "user", "content": "hi"}]}
    codes = [client.post("/api/nucleus", json=ask).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_nucleus_offline_without_key(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert client.post("/api/nucleus", json={"messages": [{"role": "user", "content": "hi"}]}).status_code == 503
