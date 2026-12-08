---
name: testing-qa
description: Test strategy and evaluation methodology. Use when writing unit/integration tests, synthetic fixtures, or reporting precision, recall and false-alarm rates.
---

# testing-qa

## Test pyramid
- Unit: plugin rules, verification math, dedup, threshold tuner, JWT, crypto. Fast, no network.
- Integration: API + DB + WebSocket with `TestClient`, temp SQLite, seeded users.
- Pipeline: synthetic clips through ingestion -> perception -> incident, with models stubbed.
- Never require downloaded datasets or GPU in CI.

## Fixtures
- Generate deterministic clips with OpenCV/Numpy: moving rectangles, flicker sequences, a "falling" shape.
- Fake detector outputs by implementing the same `Perception` dataclass; no model load needed.
- Freeze time with an injected clock; never depend on wall clock in threshold logic.

## API tests
- Every endpoint: happy path, unauthenticated (401), wrong role (403), invalid payload (422).
- Assert audit rows for mutating endpoints.
- Assert secrets never appear in responses (masked RTSP URL).

## Pipeline tests
- Fire: flicker clip confirms; static lamp clip rejects.
- Fall: pose sequence transitions vertical -> horizontal and persists; sitting does not trigger.
- Dedup: 100 frames of the same fire produce exactly one incident.
- Evidence: pre/post roll covers the event timestamp.

## Evaluation (separate from CI)
- Metrics: precision, recall, F1, mAP50 for detection; false alarms per camera-hour on continuous footage.
- Report per condition (day/night, rain/fog, near/far, shake, low resolution).
- State the exact dataset, split, threshold and hardware used.
- Never present a number that was not measured; use "not evaluated" instead.

## Quality gates
- `ruff check` and `ruff format --check` clean.
- `pytest` green, no warnings escalated to errors without a reason.
- Coverage target for `app/core`, `app/verification`, `app/response` >= 80%.
- A failing test is never skipped to make CI pass; fix or mark with a tracked issue.
