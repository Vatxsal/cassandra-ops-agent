"""Incident list and detail routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from ...db import repo
from ..schemas import (
    IncidentDetailOut,
    IncidentOut,
    action_out,
    event_out,
    incident_out,
)

router = APIRouter()


@router.get("/incidents", response_model=list[IncidentOut])
def list_incidents(
    limit: int = Query(50, ge=1, le=200),
    days: int = Query(3, ge=1, le=7),
    status: str | None = None,
) -> list[IncidentOut]:
    incidents = repo.list_recent_incidents(days=days, limit=200)
    if status is not None:
        incidents = [incident for incident in incidents if incident.status.value == status]
    return [incident_out(incident) for incident in incidents[:limit]]


@router.get("/incidents/{incident_id}", response_model=IncidentDetailOut)
def get_incident_detail(incident_id: UUID) -> IncidentDetailOut:
    incident = repo.get_incident(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail=f"incident not found: {incident_id}")
    events = [event_out(event) for event in repo.list_events(incident_id)]
    actions = [action_out(action) for action in repo.list_actions(incident_id)]
    return IncidentDetailOut(
        incident=incident_out(incident),
        events=events,
        actions=actions,
    )
