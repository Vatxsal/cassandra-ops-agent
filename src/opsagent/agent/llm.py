"""LLM interface, message models and the deterministic offline MockLLM."""

from __future__ import annotations

import json
from typing import Literal, Protocol

from pydantic import BaseModel, Field

from ..config import get_settings


class ToolCall(BaseModel):
    id: str
    name: str
    args: dict


class ToolSpec(BaseModel):
    name: str
    description: str
    parameters: dict


class Message(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_call_id: str | None = None
    name: str | None = None


class LLMResponse(BaseModel):
    text: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)


class LLMClient(Protocol):
    """Anything that can turn a message history into the next LLM step."""

    def generate(self, messages: list[Message], tools: list[ToolSpec]) -> LLMResponse: ...


_SKILL_BY_INCIDENT_TYPE = {
    "high_cpu": "high-cpu-triage",
    "disk_full": "disk-full-cleanup",
    "service_down": "service-down-recovery",
    "memory_leak": "memory-leak-diagnosis",
}


def _first_user_incident(messages: list[Message]) -> dict:
    for message in messages:
        if message.role == "user":
            try:
                data = json.loads(message.content)
            except json.JSONDecodeError:
                return {}
            return data if isinstance(data, dict) else {}
    return {}


def _tool_results(messages: list[Message]) -> dict[str, dict]:
    results: dict[str, dict] = {}
    for message in messages:
        if message.role == "tool" and message.name:
            try:
                results[message.name] = json.loads(message.content)
            except json.JSONDecodeError:
                results[message.name] = {"raw": message.content}
    return results


def _metric_samples(metrics_result: dict) -> list[dict]:
    samples = metrics_result.get("samples")
    return samples if isinstance(samples, list) else []


def _diagnose(incident_type: str, server_id: str, metrics_result: dict) -> tuple[str, float]:
    samples = _metric_samples(metrics_result)
    if not samples:
        return f"No metric data available for {server_id}.", 0.0

    newest = samples[0]
    if incident_type == "high_cpu":
        recent = samples[:3]
        net_values = [float(sample.get("net_in_kbps", 0.0)) for sample in recent]
        avg_net = sum(net_values) / len(net_values)
        cause = "traffic_surge" if avg_net > 2000 else "runaway_process"
        cpu = float(newest.get("cpu_pct", 0.0))
        diagnosis = (
            f"High CPU on {server_id} caused by {cause}: cpu_pct={cpu:.1f}% with "
            f"average net_in_kbps={avg_net:.0f} over the 3 newest samples."
        )
        return diagnosis, 0.9

    if incident_type == "disk_full":
        disk = float(newest.get("disk_pct", 0.0))
        oldest = float(samples[-1].get("disk_pct", 0.0))
        diagnosis = (
            f"Disk full on {server_id}: disk_pct={disk:.1f}% and rising by "
            f"{disk - oldest:.1f} points across {len(samples)} samples."
        )
        return diagnosis, 0.85

    if incident_type == "service_down":
        error_rate = float(newest.get("error_rate", 0.0))
        diagnosis = (
            f"Service down on {server_id}: error_rate={error_rate:.2f} with CPU and "
            "inbound network collapsed."
        )
        return diagnosis, 0.95

    if incident_type == "memory_leak":
        mem = float(newest.get("mem_pct", 0.0))
        oldest = float(samples[-1].get("mem_pct", 0.0))
        diagnosis = (
            f"Memory leak on {server_id}: mem_pct={mem:.1f}% and rising by "
            f"{mem - oldest:.1f} points across {len(samples)} samples."
        )
        return diagnosis, 0.85

    return f"Unknown incident type {incident_type!r} on {server_id}.", 0.2


class MockLLM:
    """Deterministic, stateless script driven only by the message history."""

    def generate(self, messages: list[Message], tools: list[ToolSpec]) -> LLMResponse:
        incident = _first_user_incident(messages)
        incident_id = str(incident.get("incident_id", ""))
        server_id = str(incident.get("server_id", ""))
        incident_type = str(incident.get("incident_type", ""))
        results = _tool_results(messages)

        if "load_skill" not in results:
            skill = _SKILL_BY_INCIDENT_TYPE.get(incident_type, "")
            return LLMResponse(
                tool_calls=[ToolCall(id="call_1", name="load_skill", args={"name": skill})]
            )

        if "get_recent_metrics" not in results:
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        id="call_2",
                        name="get_recent_metrics",
                        args={"server_id": server_id, "minutes": 15},
                    )
                ]
            )

        diagnosis, confidence = _diagnose(incident_type, server_id, results["get_recent_metrics"])

        if "record_diagnosis" not in results:
            return LLMResponse(
                tool_calls=[
                    ToolCall(
                        id="call_3",
                        name="record_diagnosis",
                        args={
                            "incident_id": incident_id,
                            "diagnosis": diagnosis,
                            "confidence": confidence,
                        },
                    )
                ]
            )

        return LLMResponse(
            text=f"Diagnosis: {diagnosis} (confidence {confidence:.2f}).",
            tool_calls=[],
        )


def get_llm_client() -> LLMClient:
    """Return the configured LLM client."""
    mode = get_settings().llm_mode
    if mode == "mock":
        return MockLLM()
    if mode == "vertex":
        raise NotImplementedError("Vertex mode is implemented in Task 7")
    raise ValueError(f"unknown LLM_MODE: {mode!r}")
