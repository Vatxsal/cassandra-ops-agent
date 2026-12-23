"""Shared test setup."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from opsagent.config import get_settings


@pytest.fixture(autouse=True)
def _never_send_email(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Pin every email setting so a developer's .env can never trigger or alter real email."""
    pinned = {
        "NOTIFY_ENABLED": "false",
        "SMTP_HOST": "smtp.gmail.com",
        "SMTP_PORT": "587",
        "SMTP_USERNAME": "",
        "SMTP_PASSWORD": "",
        "NOTIFY_FROM": "",
        "NOTIFY_TO": "",
        "DASHBOARD_URL": "http://localhost:3000",
        "DIGEST_INTERVAL_SECONDS": "60",
    }
    for key, value in pinned.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
