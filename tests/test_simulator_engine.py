"""Unit tests for the pure simulator engine (no Cassandra)."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

from opsagent.db.models import Fault, FaultCause, FaultType, Server, ServerStatus
from opsagent.simulator import engine

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
TICK_SECONDS = 5.0


def _server(server_id: str = "web-01") -> Server:
    return Server(
        server_id=server_id,
        hostname=f"{server_id}.example.internal",
        env="prod",
        server_role="web",
        region="asia-south1",
        status=ServerStatus.HEALTHY,
        updated_at=NOW,
    )


def _fault(
    fault_type: FaultType,
    cause: FaultCause = FaultCause.DEFAULT,
    severity: float = 0.9,
    elapsed_seconds: float = 0.0,
) -> Fault:
    return Fault(
        server_id="web-01",
        fault_type=fault_type,
        cause=cause,
        severity=severity,
        started_at=NOW - timedelta(seconds=elapsed_seconds),
    )


def _generate(fault: Fault | None, seed: int = 7, server_id: str = "web-01"):
    return engine.generate_sample(
        _server(server_id),
        engine.baseline_for(server_id),
        fault,
        NOW,
        TICK_SECONDS,
        random.Random(seed),
    )


def test_baseline_is_deterministic() -> None:
    assert engine.baseline_for("web-01") == engine.baseline_for("web-01")
    assert engine.baseline_for("web-01") != engine.baseline_for("web-02")


def test_high_cpu_runaway_process_keeps_baseline_network() -> None:
    fault = _fault(FaultType.HIGH_CPU, FaultCause.RUNAWAY_PROCESS)
    sample = _generate(fault)
    assert 82 + 16 * 0.9 - 1.5 <= sample.cpu_pct <= 82 + 16 * 0.9 + 1.5
    assert sample.net_in_kbps < 2000
    assert sample.error_rate < 0.05


def test_high_cpu_traffic_surge_raises_network_and_errors() -> None:
    fault = _fault(FaultType.HIGH_CPU, FaultCause.TRAFFIC_SURGE)
    sample = _generate(fault)
    assert 82 + 16 * 0.9 - 1.5 <= sample.cpu_pct <= 82 + 16 * 0.9 + 1.5
    assert 4000 <= sample.net_in_kbps <= 8000
    assert 0.05 <= sample.error_rate <= 0.10


def test_disk_full_grows_with_elapsed_ticks() -> None:
    baseline = engine.baseline_for("web-01")
    early = _generate(_fault(FaultType.DISK_FULL, elapsed_seconds=0.0))
    late = _generate(_fault(FaultType.DISK_FULL, elapsed_seconds=5 * TICK_SECONDS))
    assert early.disk_pct == min(98.0, baseline["disk_pct"] + 15.0)
    assert late.disk_pct == min(98.0, baseline["disk_pct"] + 1.5 * 5 + 15.0)
    assert late.disk_pct > early.disk_pct
    assert late.disk_pct <= 98.0


def test_memory_leak_grows_with_elapsed_ticks() -> None:
    baseline = engine.baseline_for("web-01")
    early = _generate(_fault(FaultType.MEMORY_LEAK, elapsed_seconds=0.0))
    late = _generate(_fault(FaultType.MEMORY_LEAK, elapsed_seconds=5 * TICK_SECONDS))
    assert early.mem_pct == min(98.0, baseline["mem_pct"])
    assert late.mem_pct == min(98.0, baseline["mem_pct"] + 2.0 * 5)
    assert late.mem_pct > early.mem_pct
    assert abs(late.cpu_pct - baseline["cpu_pct"]) < 10


def test_service_down_produces_down_metrics() -> None:
    fault = _fault(FaultType.SERVICE_DOWN)
    sample = _generate(fault)
    assert 1.0 <= sample.cpu_pct <= 4.0
    assert 0.90 <= sample.error_rate <= 1.00
    assert sample.net_in_kbps == 0.0
    assert engine.derive_server_status(sample, fault) == "down"


def test_derive_server_status_healthy_and_degraded() -> None:
    healthy = _generate(None)
    assert engine.derive_server_status(healthy, None) == "healthy"

    high_cpu = _fault(FaultType.HIGH_CPU, FaultCause.RUNAWAY_PROCESS)
    hot = _generate(high_cpu)
    assert engine.derive_server_status(hot, high_cpu) == "degraded"
