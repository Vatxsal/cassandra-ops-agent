"""Execute one approved/auto action and wait for verification samples."""

from __future__ import annotations

import time
from collections.abc import Callable

from ..config import get_settings
from ..db import repo
from ..db.models import (
    ActionRecord,
    ActionStatus,
    Actor,
    EventType,
    Incident,
    IncidentStatus,
)
from .actions import execute_action


def execute_incident_action(
    incident: Incident,
    action: ActionRecord,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> ActionRecord:
    """Run a simulated action, record the audit trail, and wait for verification."""
    settings = get_settings()
    repo.update_incident(incident.incident_id, status=IncidentStatus.REMEDIATING.value)

    try:
        result = execute_action(incident.server_id, action.action_name)
    except Exception as exc:  # noqa: BLE001 - record any execution failure
        repo.update_action(
            incident.incident_id,
            action.action_id,
            status=ActionStatus.FAILED.value,
            result=str(exc),
        )
        repo.add_event(
            incident.incident_id,
            Actor.REMEDIATOR.value,
            EventType.ACTION_FAILED.value,
            {"action": action.action_name, "error": str(exc)},
        )
    else:
        status = ActionStatus.EXECUTED if result.success else ActionStatus.FAILED
        event = EventType.ACTION_EXECUTED if result.success else EventType.ACTION_FAILED
        repo.update_action(
            incident.incident_id,
            action.action_id,
            status=status.value,
            result=result.effect,
        )
        repo.add_event(
            incident.incident_id,
            Actor.REMEDIATOR.value,
            event.value,
            {"action": action.action_name, "effect": result.effect},
        )

    repo.update_incident(incident.incident_id, status=IncidentStatus.VERIFYING.value)
    sleep_fn(settings.verify_wait_ticks * settings.sim_tick_seconds)

    updated = repo.get_action(incident.incident_id, action.action_id)
    return updated if updated is not None else action
