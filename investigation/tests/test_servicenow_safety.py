"""Safety tests for externally visible ServiceNow write-back."""
import asyncio

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from qinv.connectors import api as connector_api
from qinv.connectors.core import ConnectorError
from qinv.connectors.types import TYPES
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


def _live_connector(monkeypatch):
    monkeypatch.setattr(plant_api, "known", lambda _: True)
    monkeypatch.setattr(connector_api, "servicenow_for", lambda _: {"cfg": {}, "sec": {}})


def test_live_writeback_is_disabled_without_explicit_opt_in(monkeypatch):
    monkeypatch.delenv("SERVICENOW_WRITEBACK_ENABLED", raising=False)
    monkeypatch.setenv("AUTH_MODE", "google")
    _live_connector(monkeypatch)

    with pytest.raises(HTTPException) as exc:
        _call()

    assert exc.value.status_code == 403
    assert "write-back is disabled" in exc.value.detail


def test_member_cannot_create_servicenow_records_even_when_enabled(monkeypatch):
    from qinv.plantdb import team

    monkeypatch.setenv("SERVICENOW_WRITEBACK_ENABLED", "1")
    monkeypatch.setenv("AUTH_MODE", "google")
    monkeypatch.setattr(team, "roles_of", lambda _: {"member"})
    _live_connector(monkeypatch)

    with pytest.raises(HTTPException) as exc:
        _call()

    assert exc.value.status_code == 403
    assert "admin or quality" in exc.value.detail


def test_quality_role_passes_writeback_role_gate(monkeypatch):
    from qinv.plantdb import team

    monkeypatch.setenv("SERVICENOW_WRITEBACK_ENABLED", "1")
    monkeypatch.setenv("AUTH_MODE", "google")
    monkeypatch.setattr(team, "roles_of", lambda _: {"quality"})
    _live_connector(monkeypatch)

    async def reject_if_called(*args, **kwargs):
        raise ConnectorError("test stopped before any network request")

    monkeypatch.setattr(TYPES["servicenow"], "create", reject_if_called)
    with pytest.raises(HTTPException) as exc:
        _call()

    # The quality role passed the authorization gate; the mocked connector stopped the call.
    assert exc.value.status_code == 502
    assert "test stopped before any network request" in exc.value.detail


def test_mock_record_path_remains_available_without_writeback_opt_in(monkeypatch):
    monkeypatch.delenv("SERVICENOW_WRITEBACK_ENABLED", raising=False)
    monkeypatch.delenv("SN_INSTANCE", raising=False)
    monkeypatch.delenv("SN_CLIENT_ID", raising=False)
    monkeypatch.delenv("SN_CLIENT_SECRET", raising=False)
    monkeypatch.setenv("AUTH_MODE", "google")
    monkeypatch.setattr(plant_api, "known", lambda _: True)
    monkeypatch.setattr(connector_api, "servicenow_for", lambda _: None)
    monkeypatch.setattr(plant_api, "read", lambda *args, **kwargs: (["n"], [{"n": 0}]))
    writes = []
    monkeypatch.setattr(plant_api, "write", lambda sql, params: writes.append((sql, params)))

    result = _call()

    assert result["mode"] == "mock"
    assert result["number"].startswith("PRB")
    assert len(writes) == 1
