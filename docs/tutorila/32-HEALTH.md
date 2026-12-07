# 32 — Health

Three probes, on purpose. Mixing them makes an outage restart healthy processes, or sends traffic to a process that cannot work.

| Route | Question | What it touches | Failure |
|---|---|---|---|
| `GET /health/live` | Is this process up? | Nothing. Returns `{"status":"ok"}`. | This is the Docker `HEALTHCHECK`. A database outage must not restart the container. |
| `GET /health` | Can we talk to Postgres? | `SELECT 1`, 3 second timeout. Redis is reported `skipped`. | Body status `degraded` when the database fails. Kept so old callers do not break. |
| `GET /health/ready` | Should Nginx send traffic here? | Postgres `SELECT 1`, Redis `PING`, and storage **configuration**. | HTTP 503 when any of those fails. The body is only ok/error per dependency. No connection string, no stack. |

Readiness timeouts exist because neither asyncpg connect nor Redis ping times out by default. A hung dependency must fail the probe, not hold it. Storage is not pinged. Outside development, ready requires `s3_endpoint_url`, the documents bucket, and an access key. Development always counts storage as configured. Boot already refuses to start outside development without that config. A readiness poll is not a second connectivity test of MinIO.

A failing dependency is one warning log, `readiness_dependency_failed`, with a safe error. No traceback in the response.

`health.scheduler_heartbeat` runs every minute from Beat (doc 10). It writes the current time to Redis under `SCHEDULER_HEARTBEAT_KEY`, expiring after a day, so an outage still shows when the scheduler last ran. The task itself expires after 120 seconds, so a backlog of heartbeats is dropped instead of queued behind real work. `health.ping` returns `pong` and is the worker smoke test.

## What to say if asked

* Liveness restarts the process. Readiness removes it from the load balancer. They are different because a Redis outage should stop traffic, not kill and restart every API container.
* `/health` does not check Redis. Do not use it as the deploy gate. `/health/ready` is the gate.
* The scheduler being alive is a Redis key written by Beat, not a row in Postgres.
