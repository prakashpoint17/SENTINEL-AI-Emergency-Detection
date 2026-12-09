"""Broadcast incident alerts to all configured channels.

Used by the incident service after a new or updated incident is committed
to the database. Each channel (Telegram, ntfy, SMTP) is tried independently;
a failed channel does not prevent other channels from sending.
"""

from __future__ import annotations

import json
from typing import Any

from app.core.config import get_settings
from app.notifications.ntfy import ntfy_publish
from app.notifications.smtp import smtp_send
from app.notifications.telegram import telegram_send

settings = get_settings()


def broadcast_incident(incident: dict[str, Any]) -> dict[str, bool]:
    """Send an incident alert to all configured channels.

    Returns a dict of channel -> success boolean.
    """
    severity = str(incident.get("severity", "warning")).upper()
    event_type = str(incident.get("event_type", "event")).replace("_", " ").title()
    camera_name = incident.get("camera_name") or incident.get("camera_id", "?")
    incident_id = incident.get("incident_id") or incident.get("id", "—")
    confidence = incident.get("confidence")
    conf_line = f"\nConfidence: {round(float(confidence) * 100)}%" if confidence is not None else ""

    message = (
        f"*SENTINEL AI — Emergency Alert*\n"
        f"Severity: *{severity}*\n"
        f"Event: {event_type}\n"
        f"Camera: {camera_name}"
        f"{conf_line}\n"
        f"Incident ID: `{incident_id}`\n"
        f"Status: Awaiting acknowledgement"
    )
    parts: dict[str, bool] = {}

    # Telegram
    parts["telegram"] = telegram_send(message)

    # ntfy
    parts["ntfy"] = ntfy_publish(
        f"[{severity}] {event_type} — {camera_name} (ID: {incident_id})",
        settings.ntfy_topic,
    )

    # SMTP
    recipients = [
        addr.strip()
        for addr in settings.smtp_recipients.split(",")
        if addr.strip()
    ] or [settings.smtp_from]
    sanitized = message.replace("*", "").replace("`", "")
    parts["smtp"] = smtp_send(
        subject=f"[SENTINEL AI] {severity}: {event_type} on {camera_name}",
        body=f"{sanitized}\n\nPayload:\n{json.dumps(incident, indent=2)}",
        to_emails=recipients,
    )
    return parts
