"""Pilot leads from Nucleus: validated, scored for readiness, stored and listed."""
import os

os.environ["LEADS_DB_FILE"] = "/tmp/veritas_leads_test.db"
if os.path.exists("/tmp/veritas_leads_test.db"):
    os.remove("/tmp/veritas_leads_test.db")
os.environ.pop("PLANT_DB_URL", None); os.environ.pop("LEADS_DB_URL", None)

from fastapi import FastAPI
from fastapi.testclient import TestClient

import veritas_site

app = FastAPI(); veritas_site.mount(app)
c = TestClient(app)
GOOD = {"name": "Ravi K", "role": "Plant head", "company": "Example Forgings", "contact": "ravi@example.com", "plant": "Fasteners",
        "problem": "Customer complaints", "systems": ["SAP", "Ignition"], "closed_cases": "30-100"}


def test_ready_plant_scores_high_and_is_listed():
    r = c.post("/api/lead/new", json=GOOD).json()
    assert r["ok"] and r["score"] == 100 and r["label"] == "Ready to start"
    got = c.get("/api/leads").json()
    assert got["count"] >= 1 and got["leads"][0]["company"] == "Example Forgings"


def test_missing_data_is_named():
    r = c.post("/api/lead/new", json={**GOOD, "systems": ["Excel mostly"], "closed_cases": "<10", "role": "Engineer", "contact": "+91 98765 43210"}).json()
    assert r["score"] < 40 and any("ERP" in n for n in r["need"]) and any("closed complaints" in n for n in r["need"])


def test_bad_contact_is_refused():
    assert c.post("/api/lead/new", json={**GOOD, "contact": "call me"}).status_code == 422
