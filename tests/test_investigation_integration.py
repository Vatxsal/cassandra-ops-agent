"""Integration test for the investigation loop (needs Cassandra running)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from opsagent.agent.llm import MockLLM
from opsagent.agent.loop import run_investigation
from opsagent.db import repo
from opsagent.db.models import (
    IncidentStatus,
    MetricSample,
    Server,
    ServerStatus,
)
from opsagent.db.session import get_session

pytestmark = pytest.mark.integration


def _cleanup(server_id: str, incident, metric_days: set) -> None:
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
    for day in metric_days:
        session.execute(
            "DELETE FROM opsagent.metrics_by_server_day WHERE server_id = %s AND bucket_day = %s",
            (server_id, day),
        )


def test_investigation_records_events_and_diagnosis() -> None:
    server_id = f"test-{uuid.uuid4().hex[:10]}"
    now = datetime.now(UTC).replace(microsecond=0)
    metric_days: set = set()
    incident = None

    repo.upsert_server(
        Server(
            server_id=server_id,
            hostname=f"{server_id}.example.internal",
            env="prod",
            server_role="web",
            region="asia-south1",
            status=ServerStatus.DEGRADED,
            updated_at=now,
        )
    )

    try:
        for offset in range(5):
            ts = now - timedelta(minutes=offset)
            metric_days.add(ts.date())
            repo.insert_metric(
                MetricSample(
                    server_id=server_id,
                    bucket_day=ts.date(),
                    ts=ts,
                    cpu_pct=96.0,
                    mem_pct=50.0,
                    disk_pct=50.0,
                    net_in_kbps=5000.0,
                    error_rate=0.05,
                )
            )

        incident = repo.create_incident(
            server_id,
            "high_cpu",
            "high",
            "High CPU on test server",
            "cpu stayed above threshold",
        )

        result = run_investigation(incident.incident_id, MockLLM())

        assert result.finished is True
        assert result.steps >= 1
        assert result.diagnosis
        assert result.outcome == "awaiting_approval"

        events = repo.list_events(incident.incident_id)
        event_types = [event.event_type.value for event in events]
        assert event_types[:4] == [
            "investigation_started",
            "skill_loaded",
            "metrics_read",
            "diagnosed",
        ]
        assert "action_proposed" in event_types
        assert "approval_requested" in event_types

        stored = repo.get_incident(incident.incident_id)
        assert stored is not None
        assert stored.status == IncidentStatus.AWAITING_APPROVAL
        assert stored.diagnosis
    finally:
        _cleanup(server_id, incident, metric_days)
