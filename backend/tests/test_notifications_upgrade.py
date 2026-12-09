"""Tests for Telegram sendPhoto, HTML escaping, SMTP snapshot attachment, and deduplication."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from app.notifications import broadcast, telegram


def test_telegram_send_photo_uploads_multipart_and_falls_back(tmp_path: Path) -> None:
    snap = tmp_path / "evidence.jpg"
    snap.write_bytes(b"\xff\xd8\xff\xe0test-jpeg")

    ok_resp = MagicMock(status_code=200)
    with patch("app.notifications.telegram.httpx.post", return_value=ok_resp) as post:
        assert telegram.telegram_send_photo(snap, "<b>FALL DETECTED</b>", token="t", chat_id="1")
        assert "/sendPhoto" in post.call_args.args[0]
        assert post.call_args.kwargs["data"]["parse_mode"] == "HTML"
        assert "photo" in post.call_args.kwargs["files"]

    # Missing file falls back to sendMessage
    missing = tmp_path / "missing.jpg"
    with patch("app.notifications.telegram.httpx.post", return_value=ok_resp) as post:
        assert telegram.telegram_send_photo(missing, "fallback", token="t", chat_id="1")
        assert "/sendMessage" in post.call_args.args[0]


def test_broadcast_incident_formats_all_types_and_deduplicates(tmp_path: Path) -> None:
    snap = tmp_path / "snap.jpg"
    snap.write_bytes(b"\xff\xd8\xff\xe0test-jpeg")

    for idx, event_type in enumerate(("fire", "fall", "accident", "violence")):
        inc_id = f"inc-{event_type}-{idx}"
        payload = {
            "incident_id": inc_id,
            "camera_id": "cam-uuid-1",
            "camera_name": "SIM Demo <Cam 01>",
            "location": "Building A",
            "floor": "1",
            "zone": "Corridor",
            "event_type": event_type,
            "severity": "critical",
            "status": "open",
            "confidence": 0.92,
            "timestamp": "2026-12-09T15:56:42+00:00",
            "snapshot_path": str(snap),
        }
        with (
            patch("app.notifications.broadcast.telegram_send_photo", return_value=True) as tg,
            patch("app.notifications.broadcast.smtp_send", return_value=True) as smtp,
            patch("app.notifications.broadcast.ntfy_publish", return_value=False),
        ):
            res = broadcast.broadcast_incident(payload)
            assert res["telegram"] is True
            assert res["smtp"] is True
            caption = tg.call_args.args[1]
            assert "SIM Demo &lt;Cam 01&gt;" in caption
            assert "92%" in caption
            assert f"http://localhost:5173/incidents/{inc_id}" in caption
            assert smtp.call_args.kwargs["attachment_path"] == snap

            # Second call with same incident_id is deduplicated (no calls made)
            res2 = broadcast.broadcast_incident(payload)
            assert res2 == {"telegram": True, "ntfy": True, "smtp": True}
            assert tg.call_count == 1
            assert smtp.call_count == 1
