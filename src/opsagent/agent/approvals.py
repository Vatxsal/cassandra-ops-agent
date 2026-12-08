"""Human approval flow for risky actions."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from cassandra import InvalidRequest
from pydantic import BaseModel

from ..db import repo
from ..db.models import ActionRecord, ActionStatus, Actor, EventType, IncidentStatus


class ApprovalError(Exception):
    """Raised when an action cannot be approved or rejected."""


class ActionNotFoundError(ApprovalError):
    """Raised when the incident or action does not exist."""


class PendingApproval(BaseModel):
    incident_id: UUID
    action_id: UUID
    server_id: str
    incident_type: str
    action_name: str
    risk: str
    reason: str
    created_at: datetime


def _require_pending(incident_id: UUID, action_id: UUID) -> ActionRecord:
    try:
        action = repo.get_action(incident_id, action_id)
    except InvalidRequest as exc:
        raise ActionNotFoundError(
            f"action {action_id} not found on incident {incident_id}"
        ) from exc
    if action is None:
        raise ActionNotFoundError(f"action {action_id} not found on incident {incident_id}")
    if action.status != ActionStatus.PENDING_APPROVAL:
        raise ApprovalError(f"action {action_id} is {action.status.value}, not pending_approval")
    return action


def approve_action(incident_id: UUID, action_id: UUID, user: str) -> ActionRecord:
    """Approve a pending action as a human."""
    action = _require_pending(incident_id, action_id)
    repo.update_action(
        incident_id,
        action_id,
        status=ActionStatus.APPROVED.value,
        approved_by=user,
    )
    repo.add_event(
        incident_id,
        Actor.HUMAN.value,
        EventType.APPROVED.value,
        {"action": action.action_name, "user": user},
    )
    updated = repo.get_action(incident_id, action_id)
    return updated if updated is not None else action


def reject_action(
    incident_id: UUID,
    action_id: UUID,
    user: str,
    reason: str = "",
) -> ActionRecord:
    """Reject a pending action as a human."""
    action = _require_pending(incident_id, action_id)
    repo.update_action(
        incident_id,
        action_id,
        status=ActionStatus.REJECTED.value,
        approved_by=user,
        result=reason,
    )
    repo.add_event(
        incident_id,
        Actor.HUMAN.value,
        EventType.REJECTED.value,
        {"action": action.action_name, "user": user, "reason": reason},
    )
    updated = repo.get_action(incident_id, action_id)
    return updated if updated is not None else action


def list_pending_approvals() -> list[PendingApproval]:
    """List pending approvals across all incidents awaiting a human decision."""
    pending: list[PendingApproval] = []
    for incident in repo.list_open_incidents():
        if incident.status != IncidentStatus.AWAITING_APPROVAL:
            continue
        for action in repo.list_actions(incident.incident_id):
            if action.status != ActionStatus.PENDING_APPROVAL:
                continue
            pending.append(
                PendingApproval(
                    incident_id=incident.incident_id,
                    action_id=action.action_id,
                    server_id=incident.server_id,
                    incident_type=incident.incident_type.value,
                    action_name=action.action_name,
                    risk=action.risk.value,
                    reason=action.reason,
                    created_at=action.created_at,
                )
            )
    return pending
