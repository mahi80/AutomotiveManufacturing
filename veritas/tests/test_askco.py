"""Ask your company: an uploaded workbook becomes private read-only tables, and only a SELECT can run on them."""
import io
import sqlite3

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openpyxl import Workbook

import veritas_site
from veritas_site import askco

app = FastAPI()
veritas_site.mount(app)
c = TestClient(app)


def _xlsx():
    wb = Workbook(); ws = wb.active; ws.title = "Sales 2026"
    ws.append(["Title row only"]); ws.append(["Customer", "Order value ($)", "Region"])
    for r in [("Acme", 1200.5, "North"), ("Beta", 800, "South"), ("Acme", 300, "North")]:
        ws.append(r)
    wb.create_sheet("Notes")
    b = io.BytesIO(); wb.save(b); return b.getvalue()


def test_upload_makes_tables(monkeypatch):
    j = c.post("/api/askco/upload", content=_xlsx(), headers={"x-filename": "sales.xlsx"}).json()
    t = j["tables"]
    assert len(t) == 1 and t[0]["table"] == "sales_2026" and t[0]["rows"] == 3
    assert t[0]["columns"] == ["customer", "order_value", "region"]
    s = askco._get(j["token"])
    cols, rows = askco.run_sql(s, 'SELECT customer, SUM(order_value) FROM sales_2026 GROUP BY 1 ORDER BY 2 DESC')
    assert rows[0] == ["Acme", 1500.5]


@pytest.mark.parametrize("sql", ["DELETE FROM sales_2026", "SELECT 1; DROP TABLE sales_2026", "PRAGMA table_info(sales_2026)",
                                 "WITH x AS (SELECT 1) DELETE FROM sales_2026", "ATTACH DATABASE '/tmp/x.db' AS x"])
def test_only_reads_run(sql):
    j = c.post("/api/askco/upload", content=_xlsx()).json()
    with pytest.raises((sqlite3.Error, ValueError)):
        askco.run_sql(askco._get(j["token"]), sql)


def test_bad_files_are_refused():
    assert c.post("/api/askco/upload", content=b"not excel").status_code == 400
    assert c.post("/api/askco/upload", content=b"PK" + b"0" * (askco.MAX_BYTES + 10)).status_code == 413


def test_sample_company_and_no_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    j = c.post("/api/askco/sample").json()
    assert {t["table"] for t in j["tables"]} >= {"customers", "sales_orders", "inventory", "quality_issues"} and j["samples"]
    r = c.post("/api/askco", json={"token": j["token"], "q": "Which customer ordered most?"}).json()
    assert "sales_orders" in r["answer"] and r["ai"] is False
    assert c.post("/api/askco", json={"token": "x" * 20, "q": "hello"}).status_code == 410


def test_claude_query_runs(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    replies = iter(['{"sql": "SELECT customer_name FROM nope", "why": "x"}', '{"sql": "SELECT \\"customer_name\\" FROM customers LIMIT 2", "why": "names"}', "Two customers."])
    async def fake(system, user, n): return next(replies)
    monkeypatch.setattr(askco, "_claude", fake)
    j = c.post("/api/askco/sample").json()
    r = c.post("/api/askco", json={"token": j["token"], "q": "list customers"}).json()
    assert r["rows"] and r["columns"] == ["customer_name"] and "fixed after an error" in r["trace"][2]["detail"] and r["answer"] == "Two customers."
