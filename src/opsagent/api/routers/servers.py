"""Server and metrics routes."""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, HTTPException, Query

from ...db import repo
from ..schemas import MetricOut, ServerOut, metric_out, server_out

router = APIRouter()


@router.get("/servers", response_model=list[ServerOut])
def list_servers() -> list[ServerOut]:
    servers = repo.list_servers()
    open_counts = Counter(incident.server_id for incident in repo.list_open_incidents())
    result: list[ServerOut] = []
    for server in servers:
        latest_samples = repo.get_latest_metrics(server.server_id, n=1)
        latest = metric_out(latest_samples[0]) if latest_samples else None
        result.append(server_out(server, latest, open_counts.get(server.server_id, 0)))
    return result


@router.get("/servers/{server_id}/metrics", response_model=list[MetricOut])
def get_server_metrics(
    server_id: str,
    minutes: int = Query(15, ge=1, le=120),
) -> list[MetricOut]:
    if repo.get_server(server_id) is None:
        raise HTTPException(status_code=404, detail=f"server not found: {server_id}")
    samples = repo.get_recent_metrics(server_id, minutes)
    return [metric_out(sample) for sample in reversed(samples)]
