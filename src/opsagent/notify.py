"""Email notifications over SMTP (works with a Gmail app password).

``notify_incident`` never raises: a mail problem must not break incident handling.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from typing import Literal

from .config import Settings, get_settings
from .db.models import Incident

_LOG = logging.getLogger("opsagent.notify")

Kind = Literal["approval_needed", "escalated"]

_HEADLINES: dict[str, str] = {
    "approval_needed": "Approval needed",
    "escalated": "Escalated",
}


def _one_line(text: str) -> str:
    """Collapse whitespace so a value can never inject extra mail headers."""
    return " ".join(text.split())


def build_message(
    kind: Kind,
    incident: Incident,
    detail: str,
    settings: Settings,
) -> EmailMessage:
    """Build the email for one incident event."""
    sender = settings.notify_from or settings.smtp_username
    link = f"{settings.dashboard_url.rstrip('/')}/incidents/{incident.incident_id}"
    lines = [
        _one_line(incident.title),
        "",
        f"Server:    {incident.server_id}",
        f"Type:      {incident.incident_type.value}",
        f"Severity:  {incident.severity.value}",
        f"Diagnosis: {incident.diagnosis or 'none yet'}",
        f"Detail:    {detail or '-'}",
        "",
        f"Open in the dashboard: {link}",
    ]
    message = EmailMessage()
    message["Subject"] = f"[Ops Agent] {_HEADLINES[kind]}: {_one_line(incident.title)}"
    message["From"] = sender
    message["To"] = ", ".join(settings.notify_recipients)
    message.set_content("\n".join(lines))
    return message


def _send(message: EmailMessage, settings: Settings) -> None:
    """Deliver one message through the configured SMTP server using STARTTLS."""
    with smtplib.SMTP(
        settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds
    ) as server:
        server.starttls(context=ssl.create_default_context())
        server.login(settings.smtp_username, settings.smtp_password)
        server.send_message(message)


def _is_configured(settings: Settings) -> bool:
    return bool(settings.smtp_username and settings.smtp_password and settings.notify_recipients)


def notify_incident(kind: Kind, incident: Incident, detail: str = "") -> bool:
    """Email about an incident event; return True only if the mail was sent."""
    settings = get_settings()
    if not settings.notify_enabled:
        return False
    if not _is_configured(settings):
        _LOG.warning("notifications enabled but SMTP_USERNAME, SMTP_PASSWORD or NOTIFY_TO is empty")
        return False
    try:
        _send(build_message(kind, incident, detail, settings), settings)
    except (smtplib.SMTPException, OSError) as exc:
        _LOG.warning("notification for incident %s failed: %s", incident.incident_id, exc)
        return False
    _LOG.info("notification sent: %s for incident %s", kind, incident.incident_id)
    return True
