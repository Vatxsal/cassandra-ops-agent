"""End-to-end worker integration tests with Cassandra (MockLLM)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from opsagent.agent.approvals import approve_action, reject_action
from opsagent.agent.llm import MockLLM
from opsagent.agent.worker import process_incident
from opsagent.db import repo
from opsagent.db.models import (
    ActionStatus,
    Actor,
    EventType,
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


def _insert_initial_metrics(server_id: str, net: float, days: set) -> None:
    base = datetime.now(UTC).replace(microsecond=0)
    for offset in range(5):
        ts = base - timedelta(minutes=offset)
        days.add(ts.date())
        repo.insert_metric(
            MetricSample(
                server_id=server_id,
                bucket_day=ts.date(),
                ts=ts,
                cpu_pct=96.0,
                mem_pct=50.0,
                disk_pct=50.0,
                net_in_kbps=net,
                error_rate=0.05,
            )
        )


def _make_sleep_fn(server_id: str, days: set):
    def _sleep(_seconds: float) -> None:
        base = datetime.now(UTC)
        for index in range(3):
            ts = base + timedelta(seconds=index)
            days.add(ts.date())
            repo.insert_metric(
                MetricSample(
                    server_id=server_id,
                    bucket_day=ts.date(),
                    ts=ts,
                    cpu_pct=30.0,
                    mem_pct=50.0,
                    disk_pct=50.0,
                    net_in_kbps=300.0,
                    error_rate=0.01,
                )
            )

    return _sleep


def _setup(env: str, cause: FaultCause, net: float):
    server_id = f"test-{uuid.uuid4().hex[:10]}"
    days: set = set()
    now = datetime.now(UTC).replace(microsecond=0)
    repo.upsert_server(
        Server(
            server_id=server_id,
            hostname=f"{server_id}.example.internal",
            env=env,
            server_role="web",
            region="asia-south1",
            status=ServerStatus.DEGRADED,
            updated_at=now,
        )
    )
    repo.set_fault(
        Fault(
            server_id=server_id,
            fault_type=FaultType.HIGH_CPU,
            cause=cause,
            severity=0.9,
            started_at=now,
        )
    )
    _insert_initial_metrics(server_id, net=net, days=days)
    incident = repo.create_incident(
        server_id, "high_cpu", "high", f"High CPU on {server_id}", "cpu above threshold"
    )
    return server_id, incident, days


def _cleanup(server_id: str, incident, days: set) -> None:
    session = get_session()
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
    session.execute("DELETE FROM opsagent.incidents_by_id WHERE incident_id = %s", (incident_id,))
    session.execute("DELETE FROM opsagent.incident_events WHERE incident_id = %s", (incident_id,))
    session.execute(
        "DELETE FROM opsagent.actions_by_incident WHERE incident_id = %s", (incident_id,)
    )
    session.execute("DELETE FROM opsagent.servers WHERE server_id = %s", (server_id,))
    session.execute("DELETE FROM opsagent.faults WHERE server_id = %s", (server_id,))
    for day in days:
        session.execute(
            "DELETE FROM opsagent.metrics_by_server_day WHERE server_id = %s AND bucket_day = %s",
            (server_id, day),
        )


def test_open_staging_incident_resolves() -> None:
    server_id, incident, days = _setup("staging", FaultCause.RUNAWAY_PROCESS, 400.0)
    try:
        summary = process_incident(incident, MockLLM(), sleep_fn=_make_sleep_fn(server_id, days))
        assert "resolved" in summary

        stored = repo.get_incident(incident.incident_id)
        assert stored is not None
        assert stored.status == IncidentStatus.RESOLVED

        actions = repo.list_actions(incident.incident_id)
        assert [action.action_name for action in actions] == ["kill_runaway_process"]
        assert actions[0].status == ActionStatus.EXECUTED
        assert repo.get_fault(server_id) is None
    finally:
        _cleanup(server_id, incident, days)


def test_prod_incident_needs_approval_then_resolves_after_approve() -> None:
    server_id, incident, days = _setup("prod", FaultCause.TRAFFIC_SURGE, 5000.0)
    try:
        sleep_fn = _make_sleep_fn(server_id, days)

        first = process_incident(incident, MockLLM(), sleep_fn=sleep_fn)
        assert "awaiting_approval" in first

        stored = repo.get_incident(incident.incident_id)
        assert stored is not None
        assert stored.status == IncidentStatus.AWAITING_APPROVAL
        actions = repo.list_actions(incident.incident_id)
        assert [action.action_name for action in actions] == ["scale_up"]
        assert actions[0].status == ActionStatus.PENDING_APPROVAL

        second = process_incident(stored, MockLLM(), sleep_fn=sleep_fn)
        assert "no action" in second
        still_pending = repo.get_incident(incident.incident_id)
        assert still_pending is not None
        assert still_pending.status == IncidentStatus.AWAITING_APPROVAL

        approve_action(incident.incident_id, actions[0].action_id, "vatxsal")
        stored = repo.get_incident(incident.incident_id)
        assert stored is not None

        third = process_incident(stored, MockLLM(), sleep_fn=sleep_fn)
        assert "resolved" in third

        resolved = repo.get_incident(incident.incident_id)
        assert resolved is not None
        assert resolved.status == IncidentStatus.RESOLVED
        actions = repo.list_actions(incident.incident_id)
        assert actions[0].status == ActionStatus.EXECUTED
        assert repo.get_fault(server_id) is None
    finally:
        _cleanup(server_id, incident, days)


def test_prod_incident_rejected_escalates() -> None:
    server_id, incident, days = _setup("prod", FaultCause.TRAFFIC_SURGE, 5000.0)
    try:
        sleep_fn = _make_sleep_fn(server_id, days)
        first = process_incident(incident, MockLLM(), sleep_fn=sleep_fn)
        assert "awaiting_approval" in first

        actions = repo.list_actions(incident.incident_id)
        reject_action(
            incident.incident_id,
            actions[0].action_id,
            "vatxsal",
            "not during business hours",
        )
        stored = repo.get_incident(incident.incident_id)
        assert stored is not None

        second = process_incident(stored, MockLLM(), sleep_fn=sleep_fn)
        assert "human rejected" in second

        escalated = repo.get_incident(incident.incident_id)
        assert escalated is not None
        assert escalated.status == IncidentStatus.ESCALATED
        assert escalated.resolution_summary == "Escalated: human rejected scale_up"

        events = repo.list_events(incident.incident_id)
        escalated_events = [event for event in events if event.event_type == EventType.ESCALATED]
        assert escalated_events
        assert escalated_events[-1].actor == Actor.SYSTEM
    finally:
        _cleanup(server_id, incident, days)


def test_stale_verifying_incident_escalates() -> None:
    server_id, incident, days = _setup("staging", FaultCause.RUNAWAY_PROCESS, 400.0)
    try:
        repo.update_incident(incident.incident_id, status="verifying")
        repo.set_incident_updated_at(
            incident.incident_id, datetime.now(UTC) - timedelta(seconds=310)
        )
        stored = repo.get_incident(incident.incident_id)
        assert stored is not None
        assert stored.status == IncidentStatus.VERIFYING

        summary = process_incident(stored, MockLLM(), sleep_fn=_make_sleep_fn(server_id, days))
        assert "stale" in summary

        escalated = repo.get_incident(incident.incident_id)
        assert escalated is not None
        assert escalated.status == IncidentStatus.ESCALATED
        assert escalated.resolution_summary == "Escalated: stale run, no progress for 5 minutes"

        events = repo.list_events(incident.incident_id)
        escalated_events = [event for event in events if event.event_type == EventType.ESCALATED]
        assert escalated_events
        assert escalated_events[-1].actor == Actor.SYSTEM
    finally:
        _cleanup(server_id, incident, days)
