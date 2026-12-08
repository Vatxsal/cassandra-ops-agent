"""Pure recovery check over recent metric samples (DESIGN section 8)."""

from __future__ import annotations

from pydantic import BaseModel

from ..db.models import MetricSample

_MIN_SAMPLES = 3
_CPU_LIMIT = 80.0
_MEM_LIMIT = 80.0
_DISK_LIMIT = 85.0
_ERROR_LIMIT = 0.1


class RecoveryResult(BaseModel):
    recovered: bool
    failing: list[str]
    details: dict


def check_recovery_samples(
    samples_newest_first: list[MetricSample], server_status: str
) -> RecoveryResult:
    """Check the 3 newest samples and the server status for full recovery."""
    if len(samples_newest_first) < _MIN_SAMPLES:
        return RecoveryResult(
            recovered=False,
            failing=[],
            details={
                "samples": len(samples_newest_first),
                "server_status": server_status,
                "reason": "insufficient_samples",
            },
        )

    recent = samples_newest_first[:_MIN_SAMPLES]
    thresholds = (
        ("cpu_pct", _CPU_LIMIT),
        ("mem_pct", _MEM_LIMIT),
        ("disk_pct", _DISK_LIMIT),
        ("error_rate", _ERROR_LIMIT),
    )
    failing = [
        metric
        for metric, limit in thresholds
        if any(getattr(sample, metric) >= limit for sample in recent)
    ]
    if server_status == "down":
        failing.append("server_status")

    newest = recent[0]
    details = {
        "samples": len(recent),
        "server_status": server_status,
        "cpu_pct": newest.cpu_pct,
        "mem_pct": newest.mem_pct,
        "disk_pct": newest.disk_pct,
        "error_rate": newest.error_rate,
        "thresholds": {
            "cpu_pct": _CPU_LIMIT,
            "mem_pct": _MEM_LIMIT,
            "disk_pct": _DISK_LIMIT,
            "error_rate": _ERROR_LIMIT,
        },
    }
    return RecoveryResult(recovered=not failing, failing=failing, details=details)
