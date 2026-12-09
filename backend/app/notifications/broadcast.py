"""Broadcast incident alerts to all configured channels.

Used by the incident service after a new incident is committed to the database.
Each channel (Telegram, ntfy, SMTP) is tried independently; a failed channel
does not prevent other channels from sending. Duplicate deliveries for the same
``incident_id`` are prevented within the process.
"""

from __future__ import annotations

import html
import logging
import queue
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.notifications.ntfy import ntfy_publish
from app.notifications.smtp import smtp_send
from app.notifications.telegram import telegram_send, telegram_send_photo

log = logging.getLogger(__name__)
settings = get_settings()

_SENT_LOCK = threading.Lock()
_SENT_INCIDENTS: set[str] = set()
_DISPATCH_QUEUE: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=256)
_DISPATCH_THREAD: threading.Thread | None = None
_DISPATCH_LOCK = threading.Lock()

_STATUS_TEXT: dict[str, str] = {
    "open": "Awaiting acknowledgement",
    "acknowledged": "Acknowledged",
    "assigned": "Responder assigned",
    "escalated": "Escalated",
    "resolved": "Resolved",
}


def _format_timestamp(raw: Any) -> str:
    if not raw:
        return "Just now"
    try:
        dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        return dt.strftime("%d-%m-%Y, %H:%M:%S UTC")
    except ValueError:
        return str(raw)


def _location_line(incident: dict[str, Any]) -> str:
    parts = [
        str(incident.get("location") or "").strip(),
        f"Floor {incident['floor']}" if str(incident.get("floor") or "").strip() else "",
        str(incident.get("zone") or "").strip(),
    ]
    return " / ".join(part for part in parts if part)


def _format_alert(incident: dict[str, Any], has_snapshot: bool) -> dict[str, str]:
    current = get_settings()
    base_url = current.frontend_url.rstrip("/")
    incident_id = str(incident.get("incident_id") or incident.get("id") or "")
    short_id = incident_id[:8] if incident_id else "unknown"
    severity = str(incident.get("severity", "warning")).upper()
    event_raw = str(incident.get("event_type", "event")).replace("_", " ").upper()
    camera_name = str(incident.get("camera_name") or incident.get("camera_id") or "Unknown Camera")
    location = _location_line(incident)
    confidence = incident.get("confidence")
    conf_text = f"{round(float(confidence) * 100)}%" if confidence is not None else "N/A"
    status_raw = str(incident.get("status") or "open")
    status_text = _STATUS_TEXT.get(status_raw, status_raw.replace("_", " ").title())
    detected_at = _format_timestamp(incident.get("timestamp"))
    dashboard_url = f"{base_url}/incidents/{incident_id}" if incident_id else base_url

    loc_html = f"<b>Location:</b> {html.escape(location)}\n" if location else ""
    loc_plain = f"Location: {location}\n" if location else ""
    evidence_line = (
        "📸 Evidence snapshot attached."
        if has_snapshot
        else "ℹ️ Evidence snapshot unavailable for this event."
    )

    telegram_html = (
        f"🚨 <b>SENTINEL AI — Emergency Alert</b>\n"
        f"⚠️ <b>{html.escape(event_raw)} DETECTED</b>\n\n"
        f"<b>Severity:</b> {html.escape(severity)}\n"
        f"<b>Camera:</b> {html.escape(camera_name)}\n"
        f"{loc_html}"
        f"<b>Confidence:</b> {html.escape(conf_text)}\n"
        f"<b>Incident ID:</b> #{html.escape(short_id)}\n"
        f"<b>Status:</b> {html.escape(status_text)}\n"
        f"<b>Detection Time:</b> {html.escape(detected_at)}\n\n"
        f"{evidence_line}\n\n"
        f"<b>Response Required:</b>\n"
        f"Please open SENTINEL AI to acknowledge and assign a responder.\n\n"
        f"<b>Incident Dashboard:</b>\n"
        f'<a href="{html.escape(dashboard_url)}">{html.escape(dashboard_url)}</a>\n\n'
        f"<i>SENTINEL AI | Automated CCTV Emergency Monitoring</i>"
    )

    plain_text = (
        f"SENTINEL AI — Emergency Alert\n"
        f"{event_raw} DETECTED\n\n"
        f"Severity: {severity}\n"
        f"Camera: {camera_name}\n"
        f"{loc_plain}"
        f"Confidence: {conf_text}\n"
        f"Incident ID: #{short_id}\n"
        f"Status: {status_text}\n"
        f"Detection Time: {detected_at}\n\n"
        f"{evidence_line}\n\n"
        f"Response Required: Open SENTINEL AI to acknowledge and assign a responder.\n"
        f"Incident Dashboard: {dashboard_url}\n"
    )

    email_html = (
        f'<div style="font-family:Inter,Arial,sans-serif;background:#0B1018;color:#F1F5F9;'
        f'padding:24px;border-radius:10px;max-width:600px;">'
        f'<h2 style="margin:0 0 8px;color:#EF4444;">🚨 SENTINEL AI — Emergency Alert</h2>'
        f'<p style="margin:0 0 16px;font-size:16px;font-weight:700;">'
        f'⚠️ {html.escape(event_raw)} DETECTED ({html.escape(severity)})</p>'
        f'<table style="width:100%;border-collapse:collapse;font-size:14px;">'
        f'<tr><td style="padding:6px 0;color:#9AA9BA;">Camera</td>'
        f'<td style="padding:6px 0;font-weight:600;">{html.escape(camera_name)}</td></tr>'
        + (
            f'<tr><td style="padding:6px 0;color:#9AA9BA;">Location</td>'
            f'<td style="padding:6px 0;">{html.escape(location)}</td></tr>'
            if location
            else ""
        )
        + f'<tr><td style="padding:6px 0;color:#9AA9BA;">Confidence</td>'
        f'<td style="padding:6px 0;">{html.escape(conf_text)}</td></tr>'
        f'<tr><td style="padding:6px 0;color:#9AA9BA;">Incident ID</td>'
        f'<td style="padding:6px 0;">#{html.escape(short_id)}</td></tr>'
        f'<tr><td style="padding:6px 0;color:#9AA9BA;">Status</td>'
        f'<td style="padding:6px 0;">{html.escape(status_text)}</td></tr>'
        f'<tr><td style="padding:6px 0;color:#9AA9BA;">Detection Time</td>'
        f'<td style="padding:6px 0;">{html.escape(detected_at)}</td></tr>'
        f"</table>"
        f'<p style="margin:16px 0;">{html.escape(evidence_line)}</p>'
        f'<p style="margin:16px 0;">'
        f'<a href="{html.escape(dashboard_url)}" style="display:inline-block;'
        f'background:#EF4444;color:#FFFFFF;padding:10px 18px;border-radius:6px;'
        f'text-decoration:none;font-weight:600;">Open Incident Dashboard</a></p>'
        f'<p style="margin:16px 0 0;font-size:12px;color:#9AA9BA;">'
        f"SENTINEL AI | Automated CCTV Emergency Monitoring</p></div>"
    )

    return {
        "subject": f"[SENTINEL AI] {severity}: {event_raw} on {camera_name}",
        "telegram_html": telegram_html,
        "plain_text": plain_text,
        "email_html": email_html,
        "ntfy_text": f"[{severity}] {event_raw} — {camera_name} (#{short_id}) {dashboard_url}",
    }


