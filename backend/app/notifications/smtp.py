"""SMTP notification channel.

Sends incident alerts via email with optional HTML body and evidence snapshot
attachment. Configuration is read from ``.env`` / environment variables:
``SMTP_HOST``, ``SMTP_PORT``, ``SMTP_FROM``, ``SMTP_USERNAME``,
``SMTP_PASSWORD``, and ``SMTP_RECIPIENTS``.
"""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from pathlib import Path

from app.core.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


def smtp_send(
    subject: str,
    body: str,
    to_emails: list[str],
    from_email: str | None = None,
    *,
    html_body: str | None = None,
    attachment_path: Path | None = None,
) -> bool:
    """Send an email via SMTP, optionally with HTML alternative and JPEG attachment."""
    current = get_settings()
    sender = from_email or current.smtp_from or settings.smtp_from
    if not to_emails:
        log.debug("No SMTP recipients - skipping send")
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(to_emails)
    msg.set_content(body)

    if html_body:
        msg.add_alternative(html_body, subtype="html")

    if attachment_path and attachment_path.is_file():
        try:
            msg.add_attachment(
                attachment_path.read_bytes(),
                maintype="image",
                subtype="jpeg",
                filename=attachment_path.name,
            )
        except OSError as exc:
            log.warning("Could not attach snapshot %s: %s", attachment_path.name, exc)

    try:
        with smtplib.SMTP(current.smtp_host, current.smtp_port, timeout=10) as server:
            if current.smtp_host not in {"localhost", "127.0.0.1", "mailpit"}:
                server.starttls()
            if current.smtp_username and current.smtp_password:
                server.login(current.smtp_username, current.smtp_password)
            server.send_message(msg)
        return True
    except Exception as exc:  # noqa: BLE001 - mail errors are non-fatal
        log.warning("SMTP send failed (%s)", type(exc).__name__)
        return False
