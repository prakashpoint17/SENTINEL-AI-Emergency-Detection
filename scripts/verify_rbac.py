"""In-process verification of RBAC and page data endpoints (diagnostic).

Runs the real FastAPI app through an ASGI transport without starting the
ingestion/perception threads, so it is safe to run while no server is up.
Every assertion is against the real seeded SQLite database.
"""

from __future__ import annotations

import asyncio
import json

import httpx

from app.main import app

BASE = "http://test/api/v1"


async def main() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:

        async def login(email: str) -> str:
            r = await client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": "ChangeMe123!"},
            )
            r.raise_for_status()
            return r.json()["access_token"]

        admin = await login("admin@demo.local")
        responder = await login("responder@demo.local")
        operator = await login("operator@demo.local")
        ah = {"Authorization": f"Bearer {admin}"}
        rh = {"Authorization": f"Bearer {responder}"}
        oh = {"Authorization": f"Bearer {operator}"}

        checks: list[tuple[str, bool, str]] = []

        def record(name: str, ok: bool, detail: str = "") -> None:
            checks.append((name, ok, detail))
            print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")

        # --- Pages every role needs (read paths) -------------------------------
        for path in (
            "/cameras",
            "/incidents?limit=20",
            "/incidents/summary",
            "/analytics/overview",
            "/detection/models",
            "/detection/health",
            "/simulation/health",
            "/simulation/videos",
        ):
            r = await client.get("/api/v1" + path, headers=ah)
            record(f"admin GET {path}", r.status_code == 200, f"status={r.status_code}")

        # --- Admin-only routes must reject responder and operator --------------
        admin_only = (
            "/users",
            "/audit",
            "/system/metrics",
            "/reports/incidents.csv",
        )
        for path in admin_only:
            r = await client.get("/api/v1" + path, headers=rh)
            blocked = r.status_code in (403, 405)
            record(f"responder blocked on {path}", blocked, f"status={r.status_code}")
            r2 = await client.get("/api/v1" + path, headers=ah)
            record(f"admin allowed on {path}", r2.status_code in (200, 204), f"status={r2.status_code}")

        # Responders may read the directory (they need to contact colleagues).
        r = await client.get("/api/v1/responders", headers=rh)
        record("responder can read responder directory", r.status_code == 200, f"status={r.status_code}")

        # --- Operator has incident authority but not admin --------------------
        r = await client.get("/api/v1/audit", headers=oh)
        record("operator blocked on /audit", r.status_code == 403, f"status={r.status_code}")
        r = await client.get("/api/v1/incidents?limit=5", headers=oh)
        record("operator allowed on /incidents", r.status_code == 200, f"status={r.status_code}")

        # --- Responder cannot escalate (capability check) ---------------------
        incidents = (await client.get("/api/v1/incidents?limit=20", headers=ah)).json()
        target = next((i for i in incidents if i["status"] == "open"), None)
        if target is not None:
            r = await client.post(
                f"/api/v1/incidents/{target['id']}/escalate",
                headers=rh,
                json={"reason": "rbac probe"},
            )
            record("responder blocked on incident escalate", r.status_code == 403, f"status={r.status_code}")
        else:
            print("SKIP  responder escalate probe (no open incident)")

        # --- Audit trail exposes the acting user -----------------------------
        r = await client.get("/api/v1/audit?limit=5", headers=ah)
        body = r.json()
        rows = body.get("items", [])
        with_actor = [row for row in rows if row.get("actor_email")]
        record("audit rows carry actor_email", bool(rows) and len(with_actor) == len(rows), f"{len(with_actor)}/{len(rows)}")
        if rows:
            print("  sample:", json.dumps({k: rows[0].get(k) for k in ("action", "actor_email", "entity")}))

        # --- Simulation/camera identity is honest ----------------------------
        cams = (await client.get("/api/v1/cameras", headers=ah)).json()
        cams = cams.get("items", cams) if isinstance(cams, dict) else cams
        origins = {c["origin"] for c in cams}
        record("cameras expose origin", origins <= {"physical", "simulated"} and bool(origins), f"origins={sorted(origins)}")

        failed = [c for c in checks if not c[1]]
        print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed")
        print("RESULT:", "PASS" if not failed else "FAIL")


if __name__ == "__main__":
    asyncio.run(main())
