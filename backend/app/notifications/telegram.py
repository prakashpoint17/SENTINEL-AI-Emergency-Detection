"""Telegram notification channel.

Sends incident alerts (with evidence snapshot via ``sendPhoto`` when available,
falling back to ``sendMessage``) to a Telegram bot chat. Configuration is read
from ``.env`` / environment variables: ``TELEGRAM_BOT_TOKEN`` and
``TELEGRAM_CHAT_ID``.
"""

from __future__ import annotations

import logging
from pathlib import Path

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()

_TIMEOUT_SECONDS = 10.0


def _resolve_creds(token: str | None, chat_id: str | None) -> tuple[str, str]:
    current = get_settings()
    return (
        token or current.telegram_bot_token or settings.telegram_bot_token,
        chat_id or current.telegram_chat_id or settings.telegram_chat_id,
    )


def telegram_send(
    message: str,
    token: str | None = None,
    chat_id: str | None = None,
    *,
    parse_mode: str = "HTML",
) -> bool:
    """Send a text message via Telegram Bot API ``sendMessage``.

    Returns True on HTTP 200; False on any error without exposing the bot token.
    """
    bot_token, target_chat = _resolve_creds(token, chat_id)
    if not bot_token or not target_chat:
        log.debug("Telegram not configured - skipping send")
        return False

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": target_chat,
        "text": message,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True,
    }
    try:
        resp = httpx.post(url, json=payload, timeout=_TIMEOUT_SECONDS)
        if resp.status_code != 200:
            log.warning("Telegram sendMessage returned HTTP %d", resp.status_code)
            return False
        return True
    except httpx.HTTPError as exc:
        log.warning("Telegram sendMessage failed (%s)", type(exc).__name__)
        return False


def telegram_send_photo(
    photo_path: Path,
    caption: str,
    token: str | None = None,
    chat_id: str | None = None,
    *,
    parse_mode: str = "HTML",
) -> bool:
    """Send an evidence snapshot with caption via Telegram Bot API ``sendPhoto``.

    Uses multipart file upload so the persisted backend evidence JPEG is sent
    directly rather than relying on a public URL. Falls back to ``sendMessage``
    if the file is missing or unreadable.
    """
    bot_token, target_chat = _resolve_creds(token, chat_id)
    if not bot_token or not target_chat:
        log.debug("Telegram not configured - skipping photo send")
        return False

    if not photo_path or not photo_path.is_file():
        log.info("Evidence snapshot unavailable (%s); falling back to text alert", photo_path)
        return telegram_send(caption, token=bot_token, chat_id=target_chat, parse_mode=parse_mode)

    url = f"https://api.telegram.org/bot{bot_token}/sendPhoto"
    trimmed_caption = caption[:1020] if len(caption) > 1020 else caption
    try:
        with photo_path.open("rb") as handle:
            resp = httpx.post(
                url,
                data={
                    "chat_id": target_chat,
                    "caption": trimmed_caption,
                    "parse_mode": parse_mode,
                },
                files={"photo": (photo_path.name, handle, "image/jpeg")},
                timeout=_TIMEOUT_SECONDS,
            )
        if resp.status_code != 200:
            log.warning(
                "Telegram sendPhoto returned HTTP %d; falling back to text",
                resp.status_code,
            )
            return telegram_send(
                caption, token=bot_token, chat_id=target_chat, parse_mode=parse_mode
            )
        return True
    except (OSError, httpx.HTTPError) as exc:
        log.warning("Telegram sendPhoto failed (%s); falling back to text", type(exc).__name__)
        return telegram_send(
            caption, token=bot_token, chat_id=target_chat, parse_mode=parse_mode
        )
