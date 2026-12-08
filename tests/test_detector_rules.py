"""Unit tests for the pure detector rules (no Cassandra)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from opsagent.db.models import MetricSample, Server, ServerStatus
from opsagent.detector.rules import evaluate

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
SERVER = Server(
    server_id="web-01",
    hostname="web-01.example.internal",
    env="prod",
    server_role="web",
    region="asia-south1",
    status=ServerStatus.HEALTHY,
    updated_at=NOW,
)


def _sample(
    offset_minutes: int,
    *,
    cpu: float = 30.0,
    mem: float = 50.0,
    disk: float = 50.0,
    net: float = 200.0,
    err: float = 0.01,
) -> MetricSample:
    ts = NOW - timedelta(minutes=offset_minutes)
    return MetricSample(
        server_id=SERVER.server_id,
        bucket_day=ts.date(),
        ts=ts,
        cpu_pct=cpu,
        mem_pct=mem,
        disk_pct=disk,
        net_in_kbps=net,
        error_rate=err,
    )


def _by_type(findings) -> dict:
    return {finding.incident_type: finding for finding in findings}


def test_high_cpu_triggers_when_three_newest_over_threshold() -> None:
    samples = [_sample(0, cpu=95), _sample(1, cpu=92), _sample(2, cpu=91)]
    finding = _by_type(evaluate(SERVER, samples))["high_cpu"]
    assert finding.severity == "high"
    assert finding.title == "High CPU on web-01"
    assert finding.details["recent_cpu_pct"] == [95, 92, 91]


def test_high_cpu_is_critical_at_or_above_97() -> None:
    samples = [_sample(0, cpu=98), _sample(1, cpu=92), _sample(2, cpu=91)]
    finding = _by_type(evaluate(SERVER, samples))["high_cpu"]
    assert finding.severity == "critical"


def test_high_cpu_does_not_trigger_with_an_old_low_sample() -> None:
    samples = [_sample(0, cpu=95), _sample(1, cpu=95), _sample(2, cpu=89)]
    assert "high_cpu" not in _by_type(evaluate(SERVER, samples))


def test_high_cpu_needs_three_samples() -> None:
    samples = [_sample(0, cpu=99), _sample(1, cpu=99)]
    assert evaluate(SERVER, samples) == []


def test_disk_full_triggers_on_two_newest() -> None:
    samples = [_sample(0, disk=92), _sample(1, disk=91)]
    finding = _by_type(evaluate(SERVER, samples))["disk_full"]
    assert finding.severity == "high"
    assert finding.details["recent_disk_pct"] == [92, 91]


def test_disk_full_does_not_trigger_when_second_sample_is_low() -> None:
    samples = [_sample(0, disk=95), _sample(1, disk=89)]
    assert "disk_full" not in _by_type(evaluate(SERVER, samples))


def test_disk_full_needs_two_samples() -> None:
    samples = [_sample(0, disk=95)]
    assert evaluate(SERVER, samples) == []


def test_memory_leak_triggers_on_rising_series() -> None:
    samples = [
        _sample(0, mem=86),
        _sample(1, mem=85),
        _sample(2, mem=84),
        _sample(3, mem=83),
        _sample(4, mem=82),
    ]
    finding = _by_type(evaluate(SERVER, samples))["memory_leak"]
    assert finding.severity == "medium"
    assert finding.details["recent_mem_pct"] == [86, 85, 84, 83, 82]


def test_memory_leak_requires_strictly_increasing() -> None:
    samples = [
        _sample(0, mem=86),
        _sample(1, mem=85),
        _sample(2, mem=85),
        _sample(3, mem=83),
        _sample(4, mem=82),
    ]
    assert "memory_leak" not in _by_type(evaluate(SERVER, samples))


def test_memory_leak_requires_newest_over_threshold() -> None:
    samples = [
        _sample(0, mem=84),
        _sample(1, mem=83),
        _sample(2, mem=82),
        _sample(3, mem=81),
        _sample(4, mem=80),
    ]
    assert "memory_leak" not in _by_type(evaluate(SERVER, samples))


def test_memory_leak_needs_five_samples() -> None:
    samples = [_sample(0, mem=89), _sample(1, mem=88), _sample(2, mem=87), _sample(3, mem=86)]
    assert evaluate(SERVER, samples) == []


def test_service_down_triggers_on_two_newest_errors() -> None:
    samples = [_sample(0, err=0.9), _sample(1, err=0.6)]
    finding = _by_type(evaluate(SERVER, samples))["service_down"]
    assert finding.severity == "critical"
    assert finding.details["recent_error_rate"] == [0.9, 0.6]


def test_service_down_does_not_trigger_when_second_sample_is_low() -> None:
    samples = [_sample(0, err=0.9), _sample(1, err=0.4)]
    assert "service_down" not in _by_type(evaluate(SERVER, samples))


def test_service_down_needs_two_samples() -> None:
    samples = [_sample(0, err=0.9)]
    assert evaluate(SERVER, samples) == []
