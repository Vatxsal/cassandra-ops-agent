"""Shared test setup."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from opsagent.config import get_settings


@pytest.fixture(autouse=True)
def _never_send_email(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Keep notifications off so a developer's .env can never trigger real email."""
    monkeypatch.setenv("NOTIFY_ENABLED", "false")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
