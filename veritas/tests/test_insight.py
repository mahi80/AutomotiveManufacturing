"""Visitor signals: events are accepted, validated, summarised by section, and rate-limited."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

import veritas_site
from veritas_site import insight

app = FastAPI(); veritas_site.mount(app)
c = TestClient(app)


def setup_function():
    insight.EVENTS.clear(); insight._hits.clear()


def test_events_are_summarised_by_section():
    for kind, sec, d in [("rage", "usecases", ""), ("rage", "usecases", ""), ("select", "core", "latent space"), ("ask", "proof", "How accurate is it?"), ("unanswered", "page", "price in yen")]:
        assert c.post("/api/insight/event", json={"sid": "abc123", "kind": kind, "section": sec, "detail": d}).status_code == 204
    s = c.get("/api/insight").json()
    assert s["visitors"] == 1 and s["unclear_sections"][0]["section"] == "usecases"
    assert ["latent space", 1] in s["selected_words"] and s["unanswered"][0][0] == "price in yen"


def test_bad_events_are_refused():
    assert c.post("/api/insight/event", json={"sid": "abc123", "kind": "steal"}).status_code == 422
    assert c.post("/api/insight/event", json={"sid": "ABC!", "kind": "view"}).status_code == 422


def test_rate_limit(monkeypatch):
    monkeypatch.setattr(insight, "PER_VISITOR_HOUR", 2)
    codes = [c.post("/api/insight/event", json={"sid": "abc123", "kind": "view"}).status_code for _ in range(3)]
    assert codes == [204, 204, 429]
