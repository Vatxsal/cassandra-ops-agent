"""Unit tests for the summary email and its API routes (no network, no Cassandra)."""

from __future__ import annotations

import smtplib
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from opsagent import digest, notify
from opsagent.api.main import app
from opsagent.config import Settings, get_settings
from opsagent.db import repo
from opsagent.db.models import Incident, Server

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
client = TestClient(app)


def _server(server_id: str, status: str) -> Server:
    return Server(
        server_id=server_id,
        hostname=f"{server_id}.example.internal",
        env="prod",
        server_role="web",
        region="asia-south1",
        status=status,
        updated_at=NOW,
    )


def _incident(status: str, title: str = "High CPU on web-01", resolved_after: int | None = None):
    return Incident(
        incident_id=uuid4(),
        server_id="web-01",
        incident_type="high_cpu",
        severity="high",
        title=title,
        description="cpu 95%",
        status=status,
        created_at=NOW,
        updated_at=NOW,
        resolved_at=NOW + timedelta(seconds=resolved_after) if resolved_after else None,
    )


def _enable(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in {
        "NOTIFY_ENABLED": "true",
        "SMTP_USERNAME": "ops@example.test",
        "SMTP_PASSWORD": "secret-app-password",
        "NOTIFY_TO": "oncall@example.test",
    }.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()


@pytest.fixture
def fleet(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        repo,
        "list_servers",
        lambda: [
            _server("web-01", "degraded"),
            _server("web-02", "healthy"),
            _server("db-01", "down"),
            _server("api-01", "healthy"),
        ],
    )
    monkeypatch.setattr(
        repo,
        "list_recent_incidents",
        lambda days=3, limit=50: [
            _incident("awaiting_approval"),
            _incident("investigating", "Disk full on db-01"),
            _incident("resolved", resolved_after=60),
            _incident("resolved", resolved_after=120),
            _incident("escalated"),
        ],
    )


def test_snapshot_counts_match_the_dashboard(fleet: None) -> None:
    snapshot = digest.collect_snapshot()

    assert (snapshot.healthy, snapshot.degraded, snapshot.down) == (2, 1, 1)
    assert snapshot.needs_attention == [("web-01", "degraded"), ("db-01", "down")]
    assert (snapshot.open, snapshot.awaiting_approval) == (2, 1)
    assert (snapshot.resolved, snapshot.escalated) == (2, 1)
    assert snapshot.avg_resolution_seconds == 90.0
    assert snapshot.open_incidents == [
        ("High CPU on web-01", "awaiting_approval"),
        ("Disk full on db-01", "investigating"),
    ]


def test_subject_says_the_state_and_the_numbers(fleet: None) -> None:
    report = digest.format_digest(digest.collect_snapshot(), "http://dash.example.test/")

    assert report.subject == "[Ops Agent] Action needed: 2 of 4 servers healthy, 2 open incidents"


def test_all_clear_subject(fleet: None) -> None:
    snapshot = digest.collect_snapshot().model_copy(
        update={
            "healthy": 7,
            "degraded": 0,
            "down": 0,
            "open": 0,
            "awaiting_approval": 0,
            "needs_attention": [],
            "open_incidents": [],
        }
    )

    report = digest.format_digest(snapshot, "http://x")

    assert report.subject == "[Ops Agent] All clear: 7 of 7 servers healthy, 0 open incidents"
    assert "Needs attention" not in report.html


def test_text_body_has_numbers_and_link(fleet: None) -> None:
    report = digest.format_digest(digest.collect_snapshot(), "http://dash.example.test/")

    assert "FLEET STATUS REPORT: Action needed" in report.text
    assert "Healthy:            2" in report.text
    assert "! db-01 is down" in report.text
    assert "Avg resolution:     1m 30s" in report.text
    assert "Open the dashboard: http://dash.example.test" in report.text
    assert "http://dash.example.test/" not in report.text  # no double slash


def test_html_body_has_title_cards_and_button(fleet: None) -> None:
    report = digest.format_digest(digest.collect_snapshot(), "http://dash.example.test/")

    assert report.html.startswith("<!DOCTYPE html>")
    assert "Fleet status report" in report.html
    assert "Servers (4)" in report.html
    assert "Average resolution time" in report.html and "1m 30s" in report.html
    assert 'href="http://dash.example.test"' in report.html
    assert "db-01" in report.html and "Awaiting approval" in report.html


def test_html_escapes_incident_titles(fleet: None) -> None:
    snapshot = digest.collect_snapshot().model_copy(
        update={"open_incidents": [("<script>alert(1)</script>", "open")]}
    )

    report = digest.format_digest(snapshot, "http://x")

    assert "<script>" not in report.html
    assert "&lt;script&gt;" in report.html


def test_long_open_list_is_capped(fleet: None) -> None:
    snapshot = digest.collect_snapshot().model_copy(
        update={"open_incidents": [(f"incident {n}", "open") for n in range(14)]}
    )

    report = digest.format_digest(snapshot, "http://x")

    assert "incident 9" in report.text
    assert "incident 10" not in report.text
    assert "... and 4 more" in report.text
    assert "incident 10" not in report.html
    assert "and 4 more" in report.html


def test_send_now_off_by_default_reads_no_data(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom() -> None:
        raise AssertionError("must not read Cassandra when email is off")

    monkeypatch.setattr(digest, "collect_snapshot", boom)
    scheduler = digest.DigestScheduler()

    error = scheduler.send_now()

    assert error is not None
    assert "NOTIFY_ENABLED" in error
    assert scheduler.status().last_error == error
    assert scheduler.status().last_sent_at is None


def test_send_now_sends_and_records_time(monkeypatch: pytest.MonkeyPatch, fleet: None) -> None:
    _enable(monkeypatch)
    sent: list[EmailMessage] = []
    monkeypatch.setattr(notify, "_send", lambda message, settings: sent.append(message))
    scheduler = digest.DigestScheduler()

    assert scheduler.send_now() is None

    assert sent[0]["Subject"].startswith("[Ops Agent] Action needed:")
    assert sent[0]["To"] == "oncall@example.test"
    assert sent[0].get_body(preferencelist=("plain",)).get_content().startswith("FLEET STATUS")
    assert "<table" in sent[0].get_body(preferencelist=("html",)).get_content()
    status = scheduler.status()
    assert status.last_sent_at is not None
    assert status.last_error is None


def test_smtp_failure_is_reported_without_the_password(
    monkeypatch: pytest.MonkeyPatch, fleet: None
) -> None:
    _enable(monkeypatch)

    def boom(message: EmailMessage, settings: Settings) -> None:
        raise smtplib.SMTPAuthenticationError(535, b"bad login secret-app-password")

    monkeypatch.setattr(notify, "_send", boom)
    scheduler = digest.DigestScheduler()

    error = scheduler.send_now()

    assert error is not None
    assert "535" in error
    assert "secret-app-password" not in error


def test_unexpected_error_never_escapes(monkeypatch: pytest.MonkeyPatch) -> None:
    _enable(monkeypatch)

    def broken() -> None:
        raise RuntimeError("cassandra down")

    monkeypatch.setattr(digest, "collect_snapshot", broken)

    error = digest.DigestScheduler().send_now()

    assert error == "Could not build the summary: RuntimeError"


def test_loop_sends_first_then_waits_each_interval(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeStop:
        def __init__(self) -> None:
            self.waits: list[float] = []

        def is_set(self) -> bool:
            return False

        def wait(self, timeout: float) -> bool:
            self.waits.append(timeout)
            return len(self.waits) >= 3

    scheduler = digest.DigestScheduler()
    calls: list[int] = []
    monkeypatch.setattr(scheduler, "send_now", lambda: calls.append(1))
    stop = FakeStop()

    scheduler._run(stop)  # type: ignore[arg-type]

    assert len(calls) == 3
    assert stop.waits == [60.0, 60.0, 60.0]


def test_start_and_stop_flip_the_status(monkeypatch: pytest.MonkeyPatch) -> None:
    scheduler = digest.DigestScheduler()
    monkeypatch.setattr(scheduler, "send_now", lambda: None)

    assert scheduler.status().enabled is False
    scheduler.start()
    scheduler.start()  # a second start must not add a second timer
    assert scheduler.status().enabled is True
    scheduler.stop()
    assert scheduler.status().enabled is False


def test_interval_has_a_floor(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DIGEST_INTERVAL_SECONDS", "1")

    with pytest.raises(ValueError):
        Settings(_env_file=None)


# --- API routes ---------------------------------------------------------------


@pytest.fixture
def fresh_scheduler(monkeypatch: pytest.MonkeyPatch):
    scheduler = digest.DigestScheduler()
    monkeypatch.setattr(digest, "get_scheduler", lambda: scheduler)
    monkeypatch.setattr("opsagent.api.routers.notifications.get_scheduler", lambda: scheduler)
    yield scheduler
    scheduler.stop()


def test_status_explains_why_email_is_not_ready(fresh_scheduler: digest.DigestScheduler) -> None:
    body = client.get("/api/notifications").json()

    assert body["email_ready"] is False
    assert "NOTIFY_ENABLED" in body["problem"]
    assert body["digest_enabled"] is False
    assert body["interval_seconds"] == 60.0


def test_toggle_on_is_refused_while_email_is_off(fresh_scheduler: digest.DigestScheduler) -> None:
    response = client.post("/api/notifications/digest", json={"enabled": True})

    assert response.status_code == 409
    assert "NOTIFY_ENABLED" in response.json()["detail"]
    assert fresh_scheduler.status().enabled is False


def test_send_now_route_reports_the_reason(fresh_scheduler: digest.DigestScheduler) -> None:
    response = client.post("/api/notifications/send-now")

    assert response.status_code == 409
    assert "NOTIFY_ENABLED" in response.json()["detail"]


def test_toggle_on_and_off(
    monkeypatch: pytest.MonkeyPatch, fresh_scheduler: digest.DigestScheduler
) -> None:
    _enable(monkeypatch)
    monkeypatch.setattr(fresh_scheduler, "send_now", lambda: None)

    on = client.post("/api/notifications/digest", json={"enabled": True}).json()
    off = client.post("/api/notifications/digest", json={"enabled": False}).json()

    assert on["email_ready"] is True
    assert on["digest_enabled"] is True
    assert off["digest_enabled"] is False
