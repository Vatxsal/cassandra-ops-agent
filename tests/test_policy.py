"""Unit tests for the action policy (no Cassandra)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from opsagent.agent.policy import decide
from opsagent.db.models import ActionRecord

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _action(name: str, status: str = "executed") -> ActionRecord:
    return ActionRecord(
        incident_id=UUID(int=1),
        action_id=uuid4(),
        action_name=name,
        params={},
        risk="low",
        status=status,
        reason="test",
        created_at=NOW,
        updated_at=NOW,
    )


def test_unknown_action_is_rejected() -> None:
    decision = decide("do_the_thing", "staging", [], max_actions=3)
    assert decision.outcome == "reject"
    assert "unknown action" in decision.reason


def test_duplicate_action_is_rejected_any_status() -> None:
    previous = [_action("kill_runaway_process", status="failed")]
    decision = decide("kill_runaway_process", "staging", previous, max_actions=3)
    assert decision.outcome == "reject"
    assert decision.reason == "already tried"


def test_action_limit_reached() -> None:
    previous = [_action("clear_logs"), _action("expand_disk")]
    decision = decide("scale_up", "staging", previous, max_actions=2)
    assert decision.outcome == "reject"
    assert decision.reason == "action limit reached"


def test_duplicate_rule_runs_before_limit_rule() -> None:
    previous = [_action("clear_logs"), _action("expand_disk")]
    decision = decide("clear_logs", "staging", previous, max_actions=2)
    assert decision.outcome == "reject"
    assert decision.reason == "already tried"


def test_unknown_rule_runs_before_duplicate_rule() -> None:
    previous = [_action("bogus")]
    decision = decide("bogus", "staging", previous, max_actions=0)
    assert decision.outcome == "reject"
    assert "unknown action" in decision.reason


def test_low_risk_is_auto_on_prod_and_staging() -> None:
    for env in ("prod", "staging"):
        decision = decide("kill_runaway_process", env, [], max_actions=3)
        assert decision.outcome == "auto"


def test_medium_risk_needs_approval_on_prod() -> None:
    decision = decide("scale_up", "prod", [], max_actions=3)
    assert decision.outcome == "needs_approval"


def test_medium_risk_is_auto_on_staging() -> None:
    decision = decide("scale_up", "staging", [], max_actions=3)
    assert decision.outcome == "auto"


def test_limit_rule_runs_before_risk_rules() -> None:
    previous = [_action("clear_logs")]
    decision = decide("scale_up", "staging", previous, max_actions=1)
    assert decision.outcome == "reject"
    assert decision.reason == "action limit reached"