def _resolve_snapshot(raw_path: Any) -> Path | None:
    if not raw_path:
        return None
    from app.services.evidence import snapshot_file

    resolved = snapshot_file(str(raw_path))
    if resolved is not None:
        return resolved
    direct = Path(str(raw_path))
    return direct if direct.is_file() else None


def broadcast_incident(incident: dict[str, Any]) -> dict[str, bool]:
    """Send an incident alert to all configured channels once per incident_id."""
    incident_id = str(incident.get("incident_id") or incident.get("id") or "")
    if incident_id:
        with _SENT_LOCK:
            if incident_id in _SENT_INCIDENTS:
                log.info("Skipping duplicate broadcast for incident %s", incident_id)
                return {"telegram": True, "ntfy": True, "smtp": True}
            _SENT_INCIDENTS.add(incident_id)

    current = get_settings()
    photo_path = _resolve_snapshot(incident.get("snapshot_path"))
    if photo_path is None:
        log.info("No evidence snapshot available for incident %s", incident_id or "?")

    formatted = _format_alert(incident, has_snapshot=photo_path is not None)
    parts: dict[str, bool] = {}

    # 1. Telegram (sendPhoto with caption, or sendMessage fallback if no snapshot)
    if photo_path is not None:
        parts["telegram"] = telegram_send_photo(photo_path, formatted["telegram_html"])
    else:
        parts["telegram"] = telegram_send(formatted["telegram_html"])

    # 2. ntfy
    parts["ntfy"] = ntfy_publish(formatted["ntfy_text"], current.ntfy_topic)

    # 3. SMTP (HTML + plain text + JPEG snapshot attachment)
    recipients = [
        addr.strip() for addr in current.smtp_recipients.split(",") if addr.strip()
    ] or [current.smtp_from]
    parts["smtp"] = smtp_send(
        subject=formatted["subject"],
        body=formatted["plain_text"],
        to_emails=recipients,
        html_body=formatted["email_html"],
        attachment_path=photo_path,
    )

    return parts


def _dispatch_worker() -> None:
    while True:
        payload = _DISPATCH_QUEUE.get()
        try:
            results = broadcast_incident(payload)
            incident_id = str(payload.get("incident_id") or "")
            if incident_id:
                from app.db.models import NotificationLog
                from app.db.session import SessionLocal

                with SessionLocal() as db:
                    for channel, ok in results.items():
                        db.add(
                            NotificationLog(
                                incident_id=incident_id,
                                channel=channel,
                                success=ok,
                                detail=None if ok else "failed or channel not configured",
                            )
                        )
                    db.commit()
        except Exception:  # noqa: BLE001 - worker must never die on one bad alert
            log.exception("async notification dispatch failed")
        finally:
            _DISPATCH_QUEUE.task_done()


def enqueue_incident_broadcast(incident: dict[str, Any]) -> None:
    """Queue Telegram/ntfy/SMTP delivery off the perception critical path."""
    global _DISPATCH_THREAD
    with _DISPATCH_LOCK:
        if _DISPATCH_THREAD is None or not _DISPATCH_THREAD.is_alive():
            _DISPATCH_THREAD = threading.Thread(
                name="notification-dispatcher",
                target=_dispatch_worker,
                daemon=True,
            )
            _DISPATCH_THREAD.start()
    try:
        _DISPATCH_QUEUE.put_nowait(incident)
    except queue.Full:
        log.warning(
            "notification queue full; dropping outbound alert for %s",
            incident.get("incident_id"),
        )
