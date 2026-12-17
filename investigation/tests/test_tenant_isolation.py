"""Cross-workspace regression tests for tenant-owned custom plants.

The demo plants are intentionally shared synthetic, read-only reference data. A
custom plant and every app-owned resource beneath it must be visible only to
the workspace recorded as its owner.
"""
import uuid

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.middleware.sessions import SessionMiddleware

from qinv.plantdb import TenantScope, ensure as plantdb_ensure, tenant_for, write, custom_plants
from qinv.plantdb.eng_import import ensure as imports_ensure, router as imports_router
from qinv.connectors.api import router as connectors_router
from qinv.plantdb.cases import ensure as cases_ensure, router as cases_router


def _client():
    app = FastAPI()
    app.include_router(imports_router)
    app.include_router(connectors_router)
    app.include_router(cases_router)

    @app.get("/test-login")
    def login(request: Request, email: str):
        request.session["user"] = {"email": email}
        return {"ok": True}

    # Session middleware must wrap TenantScope so the latter sees the signed-in
    # identity in the ASGI scope for the duration of the request.
    app.add_middleware(TenantScope)
    app.add_middleware(SessionMiddleware, secret_key="tenant-isolation-test")
    return TestClient(app)


def test_custom_plant_and_its_resources_are_not_visible_to_another_workspace():
    assert plantdb_ensure()["ready"]
    imports_ensure()
    cases_ensure()

    plant_id = "c" + uuid.uuid4().hex[:10]
    owner_email = "owner@tenant-a.example"
    other_email = "user@tenant-b.example"
    owner_workspace = tenant_for(owner_email)
    assert owner_workspace != tenant_for(other_email)

    write(
        "INSERT INTO qi_app.plants VALUES (:id, :tenant, :name, :template, :location, :config, :snapshot, :by, :at)",
        {
            "id": plant_id,
            "tenant": owner_workspace,
            "name": "Tenant A test plant",
            "template": "car",
            "location": "test",
            "config": "{}",
            "snapshot": "{}",
            "by": owner_email,
            "at": "2026-12-17T00:00:00",
        },
    )
    # Seed a synthetic case owned by workspace A so the test checks resource
    # access as well as the custom-plant ownership gate.
    from qinv.plantdb import scope, set_tenant
    token = set_tenant(owner_workspace)
    try:
        write(
            "INSERT INTO qi_app.cases VALUES (:id, :plant, :number, :title, :complaint, :lot, :status, :owner, :data, :by, :created, :updated)",
            {
                "id": "case-" + plant_id,
                "plant": scope(plant_id),
                "number": "CASE-TENANT-A",
                "title": "Synthetic isolation test",
                "complaint": "Q-TEST",
                "lot": "LOT-TEST",
                "status": "open",
                "owner": owner_email,
                "data": "{}",
                "by": owner_email,
                "created": "2026-12-17T00:00:00",
                "updated": "2026-12-17T00:00:00",
            },
        )
    finally:
        from qinv.plantdb import _tenant
        _tenant.reset(token)
    custom_plants(force=True)

    try:
        client = _client()
        owner = client.get("/test-login", params={"email": owner_email})
        assert owner.status_code == 200
        assert client.get(f"/api/plant/{plant_id}/connectors").status_code == 200
        assert client.get(f"/api/plant/{plant_id}/eng/imports").status_code == 200
        owned_cases = client.get(f"/api/plant/{plant_id}/cases").json()["cases"]
        assert [case["id"] for case in owned_cases] == ["case-" + plant_id]

        client.get("/test-login", params={"email": other_email})
        # Use 404 rather than revealing that another customer's plant exists.
        assert client.get(f"/api/plant/{plant_id}/connectors").status_code == 404
        assert client.get(f"/api/plant/{plant_id}/eng/imports").status_code == 404
        assert client.get(f"/api/plant/{plant_id}/cases").status_code == 404
    finally:
        write("DELETE FROM qi_app.cases WHERE id = :id", {"id": "case-" + plant_id})
        write("DELETE FROM qi_app.plants WHERE id = :id", {"id": plant_id})
        custom_plants(force=True)


def test_background_sync_status_update_is_scoped_to_the_tenant_plant(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from qinv.connectors import api as connector_api
    from qinv.connectors import mapping

    async def fake_fetch(cfg, sec, item, limit):
        return {"rows": [], "count": 0}

    monkeypatch.setattr(connector_api, "_load", lambda p, cid: {
        "type": "test", "id": "connector-1", "name": "test", "cfg": {}, "sec": {}
    })
    monkeypatch.setattr(mapping, "TYPES", {"test": SimpleNamespace(fetch=fake_fetch)})
    monkeypatch.setattr(mapping, "scope", lambda p: "tenant-a|" + p)
    monkeypatch.setattr(mapping, "store", SimpleNamespace(save=lambda *args: {"batch": "batch-1"}))
    monkeypatch.setattr(mapping, "transform", lambda *args: {
        "rows": [], "new_tags": [], "skipped": 0, "why": {}, "newest": None
    })
    monkeypatch.setattr(mapping, "load", lambda *args: {"written": 0})
    monkeypatch.setattr(mapping, "pg", lambda: False)
    writes = []
    monkeypatch.setattr(mapping, "write", lambda sql, params: writes.append((sql, params)))

    row = {
        "id": "sync-1", "plant": "tenant-a|c0123456789",
        "connector_id": "connector-1", "item": "orders",
        "spec": '{"target":"batches"}', "cursor_ts": None,
    }
    asyncio.run(mapping.run_sync("c0123456789", row))

    assert len(writes) == 1
    sql, params = writes[0]
    assert "WHERE plant = :p AND id = :i" in sql
    assert params["p"] == "tenant-a|c0123456789"
    assert params["i"] == "sync-1"
