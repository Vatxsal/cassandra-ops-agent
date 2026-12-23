"""Fleet summary email: build it, send it on demand, or repeat it on a timer.

The on/off switch lives in this process's memory (no database table), so it is
off again after an API restart and a forgotten toggle can never keep mailing.
"""

from __future__ import annotations

import html
import logging
import threading
from datetime import UTC, datetime
from functools import lru_cache

from pydantic import BaseModel

from .config import get_settings
from .db import repo
from .db.models import IncidentStatus, ServerStatus
from .notify import config_problem, send_summary

_LOG = logging.getLogger("opsagent.digest")

_WINDOW_DAYS = 3  # same window as the dashboard counters
_MAX_LISTED = 10


class Snapshot(BaseModel):
    """Fleet numbers for one summary email."""

    generated_at: datetime
    healthy: int
    degraded: int
    down: int
    needs_attention: list[tuple[str, str]]  # (server_id, status)
    open: int
    awaiting_approval: int
    resolved: int
    escalated: int
    avg_resolution_seconds: float | None
    open_incidents: list[tuple[str, str]]  # (title, status)


class DigestStatus(BaseModel):
    """What the dashboard shows about the periodic summary."""

    enabled: bool
    last_sent_at: datetime | None
    last_error: str | None


def collect_snapshot() -> Snapshot:
    """Read servers and recent incidents and count them like the dashboard does."""
    servers = repo.list_servers()
    incidents = repo.list_recent_incidents(days=_WINDOW_DAYS, limit=200)
    finished = (IncidentStatus.RESOLVED, IncidentStatus.ESCALATED)
    open_now = [incident for incident in incidents if incident.status not in finished]
    durations = [
        (incident.resolved_at - incident.created_at).total_seconds()
        for incident in incidents
        if incident.status == IncidentStatus.RESOLVED and incident.resolved_at is not None
    ]
    return Snapshot(
        generated_at=datetime.now(UTC),
        healthy=sum(1 for server in servers if server.status == ServerStatus.HEALTHY),
        degraded=sum(1 for server in servers if server.status == ServerStatus.DEGRADED),
        down=sum(1 for server in servers if server.status == ServerStatus.DOWN),
        needs_attention=[
            (server.server_id, server.status.value)
            for server in servers
            if server.status != ServerStatus.HEALTHY
        ],
        open=len(open_now),
        awaiting_approval=sum(
            1 for incident in incidents if incident.status == IncidentStatus.AWAITING_APPROVAL
        ),
        resolved=sum(1 for incident in incidents if incident.status == IncidentStatus.RESOLVED),
        escalated=sum(1 for incident in incidents if incident.status == IncidentStatus.ESCALATED),
        avg_resolution_seconds=sum(durations) / len(durations) if durations else None,
        open_incidents=[(incident.title, incident.status.value) for incident in open_now],
    )


