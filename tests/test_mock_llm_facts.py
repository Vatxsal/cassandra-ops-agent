"""Unit tests for extract_facts and every MockLLM decision-table row."""

from __future__ import annotations

import json

from opsagent.agent.llm import Message, MockLLM, ToolCall, extract_facts

INCIDENT_ID = "11111111-1111-1111-1111-111111111111"
SERVER_ID = "web-01"


def _system() -> Message:
    return Message(role="system", content="system")


def _incident(incident_type: str = "high_cpu", server_id: str = SERVER_ID) -> Message:
    data = {
        "incident_id": INCIDENT_ID,
        "server_id": server_id,
        "incident_type": incident_type,
        "severity": "high",
        "title": "test",
        "description": "test",
        "created_at": "2026-01-01T00:00:00+00:00",
    }
    return Message(role="user", content=json.dumps(data))


def _sample(net: float = 5000.0) -> dict:
    return {
        "server_id": SERVER_ID,
        "ts": "2026-01-01T00:00:00+00:00",
        "bucket_day": "2026-01-01",
        "cpu_pct": 96.0,
        "mem_pct": 50.0,
        "disk_pct": 50.0,
        "net_in_kbps": net,
        "error_rate": 0.05,
    }


def _step(
    messages: list[Message],
    call_id: str,
    name: str,
    args: dict,
    result: dict,
) -> None:
    messages.append(
        Message(
            role="assistant", content="", tool_calls=[ToolCall(id=call_id, name=name, args=args)]
        )
    )
    messages.append(
        Message(
            role="tool",
            content=json.dumps(result),
            tool_call_id=call_id,
            name=name,
        )
    )


def _up_to_metrics(cause: str = "traffic_surge") -> list[Message]:
    messages = [_system(), _incident()]
    _step(messages, "call_1", "load_skill", {"name": "x"}, {"name": "x", "body": "b"})
    net = 5000.0 if cause == "traffic_surge" else 400.0
    metrics = {
        "server_id": SERVER_ID,
        "minutes": 15,
        "count": 3,
        "stats": {},
        "samples": [_sample(net) for _ in range(3)],
    }
    _step(
        messages,
        "call_2",
        "get_recent_metrics",
        {"server_id": SERVER_ID, "minutes": 15},
        metrics,
    )
    return messages


def _up_to_diagnosis(cause: str = "traffic_surge") -> list[Message]:
    messages = _up_to_metrics(cause)
    diagnosis = f"High CPU on {SERVER_ID} caused by {cause}: cpu_pct=96.0%."
    _step(
        messages,
        "call_3",
        "record_diagnosis",
        {"incident_id": INCIDENT_ID, "diagnosis": diagnosis, "confidence": 0.9},
        {"recorded": True, "diagnosis": diagnosis, "confidence": 0.9},
    )
    return messages


def _next(messages: list[Message]):
    return MockLLM().generate(messages, [])


def test_row_a_loads_skill() -> None:
    response = _next([_system(), _incident()])
    assert [call.name for call in response.tool_calls] == ["load_skill"]
    assert response.tool_calls[0].id == "call_1"
    assert response.tool_calls[0].args["name"] == "high-cpu-triage"


def test_row_b_reads_metrics() -> None:
    messages = [_system(), _incident()]
    _step(messages, "call_1", "load_skill", {"name": "x"}, {"name": "x", "body": "b"})
    response = _next(messages)
    assert [call.name for call in response.tool_calls] == ["get_recent_metrics"]
    assert response.tool_calls[0].args == {"server_id": SERVER_ID, "minutes": 15}


def test_row_c_records_diagnosis() -> None:
    response = _next(_up_to_metrics("traffic_surge"))
    assert [call.name for call in response.tool_calls] == ["record_diagnosis"]
    assert "traffic_surge" in response.tool_calls[0].args["diagnosis"]


def test_row_d_resolved_stops() -> None:
    messages = _up_to_diagnosis()
    _step(
        messages,
        "call_4",
        "resolve_incident",
        {"incident_id": INCIDENT_ID, "summary": "x"},
        {"status": "resolved", "summary": "x"},
    )
    response = _next(messages)
    assert response.tool_calls == []
    assert "resolved" in (response.text or "").lower()


def test_row_e_awaiting_approval_stops() -> None:
    messages = _up_to_diagnosis()
    _step(
        messages,
        "call_4",
        "propose_action",
        {"incident_id": INCIDENT_ID, "action_name": "scale_up", "params": {}, "reason": "x"},
        {"status": "awaiting_approval", "action_id": "a"},
    )
    response = _next(messages)
    assert response.tool_calls == []
    assert response.text == "Waiting for human approval."


