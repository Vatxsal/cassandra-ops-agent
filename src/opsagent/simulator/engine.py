"""Simulator engine: baseline + fault effects and the per-tick loop (DESIGN section 5)."""

from __future__ import annotations

import random
from datetime import UTC, datetime

from ..config import get_settings
from ..db import repo
from ..db.models import (
    Fault,
    FaultCause,
    FaultType,
    MetricSample,
    Server,
    ServerStatus,
)

REGION = "asia-south1"

# (server_id, env, server_role) for the fixed demo fleet (DESIGN section 5).
_SERVER_DEFS: tuple[tuple[str, str, str], ...] = (
    ("web-01", "prod", "web"),
    ("web-02", "prod", "web"),
    ("api-01", "prod", "api"),
    ("api-02", "staging", "api"),
    ("db-01", "prod", "db"),
    ("cache-01", "prod", "cache"),
    ("worker-01", "staging", "worker"),
)

_CPU_NOISE_SIGMA = 2.0
_MEM_NOISE_SIGMA = 2.0
_DISK_NOISE_SIGMA = 1.0
_NET_NOISE_SIGMA = 25.0
_ERROR_NOISE_SIGMA = 0.003

_HIGH_CPU_BASE = 82.0
_HIGH_CPU_SPAN = 16.0
_HIGH_CPU_NOISE = 1.5
_DISK_GROWTH_PER_TICK = 1.5
_DISK_JUMP = 15.0
_MEM_GROWTH_PER_TICK = 2.0
_MAX_PCT = 98.0


def baseline_for(server_id: str) -> dict[str, float]:
    """Derive a stable healthy baseline for a server id (same on every restart)."""
    rng = random.Random(server_id)
    return {
        "cpu_pct": round(rng.uniform(20.0, 45.0), 3),
        "mem_pct": round(rng.uniform(40.0, 60.0), 3),
        "disk_pct": round(rng.uniform(40.0, 70.0), 3),
        "net_in_kbps": round(rng.uniform(100.0, 800.0), 3),
        "error_rate": round(rng.uniform(0.0, 0.02), 4),
    }


def _noise(base: float, sigma: float, rng: random.Random) -> float:
    return base + rng.gauss(0.0, sigma)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _elapsed_ticks(fault: Fault, now: datetime, tick_seconds: float) -> float:
    if tick_seconds <= 0:
        return 0.0
    return max(0.0, (now - fault.started_at).total_seconds() / tick_seconds)


def generate_sample(
    server: Server,
    baseline: dict,
    fault: Fault | None,
    now: datetime,
    tick_seconds: float,
    rng: random.Random,
) -> MetricSample:
    """Generate one metric sample for a server given its baseline and current fault."""
    cpu = _noise(baseline["cpu_pct"], _CPU_NOISE_SIGMA, rng)
    mem = _noise(baseline["mem_pct"], _MEM_NOISE_SIGMA, rng)
    disk = _noise(baseline["disk_pct"], _DISK_NOISE_SIGMA, rng)
    net_in = _noise(baseline["net_in_kbps"], _NET_NOISE_SIGMA, rng)
    error_rate = _noise(baseline["error_rate"], _ERROR_NOISE_SIGMA, rng)

    if fault is not None:
        elapsed = _elapsed_ticks(fault, now, tick_seconds)
        if fault.fault_type == FaultType.HIGH_CPU:
            cpu = _HIGH_CPU_BASE + _HIGH_CPU_SPAN * fault.severity
            cpu += rng.uniform(-_HIGH_CPU_NOISE, _HIGH_CPU_NOISE)
            if fault.cause == FaultCause.TRAFFIC_SURGE:
                net_in = rng.uniform(4000.0, 8000.0)
                error_rate = rng.uniform(0.05, 0.10)
            # runaway_process keeps net_in and error_rate at baseline.
        elif fault.fault_type == FaultType.DISK_FULL:
            disk = min(
                _MAX_PCT, baseline["disk_pct"] + _DISK_GROWTH_PER_TICK * elapsed + _DISK_JUMP
            )
        elif fault.fault_type == FaultType.MEMORY_LEAK:
            mem = min(_MAX_PCT, baseline["mem_pct"] + _MEM_GROWTH_PER_TICK * elapsed)
        elif fault.fault_type == FaultType.SERVICE_DOWN:
            cpu = rng.uniform(1.0, 4.0)
            error_rate = rng.uniform(0.90, 1.00)
            net_in = 0.0

    return MetricSample(
        server_id=server.server_id,
        bucket_day=now.date(),
        ts=now,
        cpu_pct=_clamp(cpu, 0.0, 100.0),
        mem_pct=_clamp(mem, 0.0, 100.0),
        disk_pct=_clamp(disk, 0.0, 100.0),
        net_in_kbps=max(0.0, net_in),
        error_rate=_clamp(error_rate, 0.0, 1.0),
    )


def derive_server_status(sample: MetricSample, fault: Fault | None) -> str:
    """Return healthy/degraded/down from the sample and the active fault."""
    if fault is not None and fault.fault_type == FaultType.SERVICE_DOWN:
        return ServerStatus.DOWN.value
    if (
        sample.cpu_pct >= 90.0
        or sample.disk_pct >= 90.0
        or sample.mem_pct >= 85.0
        or sample.error_rate >= 0.5
    ):
        return ServerStatus.DEGRADED.value
    return ServerStatus.HEALTHY.value


def seed_servers() -> dict[str, dict[str, float]]:
    """Upsert the fixed demo fleet and return each server's baseline."""
    now = datetime.now(UTC)
    baselines: dict[str, dict[str, float]] = {}
    for server_id, env, role in _SERVER_DEFS:
        server = Server(
            server_id=server_id,
            hostname=f"{server_id}.example.internal",
            env=env,
            server_role=role,
            region=REGION,
            status=ServerStatus.HEALTHY,
            updated_at=now,
        )
        repo.upsert_server(server)
        baselines[server_id] = baseline_for(server_id)
    return baselines


def _random_fault(server_id: str, now: datetime, rng: random.Random) -> Fault:
    fault_type = rng.choice(list(FaultType))
    cause = FaultCause.DEFAULT
    if fault_type == FaultType.HIGH_CPU:
        cause = rng.choice([FaultCause.RUNAWAY_PROCESS, FaultCause.TRAFFIC_SURGE])
    return Fault(
        server_id=server_id,
        fault_type=fault_type,
        cause=cause,
        severity=rng.uniform(0.75, 1.0),
        started_at=now,
    )


def tick(rng: random.Random) -> list[MetricSample]:
    """Write one sample per server, updating status and maybe injecting a random fault."""
    settings = get_settings()
    now = datetime.now(UTC)
    samples: list[MetricSample] = []
    for server in repo.list_servers():
        fault = repo.get_fault(server.server_id)
        if settings.sim_random_faults and fault is None and rng.random() < settings.sim_fault_prob:
            fault = _random_fault(server.server_id, now, rng)
            repo.set_fault(fault)

        sample = generate_sample(
            server,
            baseline_for(server.server_id),
            fault,
            now,
            settings.sim_tick_seconds,
            rng,
        )
        repo.insert_metric(sample)
        repo.set_server_status(server.server_id, derive_server_status(sample, fault))
        samples.append(sample)
    return samples
