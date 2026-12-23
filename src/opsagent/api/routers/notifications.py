"""Email summary routes: status, send now, and the every-minute toggle."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ...config import get_settings
from ...digest import get_scheduler, ready_problem
from ..schemas import DigestToggleIn, NotificationStatusOut

router = APIRouter()


def _status() -> NotificationStatusOut:
    digest = get_scheduler().status()
    return NotificationStatusOut(
        email_ready=ready_problem() is None,
        problem=ready_problem(),
        digest_enabled=digest.enabled,
        interval_seconds=get_settings().digest_interval_seconds,
        last_sent_at=digest.last_sent_at,
        last_error=digest.last_error,
    )


@router.get("/notifications", response_model=NotificationStatusOut)
def get_notifications() -> NotificationStatusOut:
    return _status()


@router.post("/notifications/send-now", response_model=NotificationStatusOut)
def send_now() -> NotificationStatusOut:
    error = get_scheduler().send_now()
    if error is not None:
        raise HTTPException(status_code=409, detail=error)
    return _status()


@router.post("/notifications/digest", response_model=NotificationStatusOut)
def set_digest(body: DigestToggleIn) -> NotificationStatusOut:
    scheduler = get_scheduler()
    if not body.enabled:
        scheduler.stop()
        return _status()
    problem = ready_problem()
    if problem is not None:
        raise HTTPException(status_code=409, detail=problem)
    scheduler.start()
    return _status()
