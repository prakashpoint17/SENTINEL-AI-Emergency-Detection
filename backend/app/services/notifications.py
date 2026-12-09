"""Notification channel inspection and manual test sends."""

from __future__ import annotations

from app.core.config import get_settings
from app.notifications.ntfy import ntfy_publish
from app.notifications.smtp import smtp_send
from app.notifications.telegram import telegram_send

CHANNELS = ("telegram", "ntfy", "smtp")


def channel_statuses() -> list[dict]:
    settings = get_settings()
    telegram_ready = bool(settings.telegram_bot_token and settings.telegram_chat_id)
    ntfy_ready = bool(settings.ntfy_topic)
    smtp_ready = bool(settings.smtp_host and settings.smtp_from)

    return [
        {
            "name": "Telegram",
            "configured": telegram_ready,
            "detail": (
                f"bot token set, chat {settings.telegram_chat_id}"
                if telegram_ready
                else "Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env"
            ),
        },
        {
            "name": "ntfy",
            "configured": ntfy_ready,
            "detail": (
                f"publishing to topic '{settings.ntfy_topic}'"
                if ntfy_ready
                else "Set NTFY_TOPIC in .env"
            ),
        },
        {
            "name": "SMTP",
            "configured": smtp_ready,
            "detail": (
                f"{settings.smtp_host}:{settings.smtp_port} from {settings.smtp_from}"
                if smtp_ready
                else "Set SMTP_HOST, SMTP_PORT and SMTP_FROM in .env"
            ),
        },
    ]


def test_channels(channel: str = "all") -> dict[str, bool]:
    """Attempt a real send on the requested channel(s). False means it did not land."""
    settings = get_settings()
    results: dict[str, bool] = {}
    message = "SENTINEL AI test notification - no incident. Configuration check only."

    if channel in ("all", "telegram"):
        results["telegram"] = telegram_send(message)
    if channel in ("all", "ntfy"):
        results["ntfy"] = ntfy_publish(message, settings.ntfy_topic)
    if channel in ("all", "smtp"):
        recipients = [
            addr.strip()
            for addr in settings.smtp_recipients.split(",")
            if addr.strip()
        ] or [settings.smtp_from]
        results["smtp"] = smtp_send(
            subject="SENTINEL AI test notification",
            body=message,
            to_emails=recipients,
        )
    return results
