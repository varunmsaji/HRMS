# 14 — Error Handling and Observability Audit

**Commit:** `325f11a` · **Date:** 2026-12-13

## 1. API error handling (Confirmed, source: `core/errors/handlers.py`)
| Path | Behaviour |
|---|---|
| `AppError` subclasses | Typed code, status, public message, optional headers (e.g. `Retry-After`) |
| Validation errors | 422 envelope with field details |
| DB pool timeout | Dedicated handler (no traceback per request) |
| DB errors | Bad input → 4xx; unique violation → conflict; else `INTERNAL_ERROR` 500 "An unexpected error occurred" |
| HTTP exceptions | Mapped codes |
| Unhandled exceptions | 500 envelope with `request_id` and an opaque `reference` (`error_reference`); no stack trace to the client |
| Rollback | Original error preserved even if rollback fails (`core/db/session.py` `_rollback_preserving_cause`) |
| Rate limiter outage | 503 `RATE_LIMITER_UNAVAILABLE` with `Retry-After: 5` |

Users see a generic message plus a reference. Developers correlate it via the `request_id` in structured logs. **This meets the brief's requirement.**

## 2. Logging and tracing
- structlog JSON with `request_id`, `trace_id`/`span_id`, verified tenant for logging, service and environment (sample log line seen in the unit-test output).
- Redaction module (`core/observability/redaction.py`); `safe_log`/`safe_error` helpers; nginx redacts tokens in URLs.
- Security events: token rejection, tenant mismatch, rate-limited (first per window), account locked, refresh reuse.
- File sink with retention (`log_retention_days=30`); the platform log reader is super-admin only.
- Web: `/client-errors` intake (rate-limited) for browser errors; `error.tsx` boundaries.
- Mobile: `core/diagnostics` (not read in detail).

## 3. Metrics and health
- `/health/live` (process only), `/health/ready` (Postgres, Redis, storage config), `/metrics` (bearer token, HMAC compare; nginx also returns 404 for `/metrics` on the public API domain in the prod template).
- Prometheus multiprocess metrics for HTTP, DB pool, Celery, business operations.
- **30 alert rules** in `infra/monitoring/prometheus/alerts.yml`, including API down, DB down, scheduler heartbeat, missed jobs, 5xx rate, unhandled exceptions, latency, queue backlog, Redis memory, DB pool exhaustion and disk. A promtool test file exists (`alerts.test.yml`).
- 3 Grafana dashboards (system, API, background jobs).

## 4. Gaps
| ID | Gap | Sev |
|---|---|---|
| F-14 | No error tracking or crash reporting (Sentry/Crashlytics) in API, web or mobile. Mobile crashes are invisible | P2 |
| A-1 | **Alert delivery not configured in the repo.** `alertmanager.yml:5-8`: "The ONLY receiver below is a LOCAL TEST STUB … nothing in this repository is configured to notify a person." The host monitor (`hrms_monitor.sh` + 5-minute timer + `hrms_notify_email.py`) may be the live path; whether it is installed on the VPS is **unknown** | P2 (part of F-06/F-17) |
| A-2 | Monitoring stack (`docker-compose.monitoring.yml`) is optional; not known to run on the VPS | Unknown |
| A-3 | Beat container healthcheck disabled; relies on the heartbeat alert, which relies on A-1 | P2 (F-17) |
| A-4 | Refresh 429 surfaces to users as "session expired", a misclassified error (F-03) | P1 |

## 5. Swallowed errors (sampled)
- `_recalculate_neighbours` catches all exceptions per neighbour and queues a durable recalculation. That is deliberate and logged (`b00770d`).
- `refreshSession()` in the web client swallows all errors as `false`. That causes F-03's logout.
- No silent `except: pass` was found in the sampled files. No exhaustive search was done.
