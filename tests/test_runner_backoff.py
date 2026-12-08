"""Unit tests for the runner's exponential backoff helper."""

from __future__ import annotations

from opsagent.runner import next_backoff


def test_next_backoff_doubles() -> None:
    assert next_backoff(1.0) == 2.0
    assert next_backoff(2.0) == 4.0
    assert next_backoff(8.0) == 16.0


def test_next_backoff_caps_at_30() -> None:
    assert next_backoff(16.0) == 30.0
    assert next_backoff(30.0) == 30.0
    assert next_backoff(1000.0) == 30.0


def test_next_backoff_sequence_from_one() -> None:
    backoff = 1.0
    sequence = []
    for _ in range(6):
        backoff = next_backoff(backoff)
        sequence.append(backoff)
    assert sequence == [2.0, 4.0, 8.0, 16.0, 30.0, 30.0]
