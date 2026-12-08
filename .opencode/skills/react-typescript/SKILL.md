---
name: react-typescript
description: Frontend conventions for the control-room dashboard. Use for React + TypeScript + MUI pages, WebSocket hooks, camera wall, incident views and accessibility.
---

# react-typescript

## Structure
- Vite + React + TypeScript. Pages in `src/pages/`, feature components in `src/features/<domain>/`.
- API calls only through `src/api/` typed clients; no `fetch` inside components.
- Global state limited to auth + live events; server state cached per query, not mirrored everywhere.

## Types
- Generate or hand-write API types in `src/types/` and keep them in sync with Pydantic schemas.
- No `any`. Use discriminated unions for WebSocket messages (`type` field).
- Runtime-validate untrusted WS payloads before rendering.

## Realtime
- Single `useControlRoomSocket` hook owning one WS connection with exponential reconnect + heartbeat.
- Subscribe by event type; components register handlers, never open their own sockets.
- Camera preview frames are JPEG blobs at low fps; render in `<canvas>`, not `<img>` re-created per frame.
- Decode frames off the main thread where possible; drop frames when tab is hidden.

## Control-room UX
- Severity = colour + icon + text label (never colour alone).
- Critical alerts use `aria-live="assertive"` and an opt-in audio siren with a visible mute.
- Keyboard-first: 44px targets, visible focus rings, logical tab order, no hover-only actions.
- Camera tiles show status chips: LIVE / OFFLINE / DEGRADED / BLURRED / LOW FPS.
- Incident drawer: snapshot, clip player, transition timeline, Acknowledge/Assign/Escalate.

## Performance
- Virtualize long incident tables; memoize tiles by `camera_id + frame_id`.
- Never keep full-resolution frames in React state; keep only the latest blob per camera.
- Lazy-load Leaflet and chart libraries by route.

## Accessibility (WCAG 2.1 AA)
- Contrast >= 4.5:1 for text, 3:1 for large text and UI boundaries.
- Respect `prefers-reduced-motion`; disable pulsing markers and auto-play.
- All controls labelled; no icon-only buttons without `aria-label`.
