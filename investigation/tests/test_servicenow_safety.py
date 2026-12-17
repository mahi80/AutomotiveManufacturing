"""Safety tests for externally visible ServiceNow write-back."""
import asyncio

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from qinv.plantdb import api as plant_api
from qinv.plantdb.api import Raise


def _request(email="quality@example.com"):
    return Request({
        "type": "http",
        "asgi": {"version": "3.0"},
        "method": "POST",
        "path": "/api/servicenow/raise",
        "headers": [],
        "query_string": b"",
        "session": {"user": {"email": email}},
    })


def _call():
    body = Raise(plant="car", short_description="Test quality issue", kind="problem")
    return asyncio.run(plant_api.sn_raise(body, _request()))


def test_writeback_is_disabled_without_explicit_opt_in(monkeypatch):
    monkeypatch.delenv("SERVICENOW_WRITEBACK_ENABLED", raising=False)
    monkeypatch.setenv("AUTH_MODE", "google")
    monkeypatch.setattr(plant_api, "known", lambda _: pytest.fail("plant lookup must not run while write-back is disabled"))

    with pytest.raises(HTTPException) as exc:
        _call()

    assert exc.value.status_code == 403
    assert "write-back is disabled" in exc.value.detail


def test_member_cannot_create_servicenow_records_even_when_enabled(monkeypatch):
    from qinv.plantdb import team

    monkeypatch.setenv("SERVICENOW_WRITEBACK_ENABLED", "1")
    monkeypatch.setenv("AUTH_MODE", "google")
    monkeypatch.setattr(team, "roles_of", lambda _: {"member"})
    monkeypatch.setattr(plant_api, "known", lambda _: pytest.fail("authorization must run before plant lookup"))

    with pytest.raises(HTTPException) as exc:
        _call()

    assert exc.value.status_code == 403
    assert "admin or quality" in exc.value.detail


def test_quality_role_passes_writeback_role_gate(monkeypatch):
    from qinv.plantdb import team

    monkeypatch.setenv("SERVICENOW_WRITEBACK_ENABLED", "1")
    monkeypatch.setenv("AUTH_MODE", "google")
    monkeypatch.setattr(team, "roles_of", lambda _: {"quality"})
    monkeypatch.setattr(plant_api, "known", lambda _: False)

    with pytest.raises(HTTPException) as exc:
        _call()

    # Reaching the plant validation proves the quality role passed the write-back gate.
    assert exc.value.status_code == 400
    assert exc.value.detail == "bad request"
