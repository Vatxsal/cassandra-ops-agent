"""Unit tests for the API port fallback to Cloud Run's PORT variable."""

from __future__ import annotations

from opsagent.config import Settings


def test_port_env_is_used_when_api_port_missing(monkeypatch) -> None:
    monkeypatch.delenv("API_PORT", raising=False)
    monkeypatch.setenv("PORT", "9090")

    settings = Settings(_env_file=None)

    assert settings.api_port == 9090


def test_api_port_wins_when_both_are_set(monkeypatch) -> None:
    monkeypatch.setenv("API_PORT", "8123")
    monkeypatch.setenv("PORT", "9090")

    settings = Settings(_env_file=None)

    assert settings.api_port == 8123
