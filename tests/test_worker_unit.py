"""Unit tests for the worker's pure next-step decision logic."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from opsagent.agent.worker import next_step
from opsagent.db.models import ActionRecord, IncidentStatus

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def _action(name: str = "scale_up", status: str = "pending_approval") -> ActionRecord:
    return ActionRecord(
        incident_id=UUID(int=1),
        action_id=uuid4(),
        action_name=name,
        params={},
        risk="medium",
        status=status,
        reason="test",
        created_at=NOW,
        updated_at=NOW,
    )


def test_open_investigates() -> None:
    assert next_step(IncidentStatus.OPEN, [], NOW, NOW) == "investigate"


def test_awaiting_approval_with_approved_action_executes() -> None:
    actions = [_action(status="approved")]
    assert next_step(IncidentStatus.AWAITING_APPROVAL, actions, NOW, NOW) == ("execute_and_resume")


def test_awaiting_approval_with_newest_rejected_escalates() -> None:
    actions = [_action(status="executed"), _action(status="rejected")]
    assert next_step(IncidentStatus.AWAITING_APPROVAL, actions, NOW, NOW) == ("escalate_rejected")


def test_awaiting_approval_with_pending_action_waits() -> None:
    actions = [_action(status="pending_approval")]
    assert next_step(IncidentStatus.AWAITING_APPROVAL, actions, NOW, NOW) == "wait"


def test_approved_rule_runs_before_rejected_rule() -> None:
    actions = [_action(status="approved"), _action(status="rejected")]
    assert next_step(IncidentStatus.AWAITING_APPROVAL, actions, NOW, NOW) == ("execute_and_resume")


def test_fresh_investigating_waits() -> None:
    updated_at = NOW - timedelta(seconds=299)
    assert next_step(IncidentStatus.INVESTIGATING, [], updated_at, NOW) == "wait"


def test_stale_investigating_escalates() -> None:
    updated_at = NOW - timedelta(seconds=301)
    assert next_step(IncidentStatus.INVESTIGATING, [], updated_at, NOW) == "escalate_stale"


@pytest.mark.parametrize("status", [IncidentStatus.REMEDIATING, IncidentStatus.VERIFYING])
def test_stale_other_active_states_escalate(status: IncidentStatus) -> None:
    updated_at = NOW - timedelta(minutes=10)
    assert next_step(status, [], updated_at, NOW) == "escalate_stale"


@pytest.mark.parametrize("status", [IncidentStatus.RESOLVED, IncidentStatus.ESCALATED])
def test_terminal_states_wait(status: IncidentStatus) -> None:
    assert next_step(status, [], NOW - timedelta(days=1), NOW) == "wait"


def test_unknown_status_waits() -> None:
    assert next_step("not_a_status", [], NOW, NOW) == "wait"
