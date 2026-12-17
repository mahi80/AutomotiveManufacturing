"""Try your own complaint: works without a key (keyword fallback), validates input, and Hindi is accepted."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

import veritas_site

app = FastAPI(); veritas_site.mount(app)
c = TestClient(app)


def test_fallback_gives_hypotheses_and_data(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = c.post("/api/triage", json={"text": "Customer found loose wheel nuts on 14 cars from batch R-1002 after 2 weeks in service."})
    j = r.json()
    assert r.status_code == 200 and j["hypotheses"][0]["cause"].startswith("Torque") and any(d["system"] == "SAP QM" for d in j["data"]) and j["ai"] is False


def test_input_checks():
    assert c.post("/api/triage", json={"text": "short"}).status_code == 422
    assert c.post("/api/triage", json={"text": "x" * 4001}).status_code == 422
    assert c.post("/api/triage", json={"text": "Coils rejected for thickness at customer site", "lang": "fr"}).status_code == 422


def test_nucleus_accepts_hindi_choice(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = c.post("/api/nucleus", json={"messages": [{"role": "user", "content": "नमस्ते"}], "lang": "hi"})
    assert r.status_code == 503   # offline without a key, but the Hindi choice itself is valid
