"""End-to-end agent integration tests with Cassandra (MockLLM)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from opsagent.agent.llm import MockLLM
from opsagent.agent.loop import run_investigation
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


def _server_id() -> str:
    return f"test-{uuid.uuid4().hex[:10]}"


def _sample(server_id: str, ts: datetime, *, net: float, cpu: float) -> MetricSample:
    return MetricSample(
        server_id=server_id,
        bucket_day=ts.date(),
        ts=ts,
        cpu_pct=cpu,
        mem_pct=50.0,
        disk_pct=50.0,
        net_in_kbps=net,
        error_rate=0.05 if cpu >= 90 else 0.01,
    )


def _insert_initial_metrics(server_id: str, net: float, days: set) -> None:
    base = datetime.now(UTC).replace(microsecond=0)
    for offset in range(5):
        ts = base - timedelta(minutes=offset)
        days.add(ts.date())
        repo.insert_metric(_sample(server_id, ts, net=net, cpu=96.0))


def _make_sleep_fn(server_id: str, healthy: bool, days: set):
    def _sleep(_seconds: float) -> None:
        base = datetime.now(UTC)
        for index in range(3):
            ts = base + timedelta(seconds=index)
            days.add(ts.date())
            repo.insert_metric(_sample(server_id, ts, net=300.0, cpu=30.0 if healthy else 96.0))

    return _sleep


def _upsert_server(server_id: str, env: str) -> None:
    repo.upsert_server(
        Server(
            server_id=server_id,
            hostname=f"{server_id}.example.internal",
            env=env,
            server_role="web",
            region="asia-south1",
            status=ServerStatus.DEGRADED,
            updated_at=datetime.now(UTC).replace(microsecond=0),
        )
    )


def _cleanup(server_id: str, incident, days: set) -> None:
    session = get_session()
    if incident is not None:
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

    session.execute("DELETE FROM opsagent.servers WHERE server_id = %s", (server_id,))
    session.execute("DELETE FROM opsagent.faults WHERE server_id = %s", (server_id,))
    for day in days:
        session.execute(
            "DELETE FROM opsagent.metrics_by_server_day WHERE server_id = %s AND bucket_day = %s",
            (server_id, day),
        )


def _new_incident(server_id: str):
    return repo.create_incident(
        server_id,
        "high_cpu",
        "high",
        f"High CPU on {server_id}",
        "cpu stayed above 90%",
    )


def test_staging_runaway_resolves_with_one_action() -> None:
    server_id = _server_id()
    days: set = set()
    incident = None
    try:
        _upsert_server(server_id, "staging")
        repo.set_fault(
            Fault(
                server_id=server_id,
                fault_type=FaultType.HIGH_CPU,
                cause=FaultCause.RUNAWAY_PROCESS,
                severity=0.9,
                started_at=datetime.now(UTC),
            )
        )
        _insert_initial_metrics(server_id, net=400.0, days=days)
        incident = _new_incident(server_id)

        sleep_fn = _make_sleep_fn(server_id, healthy=True, days=days)
        result = run_investigation(incident.incident_id, MockLLM(), sleep_fn=sleep_fn)

        assert result.outcome == "resolved"
        actions = repo.list_actions(incident.incident_id)
        assert [action.action_name for action in actions] == ["kill_runaway_process"]
        assert actions[0].status == ActionStatus.EXECUTED

        assert repo.get_fault(server_id) is None
        stored = repo.get_incident(incident.incident_id)
        assert stored is not None
        assert stored.status == IncidentStatus.RESOLVED

        event_types = [event.event_type.value for event in repo.list_events(incident.incident_id)]
        for expected in (
            "action_proposed",
            "action_executed",
            "verification_passed",
            "resolved",
        ):
            assert expected in event_types
        assert (
            event_types.index("action_proposed")
            < event_types.index("action_executed")
            < event_types.index("verification_passed")
            < event_types.index("resolved")
        )
    finally:
        _cleanup(server_id, incident, days)


def test_prod_traffic_surge_needs_approval() -> None:
    server_id = _server_id()
    days: set = set()
    incident = None
    try:
        _upsert_server(server_id, "prod")
        repo.set_fault(
            Fault(
                server_id=server_id,
                fault_type=FaultType.HIGH_CPU,
                cause=FaultCause.TRAFFIC_SURGE,
                severity=0.9,
                started_at=datetime.now(UTC),
            )
        )
        _insert_initial_metrics(server_id, net=5000.0, days=days)
        incident = _new_incident(server_id)

        sleep_calls: list[float] = []
        result = run_investigation(
            incident.incident_id,
            MockLLM(),
            sleep_fn=sleep_calls.append,
        )

        assert result.outcome == "awaiting_approval"
        actions = repo.list_actions(incident.incident_id)
        assert [action.action_name for action in actions] == ["scale_up"]
        assert actions[0].status == ActionStatus.PENDING_APPROVAL

        stored = repo.get_incident(incident.incident_id)
        assert stored is not None
        assert stored.status == IncidentStatus.AWAITING_APPROVAL
        assert repo.get_fault(server_id) is not None
        assert sleep_calls == []
    finally:
        _cleanup(server_id, incident, days)


def test_staging_runaway_still_bad_escalates() -> None:
    server_id = _server_id()
    days: set = set()
    incident = None
    try:
        _upsert_server(server_id, "staging")
        repo.set_fault(
            Fault(
                server_id=server_id,
                fault_type=FaultType.HIGH_CPU,
                cause=FaultCause.RUNAWAY_PROCESS,
                severity=0.9,
                started_at=datetime.now(UTC),
            )
        )
        _insert_initial_metrics(server_id, net=400.0, days=days)
        incident = _new_incident(server_id)

        sleep_fn = _make_sleep_fn(server_id, healthy=False, days=days)
        result = run_investigation(incident.incident_id, MockLLM(), sleep_fn=sleep_fn)

        assert result.outcome == "escalated"
        actions = repo.list_actions(incident.incident_id)
        assert [action.action_name for action in actions] == [
            "kill_runaway_process",
            "restart_service",
        ]

        stored = repo.get_incident(incident.incident_id)
        assert stored is not None
        assert stored.status == IncidentStatus.ESCALATED
    finally:
        _cleanup(server_id, incident, days)
