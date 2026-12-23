"""Pydantic request/response models and converters for the API."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from cassandra.util import datetime_from_uuid1
from pydantic import BaseModel

from ..agent.approvals import PendingApproval
from ..db.models import ActionRecord, Fault, Incident, IncidentEvent, MetricSample, Server


class MetricOut(BaseModel):
    ts: datetime
    cpu_pct: float
    mem_pct: float
    disk_pct: float
    net_in_kbps: float
    error_rate: float


class ServerOut(BaseModel):
    server_id: str
    hostname: str
    env: str
    server_role: str
    region: str
    status: str
    updated_at: datetime
    latest: MetricOut | None
    open_incidents: int


class IncidentOut(BaseModel):
    incident_id: UUID
    server_id: str
    incident_type: str
    severity: str
    title: str
    description: str
    status: str
    diagnosis: str | None
    resolution_summary: str | None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None


class EventOut(BaseModel):
    ts: datetime
    actor: str
    event_type: str
    payload: dict | None


class ActionOut(BaseModel):
    action_id: UUID
    action_name: str
    params: dict
    risk: str
    status: str
    reason: str
    approved_by: str | None
    result: str | None
    created_at: datetime
    updated_at: datetime


class IncidentDetailOut(BaseModel):
    incident: IncidentOut
    events: list[EventOut]
    actions: list[ActionOut]


class PendingApprovalOut(BaseModel):
    incident_id: UUID
    action_id: UUID
    server_id: str
    incident_type: str
    action_name: str
    risk: str
    reason: str
    created_at: datetime


class FaultOut(BaseModel):
    server_id: str
    fault_type: str
    cause: str
    severity: float
    started_at: datetime


class ServerCounts(BaseModel):
    healthy: int
    degraded: int
    down: int


class IncidentCounts(BaseModel):
    open: int
    awaiting_approval: int
    resolved: int
    escalated: int
    total: int


class StatsOut(BaseModel):
    servers: ServerCounts
    incidents: IncidentCounts
    avg_resolution_seconds: float | None


class ApproveIn(BaseModel):
    user: str = "dashboard-user"


class RejectIn(BaseModel):
    user: str = "dashboard-user"
    reason: str = ""


class InjectIn(BaseModel):
    server_id: str
    fault_type: str
    cause: str | None = None
    severity: float = 0.9


class ClearIn(BaseModel):
    server_id: str


class DigestToggleIn(BaseModel):
    enabled: bool


class NotificationStatusOut(BaseModel):
    email_ready: bool
    problem: str | None
    digest_enabled: bool
    interval_seconds: float
    last_sent_at: datetime | None
    last_error: str | None


def _uuid_time(value: UUID) -> datetime:
    stamp = datetime_from_uuid1(value)
    if stamp.tzinfo is None:
        return stamp.replace(tzinfo=UTC)
    return stamp.astimezone(UTC)


def metric_out(sample: MetricSample) -> MetricOut:
    return MetricOut(
        ts=sample.ts,
        cpu_pct=sample.cpu_pct,
        mem_pct=sample.mem_pct,
        disk_pct=sample.disk_pct,
        net_in_kbps=sample.net_in_kbps,
        error_rate=sample.error_rate,
    )


def server_out(server: Server, latest: MetricOut | None, open_incidents: int) -> ServerOut:
    return ServerOut(
        server_id=server.server_id,
        hostname=server.hostname,
        env=server.env,
        server_role=server.server_role,
        region=server.region,
        status=server.status.value,
        updated_at=server.updated_at,
        latest=latest,
        open_incidents=open_incidents,
    )


def incident_out(incident: Incident) -> IncidentOut:
    return IncidentOut(
        incident_id=incident.incident_id,
        server_id=incident.server_id,
        incident_type=incident.incident_type.value,
        severity=incident.severity.value,
        title=incident.title,
        description=incident.description,
        status=incident.status.value,
        diagnosis=incident.diagnosis,
        resolution_summary=incident.resolution_summary,
        created_at=incident.created_at,
        updated_at=incident.updated_at,
        resolved_at=incident.resolved_at,
    )


def event_out(event: IncidentEvent) -> EventOut:
    return EventOut(
        ts=_uuid_time(event.ts),
        actor=event.actor.value,
        event_type=event.event_type.value,
        payload=event.payload,
    )


def action_out(action: ActionRecord) -> ActionOut:
    return ActionOut(
        action_id=action.action_id,
        action_name=action.action_name,
        params=action.params,
        risk=action.risk.value,
        status=action.status.value,
        reason=action.reason,
        approved_by=action.approved_by,
        result=action.result,
        created_at=action.created_at,
        updated_at=action.updated_at,
    )


def pending_out(pending: PendingApproval) -> PendingApprovalOut:
    return PendingApprovalOut(
        incident_id=pending.incident_id,
        action_id=pending.action_id,
        server_id=pending.server_id,
        incident_type=pending.incident_type,
        action_name=pending.action_name,
        risk=pending.risk,
        reason=pending.reason,
        created_at=pending.created_at,
    )


def fault_out(fault: Fault) -> FaultOut:
    return FaultOut(
        server_id=fault.server_id,
        fault_type=fault.fault_type.value,
        cause=fault.cause.value,
        severity=fault.severity,
        started_at=fault.started_at,
    )
