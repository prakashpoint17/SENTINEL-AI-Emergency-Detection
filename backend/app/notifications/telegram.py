"""Telegram notification channel.

Sends incident alerts to a Telegram bot chat. Configuration is read from
`.env` / environment variables: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.
"""

from __future__ import annotations

import json
import logging
import urllib.request

from app.core.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


def telegram_send(message: str, token: str | None = None, chat_id: str | None = None) -> bool:
    """Send a message via Telegram Bot API.

    Returns True on successful HTTP 200; False on any error.
    """
    token = token or settings.telegram_bot_token
    chat_id = chat_id or settings.telegram_chat_id
    if not token or not chat_id:
        log.debug("Telegram not configured – skipping send")
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": message, "parse_mode": "Markdown"}).encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            ok = resp.status == 200
            if not ok:
                log.warning("Telegram returned status %d", resp.status)
            return ok
    except Exception as exc:  # noqa: BLE001 - network errors are non-fatal
        log.debug("Telegram send failed: %s", exc)
        return False
