"""Thin detector runner: read metrics, evaluate rules, open incidents."""

from __future__ import annotations

from ..db import repo
from ..db.models import Actor, EventType, Incident
from .rules import evaluate


def detect_once() -> list[Incident]:
    """Run the detector against every server and return newly created incidents."""
    created: list[Incident] = []
    for server in repo.list_servers():
        samples = repo.get_latest_metrics(server.server_id, n=5)
        for finding in evaluate(server, samples):
            if repo.find_open_incident(server.server_id, finding.incident_type) is not None:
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
