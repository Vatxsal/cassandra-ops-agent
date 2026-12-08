"""Integration tests for the human approval flow (needs Cassandra)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest

from opsagent.agent.approvals import (
    ApprovalError,
    approve_action,
    list_pending_approvals,
    reject_action,
)
from opsagent.db import repo
from opsagent.db.models import (
    ActionStatus,
    Actor,
    EventType,
    Server,
    ServerStatus,
)
from opsagent.db.session import get_session

pytestmark = pytest.mark.integration


def _cleanup(server_id: str, incident) -> None:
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


@pytest.fixture
def case():
    server_id = f"test-{uuid.uuid4().hex[:10]}"
    repo.upsert_server(
        Server(
            server_id=server_id,
            hostname=f"{server_id}.example.internal",
            env="prod",
            server_role="web",
            region="asia-south1",
            status=ServerStatus.DEGRADED,
            updated_at=datetime.now(UTC).replace(microsecond=0),
        )
    )
    incident = repo.create_incident(
        server_id, "high_cpu", "high", "High CPU on test", "cpu above threshold"
    )
    yield server_id, incident
    _cleanup(server_id, incident)


def _pending_action(incident, name: str = "scale_up") -> object:
    return repo.create_action(
        incident.incident_id, name, {}, "medium", "pending_approval", "needs capacity"
    )


def test_approve_happy_path(case) -> None:
    _server_id, incident = case
    repo.update_incident(incident.incident_id, status="awaiting_approval")
    action = _pending_action(incident)

    approved = approve_action(incident.incident_id, action.action_id, "alice")

    assert approved.status == ActionStatus.APPROVED
    assert approved.approved_by == "alice"
    events = repo.list_events(incident.incident_id)
    approved_events = [event for event in events if event.event_type == EventType.APPROVED]
    assert len(approved_events) == 1
    assert approved_events[0].actor == Actor.HUMAN
    assert approved_events[0].payload == {"action": "scale_up", "user": "alice"}


def test_reject_happy_path(case) -> None:
    _server_id, incident = case
    repo.update_incident(incident.incident_id, status="awaiting_approval")
    action = _pending_action(incident)

    rejected = reject_action(
        incident.incident_id, action.action_id, "bob", "not during business hours"
    )

    assert rejected.status == ActionStatus.REJECTED
    assert rejected.approved_by == "bob"
    assert rejected.result == "not during business hours"
    events = repo.list_events(incident.incident_id)
    rejected_events = [event for event in events if event.event_type == EventType.REJECTED]
    assert len(rejected_events) == 1
    assert rejected_events[0].actor == Actor.HUMAN
    assert rejected_events[0].payload["action"] == "scale_up"
    assert rejected_events[0].payload["user"] == "bob"
    assert rejected_events[0].payload["reason"] == "not during business hours"


def test_approve_rejects_wrong_status(case) -> None:
    _server_id, incident = case
    action = repo.create_action(
        incident.incident_id, "scale_up", {}, "medium", "executed", "already ran"
    )
    with pytest.raises(ApprovalError):
        approve_action(incident.incident_id, action.action_id, "alice")


def test_reject_rejects_unknown_action(case) -> None:
    _server_id, incident = case
    with pytest.raises(ApprovalError):
        reject_action(incident.incident_id, uuid.uuid4(), "bob")


def test_list_pending_approvals(case) -> None:
    server_id, incident = case
    repo.update_incident(incident.incident_id, status="awaiting_approval")
    pending = _pending_action(incident)
    executed = repo.create_action(
        incident.incident_id, "restart_service", {}, "medium", "executed", "old"
    )

    rows = list_pending_approvals()
    matching = [row for row in rows if row.action_id == pending.action_id]
    assert len(matching) == 1
    row = matching[0]
    assert row.incident_id == incident.incident_id
    assert row.server_id == server_id
    assert row.incident_type == "high_cpu"
    assert row.action_name == "scale_up"
    assert row.risk == "medium"
    assert row.reason == "needs capacity"
    assert row.created_at is not None
    assert all(existing.action_id != executed.action_id for existing in rows)
