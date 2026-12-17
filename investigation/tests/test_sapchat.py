"""Ask SAP: every query pattern runs on the simulated data, the API answers without sign-in, and no real company name appears."""
import os

os.environ.setdefault("GOOGLE_CLIENT_ID", "x"); os.environ.setdefault("GOOGLE_CLIENT_SECRET", "x"); os.environ.setdefault("SESSION_SECRET", "x" * 32)

from fastapi.testclient import TestClient

from qinv.web import sapchat
from qinv.web.app import app


def test_every_pattern_runs():
    for i, t in enumerate(sapchat.T):
        cols, rows = sapchat.run(i)
        assert cols and rows, t["name"]


def test_keywords_pick_the_right_pattern():
    assert sapchat.T[sapchat.match("which raw materials are below safety stock")]["name"].startswith("Raw materials")
    assert sapchat.T[sapchat.match("trace sales orders to the heat")]["name"].startswith("Trace")
    assert sapchat.match("what is the weather") is None


def test_api_answers_without_sign_in(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    c = TestClient(app)
    assert c.get("/api/sapchat").json()["samples"]
    r = c.post("/api/sapchat", json={"q": "What is the rejection rate by customer?"})
    assert r.status_code == 200
    j = r.json()
    assert j["rows"] and len(j["trace"]) == 7 and "QM" in j["modules"]


def test_data_is_anonymous():
    text = repr([sapchat.run(i) for i in range(len(sapchat.T))]) + repr(sapchat.SAMPLES)
    for name in ("Jindal", "HISAR", "JAJPUR", "Tata", "Maruti", "JSW", "SAIL", "POSCO", "Mahindra", "Bajaj", "Larsen", "Godrej", "Havells", "Voltas", "SMS Group"):
        assert name.lower() not in text.lower(), name
