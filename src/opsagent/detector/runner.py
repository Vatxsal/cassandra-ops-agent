"""Thin detector runner: read metrics, evaluate rules, open incidents."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from ..config import get_settings
from ..db import repo
from ..db.models import Actor, EventType, Incident
from .rules import evaluate
from .suppression import is_suppressed

_LOG = logging.getLogger("opsagent.detector")


def detect_once() -> list[Incident]:
    """Run the detector against every server and return newly created incidents."""
    settings = get_settings()
    now = datetime.now(UTC)
    recent_incidents = repo.list_recent_incidents(days=1, limit=200)

    created: list[Incident] = []
    for server in repo.list_servers():
        samples = repo.get_latest_metrics(server.server_id, n=5)
        for finding in evaluate(server, samples):
            if repo.find_open_incident(server.server_id, finding.incident_type) is not None:
                continue
            if is_suppressed(
                recent_incidents,
                server.server_id,
                finding.incident_type,
                now,
                settings.escalation_cooldown_minutes,
            ):
                _LOG.info(
                    "suppressed: recent escalation for %s %s",
                    server.server_id,
                    finding.incident_type,
                )
                continue
            incident = repo.create_incident(
                server.server_id,
                finding.incident_type,
                finding.severity,
                finding.title,
                finding.description,
            )
            repo.add_event(
                incident.incident_id,
                Actor.DETECTOR.value,
                EventType.DETECTED.value,
                finding.details,
            )
            created.append(incident)
    return created
