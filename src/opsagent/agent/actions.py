"""Simulated remediation actions (DESIGN section 8)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel

from ..db import repo
from ..db.models import Fault, FaultCause, FaultType


@dataclass(frozen=True)
class ActionDef:
    name: str
    risk: str
    description: str
    fixes: Callable[[Fault], bool]


class ActionResult(BaseModel):
    success: bool
    effect: str


def _is_high_cpu(fault: Fault, cause: FaultCause | None = None) -> bool:
    if fault.fault_type != FaultType.HIGH_CPU:
        return False
    return cause is None or fault.cause == cause


def _is_disk_full(fault: Fault) -> bool:
    return fault.fault_type == FaultType.DISK_FULL


def _is_restartable(fault: Fault) -> bool:
    return fault.fault_type in (
        FaultType.SERVICE_DOWN,
        FaultType.MEMORY_LEAK,
        FaultType.HIGH_CPU,
    )


ACTIONS: dict[str, ActionDef] = {
    "kill_runaway_process": ActionDef(
        name="kill_runaway_process",
        risk="low",
        description="Kill a runaway process that is pinning the CPU.",
        fixes=lambda fault: _is_high_cpu(fault, FaultCause.RUNAWAY_PROCESS),
    ),
    "clear_logs": ActionDef(
        name="clear_logs",
        risk="low",
        description="Remove old logs to free disk space.",
        fixes=_is_disk_full,
    ),
    "scale_up": ActionDef(
        name="scale_up",
        risk="medium",
        description="Add capacity to absorb a traffic surge.",
        fixes=lambda fault: _is_high_cpu(fault, FaultCause.TRAFFIC_SURGE),
    ),
    "expand_disk": ActionDef(
        name="expand_disk",
        risk="medium",
        description="Expand the server's disk volume.",
        fixes=_is_disk_full,
    ),
    "restart_service": ActionDef(
        name="restart_service",
        risk="medium",
        description="Restart the service.",
        fixes=_is_restartable,
    ),
}


def execute_action(server_id: str, action_name: str) -> ActionResult:
    """Apply a simulated action to the server's current fault, if it matches."""
    action = ACTIONS.get(action_name)
    if action is None:
        raise ValueError(f"unknown action: {action_name}")

    fault = repo.get_fault(server_id)
    if fault is not None and action.fixes(fault):
        repo.clear_fault(server_id)
        return ActionResult(success=True, effect=f"cleared {fault.fault_type.value} fault")
    return ActionResult(success=True, effect="no effect on the current condition")