def test_row_f_policy_rejection_escalates() -> None:
    messages = _up_to_diagnosis()
    _step(
        messages,
        "call_4",
        "propose_action",
        {"incident_id": INCIDENT_ID, "action_name": "scale_up", "params": {}, "reason": "x"},
        {"status": "rejected_by_policy", "reason": "already tried"},
    )
    response = _next(messages)
    assert [call.name for call in response.tool_calls] == ["escalate_incident"]
    assert response.tool_calls[0].args["reason"] == "already tried"


def test_row_g_checks_recovery_after_executed_action() -> None:
    messages = _up_to_diagnosis()
    _step(
        messages,
        "call_4",
        "propose_action",
        {"incident_id": INCIDENT_ID, "action_name": "scale_up", "params": {}, "reason": "x"},
        {"status": "executed", "action_id": "a", "effect": "cleared high_cpu fault"},
    )
    response = _next(messages)
    assert [call.name for call in response.tool_calls] == ["check_recovery"]
    assert response.tool_calls[0].args["server_id"] == SERVER_ID


def test_row_h_passed_resolves() -> None:
    messages = _up_to_diagnosis("traffic_surge")
    _step(
        messages,
        "call_4",
        "propose_action",
        {"incident_id": INCIDENT_ID, "action_name": "scale_up", "params": {}, "reason": "x"},
        {"status": "executed", "action_id": "a", "effect": "cleared high_cpu fault"},
    )
    _step(
        messages,
        "call_5",
        "check_recovery",
        {"server_id": SERVER_ID},
        {"recovered": True, "failing": [], "details": {}},
    )
    response = _next(messages)
    assert [call.name for call in response.tool_calls] == ["resolve_incident"]
    summary = response.tool_calls[0].args["summary"]
    assert "scale_up" in summary
    assert "traffic_surge" in summary


def test_row_i_insufficient_escalates() -> None:
    messages = _up_to_diagnosis()
    _step(
        messages,
        "call_4",
        "propose_action",
        {"incident_id": INCIDENT_ID, "action_name": "scale_up", "params": {}, "reason": "x"},
        {"status": "executed", "action_id": "a", "effect": "x"},
    )
    _step(
        messages,
        "call_5",
        "check_recovery",
        {"server_id": SERVER_ID},
        {"recovered": False, "reason": "insufficient_samples"},
    )
    response = _next(messages)
    assert [call.name for call in response.tool_calls] == ["escalate_incident"]
    assert response.tool_calls[0].args["reason"] == "no fresh metrics after the action"


def test_row_j_first_action_for_traffic_surge() -> None:
    response = _next(_up_to_diagnosis("traffic_surge"))
    assert [call.name for call in response.tool_calls] == ["propose_action"]
    assert response.tool_calls[0].args["action_name"] == "scale_up"


def test_row_j_first_action_for_runaway_process() -> None:
    response = _next(_up_to_diagnosis("runaway_process"))
    assert [call.name for call in response.tool_calls] == ["propose_action"]
    assert response.tool_calls[0].args["action_name"] == "kill_runaway_process"


def test_row_j_next_action_after_failed_verification() -> None:
    messages = _up_to_diagnosis("runaway_process")
    _step(
        messages,
        "call_4",
        "propose_action",
        {
            "incident_id": INCIDENT_ID,
            "action_name": "kill_runaway_process",
            "params": {},
            "reason": "x",
        },
        {"status": "executed", "action_id": "a", "effect": "cleared high_cpu fault"},
    )
    _step(
        messages,
        "call_5",
        "check_recovery",
        {"server_id": SERVER_ID},
        {"recovered": False, "failing": ["cpu_pct"], "details": {}},
    )
    response = _next(messages)
    assert [call.name for call in response.tool_calls] == ["propose_action"]
    assert response.tool_calls[0].args["action_name"] == "restart_service"


def test_row_j_all_options_exhausted_escalates() -> None:
    messages = _up_to_diagnosis("runaway_process")
    _step(
        messages,
        "call_4",
        "propose_action",
        {
            "incident_id": INCIDENT_ID,
            "action_name": "kill_runaway_process",
            "params": {},
            "reason": "x",
        },
        {"status": "executed", "action_id": "a", "effect": "x"},
    )
    _step(
        messages,
        "call_5",
        "check_recovery",
        {"server_id": SERVER_ID},
        {"recovered": False, "failing": ["cpu_pct"], "details": {}},
    )
    _step(
        messages,
        "call_6",
        "propose_action",
        {
            "incident_id": INCIDENT_ID,
            "action_name": "restart_service",
            "params": {},
            "reason": "x",
        },
        {"status": "executed", "action_id": "b", "effect": "x"},
    )
    _step(
        messages,
        "call_7",
        "check_recovery",
        {"server_id": SERVER_ID},
        {"recovered": False, "failing": ["cpu_pct"], "details": {}},
    )
    response = _next(messages)
    assert [call.name for call in response.tool_calls] == ["escalate_incident"]
    assert response.tool_calls[0].args["reason"] == "all remediation options exhausted"


