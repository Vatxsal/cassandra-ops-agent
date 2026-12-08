"""Every Cassandra query in the app lives here (see docs/DESIGN.md section 4.2)."""

from __future__ import annotations

import json
import time
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

from cassandra.query import BatchStatement, BatchType
from cassandra.util import uuid_from_time

from .models import (
    ActionRecord,
    ActionStatus,
    Fault,
    Incident,
    IncidentEvent,
    IncidentStatus,
    MetricSample,
    Server,
    ServerStatus,
)
from .session import get_prepared, get_session

SHARD_COUNT = 4
OPEN_SHARDS = range(SHARD_COUNT)

_INSERT_SERVER = """
INSERT INTO opsagent.servers
    (server_id, hostname, env, server_role, region, status, updated_at)
VALUES (?, ?, ?, ?, ?, ?, ?)
"""
_SELECT_SERVER = """
SELECT server_id, hostname, env, server_role, region, status, updated_at
FROM opsagent.servers WHERE server_id = ?
"""
_SELECT_SERVERS = """
SELECT server_id, hostname, env, server_role, region, status, updated_at
FROM opsagent.servers
"""
_UPDATE_SERVER_STATUS = """
UPDATE opsagent.servers SET status = ?, updated_at = ? WHERE server_id = ?
"""

