"""Integration tests for the Cassandra repository (needs `docker compose up -d`)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta

import pytest

from opsagent.db import repo
from opsagent.db.models import (
    ActionStatus,
    Fault,
    FaultCause,
    FaultType,
    IncidentStatus,
    MetricSample,
    Server,
    ServerStatus,
)
from opsagent.db.session import get_session

pytestmark = pytest.mark.integration


def _now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


class Tracker:
    """Register ids created by a test so teardown can remove them."""

    def __init__(self) -> None:
        self.server_ids: list[str] = []
        self.incident_ids: list[uuid.UUID] = []
        self.metric_days: dict[str, set[date]] = {}

    def server(self) -> str:
        server_id = f"test-{uuid.uuid4().hex[:10]}"
        self.server_ids.append(server_id)
        self.metric_days[server_id] = set()
        return server_id

    def incident(self, incident) -> object:
        self.incident_ids.append(incident.incident_id)
        return incident

    def metric_day(self, server_id: str, day: date) -> None:
        self.metric_days.setdefault(server_id, set()).add(day)


@pytest.fixture
def track():
    tracker = Tracker()
    yield tracker

    session = get_session()
    for incident_id in tracker.incident_ids:
        incident = repo.get_incident(incident_id)
        if incident is not None:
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


def test_server_upsert_and_get(track: Tracker) -> None:
    server_id = track.server()
    now = _now()
    server = Server(
        server_id=server_id,
        hostname=f"{server_id}.example.internal",
        env="prod",
        server_role="web",
        region="asia-south1",
        status=ServerStatus.HEALTHY,
        updated_at=now,
    )

    repo.upsert_server(server)
    fetched = repo.get_server(server_id)
    assert fetched is not None
    assert fetched.server_id == server_id
    assert fetched.status == ServerStatus.HEALTHY
    assert fetched.updated_at == now

    repo.set_server_status(server_id, "degraded")
    updated = repo.get_server(server_id)
    assert updated is not None
    assert updated.status == ServerStatus.DEGRADED
    assert server_id in {s.server_id for s in repo.list_servers()}


def _sample(server_id: str, ts: datetime, cpu: float) -> MetricSample:
    return MetricSample(
        server_id=server_id,
        bucket_day=ts.date(),
        ts=ts,
        cpu_pct=cpu,
        mem_pct=50.0,
        disk_pct=55.0,
        net_in_kbps=200.0,
        error_rate=0.01,
    )


def test_metrics_insert_and_query(track: Tracker) -> None:
    server_id = track.server()
    now = _now()

    for offset, cpu in ((0, 90.0), (1, 80.0), (2, 70.0)):
        ts = now - timedelta(minutes=offset)
        track.metric_day(server_id, ts.date())
        repo.insert_metric(_sample(server_id, ts, cpu))

    latest = repo.get_latest_metrics(server_id, n=3)
    assert [s.cpu_pct for s in latest] == [90.0, 80.0, 70.0]
    assert all(latest[i].ts >= latest[i + 1].ts for i in range(len(latest) - 1))

    recent = repo.get_recent_metrics(server_id, minutes=15)
    assert {s.cpu_pct for s in recent} >= {90.0, 80.0, 70.0}
    assert all(recent[i].ts >= recent[i + 1].ts for i in range(len(recent) - 1))


def test_metrics_window_crosses_midnight(track: Tracker) -> None:
    server_id = track.server()
    now = _now()

    today_sample = _sample(server_id, now, 42.0)
    yesterday = now.date() - timedelta(days=1)
    yesterday_ts = datetime.combine(yesterday, time(23, 59), tzinfo=UTC)
    yesterday_sample = _sample(server_id, yesterday_ts, 99.0)
    for sample in (today_sample, yesterday_sample):
        track.metric_day(server_id, sample.bucket_day)
        repo.insert_metric(sample)

    recent = repo.get_recent_metrics(server_id, minutes=1500)
    timestamps = {s.ts for s in recent}
    assert yesterday_ts in timestamps
    assert any(s.cpu_pct == 99.0 for s in recent)
    assert today_sample.ts in timestamps


def test_fault_set_get_clear(track: Tracker) -> None:
    server_id = track.server()
    fault = Fault(
        server_id=server_id,
        fault_type=FaultType.HIGH_CPU,
        cause=FaultCause.TRAFFIC_SURGE,
        severity=0.9,
        started_at=_now(),
    )

    repo.set_fault(fault)
    fetched = repo.get_fault(server_id)
    assert fetched is not None
    assert fetched.fault_type == FaultType.HIGH_CPU
    assert fetched.cause == FaultCause.TRAFFIC_SURGE
    assert fetched.severity == pytest.approx(0.9)
    assert server_id in {f.server_id for f in repo.list_faults()}

    repo.clear_fault(server_id)
    assert repo.get_fault(server_id) is None


def test_incident_lifecycle(track: Tracker) -> None:
    server_id = track.server()
    incident = track.incident(
        repo.create_incident(
            server_id,
            "high_cpu",
            "high",
            "High CPU on test server",
            "cpu above threshold",
        )
    )

    assert incident.status == IncidentStatus.OPEN
    fetched = repo.get_incident(incident.incident_id)
    assert fetched is not None
    assert fetched.incident_id == incident.incident_id

    assert incident.incident_id in {i.incident_id for i in repo.list_open_incidents()}
    assert incident.incident_id in {
        i.incident_id for i in repo.list_recent_incidents(days=3, limit=50)
    }
    found = repo.find_open_incident(server_id, "high_cpu")
    assert found is not None
    assert found.incident_id == incident.incident_id

    repo.update_incident(incident.incident_id, status="investigating")
    investigating = repo.get_incident(incident.incident_id)
    assert investigating is not None
    assert investigating.status == IncidentStatus.INVESTIGATING

    repo.update_incident(
        incident.incident_id,
        status="resolved",
        resolution_summary="recovered",
    )
    resolved = repo.get_incident(incident.incident_id)
    assert resolved is not None
    assert resolved.status == IncidentStatus.RESOLVED
    assert resolved.resolution_summary == "recovered"
    assert resolved.resolved_at is not None

    assert incident.incident_id not in {i.incident_id for i in repo.list_open_incidents()}
    assert repo.find_open_incident(server_id, "high_cpu") is None
    assert incident.incident_id in {
        i.incident_id for i in repo.list_recent_incidents(days=3, limit=50)
    }


def test_events_appended_oldest_first(track: Tracker) -> None:
    server_id = track.server()
    incident = track.incident(
        repo.create_incident(server_id, "disk_full", "high", "Disk full", "disk above 90")
    )

    repo.add_event(incident.incident_id, "detector", "detected", {"disk_pct": 92.0})
    repo.add_event(incident.incident_id, "agent", "metrics_read", {"minutes": 15})
    repo.add_event(incident.incident_id, "agent", "diagnosed", {"diagnosis": "logs"})

    events = repo.list_events(incident.incident_id)
    assert len(events) == 3
    assert [e.event_type.value for e in events] == [
        "detected",
        "metrics_read",
        "diagnosed",
    ]
    assert events[0].payload == {"disk_pct": 92.0}
    assert events[1].payload == {"minutes": 15}
    assert events[2].payload == {"diagnosis": "logs"}
    assert all(events[i].ts < events[i + 1].ts for i in range(len(events) - 1))


def test_actions_create_update_list(track: Tracker) -> None:
    server_id = track.server()
    incident = track.incident(
        repo.create_incident(server_id, "disk_full", "high", "Disk full", "disk above 90")
    )

    action = repo.create_action(
        incident.incident_id,
        "clear_logs",
        {"path": "/var/log"},
        "low",
        "pending_approval",
        "free disk space",
    )
    assert action.params == {"path": "/var/log"}
    assert action.status == ActionStatus.PENDING_APPROVAL

    fetched = repo.get_action(incident.incident_id, action.action_id)
    assert fetched is not None
    assert fetched.action_name == "clear_logs"
    assert fetched.params == {"path": "/var/log"}
    assert incident.incident_id in {a.incident_id for a in repo.list_actions(incident.incident_id)}

    repo.update_action(
        incident.incident_id,
        action.action_id,
        status="approved",
        approved_by="alice",
    )
    approved = repo.get_action(incident.incident_id, action.action_id)
    assert approved is not None
    assert approved.status == ActionStatus.APPROVED
    assert approved.approved_by == "alice"

    repo.update_action(
        incident.incident_id,
        action.action_id,
        status="executed",
        result="removed 3GB",
    )
    executed = repo.get_action(incident.incident_id, action.action_id)
    assert executed is not None
    assert executed.status == ActionStatus.EXECUTED
    assert executed.result == "removed 3GB"
    assert executed.approved_by == "alice"
    assert len(repo.list_actions(incident.incident_id)) == 1
