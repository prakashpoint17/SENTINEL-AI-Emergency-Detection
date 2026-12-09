"""Live check for the incident WebSocket (diagnostic, mutates one test incident).

Connects like a control-room client, sends the bearer token as the first
message, expects catch-up events for unresolved incidents, then performs a real
API transition (acknowledge) and waits for the resulting push.

Uses only open incidents that were produced by the detector, so the test does
not fabricate any incident data.
"""

from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.request

import websockets

BASE = "http://127.0.0.1:8000/api/v1"
WS = "ws://127.0.0.1:8000/api/v1/ws/incidents"


def _request(method: str, path: str, token: str | None = None, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read()
        return json.loads(raw) if raw else {}


def _login() -> str:
    return _request(
        "POST", "/auth/login", body={"email": "admin@demo.local", "password": "ChangeMe123!"}
    )["access_token"]


async def main() -> None:
    token = _login()
    incidents = _request("GET", "/incidents?limit=20", token=token)
    open_incident = next((i for i in incidents if i["status"] == "open"), None)
    print(f"open incidents available: {sum(1 for i in incidents if i['status'] == 'open')}")

    catchup = 0
    async with websockets.connect(WS, max_size=None) as ws:
        await ws.send(json.dumps({"token": token}))
        # Catch-up: read whatever is queued, stopping when the queue empties.
        while True:
            try:
                message = await asyncio.wait_for(ws.recv(), timeout=4)
            except TimeoutError:
                break
            catchup += 1
            event = json.loads(message)
            print(f"catch-up #{catchup}: type={event.get('type')} id={event.get('incident_id', '')[:8]}")
        print(f"catch-up events received: {catchup}")

        live = None
        if open_incident is not None:
            incident_id = open_incident["id"]
            print(f"acknowledging incident {incident_id[:8]} to trigger a live push")
            _request("POST", f"/incidents/{incident_id}/ack", token=token, body={})
            try:
                message = await asyncio.wait_for(ws.recv(), timeout=20)
                event = json.loads(message)
                live = event
                print(
                    f"live event: type={event.get('type')} id={event.get('incident_id', '')[:8]} "
                    f"status={event.get('incident', {}).get('status')}"
                )
            except TimeoutError:
                print("TIMEOUT: no live event after acknowledgement")
        else:
            print("no open incident to transition; only catch-up was tested")

    ok = catchup > 0 and (live is not None if open_incident is not None else True)
    print("RESULT:", "PASS" if ok else "FAIL")


if __name__ == "__main__":
    asyncio.run(main())
