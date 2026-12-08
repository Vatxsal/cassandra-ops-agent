"""Unit tests for the API (repo/routers monkeypatched, no Cassandra)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient

from opsagent.agent.approvals import ActionNotFoundError, ApprovalError
from opsagent.api import main as main_module
from opsagent.api.main import app
from opsagent.api.routers import approvals as approvals_router
from opsagent.config import Settings
from opsagent.db import repo
from opsagent.db.models import MetricSample, Server, ServerStatus

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
client = TestClient(app)


def _server(server_id: str = "srv-1") -> Server:
    return Server(
        server_id=server_id,
        hostname=f"{server_id}.example.internal",
        env="prod",
        server_role="web",
        region="asia-south1",
        status=ServerStatus.HEALTHY,
        updated_at=NOW,
    )


def _sample(offset_minutes: int, cpu: float) -> MetricSample:
    ts = NOW - timedelta(minutes=offset_minutes)
    return MetricSample(
        server_id="srv-1",
        bucket_day=ts.date(),
        ts=ts,
        cpu_pct=cpu,
        mem_pct=50.0,
        disk_pct=50.0,
        net_in_kbps=200.0,
        error_rate=0.01,
    )


def test_health_never_raises(monkeypatch) -> None:
    def boom(server_id: str):
        raise RuntimeError("cassandra down")

    monkeypatch.setattr(repo, "get_server", boom)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "cassandra": False}


def test_unknown_server_404(monkeypatch) -> None:
    monkeypatch.setattr(repo, "get_server", lambda server_id: None)
    response = client.get("/api/servers/nope/metrics")
    assert response.status_code == 404


def test_minutes_validation() -> None:
    assert client.get("/api/servers/srv-1/metrics", params={"minutes": 0}).status_code == 422
    assert client.get("/api/servers/srv-1/metrics", params={"minutes": 500}).status_code == 422


def test_metrics_oldest_first(monkeypatch) -> None:
    monkeypatch.setattr(repo, "get_server", lambda server_id: _server())
    newest = _sample(0, 90.0)
    older = _sample(1, 80.0)
    monkeypatch.setattr(repo, "get_recent_metrics", lambda server_id, minutes: [newest, older])

    response = client.get("/api/servers/srv-1/metrics", params={"minutes": 15})
    assert response.status_code == 200
    body = response.json()
    assert [row["cpu_pct"] for row in body] == [80.0, 90.0]
    assert datetime.fromisoformat(body[0]["ts"]) == older.ts
    assert datetime.fromisoformat(body[1]["ts"]) == newest.ts


def test_api_key_required_and_health_open(monkeypatch) -> None:
    secure_settings = Settings(api_key="secret")
    monkeypatch.setattr(main_module, "get_settings", lambda: secure_settings)
    monkeypatch.setattr(repo, "get_server", lambda server_id: None)
    monkeypatch.setattr(repo, "list_open_incidents", list)
    secure_app = main_module.create_app()
    secure_client = TestClient(secure_app)

    assert secure_client.get("/api/approvals/pending").status_code == 401
    assert (
        secure_client.get("/api/approvals/pending", headers={"X-API-Key": "secret"}).status_code
        == 200
    )
    assert secure_client.get("/api/health").status_code == 200


def _raise_not_found(*args, **kwargs):
    raise ActionNotFoundError("missing")


def _raise_conflict(*args, **kwargs):
    raise ApprovalError("conflict")


def test_approve_error_mapping(monkeypatch) -> None:
    incident_id = uuid4()
    action_id = uuid4()
    path = f"/api/incidents/{incident_id}/actions/{action_id}/approve"

    monkeypatch.setattr(approvals_router, "approve_action", _raise_not_found)
    assert client.post(path, json={"user": "alice"}).status_code == 404

    monkeypatch.setattr(approvals_router, "approve_action", _raise_conflict)
    assert client.post(path, json={"user": "alice"}).status_code == 409


def test_reject_error_mapping(monkeypatch) -> None:
    incident_id = uuid4()
    action_id = uuid4()
    path = f"/api/incidents/{incident_id}/actions/{action_id}/reject"

    monkeypatch.setattr(approvals_router, "reject_action", _raise_not_found)
    assert client.post(path, json={"user": "bob"}).status_code == 404

    monkeypatch.setattr(approvals_router, "reject_action", _raise_conflict)
    assert client.post(path, json={"user": "bob"}).status_code == 409


def test_invalid_incident_uuid_is_422() -> None:
    assert client.get("/api/incidents/not-a-uuid").status_code == 422


def test_incident_list_validation() -> None:
    assert client.get("/api/incidents", params={"limit": 0}).status_code == 422
    assert client.get("/api/incidents", params={"limit": 201}).status_code == 422
    assert client.get("/api/incidents", params={"days": 0}).status_code == 422
    assert client.get("/api/incidents", params={"days": 8}).status_code == 422
