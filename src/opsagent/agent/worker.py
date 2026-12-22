"""Background worker: poll open incidents, drive them to resolution."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from threading import Event
from typing import Literal
from uuid import UUID

from cassandra import DriverException
from cassandra.cluster import NoHostAvailable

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
from ..logging_setup import setup_logging
from ..notify import notify_incident
from ..runner import next_backoff
from ..shutdown import install_signal_handlers
from .llm import LLMClient
from .loop import InvestigationResult, run_investigation
from .remediation import execute_incident_action

_LOG = logging.getLogger("opsagent.agent.worker")

_transient_errors = (DriverException, NoHostAvailable)

_STALE_SECONDS = 300
_INITIAL_BACKOFF_SECONDS = 1.0

NextStep = Literal[
    "investigate",
    "execute_and_resume",
    "escalate_rejected",
    "escalate_stale",
    "wait",
]


def next_step(
    incident_status: IncidentStatus | str,
    actions: list[ActionRecord],
    updated_at: datetime,
    now: datetime,
) -> NextStep:
    """Pure decision: what should the worker do for this incident right now?"""
    try:
        status = IncidentStatus(incident_status)
    except ValueError:
        return "wait"

    if status == IncidentStatus.OPEN:
        return "investigate"

    if status == IncidentStatus.AWAITING_APPROVAL:
        if any(action.status == ActionStatus.APPROVED for action in actions):
            return "execute_and_resume"
        if actions and actions[-1].status == ActionStatus.REJECTED:
            return "escalate_rejected"
        return "wait"

    if status in (
        IncidentStatus.INVESTIGATING,
        IncidentStatus.REMEDIATING,
        IncidentStatus.VERIFYING,
    ):
        if (now - updated_at).total_seconds() > _STALE_SECONDS:
            return "escalate_stale"
        return "wait"

    return "wait"


def _escalate(incident: Incident, reason: str, summary: str) -> None:
    repo.update_incident(
        incident.incident_id,
        status=IncidentStatus.ESCALATED.value,
        resolution_summary=summary,
    )
    repo.add_event(
        incident.incident_id,
        Actor.SYSTEM.value,
        EventType.ESCALATED.value,
        {"reason": reason},
    )
    notify_incident("escalated", incident, reason)


def _agent_error(incident: Incident, exc: Exception) -> None:
    _LOG.exception("agent error for incident %s: %s", incident.incident_id, exc)
    repo.add_event(
        incident.incident_id,
        Actor.SYSTEM.value,
        EventType.NOTE.value,
        {"error": str(exc)},
    )
    _escalate(incident, "agent error", "Escalated: agent error")


def _run_llm(
    incident: Incident,
    llm: LLMClient | None,
    *,
    resume: bool,
    sleep_fn: Callable[[float], None],
) -> InvestigationResult | None:
    try:
        return run_investigation(
            incident.incident_id,
            llm,
            resume=resume,
            sleep_fn=sleep_fn,
        )
    except _transient_errors:
        raise
    except Exception as exc:  # noqa: BLE001 - any agent failure is escalated
        _agent_error(incident, exc)
        return None


def _execute_and_resume(
    incident: Incident,
    action: ActionRecord,
    llm: LLMClient | None,
    sleep_fn: Callable[[float], None],
) -> InvestigationResult | None:
    try:
        execute_incident_action(incident, action, sleep_fn=sleep_fn)
    except _transient_errors:
        raise
    except Exception as exc:  # noqa: BLE001 - any execution failure is escalated
        _agent_error(incident, exc)
        return None
    return _run_llm(incident, llm, resume=True, sleep_fn=sleep_fn)


def process_incident(
    incident: Incident,
    llm: LLMClient | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> str:
    """Take the next worker step for one incident and return a short summary."""
    actions = repo.list_actions(incident.incident_id)
    step = next_step(incident.status, actions, incident.updated_at, datetime.now(UTC))

    if step == "investigate":
        result = _run_llm(incident, llm, resume=False, sleep_fn=sleep_fn)
        if result is None:
            return f"escalated {incident.incident_id}: agent error"
        return f"investigated {incident.incident_id}: {result.outcome}"

    if step == "execute_and_resume":
        approved = next(
            (action for action in actions if action.status == ActionStatus.APPROVED),
            None,
        )
        if approved is None:
            return f"no action ({incident.status.value})"
        result = _execute_and_resume(incident, approved, llm, sleep_fn)
        if result is None:
            return f"escalated {incident.incident_id}: agent error"
        return f"executed {approved.action_name} for {incident.incident_id}: {result.outcome}"

    if step == "escalate_rejected":
        newest = actions[-1]
        reason = f"human rejected {newest.action_name}"
        _escalate(incident, reason, f"Escalated: {reason}")
        return f"escalated {incident.incident_id}: {reason}"

    if step == "escalate_stale":
        reason = "stale run, no progress for 5 minutes"
        _escalate(incident, reason, f"Escalated: {reason}")
        return f"escalated {incident.incident_id}: stale run"

    return f"no action ({incident.status.value})"


def run_worker(stop_event: Event | None = None) -> None:
    """Poll open incidents forever until stopped or interrupted."""
    setup_logging()
    event = stop_event if stop_event is not None else Event()
    install_signal_handlers(event)

    settings = get_settings()
    active: set[UUID] = set()
    backoff = _INITIAL_BACKOFF_SECONDS

    try:
        while not event.is_set():
            try:
                incidents = repo.list_open_incidents()
            except _transient_errors as exc:
                _LOG.warning(
                    "transient Cassandra error (%s): %s; retrying in %.0fs",
                    type(exc).__name__,
                    exc,
                    backoff,
                )
                if event.wait(backoff):
                    break
                backoff = next_backoff(backoff)
                continue

            backoff = _INITIAL_BACKOFF_SECONDS
            try:
                for incident in incidents:
                    if incident.incident_id in active:
                        continue
                    active.add(incident.incident_id)
                    try:
                        summary = process_incident(incident)
                        _LOG.info("incident %s: %s", incident.incident_id, summary)
                    finally:
                        active.discard(incident.incident_id)
            except _transient_errors as exc:
                _LOG.warning(
                    "transient Cassandra error (%s): %s; retrying in %.0fs",
                    type(exc).__name__,
                    exc,
                    backoff,
                )
                if event.wait(backoff):
                    break
                backoff = next_backoff(backoff)
                continue

            event.wait(settings.agent_poll_seconds)
    except KeyboardInterrupt:
        event.set()

    _LOG.info("worker stopped")