_INSERT_METRIC = """
INSERT INTO opsagent.metrics_by_server_day
    (server_id, bucket_day, ts, cpu_pct, mem_pct, disk_pct, net_in_kbps, error_rate)
VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""
_SELECT_METRICS_SINCE = """
SELECT server_id, bucket_day, ts, cpu_pct, mem_pct, disk_pct, net_in_kbps, error_rate
FROM opsagent.metrics_by_server_day
WHERE server_id = ? AND bucket_day = ? AND ts >= ?
"""
_SELECT_METRICS_DAY_LIMIT = """
SELECT server_id, bucket_day, ts, cpu_pct, mem_pct, disk_pct, net_in_kbps, error_rate
FROM opsagent.metrics_by_server_day
WHERE server_id = ? AND bucket_day = ? LIMIT ?
"""

_INSERT_FAULT = """
INSERT INTO opsagent.faults (server_id, fault_type, cause, severity, started_at)
VALUES (?, ?, ?, ?, ?)
"""
_SELECT_FAULT = """
SELECT server_id, fault_type, cause, severity, started_at
FROM opsagent.faults WHERE server_id = ?
"""
_SELECT_FAULTS = """
SELECT server_id, fault_type, cause, severity, started_at FROM opsagent.faults
"""
_DELETE_FAULT = "DELETE FROM opsagent.faults WHERE server_id = ?"

_INSERT_INCIDENT = """
INSERT INTO opsagent.incidents_by_id
    (incident_id, server_id, incident_type, severity, title, description, status,
     diagnosis, resolution_summary, created_at, updated_at, resolved_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""
_SELECT_INCIDENT = """
SELECT incident_id, server_id, incident_type, severity, title, description, status,
       diagnosis, resolution_summary, created_at, updated_at, resolved_at
FROM opsagent.incidents_by_id WHERE incident_id = ?
"""
_UPDATE_INCIDENT_UPDATED_AT = """
UPDATE opsagent.incidents_by_id SET updated_at = ? WHERE incident_id = ?
"""
_UPDATE_INCIDENT = """
UPDATE opsagent.incidents_by_id
SET status = ?, diagnosis = ?, resolution_summary = ?, updated_at = ?, resolved_at = ?
WHERE incident_id = ?
"""
_INSERT_OPEN_INCIDENT = """
INSERT INTO opsagent.open_incidents
    (shard, created_at, incident_id, server_id, incident_type)
VALUES (?, ?, ?, ?, ?)
"""
_DELETE_OPEN_INCIDENT = """
DELETE FROM opsagent.open_incidents WHERE shard = ? AND created_at = ? AND incident_id = ?
"""
_SELECT_OPEN_IDS = "SELECT incident_id FROM opsagent.open_incidents WHERE shard = ?"
_SELECT_OPEN_ROWS = """
SELECT incident_id, server_id, incident_type, created_at
FROM opsagent.open_incidents WHERE shard = ?
"""
_INSERT_INCIDENT_BY_DAY = """
INSERT INTO opsagent.incidents_by_day (bucket_day, created_at, incident_id)
VALUES (?, ?, ?)
"""
_SELECT_INCIDENT_IDS_BY_DAY = """
SELECT incident_id FROM opsagent.incidents_by_day
WHERE bucket_day = ? LIMIT ?
"""

_INSERT_EVENT = """
INSERT INTO opsagent.incident_events (incident_id, ts, actor, event_type, payload)
VALUES (?, ?, ?, ?, ?)
"""
_SELECT_EVENTS = """
SELECT incident_id, ts, actor, event_type, payload
FROM opsagent.incident_events WHERE incident_id = ?
"""

_INSERT_ACTION = """
INSERT INTO opsagent.actions_by_incident
    (incident_id, action_id, action_name, params, risk, status, reason,
     approved_by, result, created_at, updated_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""
_SELECT_ACTION = """
SELECT incident_id, action_id, action_name, params, risk, status, reason,
       approved_by, result, created_at, updated_at
FROM opsagent.actions_by_incident WHERE incident_id = ? AND action_id = ?
"""
_SELECT_ACTIONS = """
SELECT incident_id, action_id, action_name, params, risk, status, reason,
       approved_by, result, created_at, updated_at
FROM opsagent.actions_by_incident WHERE incident_id = ?
"""
_UPDATE_ACTION = """
UPDATE opsagent.actions_by_incident
SET action_name = ?, params = ?, risk = ?, status = ?, reason = ?,
    approved_by = ?, result = ?, updated_at = ?
WHERE incident_id = ? AND action_id = ?
"""


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _as_utc(value: datetime | None) -> datetime | None:
    """Normalize a driver datetime to timezone-aware UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _as_date(value) -> date:
    """Convert a driver ``Date`` (or date) to a plain ``datetime.date``."""
    if isinstance(value, date):
        return value
    return value.date()


def _dumps(payload: dict | None) -> str | None:
    if payload is None:
        return None
    return json.dumps(payload)


def _loads(text: str | None) -> dict | None:
    if text is None:
        return None
    return json.loads(text)


def _server_from_row(row) -> Server:
    return Server(
        server_id=row.server_id,
        hostname=row.hostname,
        env=row.env,
        server_role=row.server_role,
        region=row.region,
        status=row.status,
        updated_at=_as_utc(row.updated_at),
    )


def _metric_from_row(row) -> MetricSample:
    return MetricSample(
        server_id=row.server_id,
        bucket_day=_as_date(row.bucket_day),
        ts=_as_utc(row.ts),
        cpu_pct=row.cpu_pct,
        mem_pct=row.mem_pct,
        disk_pct=row.disk_pct,
        net_in_kbps=row.net_in_kbps,
        error_rate=row.error_rate,
    )


def _fault_from_row(row) -> Fault:
    return Fault(
        server_id=row.server_id,
        fault_type=row.fault_type,
        cause=row.cause,
        severity=row.severity,
        started_at=_as_utc(row.started_at),
    )


def _incident_from_row(row) -> Incident:
    return Incident(
        incident_id=row.incident_id,
        server_id=row.server_id,
        incident_type=row.incident_type,
        severity=row.severity,
        title=row.title,
        description=row.description,
        status=row.status,
        diagnosis=row.diagnosis,
        resolution_summary=row.resolution_summary,
        created_at=_as_utc(row.created_at),
        updated_at=_as_utc(row.updated_at),
        resolved_at=_as_utc(row.resolved_at),
    )


def _event_from_row(row) -> IncidentEvent:
    return IncidentEvent(
        incident_id=row.incident_id,
        ts=row.ts,
        actor=row.actor,
        event_type=row.event_type,
        payload=_loads(row.payload),
    )


def _action_from_row(row) -> ActionRecord:
    return ActionRecord(
        incident_id=row.incident_id,
        action_id=row.action_id,
        action_name=row.action_name,
        params=_loads(row.params) or {},
        risk=row.risk,
        status=row.status,
        reason=row.reason,
        approved_by=row.approved_by,
        result=row.result,
        created_at=_as_utc(row.created_at),
        updated_at=_as_utc(row.updated_at),
    )


# --- servers ---------------------------------------------------------------


def upsert_server(server: Server) -> None:
    get_session().execute(
        get_prepared(_INSERT_SERVER),
        (
            server.server_id,
            server.hostname,
            server.env,
            server.server_role,
            server.region,
            server.status.value,
            _as_utc(server.updated_at),
        ),
    )


def get_server(server_id: str) -> Server | None:
    row = get_session().execute(get_prepared(_SELECT_SERVER), (server_id,)).one()
    return None if row is None else _server_from_row(row)


def list_servers() -> list[Server]:
    rows = get_session().execute(get_prepared(_SELECT_SERVERS))
    return [_server_from_row(row) for row in rows]


def set_server_status(server_id: str, status: str) -> None:
    get_session().execute(
        get_prepared(_UPDATE_SERVER_STATUS),
        (ServerStatus(status).value, _utcnow(), server_id),
    )


# --- metrics ---------------------------------------------------------------


def insert_metric(sample: MetricSample) -> None:
    get_session().execute(
        get_prepared(_INSERT_METRIC),
        (
            sample.server_id,
            sample.bucket_day,
            _as_utc(sample.ts),
            sample.cpu_pct,
            sample.mem_pct,
            sample.disk_pct,
            sample.net_in_kbps,
            sample.error_rate,
        ),
    )


def get_recent_metrics(server_id: str, minutes: int = 15) -> list[MetricSample]:
    now = _utcnow()
    window_start = now - timedelta(minutes=minutes)
    statement = get_prepared(_SELECT_METRICS_SINCE)
    rows = []
    day: date = window_start.date()
    while day <= now.date():
        rows.extend(get_session().execute(statement, (server_id, day, window_start)))
        day += timedelta(days=1)
    samples = [_metric_from_row(row) for row in rows]
    samples.sort(key=lambda sample: sample.ts, reverse=True)
    return samples


def get_latest_metrics(server_id: str, n: int = 3) -> list[MetricSample]:
    statement = get_prepared(_SELECT_METRICS_DAY_LIMIT)
    rows = []
    day: date = _utcnow().date()
    for _ in range(7):
        rows.extend(get_session().execute(statement, (server_id, day, n)))
        if len(rows) >= n:
            break
        day -= timedelta(days=1)
    samples = [_metric_from_row(row) for row in rows]
    samples.sort(key=lambda sample: sample.ts, reverse=True)
    return samples[:n]


# --- faults ----------------------------------------------------------------


def set_fault(fault: Fault) -> None:
    get_session().execute(
        get_prepared(_INSERT_FAULT),
        (
            fault.server_id,
            fault.fault_type.value,
            fault.cause.value,
            fault.severity,
            _as_utc(fault.started_at),
        ),
    )


def get_fault(server_id: str) -> Fault | None:
    row = get_session().execute(get_prepared(_SELECT_FAULT), (server_id,)).one()
    return None if row is None else _fault_from_row(row)


def clear_fault(server_id: str) -> None:
    get_session().execute(get_prepared(_DELETE_FAULT), (server_id,))


def list_faults() -> list[Fault]:
    rows = get_session().execute(get_prepared(_SELECT_FAULTS))
    return [_fault_from_row(row) for row in rows]


# --- incidents -------------------------------------------------------------


def create_incident(
    server_id: str,
    incident_type: str,
    severity: str,
    title: str,
    description: str,
) -> Incident:
    incident_id = uuid4()
    now = _utcnow()
    status = IncidentStatus.OPEN
    shard = incident_id.int % SHARD_COUNT
    batch = BatchStatement(batch_type=BatchType.LOGGED)
    batch.add(
        get_prepared(_INSERT_INCIDENT),
        (
            incident_id,
            server_id,
            incident_type,
            severity,
            title,
            description,
            status.value,
            None,
            None,
            now,
            now,
            None,
        ),
    )
    batch.add(
        get_prepared(_INSERT_OPEN_INCIDENT),
        (shard, now, incident_id, server_id, incident_type),
    )
    batch.add(
        get_prepared(_INSERT_INCIDENT_BY_DAY),
        (now.date(), now, incident_id),
    )
    get_session().execute(batch)
    return Incident(
        incident_id=incident_id,
        server_id=server_id,
        incident_type=incident_type,
        severity=severity,
        title=title,
        description=description,
        status=status,
        created_at=now,
        updated_at=now,
    )


def get_incident(incident_id: UUID) -> Incident | None:
    row = get_session().execute(get_prepared(_SELECT_INCIDENT), (incident_id,)).one()
    return None if row is None else _incident_from_row(row)


def list_recent_incidents(days: int = 3, limit: int = 50) -> list[Incident]:
    statement = get_prepared(_SELECT_INCIDENT_IDS_BY_DAY)
    today = _utcnow().date()
    incidents: list[Incident] = []
    for offset in range(days):
        if len(incidents) >= limit:
            break
        day = today - timedelta(days=offset)
        rows = get_session().execute(statement, (day, limit - len(incidents)))
        for row in rows:
            incident = get_incident(row.incident_id)
            if incident is not None:
                incidents.append(incident)
            if len(incidents) >= limit:
                break
    return incidents


def list_open_incidents() -> list[Incident]:
    statement = get_prepared(_SELECT_OPEN_IDS)
    incidents: list[Incident] = []
    for shard in OPEN_SHARDS:
        for row in get_session().execute(statement, (shard,)):
            incident = get_incident(row.incident_id)
            if incident is not None:
                incidents.append(incident)
    incidents.sort(key=lambda incident: incident.created_at)
    return incidents


def find_open_incident(server_id: str, incident_type: str) -> Incident | None:
    statement = get_prepared(_SELECT_OPEN_ROWS)
    matches: list[tuple[datetime, UUID]] = []
    for shard in OPEN_SHARDS:
        for row in get_session().execute(statement, (shard,)):
            if row.server_id == server_id and row.incident_type == incident_type:
                matches.append((_as_utc(row.created_at), row.incident_id))
    if not matches:
        return None
    matches.sort(key=lambda match: match[0])
    return get_incident(matches[0][1])


def update_incident(
    incident_id: UUID,
    *,
    status: str | None = None,
    diagnosis: str | None = None,
    resolution_summary: str | None = None,
) -> None:
    incident = get_incident(incident_id)
    if incident is None:
        raise ValueError(f"incident {incident_id} not found")

    now = _utcnow()
    new_status = IncidentStatus(status) if status is not None else incident.status
    new_diagnosis = diagnosis if diagnosis is not None else incident.diagnosis
    new_summary = (
        resolution_summary if resolution_summary is not None else incident.resolution_summary
    )
    terminal = new_status in (IncidentStatus.RESOLVED, IncidentStatus.ESCALATED)
    resolved_at = incident.resolved_at
    if terminal and resolved_at is None:
        resolved_at = now

    get_session().execute(
        get_prepared(_UPDATE_INCIDENT),
        (new_status.value, new_diagnosis, new_summary, now, resolved_at, incident_id),
    )
    if terminal:
        get_session().execute(
            get_prepared(_DELETE_OPEN_INCIDENT),
            (incident_id.int % SHARD_COUNT, incident.created_at, incident_id),
        )


def set_incident_updated_at(incident_id: UUID, updated_at: datetime) -> None:
    """Force an incident's ``updated_at`` (used to simulate a stale run in tests)."""
    get_session().execute(
        get_prepared(_UPDATE_INCIDENT_UPDATED_AT), (_as_utc(updated_at), incident_id)
    )


# --- events ----------------------------------------------------------------


def add_event(
    incident_id: UUID,
    actor: str,
    event_type: str,
    payload: dict | None = None,
) -> None:
    get_session().execute(
        get_prepared(_INSERT_EVENT),
        (incident_id, uuid_from_time(time.time()), actor, event_type, _dumps(payload)),
    )


def list_events(incident_id: UUID) -> list[IncidentEvent]:
    rows = get_session().execute(get_prepared(_SELECT_EVENTS), (incident_id,))
    return [_event_from_row(row) for row in rows]


# --- actions ---------------------------------------------------------------


def create_action(
    incident_id: UUID,
    action_name: str,
    params: dict,
    risk: str,
    status: str,
    reason: str,
) -> ActionRecord:
    action_id = uuid_from_time(time.time())
    now = _utcnow()
    get_session().execute(
        get_prepared(_INSERT_ACTION),
        (
            incident_id,
            action_id,
            action_name,
            _dumps(params),
            risk,
            status,
            reason,
            None,
            None,
            now,
            now,
        ),
    )
    return ActionRecord(
        incident_id=incident_id,
        action_id=action_id,
        action_name=action_name,
        params=params,
        risk=risk,
        status=status,
        reason=reason,
        created_at=now,
        updated_at=now,
    )


def update_action(
    incident_id: UUID,
    action_id: UUID,
    *,
    status: str | None = None,
    approved_by: str | None = None,
    result: str | None = None,
) -> None:
    action = get_action(incident_id, action_id)
    if action is None:
        raise ValueError(f"action {action_id} on incident {incident_id} not found")

    new_status = ActionStatus(status) if status is not None else action.status
    new_approved_by = approved_by if approved_by is not None else action.approved_by
    new_result = result if result is not None else action.result
    get_session().execute(
        get_prepared(_UPDATE_ACTION),
        (
            action.action_name,
            _dumps(action.params),
            action.risk.value,
            new_status.value,
            action.reason,
            new_approved_by,
            new_result,
            _utcnow(),
            incident_id,
            action_id,
        ),
    )


def get_action(incident_id: UUID, action_id: UUID) -> ActionRecord | None:
    row = get_session().execute(get_prepared(_SELECT_ACTION), (incident_id, action_id)).one()
    return None if row is None else _action_from_row(row)


def list_actions(incident_id: UUID) -> list[ActionRecord]:
    rows = get_session().execute(get_prepared(_SELECT_ACTIONS), (incident_id,))
    return [_action_from_row(row) for row in rows]


# --- maintenance -----------------------------------------------------------

_TRUNCATE_CQL: dict[str, str] = {
    "faults": "TRUNCATE opsagent.faults",
    "incidents_by_id": "TRUNCATE opsagent.incidents_by_id",
    "open_incidents": "TRUNCATE opsagent.open_incidents",
    "incidents_by_day": "TRUNCATE opsagent.incidents_by_day",
    "incident_events": "TRUNCATE opsagent.incident_events",
    "actions_by_incident": "TRUNCATE opsagent.actions_by_incident",
    "metrics_by_server_day": "TRUNCATE opsagent.metrics_by_server_day",
}


def truncate_tables(tables: Iterable[str]) -> None:
    """TRUNCATE the named allow-listed tables (never ``servers`` or the keyspace)."""
    session = get_session()
    for table in tables:
        try:
            statement = _TRUNCATE_CQL[table]
        except KeyError as exc:
            raise ValueError(f"table is not resetable: {table}") from exc
        session.execute(statement)