def test_extract_facts_current_run() -> None:
    messages = _up_to_diagnosis("runaway_process")
    _step(
        messages,
        "call_4",
        "propose_action",
        {
            "incident_id": INCIDENT_ID,
            "action_name": "kill_runaway_process",
            "params": {},
            "reason": "x",
        },
        {"status": "executed", "action_id": "a", "effect": "cleared high_cpu fault"},
    )
    _step(
        messages,
        "call_5",
        "check_recovery",
        {"server_id": SERVER_ID},
        {"recovered": False, "failing": ["cpu_pct"], "details": {}},
    )
    facts = extract_facts(messages)
    assert facts.incident_id == INCIDENT_ID
    assert facts.server_id == SERVER_ID
    assert facts.incident_type == "high_cpu"
    assert facts.skill_loaded is True
    assert facts.metrics_read is True
    assert facts.diagnosed is True
    assert facts.cause == "runaway_process"
    assert facts.actions_tried == ["kill_runaway_process"]
    assert facts.last_action_status == "executed"
    assert facts.verification == "failed"
    assert facts.resolved is False
    assert facts.escalated is False
    assert facts.last_policy_rejected is None


def _resume_message(events: list[dict], actions: list[dict]) -> Message:
    return Message(
        role="user",
        content=json.dumps({"resume": True, "events": events, "actions": actions}),
    )


def test_resume_context_drives_check_recovery() -> None:
    events = [
        {"event_type": "skill_loaded", "actor": "agent", "payload": {"name": "high-cpu-triage"}},
        {"event_type": "metrics_read", "actor": "agent", "payload": {}},
        {
            "event_type": "diagnosed",
            "actor": "agent",
            "payload": {"diagnosis": "High CPU caused by runaway_process."},
        },
        {
            "event_type": "action_proposed",
            "actor": "agent",
            "payload": {"action": "kill_runaway_process"},
        },
        {
            "event_type": "action_executed",
            "actor": "remediator",
            "payload": {"action": "kill_runaway_process", "effect": "cleared high_cpu fault"},
        },
    ]
    actions = [{"action_name": "kill_runaway_process", "status": "executed"}]
    messages = [_system(), _incident(), _resume_message(events, actions)]

    facts = extract_facts(messages)
    assert facts.skill_loaded is True
    assert facts.metrics_read is True
    assert facts.diagnosed is True
    assert facts.cause == "runaway_process"
    assert facts.actions_tried == ["kill_runaway_process"]
    assert facts.last_action_status == "executed"
    assert facts.verification == "none"

    response = _next(messages)
    assert [call.name for call in response.tool_calls] == ["check_recovery"]


def test_resume_with_failed_verification_picks_next_action() -> None:
    events = [
        {"event_type": "skill_loaded", "actor": "agent", "payload": {"name": "x"}},
        {"event_type": "metrics_read", "actor": "agent", "payload": {}},
        {
            "event_type": "diagnosed",
            "actor": "agent",
            "payload": {"diagnosis": "High CPU caused by runaway_process."},
        },
        {
            "event_type": "action_executed",
            "actor": "remediator",
            "payload": {"action": "kill_runaway_process"},
        },
        {
            "event_type": "verification_failed",
            "actor": "agent",
            "payload": {"failing": ["cpu_pct"]},
        },
    ]
    actions = [{"action_name": "kill_runaway_process", "status": "executed"}]
    messages = [_system(), _incident(), _resume_message(events, actions)]

    response = _next(messages)
    assert [call.name for call in response.tool_calls] == ["propose_action"]
    assert response.tool_calls[0].args["action_name"] == "restart_service"


def test_resume_policy_rejection_escalates() -> None:
    events = [
        {"event_type": "skill_loaded", "actor": "agent", "payload": {"name": "x"}},
        {"event_type": "metrics_read", "actor": "agent", "payload": {}},
        {
            "event_type": "diagnosed",
            "actor": "agent",
            "payload": {"diagnosis": "High CPU caused by traffic_surge."},
        },
        {
            "event_type": "note",
            "actor": "agent",
            "payload": {"policy_rejected": "scale_up", "reason": "action limit reached"},
        },
    ]
    messages = [_system(), _incident(), _resume_message(events, [])]
    response = _next(messages)
    assert [call.name for call in response.tool_calls] == ["escalate_incident"]
    assert response.tool_calls[0].args["reason"] == "action limit reached"
