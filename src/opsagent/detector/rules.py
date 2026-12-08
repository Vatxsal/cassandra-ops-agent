"""Pure detector rules (see docs/DESIGN.md section 6)."""

from __future__ import annotations

from pydantic import BaseModel

from ..db.models import FaultType, MetricSample, Server, Severity

_HIGH_CPU_THRESHOLD = 90.0
_HIGH_CPU_CRITICAL = 97.0
_DISK_THRESHOLD = 90.0
_MEM_THRESHOLD = 85.0
_ERROR_THRESHOLD = 0.5


class Finding(BaseModel):
    """One detection result, ready to become an incident."""

    incident_type: str
    severity: str
    title: str
    description: str
    details: dict


def _describe(sample: MetricSample) -> str:
    return (
        f"cpu={sample.cpu_pct:.1f}% mem={sample.mem_pct:.1f}% "
        f"disk={sample.disk_pct:.1f}% net_in={sample.net_in_kbps:.1f}kbps "
        f"error_rate={sample.error_rate:.3f}"
    )


def _strictly_increasing_over_time(values_newest_first: list[float]) -> bool:
    """True when values increase as time advances (i.e. decrease newest-first)."""
    return all(
        values_newest_first[index] > values_newest_first[index + 1]
        for index in range(len(values_newest_first) - 1)
    )


def evaluate(server: Server, samples_newest_first: list[MetricSample]) -> list[Finding]:
    """Evaluate all rules against the newest samples and return every finding."""
    samples = samples_newest_first
    findings: list[Finding] = []

    if len(samples) >= 3 and all(sample.cpu_pct >= _HIGH_CPU_THRESHOLD for sample in samples[:3]):
        newest = samples[0]
        severity = (
            Severity.CRITICAL.value if newest.cpu_pct >= _HIGH_CPU_CRITICAL else Severity.HIGH.value
        )
        findings.append(
            Finding(
                incident_type=FaultType.HIGH_CPU.value,
                severity=severity,
                title=f"High CPU on {server.server_id}",
                description=_describe(newest),
                details={
                    "cpu_pct": newest.cpu_pct,
                    "recent_cpu_pct": [sample.cpu_pct for sample in samples[:3]],
                },
            )
        )

    if len(samples) >= 2 and all(sample.disk_pct >= _DISK_THRESHOLD for sample in samples[:2]):
        newest = samples[0]
        findings.append(
            Finding(
                incident_type=FaultType.DISK_FULL.value,
                severity=Severity.HIGH.value,
                title=f"Disk full on {server.server_id}",
                description=_describe(newest),
                details={
                    "disk_pct": newest.disk_pct,
                    "recent_disk_pct": [sample.disk_pct for sample in samples[:2]],
                },
            )
        )

    memory_series = [sample.mem_pct for sample in samples[:5]]
    if (
        len(samples) >= 5
        and samples[0].mem_pct >= _MEM_THRESHOLD
        and _strictly_increasing_over_time(memory_series)
    ):
        newest = samples[0]
        findings.append(
            Finding(
                incident_type=FaultType.MEMORY_LEAK.value,
                severity=Severity.MEDIUM.value,
                title=f"Memory leak on {server.server_id}",
                description=_describe(newest),
                details={
                    "mem_pct": newest.mem_pct,
                    "recent_mem_pct": memory_series,
                },
            )
        )

    if len(samples) >= 2 and all(sample.error_rate >= _ERROR_THRESHOLD for sample in samples[:2]):
        newest = samples[0]
        findings.append(
            Finding(
                incident_type=FaultType.SERVICE_DOWN.value,
                severity=Severity.CRITICAL.value,
                title=f"Service down on {server.server_id}",
                description=_describe(newest),
                details={
                    "error_rate": newest.error_rate,
                    "recent_error_rate": [sample.error_rate for sample in samples[:2]],
                },
            )
        )

    return findings
