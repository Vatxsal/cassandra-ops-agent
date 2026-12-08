"""Health route."""

from __future__ import annotations

from fastapi import APIRouter

from ...db import repo

router = APIRouter()


@router.get("/health")
def health() -> dict:
    """Return app status and whether Cassandra is reachable; never raises."""
    try:
        repo.get_server("__healthcheck__")
        cassandra = True
    except Exception:  # noqa: BLE001 - health must never raise
        cassandra = False
    return {"status": "ok", "cassandra": cassandra}
