"""Read-only investigation tools exposed to the LLM (Task 3 subset)."""

from __future__ import annotations

from uuid import UUID

from ..db import repo
from ..db.models import Actor, EventType
from . import skills
from .llm import ToolCall, ToolSpec

_SPECS: list[ToolSpec] = [
    ToolSpec(
        name="list_skills",
        description="List the available runbooks (name and description only).",
        parameters={"type": "object", "properties": {}, "additionalProperties": False},
    ),
    ToolSpec(
        name="load_skill",
        description="Load the full markdown body of a runbook by name.",
        parameters={
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="get_incident",
        description="Get the incident this agent is working on.",
        parameters={
            "type": "object",
            "properties": {"incident_id": {"type": "string"}},
            "required": ["incident_id"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="get_server",
        description="Get a server's metadata and current status.",
        parameters={
            "type": "object",
            "properties": {"server_id": {"type": "string"}},
            "required": ["server_id"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="get_recent_metrics",
        description="Get recent metric samples and per-metric statistics for a server.",
        parameters={
            "type": "object",
            "properties": {
                "server_id": {"type": "string"},
                "minutes": {"type": "integer", "default": 15},
            },
            "required": ["server_id"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="record_diagnosis",
        description="Persist the incident diagnosis and its confidence.",
        parameters={
            "type": "object",
            "properties": {
                "incident_id": {"type": "string"},
                "diagnosis": {"type": "string"},
                "confidence": {"type": "number"},
            },
            "required": ["incident_id", "diagnosis", "confidence"],
            "additionalProperties": False,
        },
    ),
]

_METRICS = ("cpu_pct", "mem_pct", "disk_pct", "net_in_kbps", "error_rate")


class ToolRegistry:
    """Executes tool calls for exactly one incident; never raises."""

    def __init__(self, incident_id: UUID) -> None:
        self.incident_id = incident_id

    def specs(self) -> list[ToolSpec]:
        return list(_SPECS)

    def execute(self, call: ToolCall) -> dict:
        handler = self._handlers().get(call.name)
        if handler is None:
            return {"error": f"unknown tool: {call.name}"}
        try:
            return handler(call.args or {})
        except Exception as exc:  # noqa: BLE001 - tool execution must never raise
            return {"error": str(exc)}

    def _handlers(self) -> dict:
        return {
            "list_skills": self._list_skills,
            "load_skill": self._load_skill,
            "get_incident": self._get_incident,
            "get_server": self._get_server,
            "get_recent_metrics": self._get_recent_metrics,
            "record_diagnosis": self._record_diagnosis,
        }

    def _incident_error(self, raw: object) -> dict | None:
        if raw is None:
            return {"error": "incident_id is required"}
        try:
            incident_id = UUID(str(raw))
        except (ValueError, AttributeError, TypeError):
            return {"error": f"invalid incident_id: {raw!r}"}
        if incident_id != self.incident_id:
            return {
                "error": (
                    f"incident_id {incident_id} does not match the bound incident "
                    f"{self.incident_id}"
                )
            }
        return None

    def _list_skills(self, args: dict) -> dict:
        return {
            "skills": [
                {"name": meta.name, "description": meta.description}
                for meta in skills.list_skills()
            ]
        }

    def _load_skill(self, args: dict) -> dict:
        name = args.get("name")
        if not isinstance(name, str):
            return {"error": "name is required"}
        body = skills.load_skill(name)
        repo.add_event(
            self.incident_id,
            Actor.AGENT.value,
            EventType.SKILL_LOADED.value,
            {"name": name},
        )
        return {"name": name, "body": body}

    def _get_incident(self, args: dict) -> dict:
        error = self._incident_error(args.get("incident_id"))
        if error is not None:
            return error
        incident = repo.get_incident(self.incident_id)
        if incident is None:
            return {"error": f"incident not found: {self.incident_id}"}
        return {"incident": incident.model_dump(mode="json")}

    def _get_server(self, args: dict) -> dict:
        server_id = args.get("server_id")
        if not isinstance(server_id, str):
            return {"error": "server_id is required"}
        server = repo.get_server(server_id)
        if server is None:
            return {"error": f"server not found: {server_id}"}
        return {"server": server.model_dump(mode="json")}

    def _get_recent_metrics(self, args: dict) -> dict:
        server_id = args.get("server_id")
        if not isinstance(server_id, str):
            return {"error": "server_id is required"}
        minutes = int(args.get("minutes", 15))
        samples = repo.get_recent_metrics(server_id, minutes)
        repo.add_event(
            self.incident_id,
            Actor.AGENT.value,
            EventType.METRICS_READ.value,
            {"server_id": server_id, "minutes": minutes, "count": len(samples)},
        )

        stats: dict[str, dict] = {}
        for metric in _METRICS:
            values = [float(getattr(sample, metric)) for sample in samples]
            if values:
                stats[metric] = {
                    "min": min(values),
                    "max": max(values),
                    "avg": sum(values) / len(values),
                }
            else:
                stats[metric] = {"min": None, "max": None, "avg": None}

        return {
            "server_id": server_id,
            "minutes": minutes,
            "count": len(samples),
            "stats": stats,
            "samples": [sample.model_dump(mode="json") for sample in samples[:10]],
        }

    def _record_diagnosis(self, args: dict) -> dict:
        error = self._incident_error(args.get("incident_id"))
        if error is not None:
            return error
        diagnosis = args.get("diagnosis")
        if not isinstance(diagnosis, str) or not diagnosis.strip():
            return {"error": "diagnosis is required"}
        try:
            confidence = float(args.get("confidence"))
        except (TypeError, ValueError):
            return {"error": "confidence must be a number"}

        repo.update_incident(self.incident_id, diagnosis=diagnosis)
        repo.add_event(
            self.incident_id,
            Actor.AGENT.value,
            EventType.DIAGNOSED.value,
            {"diagnosis": diagnosis, "confidence": confidence},
        )
        return {
            "recorded": True,
            "incident_id": str(self.incident_id),
            "diagnosis": diagnosis,
            "confidence": confidence,
        }
