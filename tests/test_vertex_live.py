"""Live Vertex AI investigation test (requires real GCP credentials + Cassandra)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from opsagent.agent.llm import VertexLLM
from opsagent.agent.loop import run_investigation
from opsagent.db import repo
from opsagent.db.models import (
    Fault,
    FaultCause,
    FaultType,
    MetricSample,
    Server,
    ServerStatus,
)
from opsagent.db.session import get_session

pytestmark = pytest.mark.vertex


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


def test_vertex_investigation_resolves_runaway_process() -> None:
    server_id = f"test-{uuid.uuid4().hex[:10]}"
    days: set = set()
    incident = None
    base = datetime.now(UTC).replace(microsecond=0)

    repo.upsert_server(
        Server(
            server_id=server_id,
            hostname=f"{server_id}.example.internal",
            env="staging",
            server_role="web",
            region="asia-south1",
            status=ServerStatus.DEGRADED,
            updated_at=base,
        )
    )
    repo.set_fault(
        Fault(
            server_id=server_id,
            fault_type=FaultType.HIGH_CPU,
            cause=FaultCause.RUNAWAY_PROCESS,
            severity=0.9,
            started_at=base,
        )
    )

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
                net_in_kbps=400.0,
                error_rate=0.05,
            )
        )

    incident = repo.create_incident(
        server_id,
        "high_cpu",
        "high",
        f"High CPU on {server_id}",
        "cpu stayed above threshold",
    )

    def sleep_fn(_seconds: float) -> None:
        healthy_base = datetime.now(UTC)
        for index in range(3):
            ts = healthy_base + timedelta(seconds=index)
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

    try:
        result = run_investigation(incident.incident_id, VertexLLM(), sleep_fn=sleep_fn)

        assert result.outcome == "resolved"
        events = repo.list_events(incident.incident_id)
        event_types = {event.event_type.value for event in events}
        assert {"skill_loaded", "metrics_read", "diagnosed"} <= event_types
    finally:
        _cleanup(server_id, incident, days)
