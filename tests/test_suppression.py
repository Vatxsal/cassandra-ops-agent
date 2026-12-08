"""Unit tests for escalation flap suppression (no Cassandra)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from opsagent.db.models import Incident
from opsagent.detector.suppression import is_suppressed

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
COOLDOWN = 30
_UNSET = object()


def _incident(
    *,
    server_id: str = "web-01",
    incident_type: str = "high_cpu",
    status: str = "escalated",
    resolved_at: datetime | None | object = _UNSET,
) -> Incident:
    if resolved_at is _UNSET:
        resolved_at = NOW - timedelta(minutes=5) if status == "escalated" else None
    return Incident(
        incident_id=uuid4(),
        server_id=server_id,
        incident_type=incident_type,
        severity="high",
        title="test",
        description="test",
        status=status,
        created_at=NOW - timedelta(hours=1),
        updated_at=NOW,
        resolved_at=resolved_at,
    )


def test_suppressed_inside_cooldown() -> None:
    incidents = [_incident(resolved_at=NOW - timedelta(minutes=10))]
    assert is_suppressed(incidents, "web-01", "high_cpu", NOW, COOLDOWN) is True


def test_suppresses_at_cooldown_boundary() -> None:
    incidents = [_incident(resolved_at=NOW - timedelta(minutes=COOLDOWN))]
    assert is_suppressed(incidents, "web-01", "high_cpu", NOW, COOLDOWN) is True


def test_not_suppressed_after_cooldown() -> None:
    incidents = [_incident(resolved_at=NOW - timedelta(minutes=31))]
    assert is_suppressed(incidents, "web-01", "high_cpu", NOW, COOLDOWN) is False


def test_other_server_does_not_suppress() -> None:
    incidents = [_incident(server_id="web-02", resolved_at=NOW - timedelta(minutes=5))]
    assert is_suppressed(incidents, "web-01", "high_cpu", NOW, COOLDOWN) is False


def test_other_type_does_not_suppress() -> None:
    incidents = [_incident(incident_type="disk_full", resolved_at=NOW - timedelta(minutes=5))]
    assert is_suppressed(incidents, "web-01", "high_cpu", NOW, COOLDOWN) is False


def test_resolved_incident_does_not_suppress() -> None:
    incidents = [_incident(status="resolved", resolved_at=NOW - timedelta(minutes=5))]
    assert is_suppressed(incidents, "web-01", "high_cpu", NOW, COOLDOWN) is False


def test_escalated_without_resolved_at_does_not_suppress() -> None:
    incidents = [_incident(status="escalated", resolved_at=None)]
    assert is_suppressed(incidents, "web-01", "high_cpu", NOW, COOLDOWN) is False


def test_empty_list_does_not_suppress() -> None:
    assert is_suppressed([], "web-01", "high_cpu", NOW, COOLDOWN) is False
