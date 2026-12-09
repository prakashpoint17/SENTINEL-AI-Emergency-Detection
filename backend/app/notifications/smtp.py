"""SMTP notification channel.

Sends incident alerts via email. Configuration is read from `.env` / environment
variables: SMTP_HOST, SMTP_PORT (default 1025 for Mailpit), SMTP_FROM.

Designed to work with Mailpit in development, but also compatible with any
standard SMTP server.
"""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


def smtp_send(subject: str, body: str, to_emails: list[str], from_email: str | None = None) -> bool:
    """Send an email via SMTP.

    Returns True on success; False on any error.
    Designed for Mailpit/dev mode (localhost:1025) but works with any SMTP server.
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
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            if settings.smtp_host not in {"localhost", "127.0.0.1", "mailpit"}:
                server.starttls()
            if settings.smtp_username and settings.smtp_password:
                server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(msg)
        return True
    except Exception as exc:  # noqa: BLE001 - mail errors are non-fatal
        log.debug("SMTP send failed: %s", exc)
        return False