def _duration(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    minutes, secs = divmod(int(seconds), 60)
    return f"{minutes}m {secs:02d}s" if minutes else f"{secs}s"


class Digest(BaseModel):
    """One rendered summary email."""

    subject: str
    text: str
    html: str


# (text colour, background colour) per tone
_TONES = {
    "ok": ("#166534", "#dcfce7"),
    "warn": ("#92400e", "#fef3c7"),
    "bad": ("#991b1b", "#fee2e2"),
}
_STATUS_TONE = {"healthy": "ok", "degraded": "warn", "down": "bad"}
_FONT = "-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"


def _overall(snapshot: Snapshot) -> tuple[str, str]:
    """Return (headline, tone) describing the fleet at a glance."""
    if snapshot.down or snapshot.awaiting_approval:
        return "Action needed", "bad"
    if snapshot.degraded or snapshot.open:
        return "Degraded", "warn"
    return "All clear", "ok"


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def _label(status: str) -> str:
    text = status.replace("_", " ")
    return text[:1].upper() + text[1:]


def _text_body(snapshot: Snapshot, headline: str, dashboard_url: str) -> str:
    total = snapshot.healthy + snapshot.degraded + snapshot.down
    lines = [
        f"FLEET STATUS REPORT: {headline}",
        f"{snapshot.generated_at:%d %b %Y, %H:%M} UTC",
        "",
        f"SERVERS ({total})",
        f"  Healthy:            {snapshot.healthy}",
        f"  Degraded:           {snapshot.degraded}",
        f"  Down:               {snapshot.down}",
    ]
    lines += [f"  ! {server_id} is {status}" for server_id, status in snapshot.needs_attention]
    lines += [
        "",
        f"INCIDENTS (last {_WINDOW_DAYS} days, same as the dashboard)",
        f"  Open:               {snapshot.open}",
        f"  Awaiting approval:  {snapshot.awaiting_approval}",
        f"  Resolved:           {snapshot.resolved}",
        f"  Escalated:          {snapshot.escalated}",
        f"  Avg resolution:     {_duration(snapshot.avg_resolution_seconds)}",
    ]
    if snapshot.open_incidents:
        lines += ["", "OPEN NOW"]
        lines += [
            f"  - {title} ({_label(status)})"
            for title, status in snapshot.open_incidents[:_MAX_LISTED]
        ]
        hidden = len(snapshot.open_incidents) - _MAX_LISTED
        if hidden > 0:
            lines.append(f"  ... and {hidden} more")
    lines += ["", f"Open the dashboard: {dashboard_url}"]
    return "\n".join(lines)


def _pill(text: str, tone: str) -> str:
    color, background = _TONES[tone]
    return (
        f'<span style="display:inline-block;padding:3px 10px;border-radius:999px;'
        f'font-size:12px;font-weight:600;color:{color};background:{background}">'
        f"{html.escape(text)}</span>"
    )


def _stat_cell(value: int, label: str, tone: str) -> str:
    color, background = _TONES[tone]
    return (
        f'<td width="33%" style="padding:4px"><div style="background:{background};'
        f'border-radius:8px;padding:12px 8px;text-align:center">'
        f'<div style="font-size:28px;font-weight:700;line-height:1.1;color:{color}">{value}</div>'
        f'<div style="font-size:12px;color:{color};margin-top:2px">{label}</div></div></td>'
    )


def _row(label: str, value: str) -> str:
    return (
        '<tr><td style="padding:7px 0;border-bottom:1px solid #e2e8f0;color:#475569">'
        f'{label}</td><td align="right" style="padding:7px 0;border-bottom:1px solid #e2e8f0;'
        f'font-weight:600;color:#0f172a">{value}</td></tr>'
    )


def _section(title: str, note: str | None = None) -> str:
    hint = f'<div style="font-size:12px;color:#64748b;margin-top:2px">{note}</div>' if note else ""
    return (
        '<div style="margin-top:22px"><div style="font-size:13px;font-weight:700;'
        f'letter-spacing:.04em;text-transform:uppercase;color:#334155">{title}</div>{hint}</div>'
    )


def _html_body(snapshot: Snapshot, headline: str, tone: str, dashboard_url: str) -> str:
    total = snapshot.healthy + snapshot.degraded + snapshot.down
    attention = "".join(
        f'<div style="margin-top:8px;font-size:14px;color:#0f172a">{html.escape(server_id)} '
        f"{_pill(_label(status), _STATUS_TONE.get(status, 'warn'))}</div>"
        for server_id, status in snapshot.needs_attention
    )
    open_now = "".join(
        f'<div style="margin-top:8px;font-size:14px;color:#0f172a">{html.escape(title)} '
        f"{_pill(_label(status), 'warn')}</div>"
        for title, status in snapshot.open_incidents[:_MAX_LISTED]
    )
    hidden = len(snapshot.open_incidents) - _MAX_LISTED
    if hidden > 0:
        open_now += (
            f'<div style="margin-top:8px;font-size:13px;color:#64748b">and {hidden} more</div>'
        )
    open_block = _section("Open now") + open_now if snapshot.open_incidents else ""
    link = html.escape(dashboard_url, quote=True)
    rows = "".join(
        [
            _row("Open", str(snapshot.open)),
            _row("Awaiting approval", str(snapshot.awaiting_approval)),
            _row("Resolved", str(snapshot.resolved)),
            _row("Escalated", str(snapshot.escalated)),
            _row("Average resolution time", _duration(snapshot.avg_resolution_seconds)),
        ]
    )
    return f"""<!DOCTYPE html>
<html><body style="margin:0;padding:0;background:#f1f5f9">
<div style="padding:24px 12px;font-family:{_FONT}">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;margin:0 auto;background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden">
<tr><td style="background:#0f172a;padding:20px 24px">
<div style="font-size:12px;letter-spacing:.08em;color:#94a3b8;font-weight:600">OPS AGENT</div>
<div style="font-size:22px;font-weight:700;color:#ffffff;margin-top:4px">Fleet status report</div>
<div style="font-size:13px;color:#cbd5e1;margin-top:4px">{snapshot.generated_at:%d %b %Y, %H:%M} UTC &nbsp;&middot;&nbsp; {_pill(headline, tone)}</div>
</td></tr>
<tr><td style="padding:8px 24px 24px">
{_section(f"Servers ({total})")}
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:8px"><tr>
{_stat_cell(snapshot.healthy, "Healthy", "ok")}{_stat_cell(snapshot.degraded, "Degraded", "warn")}{_stat_cell(snapshot.down, "Down", "bad")}
</tr></table>
{attention}
{_section("Incidents", f"Last {_WINDOW_DAYS} days, same as the dashboard")}
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:6px;font-size:14px">{rows}</table>
{open_block}
<div style="margin-top:26px;text-align:center"><a href="{link}" style="display:inline-block;background:#0891b2;color:#ffffff;text-decoration:none;font-weight:600;font-size:14px;padding:10px 22px;border-radius:8px">Open the dashboard</a></div>
</td></tr>
<tr><td style="background:#f8fafc;padding:12px 24px;font-size:12px;color:#64748b;border-top:1px solid #e2e8f0">Sent by the Ops Agent. Turn these summaries off with the Email alerts switch on the dashboard.</td></tr>
</table></div></body></html>"""


def format_digest(snapshot: Snapshot, dashboard_url: str) -> Digest:
    """Render the snapshot as a subject, a plain-text body and an HTML body."""
    total = snapshot.healthy + snapshot.degraded + snapshot.down
    headline, tone = _overall(snapshot)
    url = dashboard_url.rstrip("/")
    subject = (
        f"[Ops Agent] {headline}: {snapshot.healthy} of {total} servers healthy, "
        f"{_plural(snapshot.open, 'open incident')}"
    )
    return Digest(
        subject=subject,
        text=_text_body(snapshot, headline, url),
        html=_html_body(snapshot, headline, tone, url),
    )


def ready_problem() -> str | None:
    """Return why a summary cannot be sent, or None when email is ready."""
    return config_problem(get_settings())


class DigestScheduler:
    """Sends the summary now, or every ``DIGEST_INTERVAL_SECONDS`` while switched on."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop: threading.Event | None = None
        self._last_sent_at: datetime | None = None
        self._last_error: str | None = None

    def status(self) -> DigestStatus:
        with self._lock:
            return DigestStatus(
                enabled=self._stop is not None and not self._stop.is_set(),
                last_sent_at=self._last_sent_at,
                last_error=self._last_error,
            )

    def send_now(self) -> str | None:
        """Send one summary; return None on success or the reason it was not sent."""
        try:
            error = ready_problem()
            if error is None:
                report = format_digest(collect_snapshot(), get_settings().dashboard_url)
                error = send_summary(report.subject, report.text, report.html)
        except Exception as exc:  # noqa: BLE001 - a background send must never crash its thread
            _LOG.exception("summary email failed")
            error = f"Could not build the summary: {type(exc).__name__}"
        with self._lock:
            if error is None:
                self._last_sent_at = datetime.now(UTC)
            self._last_error = error
        if error is None:
            _LOG.info("summary email sent")
        else:
            _LOG.warning("summary email not sent: %s", error)
        return error

    def start(self) -> None:
        """Switch the periodic summary on; the first mail goes out immediately."""
        with self._lock:
            if self._stop is not None and not self._stop.is_set():
                return
            self._stop = threading.Event()
            stop = self._stop
        threading.Thread(target=self._run, args=(stop,), name="digest", daemon=True).start()

    def stop(self) -> None:
        """Switch the periodic summary off."""
        with self._lock:
            if self._stop is not None:
                self._stop.set()

    def _run(self, stop: threading.Event) -> None:
        while not stop.is_set():
            self.send_now()
            if stop.wait(get_settings().digest_interval_seconds):
                break


@lru_cache
def get_scheduler() -> DigestScheduler:
    """Return the process-wide scheduler."""
    return DigestScheduler()
