"""Tools exposed to the LLM: read-only investigation plus remediation (Task 4a)."""

from __future__ import annotations

import time
from collections.abc import Callable
from uuid import UUID

from ..config import get_settings
from ..db import repo
from ..db.models import (
    ActionStatus,
    Actor,
    EventType,
    Incident,
    IncidentStatus,
    Server,
)
from ..notify import notify_incident
from . import skills
from .actions import ACTIONS
from .llm import ToolCall, ToolSpec
from .policy import decide
from .recovery import check_recovery_samples
from .remediation import execute_incident_action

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
    ToolSpec(
        name="propose_action",
        description="Propose a remediation action for this incident.",
        parameters={
            "type": "object",
            "properties": {
                "incident_id": {"type": "string"},
                "action_name": {
                    "type": "string",
                    "enum": list(ACTIONS.keys()),
                },
                "params": {"type": "object"},
                "reason": {"type": "string"},
            },
            "required": ["incident_id", "action_name", "reason"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="check_recovery",
        description="Check whether the server has recovered from the incident.",
        parameters={
            "type": "object",
            "properties": {"server_id": {"type": "string"}},
            "required": ["server_id"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="resolve_incident",
        description="Close the incident. Refused unless recovery is confirmed.",
        parameters={
            "type": "object",
            "properties": {
                "incident_id": {"type": "string"},
                "summary": {"type": "string"},
            },
            "required": ["incident_id", "summary"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        name="escalate_incident",
        description="Escalate the incident to a human with a reason.",
        parameters={
            "type": "object",
            "properties": {
                "incident_id": {"type": "string"},
                "reason": {"type": "string"},
            },
            "required": ["incident_id", "reason"],
            "additionalProperties": False,
        },
    ),
]

_METRICS = ("cpu_pct", "mem_pct", "disk_pct", "net_in_kbps", "error_rate")
_MAX_RECOVERY_RETRIES = 6


class ToolRegistry:
    """Executes tool calls for exactly one incident; never raises."""

    def __init__(
        self,
        incident_id: UUID,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.incident_id = incident_id
        self.sleep_fn = sleep_fn
        self.paused = False
        self.finished = False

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
            "propose_action": self._propose_action,
            "check_recovery": self._check_recovery,
            "resolve_incident": self._resolve_incident,
            "escalate_incident": self._escalate_incident,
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

    def _context(self) -> tuple[Incident, Server] | dict:
        incident = repo.get_incident(self.incident_id)
        if incident is None:
            return {"error": f"incident not found: {self.incident_id}"}
        server = repo.get_server(incident.server_id)
        if server is None:
            return {"error": f"server not found: {incident.server_id}"}
        return incident, server

    def _fresh_samples(self, server_id: str) -> list:
        actions = repo.list_actions(self.incident_id)
        cutoff = None
        for action in reversed(actions):
            if action.status == ActionStatus.EXECUTED:
                cutoff = action.updated_at
                break

        samples = repo.get_recent_metrics(server_id, 15)
        if cutoff is not None:
            samples = [sample for sample in samples if sample.ts > cutoff]
        return samples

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

    def _propose_action(self, args: dict) -> dict:
        error = self._incident_error(args.get("incident_id"))
        if error is not None:
            return error
        action_name = args.get("action_name")
        if not isinstance(action_name, str):
            return {"error": "action_name is required"}
        reason = args.get("reason")
        reason = reason if isinstance(reason, str) else ""

        context = self._context()
        if isinstance(context, dict):
            return context
        incident, server = context

        settings = get_settings()
        previous = repo.list_actions(self.incident_id)
        decision = decide(action_name, server.env, previous, settings.max_actions_per_incident)

        if decision.outcome == "reject":
            repo.add_event(
                self.incident_id,
                Actor.AGENT.value,
                EventType.NOTE.value,
                {"policy_rejected": action_name, "reason": decision.reason},
            )
            return {"status": "rejected_by_policy", "reason": decision.reason}

        action_def = ACTIONS[action_name]

        if decision.outcome == "needs_approval":
            action = repo.create_action(
                self.incident_id,
                action_name,
                {},
                action_def.risk,
                ActionStatus.PENDING_APPROVAL.value,
                reason,
            )
            repo.add_event(
                self.incident_id,
                Actor.AGENT.value,
                EventType.ACTION_PROPOSED.value,
                {"action": action_name, "reason": reason},
            )
            repo.add_event(
                self.incident_id,
                Actor.AGENT.value,
                EventType.APPROVAL_REQUESTED.value,
                {"action": action_name, "risk": action_def.risk, "reason": reason},
            )
            repo.update_incident(self.incident_id, status=IncidentStatus.AWAITING_APPROVAL.value)
            self.paused = True
            notify_incident(
                "approval_needed",
                incident,
                f"{action_name} ({action_def.risk} risk): {reason}",
            )
            return {
                "status": "awaiting_approval",
                "action_id": str(action.action_id),
                "message": (
                    "A human must approve. Stop now; the investigation resumes after the decision."
                ),
            }

        action = repo.create_action(
            self.incident_id,
            action_name,
            {},
            action_def.risk,
            ActionStatus.APPROVED.value,
            reason,
        )
        repo.update_action(self.incident_id, action.action_id, approved_by="policy:auto")
        repo.add_event(
            self.incident_id,
            Actor.AGENT.value,
            EventType.ACTION_PROPOSED.value,
            {"action": action_name, "reason": reason},
        )
        executed = execute_incident_action(incident, action, sleep_fn=self.sleep_fn)
        return {
            "status": "executed",
            "action_id": str(action.action_id),
            "effect": executed.result or "",
            "next": "call check_recovery",
        }

    def _check_recovery(self, args: dict) -> dict:
        server_id = args.get("server_id")
        if not isinstance(server_id, str):
            return {"error": "server_id is required"}
        incident = repo.get_incident(self.incident_id)
        if incident is None:
            return {"error": f"incident not found: {self.incident_id}"}
        if server_id != incident.server_id:
            return {
                "error": (
                    f"server_id {server_id} does not match incident server {incident.server_id}"
                )
            }

        settings = get_settings()
        samples = self._fresh_samples(server_id)
        retries = 0
        while len(samples) < 3 and retries < _MAX_RECOVERY_RETRIES:
            self.sleep_fn(settings.sim_tick_seconds)
            retries += 1
            samples = self._fresh_samples(server_id)

        if len(samples) < 3:
            return {"recovered": False, "reason": "insufficient_samples"}

        server = repo.get_server(server_id)
        status = server.status.value if server is not None else "unknown"
        result = check_recovery_samples(samples, status)
        event = EventType.VERIFICATION_PASSED if result.recovered else EventType.VERIFICATION_FAILED
        repo.add_event(
            self.incident_id,
            Actor.AGENT.value,
            event.value,
            {"failing": result.failing, "details": result.details},
        )
        return {
            "recovered": result.recovered,
            "failing": result.failing,
            "details": result.details,
        }

    def _resolve_incident(self, args: dict) -> dict:
        error = self._incident_error(args.get("incident_id"))
        if error is not None:
            return error
        summary = args.get("summary")
        if not isinstance(summary, str) or not summary.strip():
            return {"error": "summary is required"}

        incident = repo.get_incident(self.incident_id)
        if incident is None:
            return {"error": f"incident not found: {self.incident_id}"}
        samples = self._fresh_samples(incident.server_id)
        server = repo.get_server(incident.server_id)
        status = server.status.value if server is not None else "unknown"
        result = check_recovery_samples(samples, status)
        if not result.recovered:
            return {"error": "cannot resolve: not recovered", "failing": result.failing}

        repo.update_incident(
            self.incident_id,
            status=IncidentStatus.RESOLVED.value,
            resolution_summary=summary,
        )
        repo.add_event(
            self.incident_id,
            Actor.AGENT.value,
            EventType.RESOLVED.value,
            {"summary": summary},
        )
        self.finished = True
        return {"status": "resolved", "summary": summary}

    def _escalate_incident(self, args: dict) -> dict:
        error = self._incident_error(args.get("incident_id"))
        if error is not None:
            return error
        reason = args.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            return {"error": "reason is required"}

        repo.update_incident(
            self.incident_id,
            status=IncidentStatus.ESCALATED.value,
            resolution_summary=f"Escalated: {reason}",
        )
        repo.add_event(
            self.incident_id,
            Actor.AGENT.value,
            EventType.ESCALATED.value,
            {"reason": reason},
        )
        incident = repo.get_incident(self.incident_id)
        if incident is not None:
            notify_incident("escalated", incident, reason)
        self.finished = True
        return {"status": "escalated", "reason": reason}
