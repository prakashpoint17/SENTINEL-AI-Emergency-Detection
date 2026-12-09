"""NTFY notification channel.

Publishes incident alerts to an ntfy topic. Configuration is read from
`.env` / environment variable: NTFFY_TOPIC (note: the env var is `ntfy_topic`).
"""

from __future__ import annotations

import logging
import urllib.request

from app.core.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


def ntfy_publish(message: str, topic: str | None = None) -> bool:
    """Publish a message to an ntfy topic.

    Returns True on HTTP 200; False on any error.
    """
    topic = topic or settings.ntfy_topic
    if not topic:
        log.debug("NTFY topic not configured – skipping send")
        return False

    url = f"https://ntfy.sh/{topic}"
    payload = message.encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "text/plain"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            ok = resp.status == 200
            if not ok:
                log.warning("NTFY returned status %d", resp.status)
            return ok
    except Exception as exc:  # noqa: BLE001 - network errors are non-fatal
        log.debug("NTFY publish failed: %s", exc)
        return False
