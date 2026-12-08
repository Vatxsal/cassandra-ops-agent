"""Integration tests for the API against Cassandra (needs Cassandra running)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from opsagent.api.main import app
from opsagent.db import repo
from opsagent.db.models import (
    Actor,
    EventType,
    MetricSample,
    Server,
    ServerStatus,
)
from opsagent.db.session import get_session

pytestmark = pytest.mark.integration

client = TestClient(app)


class Tracker:
    def __init__(self) -> None:
        self.server_ids: list[str] = []
        self.incidents: list = []
        self.metric_days: dict[str, set] = {}

    def server(self) -> str:
        server_id = f"test-{uuid.uuid4().hex[:10]}"
        self.server_ids.append(server_id)
        self.metric_days[server_id] = set()
        return server_id

    def incident(self, incident) -> object:
        self.incidents.append(incident)
        return incident

    def metric_day(self, server_id: str, day) -> None:
        self.metric_days.setdefault(server_id, set()).add(day)


@pytest.fixture
def track():
    tracker = Tracker()
    yield tracker

    session = get_session()
    for incident in tracker.incidents:
        incident_id = incident.incident_id
        session.execute(
            "DELETE FROM opsagent.open_incidents "
            "WHERE shard = %s AND created_at = %s AND incident_id = %s",
            (incident_id.int % 4, incident.created_at, incident_id),
        )
        session.execute(
            "DELETE FROM opsagent.incidents_by_day "
            "WHERE bucket_day = %s AND created_at = %s AND incident_id = %s",
            (incident.created_at.date(), incident.created_at, incident_id),
        )
        session.execute(
            "DELETE FROM opsagent.incidents_by_id WHERE incident_id = %s", (incident_id,)
        )
        session.execute(
            "DELETE FROM opsagent.incident_events WHERE incident_id = %s", (incident_id,)
        )
        session.execute(
            "DELETE FROM opsagent.actions_by_incident WHERE incident_id = %s",
            (incident_id,),
        )

    for server_id in tracker.server_ids:
        session.execute("DELETE FROM opsagent.servers WHERE server_id = %s", (server_id,))
        session.execute("DELETE FROM opsagent.faults WHERE server_id = %s", (server_id,))
        for day in tracker.metric_days.get(server_id, set()):
            session.execute(
                "DELETE FROM opsagent.metrics_by_server_day "
                "WHERE server_id = %s AND bucket_day = %s",
                (server_id, day),
            )


def _server(server_id: str, status: ServerStatus = ServerStatus.HEALTHY) -> Server:
    return Server(
        server_id=server_id,
        hostname=f"{server_id}.example.internal",
        env="prod",
        server_role="web",
        region="asia-south1",
        status=status,
        updated_at=datetime.now(UTC).replace(microsecond=0),
    )


def _metric(server_id: str, ts: datetime, cpu: float) -> MetricSample:
    return MetricSample(
        server_id=server_id,
        bucket_day=ts.date(),
        ts=ts,
        cpu_pct=cpu,
        mem_pct=50.0,
        disk_pct=50.0,
        net_in_kbps=200.0,
        error_rate=0.01,
    )


def test_servers_include_latest_metric(track: Tracker) -> None:
    server_id = track.server()
    repo.upsert_server(_server(server_id))
    base = datetime.now(UTC).replace(microsecond=0)
    older = base - timedelta(minutes=1)
    newer = base
    for ts, cpu in ((older, 40.0), (newer, 55.0)):
        track.metric_day(server_id, ts.date())
        repo.insert_metric(_metric(server_id, ts, cpu))

    response = client.get("/api/servers")
    assert response.status_code == 200
    row = next(item for item in response.json() if item["server_id"] == server_id)
    assert row["latest"] is not None
    assert datetime.fromisoformat(row["latest"]["ts"]) == newer
    assert row["latest"]["cpu_pct"] == 55.0
    assert row["open_incidents"] == 0


def test_incident_detail_pending_and_approve(track: Tracker) -> None:
    server_id = track.server()
    repo.upsert_server(_server(server_id))
    incident = track.incident(
        repo.create_incident(
            server_id, "high_cpu", "high", "High CPU on test", "cpu above threshold"
        )
    )
    repo.update_incident(incident.incident_id, status="awaiting_approval")
    repo.add_event(incident.incident_id, "detector", "detected", {"cpu_pct": 95.0})
    repo.add_event(incident.incident_id, "agent", "diagnosed", {"diagnosis": "surge"})
    repo.add_event(incident.incident_id, "agent", "note", {"text": "working"})
    action = repo.create_action(
        incident.incident_id, "scale_up", {}, "medium", "pending_approval", "capacity"
    )

    detail = client.get(f"/api/incidents/{incident.incident_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert [event["event_type"] for event in body["events"]] == [
        "detected",
        "diagnosed",
        "note",
    ]
    assert [item["action_name"] for item in body["actions"]] == ["scale_up"]

    pending = client.get("/api/approvals/pending").json()
    assert any(
        row["action_id"] == str(action.action_id)
        and row["incident_id"] == str(incident.incident_id)
        for row in pending
    )

    response = client.post(
        f"/api/incidents/{incident.incident_id}/actions/{action.action_id}/approve",
        json={"user": "alice"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["approved_by"] == "alice"

    events = repo.list_events(incident.incident_id)
    approved_events = [event for event in events if event.event_type == EventType.APPROVED]
    assert approved_events
    assert approved_events[0].actor == Actor.HUMAN
    assert approved_events[0].payload["user"] == "alice"


def test_reject_path(track: Tracker) -> None:
    server_id = track.server()
    repo.upsert_server(_server(server_id))
    incident = track.incident(
        repo.create_incident(
            server_id, "service_down", "critical", "Service down on test", "errors"
        )
    )
    repo.update_incident(incident.incident_id, status="awaiting_approval")
    action = repo.create_action(
        incident.incident_id, "restart_service", {}, "medium", "pending_approval", "restart"
    )

    response = client.post(
        f"/api/incidents/{incident.incident_id}/actions/{action.action_id}/reject",
        json={"user": "bob", "reason": "not during business hours"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert response.json()["result"] == "not during business hours"

    events = repo.list_events(incident.incident_id)
    rejected_events = [event for event in events if event.event_type == EventType.REJECTED]
    assert rejected_events
    assert rejected_events[0].actor == Actor.HUMAN
    assert rejected_events[0].payload["user"] == "bob"


def test_inject_and_clear_fault(track: Tracker) -> None:
    server_id = track.server()
    repo.upsert_server(_server(server_id))

    response = client.post(
        "/api/simulator/inject",
        json={
            "server_id": server_id,
            "fault_type": "high_cpu",
            "cause": "traffic_surge",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["fault_type"] == "high_cpu"
    assert body["cause"] == "traffic_surge"

    faults = client.get("/api/simulator/faults").json()
    assert any(fault["server_id"] == server_id for fault in faults)

    clear = client.post("/api/simulator/clear", json={"server_id": server_id})
    assert clear.status_code == 200
    assert clear.json() == {"cleared": True}
    assert repo.get_fault(server_id) is None


def test_inject_invalid_server_is_422(track: Tracker) -> None:
    response = client.post(
        "/api/simulator/inject",
        json={"server_id": "does-not-exist", "fault_type": "high_cpu"},
    )
    assert response.status_code == 422


def test_stats_counts_are_consistent(track: Tracker) -> None:
    baseline = client.get("/api/stats").json()
    server_id = track.server()
    repo.upsert_server(_server(server_id))

    resolved = track.incident(
        repo.create_incident(server_id, "high_cpu", "high", "resolved case", "desc")
    )
    repo.update_incident(resolved.incident_id, status="resolved", resolution_summary="fixed")
    escalated = track.incident(
        repo.create_incident(server_id, "disk_full", "high", "escalated case", "desc")
    )
    repo.update_incident(escalated.incident_id, status="escalated", resolution_summary="escalated")

    after = client.get("/api/stats").json()
    base_counts = baseline["incidents"]
    new_counts = after["incidents"]
    assert new_counts["total"] == base_counts["total"] + 2
    assert new_counts["resolved"] == base_counts["resolved"] + 1
    assert new_counts["escalated"] == base_counts["escalated"] + 1
    assert new_counts["open"] == base_counts["open"]
    assert after["avg_resolution_seconds"] is not None
