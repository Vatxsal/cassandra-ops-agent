"""Run one incident investigation loop with the LLM and tools (Task 3: no actions)."""

from __future__ import annotations

import json
from uuid import UUID

from pydantic import BaseModel

from ..config import get_settings
from ..db import repo
from ..db.models import Actor, EventType, IncidentStatus
from .llm import LLMClient, Message, get_llm_client
from .prompts import SYSTEM_PROMPT, build_skills_index
from .skills import list_skills
from .tools import ToolRegistry


class InvestigationResult(BaseModel):
    incident_id: UUID
    steps: int
    diagnosis: str | None
    final_text: str | None
    finished: bool


def run_investigation(incident_id: UUID, llm: LLMClient | None = None) -> InvestigationResult:
    """Investigate one incident, leaving it in the ``investigating`` state."""
    client = llm or get_llm_client()
    incident = repo.get_incident(incident_id)
    if incident is None:
        raise ValueError(f"incident {incident_id} not found")

    settings = get_settings()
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

    registry = ToolRegistry(incident_id)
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

    if not finished:
        repo.add_event(
            incident_id,
            Actor.AGENT.value,
            EventType.NOTE.value,
            {"text": "step limit reached"},
        )

    updated = repo.get_incident(incident_id)
    diagnosis = updated.diagnosis if updated is not None else None
    return InvestigationResult(
        incident_id=incident_id,
        steps=steps,
        diagnosis=diagnosis,
        final_text=final_text,
        finished=finished,
    )
