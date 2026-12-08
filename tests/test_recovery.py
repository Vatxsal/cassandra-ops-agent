"""Unit tests for the pure recovery check (no Cassandra)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from opsagent.agent.recovery import check_recovery_samples
from opsagent.db.models import MetricSample

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def _sample(
    offset: int = 0,
    *,
    cpu_pct: float = 50.0,
    mem_pct: float = 50.0,
    disk_pct: float = 50.0,
    error_rate: float = 0.01,
) -> MetricSample:
    ts = NOW - timedelta(minutes=offset)
    return MetricSample(
        server_id="test-srv",
        bucket_day=ts.date(),
        ts=ts,
        cpu_pct=cpu_pct,
        mem_pct=mem_pct,
        disk_pct=disk_pct,
        net_in_kbps=200.0,
        error_rate=error_rate,
    )


def test_recovered_when_three_newest_are_healthy() -> None:
    result = check_recovery_samples([_sample(0), _sample(1), _sample(2)], "healthy")
    assert result.recovered is True
    assert result.failing == []


@pytest.mark.parametrize(
    ("metric", "value"),
    [
        ("cpu_pct", 80.0),
        ("mem_pct", 80.0),
        ("disk_pct", 85.0),
        ("error_rate", 0.10),
    ],
)
def test_each_metric_violation_fails(metric: str, value: float) -> None:
    samples = [_sample(0, **{metric: value}), _sample(1), _sample(2)]
    result = check_recovery_samples(samples, "healthy")
    assert result.recovered is False
    assert metric in result.failing


def test_only_three_newest_samples_matter() -> None:
    samples = [_sample(0), _sample(1), _sample(2), _sample(3, cpu_pct=99.0)]
    result = check_recovery_samples(samples, "healthy")
    assert result.recovered is True


def test_status_down_fails_even_with_healthy_metrics() -> None:
    result = check_recovery_samples([_sample(0), _sample(1), _sample(2)], "down")
    assert result.recovered is False
    assert "server_status" in result.failing


def test_fewer_than_three_samples_is_not_recovered() -> None:
    result = check_recovery_samples([_sample(0), _sample(1)], "healthy")
    assert result.recovered is False
    assert result.failing == []
    assert result.details["reason"] == "insufficient_samples"
