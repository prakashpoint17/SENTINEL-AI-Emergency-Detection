---
name: async-processing
description: Concurrency, queues and worker lifecycle for ingestion and inference. Use for asyncio supervisors, bounded queues, backpressure, retries and Celery migration.
---

# async-processing

## Golden rule
- The frame loop never awaits network, database or notification work.
- Communicate through bounded `asyncio.Queue`s and typed events.

## Processes vs threads
- CPU-bound inference cannot run in the event loop. Use one worker process per camera group.
- Blocking `cap.read()` runs in a dedicated thread (`asyncio.to_thread` or a thread per camera).
- Set `torch.set_num_threads(2)` and `cv2.setNumThreads(1)` per process; on 4 threads, two workers max.

## Backpressure
- Every queue has `maxsize`. On full: drop oldest frame for video, then emit a `pipeline.overloaded` metric.
- Never unbounded-grow a buffer; never block the producer on a slow consumer.
- Adaptive sampling is the first mitigation, before resolution reduction.

## Lifecycle
- Supervisor starts/stops camera workers, restarts on crash with exponential backoff and jitter.
- Heartbeat per worker; a missed heartbeat marks the camera DEGRADED, not the whole service.
- Shutdown must cancel tasks, flush clips and close DB sessions; handle `SIGINT`/`SIGTERM`.

## Retries
- Retries only for idempotent operations (notifications, uploads), with jitter and a max attempt count.
- Use an idempotency key per alert/channel row so a retry cannot double-send.
- Dead-letter after N failures and surface it in the admin panel.

## Celery migration path
- Keep publisher/consumer contracts as plain functions taking dict payloads.
- Dev uses an in-process `asyncio.Queue`; prod swaps in Celery + Redis without changing plugin code.
- Never let Celery task state be the source of truth; the database is.

## Observability
- Emit per-camera metrics: decode fps, inference latency p50/p95, queue depth, dropped frames.
- Log with correlation ids: `request_id`, `camera_id`, `incident_id`.
