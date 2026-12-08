"""Encryption for camera credentials. Never store RTSP passwords in plaintext."""

from __future__ import annotations

import base64
import hashlib
from functools import lru_cache
from urllib.parse import urlsplit, urlunsplit

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


class CredentialError(RuntimeError):
    """Raised when a stored credential cannot be encrypted or decrypted."""


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    settings = get_settings()
    key = settings.fernet_key.strip()
    if not key:
        # Dev fallback: derive a deterministic key from JWT_SECRET instead of
        # failing startup. Production must set FERNET_KEY explicitly.
        digest = hashlib.sha256(settings.jwt_secret.encode("utf-8")).digest()
        key = base64.urlsafe_b64encode(digest).decode("ascii")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, TypeError) as exc:  # pragma: no cover - misconfiguration
        raise CredentialError("FERNET_KEY must be a 32-byte url-safe base64 value") from exc


def encrypt_secret(value: str | None) -> str | None:
    if value is None:
        return None
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(token: str | None) -> str | None:
    if token is None:
        return None
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise CredentialError("stored credential cannot be decrypted") from exc


def mask_stream_url(url: str | None) -> str | None:
    """Return a URL safe for API/UI display: passwords are replaced by ***."""
    if not url:
        return url
    try:
        parts = urlsplit(url)
    except ValueError:
        return "***"
    if "@" not in parts.netloc:
        return url
    userinfo, host = parts.netloc.rsplit("@", 1)
    if ":" in userinfo:
        user = userinfo.split(":", 1)[0]
        masked_netloc = f"{user}:***@{host}"
    else:
        masked_netloc = f"***@{host}"
    return urlunsplit((parts.scheme, masked_netloc, parts.path, parts.query, parts.fragment))
