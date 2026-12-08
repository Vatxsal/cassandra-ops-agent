"""Unit tests for the deterministic MockLLM script (no Cassandra)."""

from __future__ import annotations

import json

from opsagent.agent.llm import Message, MockLLM

_INCIDENT_ID = "11111111-1111-1111-1111-111111111111"


def _sample(
    *,
    cpu: float = 95.0,
    mem: float = 50.0,
    disk: float = 50.0,
    net: float = 5000.0,
    err: float = 0.05,
) -> dict:
    return {
        "server_id": "web-01",
        "ts": "2026-01-01T00:00:00+00:00",
        "bucket_day": "2026-01-01",
        "cpu_pct": cpu,
        "mem_pct": mem,
        "disk_pct": disk,
        "net_in_kbps": net,
        "error_rate": err,
    }


def _metrics(samples: list[dict]) -> dict:
    return {
        "server_id": "web-01",
        "minutes": 15,
        "count": len(samples),
        "stats": {},
        "samples": samples,
    }


def _drive(incident_type: str, metrics: dict) -> dict:
    incident = {
        "incident_id": _INCIDENT_ID,
        "server_id": "web-01",
        "incident_type": incident_type,
        "severity": "high",
        "title": "test incident",
        "description": "test",
        "created_at": "2026-01-01T00:00:00+00:00",
    }
    messages = [
        Message(role="system", content="system"),
        Message(role="user", content=json.dumps(incident)),
    ]
    llm = MockLLM()
    calls: list[str] = []
    loaded_skill: str | None = None
    diagnosis_args: dict | None = None
    final_text: str | None = None

    for _ in range(10):
        response = llm.generate(messages, [])
        if not response.tool_calls:
            final_text = response.text
            break

        messages.append(
            Message(
                role="assistant",
                content=response.text or "",
                tool_calls=response.tool_calls,
            )
        )
        stop = False
        for call in response.tool_calls:
            calls.append(call.name)
            if call.name == "load_skill":
                loaded_skill = call.args["name"]
                result = {"name": call.args["name"], "body": "# runbook"}
            elif call.name == "get_recent_metrics":
                result = metrics
            elif call.name == "record_diagnosis":
                diagnosis_args = call.args
                result = {"recorded": True}
                stop = True
            else:
                result = {"error": "unexpected"}
            messages.append(
                Message(
                    role="tool",
                    content=json.dumps(result),
                    tool_call_id=call.id,
                    name=call.name,
                )
            )
        if stop:
            break

    return {
        "calls": calls,
        "loaded_skill": loaded_skill,
        "diagnosis_args": diagnosis_args,
        "final_text": final_text,
    }


_EXPECTED_SKILL = {
    "high_cpu": "high-cpu-triage",
    "disk_full": "disk-full-cleanup",
    "service_down": "service-down-recovery",
    "memory_leak": "memory-leak-diagnosis",
}


def test_mock_llm_follows_script_for_every_incident_type() -> None:
    metrics_by_type = {
        "high_cpu": _metrics([_sample(net=5000) for _ in range(3)]),
        "disk_full": _metrics([_sample(disk=95), _sample(disk=93), _sample(disk=91)]),
        "service_down": _metrics([_sample(cpu=2, net=0, err=0.95), _sample(cpu=3, net=0, err=0.9)]),
        "memory_leak": _metrics(
            [_sample(mem=90), _sample(mem=88), _sample(mem=86), _sample(mem=84)]
        ),
    }

    for incident_type, metrics in metrics_by_type.items():
        result = _drive(incident_type, metrics)
        assert result["calls"] == ["load_skill", "get_recent_metrics", "record_diagnosis"]
        assert result["loaded_skill"] == _EXPECTED_SKILL[incident_type]
        assert result["diagnosis_args"] is not None
        assert result["diagnosis_args"]["diagnosis"]
        assert str(_INCIDENT_ID) == result["diagnosis_args"]["incident_id"]


def test_high_cpu_picks_traffic_surge_for_high_network() -> None:
    metrics = _metrics([_sample(net=5000) for _ in range(3)])
    result = _drive("high_cpu", metrics)
    assert "traffic_surge" in result["diagnosis_args"]["diagnosis"]


def test_high_cpu_picks_runaway_process_for_low_network() -> None:
    metrics = _metrics([_sample(net=400) for _ in range(3)])
    result = _drive("high_cpu", metrics)
    assert "runaway_process" in result["diagnosis_args"]["diagnosis"]
