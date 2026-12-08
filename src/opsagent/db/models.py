"""Pydantic models and string enums for all data crossing the data layer."""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel


class IncidentStatus(str, Enum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    AWAITING_APPROVAL = "awaiting_approval"
    REMEDIATING = "remediating"
    VERIFYING = "verifying"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class FaultType(str, Enum):
    HIGH_CPU = "high_cpu"
    DISK_FULL = "disk_full"
    SERVICE_DOWN = "service_down"
    MEMORY_LEAK = "memory_leak"


class FaultCause(str, Enum):
    RUNAWAY_PROCESS = "runaway_process"
    TRAFFIC_SURGE = "traffic_surge"
    DEFAULT = "default"


class Severity(str, Enum):
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ServerStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"


class Risk(str, Enum):
    LOW = "low"
    MEDIUM = "medium"


class ActionStatus(str, Enum):
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXECUTED = "executed"
    FAILED = "failed"


class Actor(str, Enum):
    DETECTOR = "detector"
    AGENT = "agent"
    HUMAN = "human"
    REMEDIATOR = "remediator"
    SYSTEM = "system"


class EventType(str, Enum):
    DETECTED = "detected"
    INVESTIGATION_STARTED = "investigation_started"
    SKILL_LOADED = "skill_loaded"
    METRICS_READ = "metrics_read"
    DIAGNOSED = "diagnosed"
    ACTION_PROPOSED = "action_proposed"
    APPROVAL_REQUESTED = "approval_requested"
    APPROVED = "approved"
    REJECTED = "rejected"
    ACTION_EXECUTED = "action_executed"
    ACTION_FAILED = "action_failed"
    VERIFICATION_PASSED = "verification_passed"
    VERIFICATION_FAILED = "verification_failed"
    RESOLVED = "resolved"
    ESCALATED = "escalated"
    NOTE = "note"


class Server(BaseModel):
    server_id: str
    hostname: str
    env: str
    server_role: str
    region: str
    status: ServerStatus
    updated_at: datetime


class MetricSample(BaseModel):
    server_id: str
    bucket_day: date
    ts: datetime
    cpu_pct: float
    mem_pct: float
    disk_pct: float
    net_in_kbps: float
    error_rate: float


class Fault(BaseModel):
    server_id: str
    fault_type: FaultType
    cause: FaultCause
    severity: float
    started_at: datetime


class Incident(BaseModel):
    incident_id: UUID
    server_id: str
    incident_type: FaultType
    severity: Severity
    title: str
    description: str
    status: IncidentStatus
    diagnosis: str | None = None
    resolution_summary: str | None = None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None


class IncidentEvent(BaseModel):
    incident_id: UUID
    ts: UUID
    actor: Actor
    event_type: EventType
    payload: dict | None = None


class ActionRecord(BaseModel):
    incident_id: UUID
    action_id: UUID
    action_name: str
    params: dict
    risk: Risk
    status: ActionStatus
    reason: str
    approved_by: str | None = None
    result: str | None = None
    created_at: datetime
    updated_at: datetime
