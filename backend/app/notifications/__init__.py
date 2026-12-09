"""Notification service for incident alerts.

Provides per-channel delivery (Telegram, ntfy, SMTP/Mailpit) and a
broadcast function used by the perception loop when an incident is confirmed.
"""

from __future__ import annotations

import json
import logging
import smtplib
from email.message import EmailMessage
from typing import Any

from app.core.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


def _incident_payload(incident: dict[str, Any]) -> dict[str, Any]:
    """Normalise an incident dict for notification payloads."""
    return {
        "incident_id": incident.get("incident_id"),
        "camera_id": incident.get("camera_id"),
        "event_type": incident.get("event_type"),
        "severity": incident.get("severity", "warning"),
        "confidence": incident.get("confidence", 0.0),
        "timestamp": incident.get("timestamp"),
        "snapshot_path": incident.get("snapshot_path"),
        "message": incident.get("message", "New emergency detected"),
    }


def telegram_send(message: str, token: str | None = None, chat_id: str | None = None) -> bool:
    """Send a message via Telegram Bot API.

    Returns True on successful HTTP 200; False on any error (network, auth, rate-limit).
    """
    token = token or settings.telegram_bot_token
    chat_id = chat_id or settings.telegram_chat_id
    if not token or not chat_id:
        log.debug("Telegram not configured – skipping send")
        return False

    import urllib.request

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": message, "parse_mode": "Markdown"}).encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status == 200
    except Exception as exc:  # noqa: BLE001 - network errors are non-fatal
        log.debug("Telegram send failed: %s", exc)
        return False


def ntfy_publish(message: str, topic: str | None = None) -> bool:
    """Publish a message to an ntfy topic.

    Returns True on 200; False on any error.
    """
    topic = topic or settings.ntfy_topic
    if not topic:
        log.debug("NTFY topic not configured – skipping send")
        return False

    import urllib.request

    url = f"https://ntfy.sh/{topic}"
    payload = message.encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "text/plain"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status == 200
    except Exception as exc:  # noqa: BLE001 - network errors are non-fatal
        log.debug("NTFY publish failed: %s", exc)
        return False


def smtp_send(subject: str, body: str, to_emails: list[str], from_email: str | None = None) -> bool:
    """Send an email via SMTP.

    Returns True on success; False on any error. Designed for Mailpit locally
    (localhost:1025) but works with any SMTP server.
    """
    from_email = from_email or settings.smtp_from
    if not to_emails:
        log.debug("No SMTP recipients – skipping send")
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_email
    msg["To"] = ", ".join(to_emails)
    msg.set_content(body)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            if settings.smtp_host != "localhost":
                server.starttls()
            server.send_message(msg)
        return True
    except Exception as exc:  # noqa: BLE001 - mail errors are non-fatal
        log.debug("SMTP send failed: %s", exc)
        return False


def broadcast_incident(incident: dict[str, Any]) -> dict[str, bool]:
    """Send an incident alert to all configured channels.

    Returns a dict of channel -> success boolean.
    """
    severity = str(incident.get("severity", "warning")).upper()
    event_type = incident.get("event_type", "event")
    camera_id = incident.get("camera_id", "?")
    message = f"[{severity}] {event_type} on camera {camera_id}"
    parts: dict[str, bool] = {}

    # Telegram
    parts["telegram"] = telegram_send(message)

    # ntfy
    parts["ntfy"] = ntfy_publish(message, settings.ntfy_topic)

    # SMTP – send to the configured from-address as a single recipient
    # (Mailpit accepts any sender; in production replace with real user lists).
    parts["smtp"] = smtp_send(
        subject=message,
        body=json.dumps(incident, indent=2),
        to_emails=[settings.smtp_from],
    )

    return parts
