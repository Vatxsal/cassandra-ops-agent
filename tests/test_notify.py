"""Unit tests for email notifications (no network, no Cassandra)."""

from __future__ import annotations

import logging
import smtplib
from datetime import UTC, datetime
from email.message import EmailMessage
from typing import Self
from uuid import uuid4

import pytest

from opsagent import notify
from opsagent.config import Settings, get_settings
from opsagent.db.models import Incident

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def _incident(title: str = "High CPU on web-01") -> Incident:
    return Incident(
        incident_id=uuid4(),
        server_id="web-01",
        incident_type="high_cpu",
        severity="high",
        title=title,
        description="cpu 95%",
        status="awaiting_approval",
        diagnosis="traffic_surge",
        created_at=NOW,
        updated_at=NOW,
    )


def _enable(monkeypatch: pytest.MonkeyPatch, **overrides: str) -> None:
    values = {
        "NOTIFY_ENABLED": "true",
        "SMTP_USERNAME": "ops@example.test",
        "SMTP_PASSWORD": "secret-app-password",
        "NOTIFY_TO": "oncall@example.test, backup@example.test",
        "DASHBOARD_URL": "http://dash.example.test/",
    }
    values.update(overrides)
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()


def _capture(monkeypatch: pytest.MonkeyPatch) -> list[EmailMessage]:
    sent: list[EmailMessage] = []
    monkeypatch.setattr(notify, "_send", lambda message, settings: sent.append(message))
    return sent


def test_disabled_sends_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = _capture(monkeypatch)

    assert notify.notify_incident("escalated", _incident(), "why") is False
    assert sent == []


def test_missing_credentials_sends_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    _enable(monkeypatch, SMTP_PASSWORD="")
    sent = _capture(monkeypatch)

    assert notify.notify_incident("escalated", _incident(), "why") is False
    assert sent == []


def test_approval_email_has_subject_recipients_and_link(monkeypatch: pytest.MonkeyPatch) -> None:
    _enable(monkeypatch)
    sent = _capture(monkeypatch)
    incident = _incident()

    assert notify.notify_incident("approval_needed", incident, "scale_up (medium risk)") is True

    message = sent[0]
    assert message["Subject"] == "[Ops Agent] Approval needed: High CPU on web-01"
    assert message["From"] == "ops@example.test"
    assert message["To"] == "oncall@example.test, backup@example.test"
    body = message.get_content()
    assert "scale_up (medium risk)" in body
    assert f"http://dash.example.test/incidents/{incident.incident_id}" in body


def test_title_cannot_inject_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    _enable(monkeypatch)
    settings = Settings(_env_file=None)

    message = notify.build_message(
        "escalated", _incident("Bad\r\nBcc: attacker@example.test"), "", settings
    )

    assert "\n" not in message["Subject"]
    assert message["Bcc"] is None


def test_smtp_failure_is_swallowed_and_never_logs_the_password(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _enable(monkeypatch)

    def boom(message: EmailMessage, settings: Settings) -> None:
        raise smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")

    monkeypatch.setattr(notify, "_send", boom)

    with caplog.at_level(logging.INFO, logger="opsagent.notify"):
        assert notify.notify_incident("escalated", _incident(), "why") is False

    assert "failed" in caplog.text
    assert "secret-app-password" not in caplog.text


def test_network_error_is_swallowed(monkeypatch: pytest.MonkeyPatch) -> None:
    _enable(monkeypatch)

    def offline(message: EmailMessage, settings: Settings) -> None:
        raise OSError("network unreachable")

    monkeypatch.setattr(notify, "_send", offline)

    assert notify.notify_incident("escalated", _incident(), "why") is False


def test_send_uses_starttls_then_login(monkeypatch: pytest.MonkeyPatch) -> None:
    _enable(monkeypatch)
    calls: list[str] = []

    class FakeSMTP:
        def __init__(self, host: str, port: int, timeout: float) -> None:
            calls.append(f"connect {host}:{port}")

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            calls.append("quit")

        def starttls(self, context: object) -> None:
            calls.append("starttls")

        def login(self, user: str, password: str) -> None:
            calls.append(f"login {user}")

        def send_message(self, message: EmailMessage) -> None:
            calls.append("send")

    monkeypatch.setattr(notify.smtplib, "SMTP", FakeSMTP)
    settings = get_settings()

    notify._send(notify.build_message("escalated", _incident(), "", settings), settings)

    assert calls == [
        "connect smtp.gmail.com:587",
        "starttls",
        "login ops@example.test",
        "send",
        "quit",
    ]
