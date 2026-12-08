"""Suppress re-detection shortly after an escalation (flap suppression)."""

from __future__ import annotations

from datetime import datetime, timedelta

from ..db.models import Incident, IncidentStatus


def is_suppressed(
    incidents: list[Incident],
    server_id: str,
    incident_type: str,
    now: datetime,
    cooldown_minutes: int,
) -> bool:
    """True if a recent escalation for the same server and type is still in cooldown."""
    cutoff = now - timedelta(minutes=cooldown_minutes)
    for incident in incidents:
        if incident.server_id != server_id:
            continue
        if getattr(incident.incident_type, "value", incident.incident_type) != incident_type:
            continue
        if incident.status != IncidentStatus.ESCALATED:
            continue
        if incident.resolved_at is None:
            continue
        if cutoff <= incident.resolved_at <= now:
            return True
    return False
