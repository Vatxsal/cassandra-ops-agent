"""Unit tests for simulated actions (repo monkeypatched, no Cassandra)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from opsagent.agent import actions as actions_module
from opsagent.agent.actions import ACTIONS, execute_action
from opsagent.db.models import Fault, FaultCause, FaultType

NOW = datetime(2026, 1, 1, tzinfo=UTC)
FAULT_KEYS = (
    "high_cpu_runaway",
    "high_cpu_traffic",
    "disk_full",
    "service_down",
    "memory_leak",
)


def _fault(key: str) -> Fault:
    mapping = {
        "high_cpu_runaway": (FaultType.HIGH_CPU, FaultCause.RUNAWAY_PROCESS),
        "high_cpu_traffic": (FaultType.HIGH_CPU, FaultCause.TRAFFIC_SURGE),
        "disk_full": (FaultType.DISK_FULL, FaultCause.DEFAULT),
        "service_down": (FaultType.SERVICE_DOWN, FaultCause.DEFAULT),
        "memory_leak": (FaultType.MEMORY_LEAK, FaultCause.DEFAULT),
    }
    fault_type, cause = mapping[key]
    return Fault(
        server_id="test-srv",
        fault_type=fault_type,
        cause=cause,
        severity=0.9,
        started_at=NOW,
    )


def _row(*true_keys: str) -> dict[str, bool]:
    return {key: key in true_keys for key in FAULT_KEYS}


EXPECTED = {
    "kill_runaway_process": _row("high_cpu_runaway"),
    "clear_logs": _row("disk_full"),
    "scale_up": _row("high_cpu_traffic"),
    "expand_disk": _row("disk_full"),
    "restart_service": _row("high_cpu_runaway", "high_cpu_traffic", "service_down", "memory_leak"),
}

CASES = [
    (action_name, fault_key, EXPECTED[action_name][fault_key])
    for action_name in ACTIONS
    for fault_key in FAULT_KEYS
]


def test_actions_table_matches_design() -> None:
    assert set(ACTIONS) == {
        "kill_runaway_process",
        "clear_logs",
        "scale_up",
        "expand_disk",
        "restart_service",
    }
    assert ACTIONS["kill_runaway_process"].risk == "low"
    assert ACTIONS["clear_logs"].risk == "low"
    assert ACTIONS["scale_up"].risk == "medium"
    assert ACTIONS["expand_disk"].risk == "medium"
    assert ACTIONS["restart_service"].risk == "medium"


@pytest.mark.parametrize(("action_name", "fault_key", "expected"), CASES)
def test_action_fault_matrix(monkeypatch, action_name: str, fault_key: str, expected: bool) -> None:
    fault = _fault(fault_key)
    cleared = {"count": 0, "server": None}

    def fake_get_fault(server_id: str) -> Fault:
        return fault

    def fake_clear_fault(server_id: str) -> None:
        cleared["count"] += 1
        cleared["server"] = server_id

    monkeypatch.setattr(actions_module.repo, "get_fault", fake_get_fault)
    monkeypatch.setattr(actions_module.repo, "clear_fault", fake_clear_fault)

    result = execute_action("test-srv", action_name)

    assert result.success is True
    if expected:
        assert cleared["count"] == 1
        assert cleared["server"] == "test-srv"
        assert result.effect == f"cleared {fault.fault_type.value} fault"
    else:
        assert cleared["count"] == 0
        assert result.effect == "no effect on the current condition"


def test_no_fault_means_no_effect(monkeypatch) -> None:
    monkeypatch.setattr(actions_module.repo, "get_fault", lambda server_id: None)
    monkeypatch.setattr(
        actions_module.repo,
        "clear_fault",
        lambda server_id: pytest.fail("clear_fault should not be called"),
    )
    result = execute_action("test-srv", "clear_logs")
    assert result.success is True
    assert result.effect == "no effect on the current condition"


def test_unknown_action_raises() -> None:
    with pytest.raises(ValueError):
        execute_action("test-srv", "not_a_real_action")
