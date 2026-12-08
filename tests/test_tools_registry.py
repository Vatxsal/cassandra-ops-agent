"""Unit tests for tool dispatch safety (no Cassandra)."""

from __future__ import annotations

import uuid

from opsagent.agent import tools as tools_module
from opsagent.agent.llm import ToolCall
from opsagent.agent.tools import ToolRegistry


def test_wrong_incident_id_is_rejected_before_db_access(monkeypatch) -> None:
    registry = ToolRegistry(uuid.uuid4())
    other = uuid.uuid4()
    calls = {"get_incident": 0, "update_incident": 0, "add_event": 0}

    monkeypatch.setattr(
        tools_module.repo,
        "get_incident",
        lambda *args, **kwargs: calls.__setitem__("get_incident", calls["get_incident"] + 1),
    )
    monkeypatch.setattr(
        tools_module.repo,
        "update_incident",
        lambda *args, **kwargs: calls.__setitem__("update_incident", calls["update_incident"] + 1),
    )
    monkeypatch.setattr(
        tools_module.repo,
        "add_event",
        lambda *args, **kwargs: calls.__setitem__("add_event", calls["add_event"] + 1),
    )

    get_result = registry.execute(
        ToolCall(id="call_1", name="get_incident", args={"incident_id": str(other)})
    )
    diagnosis_result = registry.execute(
        ToolCall(
            id="call_2",
            name="record_diagnosis",
            args={"incident_id": str(other), "diagnosis": "x", "confidence": 0.5},
        )
    )

    assert "error" in get_result
    assert "error" in diagnosis_result
    assert calls == {"get_incident": 0, "update_incident": 0, "add_event": 0}


def test_unknown_tool_name_returns_error() -> None:
    registry = ToolRegistry(uuid.uuid4())
    result = registry.execute(ToolCall(id="call_1", name="not_a_real_tool", args={}))
    assert "error" in result
    assert "unknown tool" in result["error"].lower()
