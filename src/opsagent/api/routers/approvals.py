"""Human approval routes (pending, approve, reject)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException

from ...agent.approvals import (
    ActionNotFoundError,
    ApprovalError,
    approve_action,
    list_pending_approvals,
    reject_action,
)
from ..schemas import (
    ActionOut,
    ApproveIn,
    PendingApprovalOut,
    RejectIn,
    action_out,
    pending_out,
)

router = APIRouter()


@router.get("/approvals/pending", response_model=list[PendingApprovalOut])
def get_pending_approvals() -> list[PendingApprovalOut]:
    return [pending_out(pending) for pending in list_pending_approvals()]


@router.post(
    "/incidents/{incident_id}/actions/{action_id}/approve",
    response_model=ActionOut,
)
def approve(
    incident_id: UUID,
    action_id: UUID,
    body: ApproveIn,
) -> ActionOut:
    try:
        action = approve_action(incident_id, action_id, body.user)
    except ActionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ApprovalError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return action_out(action)


@router.post(
    "/incidents/{incident_id}/actions/{action_id}/reject",
    response_model=ActionOut,
)
def reject(
    incident_id: UUID,
    action_id: UUID,
    body: RejectIn,
) -> ActionOut:
    try:
        action = reject_action(incident_id, action_id, body.user, body.reason)
    except ActionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ApprovalError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return action_out(action)
