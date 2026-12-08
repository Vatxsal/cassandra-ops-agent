"""Aggregate stats route."""

from __future__ import annotations

from fastapi import APIRouter

from ...db import repo
from ...db.models import IncidentStatus
from ..schemas import IncidentCounts, ServerCounts, StatsOut

router = APIRouter()

_STAT_WINDOW_DAYS = 3


@router.get("/stats", response_model=StatsOut)
def get_stats() -> StatsOut:
    server_counts = {"healthy": 0, "degraded": 0, "down": 0}
    for server in repo.list_servers():
        status = server.status.value
        if status in server_counts:
            server_counts[status] += 1

    incidents = repo.list_recent_incidents(days=_STAT_WINDOW_DAYS, limit=200)
    open_count = sum(
        1
        for incident in incidents
        if incident.status not in (IncidentStatus.RESOLVED, IncidentStatus.ESCALATED)
    )
    awaiting = sum(
        1 for incident in incidents if incident.status == IncidentStatus.AWAITING_APPROVAL
    )
    resolved = sum(1 for incident in incidents if incident.status == IncidentStatus.RESOLVED)
    escalated = sum(1 for incident in incidents if incident.status == IncidentStatus.ESCALATED)
    durations = [
        (incident.resolved_at - incident.created_at).total_seconds()
        for incident in incidents
        if incident.status == IncidentStatus.RESOLVED and incident.resolved_at is not None
    ]
    avg = sum(durations) / len(durations) if durations else None

    return StatsOut(
        servers=ServerCounts(**server_counts),
        incidents=IncidentCounts(
            open=open_count,
            awaiting_approval=awaiting,
            resolved=resolved,
            escalated=escalated,
            total=len(incidents),
        ),
        avg_resolution_seconds=avg,
    )
