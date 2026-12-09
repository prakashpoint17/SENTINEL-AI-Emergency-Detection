"""Live WebSocket check for the camera preview stream (diagnostic, read-only).

Connects exactly like the frontend CameraTile: open /api/v1/cameras/{id}/preview,
send {"type": "auth", "token": ...} as the first message, then read status text
and binary JPEG frames.
"""

from __future__ import annotations

import asyncio
import json
import urllib.request

import websockets

BASE = "http://127.0.0.1:8000/api/v1"


def _login() -> dict:
    body = json.dumps({"email": "admin@demo.local", "password": "ChangeMe123!"}).encode()
    req = urllib.request.Request(
        BASE + "/auth/login",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def _cameras(token: str) -> list[dict]:
    req = urllib.request.Request(
        BASE + "/cameras", headers={"Authorization": f"Bearer {token}"}
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


async def main() -> None:
    auth = _login()
    token = auth["access_token"]
    cameras = _cameras(token)
    camera = next(
        (c for c in cameras if c.get("origin") == "simulated" and c.get("is_enabled")),
        None,
    ) or next((c for c in cameras if c.get("is_enabled")), None)
    if camera is None:
        print("no enabled camera to preview")
        return

    print(f"camera: {camera['name']} id={camera['id']} origin={camera.get('origin')}")
    uri = f"ws://127.0.0.1:8000/api/v1/cameras/{camera['id']}/preview"
    frames = 0
    statuses: list[str] = []

    async with websockets.connect(uri, max_size=None) as ws:
        await ws.send(json.dumps({"type": "auth", "token": token}))
        for _ in range(60):
            try:
                message = await asyncio.wait_for(ws.recv(), timeout=10)
            except TimeoutError:
                print("timeout waiting for a message")
                break
            if isinstance(message, (bytes, bytearray)):
                frames += 1
                if frames == 1:
                    print(f"first binary frame: {len(message)} bytes")
                if frames >= 5:
                    break
            else:
                try:
                    obj = json.loads(message)
                except json.JSONDecodeError:
                    continue
                kind = obj.get("type")
                if kind == "status" and obj.get("state"):
                    statuses.append(obj["state"])
                    print(f"status: {obj['state']}")
                else:
                    print(f"message: {obj}")

    print(f"binary frames received: {frames}")
    print(f"status states: {statuses}")
    print("RESULT:", "PASS" if frames >= 1 else "FAIL")


if __name__ == "__main__":
    asyncio.run(main())
