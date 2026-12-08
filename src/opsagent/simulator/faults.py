"""Fault injection/clear helpers shared by the simulator CLI and the API."""

from __future__ import annotations

from datetime import UTC, datetime

from ..db import repo
from ..db.models import Fault, FaultCause, FaultType

_MIN_SEVERITY = 0.3
_MAX_SEVERITY = 1.0


def _require_server(server_id: str) -> None:
    if repo.get_server(server_id) is None:
        raise ValueError(f"unknown server id: {server_id}")


def inject_fault(
    server_id: str,
    fault_type: str,
    cause: str | None = None,
    severity: float = 0.9,
) -> Fault:
    """Validate and persist a fault for one server."""
    _require_server(server_id)
    if not _MIN_SEVERITY <= severity <= _MAX_SEVERITY:
        raise ValueError(f"severity must be between {_MIN_SEVERITY:.1f} and {_MAX_SEVERITY:.1f}")
    try:
        parsed_type = FaultType(fault_type)
    except ValueError as exc:
        raise ValueError(f"invalid fault type: {fault_type}") from exc

    if cause is None:
        parsed_cause = FaultCause.DEFAULT
    else:
        try:
            parsed_cause = FaultCause(cause)
        except ValueError as exc:
            raise ValueError(f"invalid cause: {cause}") from exc
    if parsed_type != FaultType.HIGH_CPU:
        parsed_cause = FaultCause.DEFAULT

    fault = Fault(
        server_id=server_id,
        fault_type=parsed_type,
        cause=parsed_cause,
        severity=severity,
        started_at=datetime.now(UTC),
    )
    repo.set_fault(fault)
    return fault


def clear_server_fault(server_id: str) -> None:
    """Validate the server and clear its fault."""
    _require_server(server_id)
    repo.clear_fault(server_id)
