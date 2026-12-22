"""Run one incident investigation/remediation loop with the LLM and tools."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from ..config import get_settings
from ..db import repo
from ..db.models import Actor, EventType, IncidentStatus
from .llm import LLMClient, Message, get_llm_client
from .prompts import SYSTEM_PROMPT, build_skills_index
from .skills import list_skills
from .tools import ToolRegistry

Outcome = Literal["resolved", "escalated", "awaiting_approval", "incomplete"]


class InvestigationResult(BaseModel):
    incident_id: UUID
    steps: int
    diagnosis: str | None
    final_text: str | None
    finished: bool
    outcome: Outcome


def _outcome_from_status(status: IncidentStatus | None) -> Outcome:
    if status == IncidentStatus.RESOLVED:
        return "resolved"
    if status == IncidentStatus.ESCALATED:
        return "escalated"
    if status == IncidentStatus.AWAITING_APPROVAL:
        return "awaiting_approval"
    return "incomplete"


def _resume_context(incident_id: UUID) -> dict:
    events = [
        {
            "event_type": event.event_type.value,
            "actor": event.actor.value,
            "payload": event.payload,
        }
        for event in repo.list_events(incident_id)
    ]
    actions = [
        {"action_name": action.action_name, "status": action.status.value}
        for action in repo.list_actions(incident_id)
    ]
    return {"resume": True, "events": events, "actions": actions}


def run_investigation(
    incident_id: UUID,
    llm: LLMClient | None = None,
    resume: bool = False,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> InvestigationResult:
    """Investigate (or resume) one incident, acting through tools only."""
    client = llm or get_llm_client()
    incident = repo.get_incident(incident_id)
    if incident is None:
        raise ValueError(f"incident {incident_id} not found")

    settings = get_settings()
    if resume:
        repo.add_event(
            incident_id,
            Actor.AGENT.value,
            EventType.INVESTIGATION_STARTED.value,
            {"resume": True},
        )
    else:
        repo.update_incident(incident_id, status=IncidentStatus.INVESTIGATING.value)
        repo.add_event(incident_id, Actor.AGENT.value, EventType.INVESTIGATION_STARTED.value)

    skills_index = build_skills_index(list_skills())
    system_content = f"{SYSTEM_PROMPT}\n\nAvailable runbooks:\n{skills_index}"
    summary = {
        "incident_id": str(incident.incident_id),
        "server_id": incident.server_id,
        "incident_type": incident.incident_type.value,
        "severity": incident.severity.value,
        "title": incident.title,
        "description": incident.description,
        "created_at": incident.created_at.isoformat(),
    }
    messages = [
        Message(role="system", content=system_content),
        Message(role="user", content=json.dumps(summary)),
    ]
    if resume:
        messages.append(Message(role="user", content=json.dumps(_resume_context(incident_id))))

    registry = ToolRegistry(incident_id, sleep_fn=sleep_fn)
    steps = 0
    final_text: str | None = None
    finished = False

    for _ in range(settings.max_agent_steps):
        response = client.generate(messages, registry.specs())
        steps += 1
        messages.append(
            Message(
                role="assistant",
                content=response.text or "",
                tool_calls=response.tool_calls,
                raw=response.raw,
            )
        )

        if not response.tool_calls:
            final_text = response.text
            repo.add_event(
                incident_id,
                Actor.AGENT.value,
                EventType.NOTE.value,
                {"text": final_text or ""},
            )
            finished = True
            break

        for call in response.tool_calls:
            result = registry.execute(call)
            messages.append(
                Message(
                    role="tool",
                    content=json.dumps(result, default=str),
                    tool_call_id=call.id,
                    name=call.name,
                )
            )

        if registry.paused or registry.finished:
            finished = True
            break
    else:
        repo.add_event(
            incident_id,
            Actor.AGENT.value,
            EventType.NOTE.value,
            {"text": "step limit reached"},
        )
        finished = False

    updated = repo.get_incident(incident_id)
    diagnosis = updated.diagnosis if updated is not None else None
    status = updated.status if updated is not None else None
    return InvestigationResult(
        incident_id=incident_id,
        steps=steps,
        diagnosis=diagnosis,
        final_text=final_text,
        finished=finished,
        outcome=_outcome_from_status(status),
    )
