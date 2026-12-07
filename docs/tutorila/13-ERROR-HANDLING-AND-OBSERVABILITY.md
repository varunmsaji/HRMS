# 13 — Error Handling and Observability

Everything here is ✅ unless marked. Code: `core/errors/*`, `core/observability/*`, `modules/health`, `apps/web/src/lib/api/errors.ts`, `lib/observability/*`, `apps/mobile/lib/core/diagnostics`, `infra/monitoring/*`.

## 1. Strategy in one paragraph
Business problems are raised as **typed `AppError` subclasses** at the point they are detected; one handler layer converts them to a single JSON **error envelope**; the outermost middleware guarantees *every* failure (even one inside middleware) yields that envelope with CORS and security headers, a **request id**, and exactly **one** log line with a traceback. 5xx details never reach the client — only a support **reference** (`ERR-XXXXXXXX`) that maps to the log. Clients (web, mobile) report their own uncaught errors back to the API.

## 2. Server-side flow
```mermaid
flowchart TD
  H[handler / service raises AppError subclass] --> EH[errors/handlers.py<br/>@exception_handler AppError]
  V[Pydantic RequestValidationError] --> EH2[→ 422 VALIDATION_ERROR + per-field details]
  D[DBAPIError / PoolTimeoutError] --> EH3[→ safe 5xx/503, SQL detail not exposed]
  X[any other Exception inside the route] --> EH4[catch-all handler]
  Z[exception escaping middleware] --> RCM[RequestContextMiddleware catch → log once + 500 envelope + CORS + security headers]
  EH & EH2 & EH3 & EH4 & RCM --> ENV["{error:{code,message,details[],request_id,reference?}} + X-Request-Id header"]
```
* **Class attributes drive the response**: `status_code`, `code`, optional `headers` (`WWW-Authenticate`, `Retry-After`), `public_message` for 5xx (`errors/base.py`).
* **Stable error codes** (`code`) are the contract clients branch on (`PERMISSION_DENIED`, `NOT_FOUND`, `VALIDATION_ERROR`, `CONFLICT`, `LOCKED`, `INVALID_CREDENTIALS`, module-specific such as `INVALID_REPORTING_MANAGER`). Messages are for humans.
* **`reference`** only on 5xx: `ERR-` + SHA-256(request_id)[:8] — a client cannot forge one by sending its own `X-Request-Id`, and support can grep the log for it.

## 3. Request correlation (`core/observability/request_context.py`)
* Accepts the client's `X-Request-Id` only if it matches `^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$`-style rule (1–64 chars, safe alphabet) — else generates a UUID; bad values are **replaced, not rejected**, so an audited write can never fail because of a header.
* Exposes it via `current_request_id()` (a `ContextVar`), structlog context, response header `X-Request-Id` (also listed in CORS `expose_headers` so browser JS can read it), the audit row (`audit_log.request_id`, VARCHAR(64) — that's why the cap is 64), and Nginx's JSON log (`$hrms_request_id`, falls back to Nginx's own `$request_id`).
* One `http_request` access event per request: method, **route template** (not the raw URL with ids/tokens), status, duration, handled error code, verified company/user. Successful health probes are not logged.
* W3C `traceparent` support in `trace_context.py` ⚠️ (named, not read).

## 4. Logging
* `structlog` JSON to stdout (+ optional per-module rotating files under `LOG_DIR`, shared by api/worker/beat — `file_sink.py`, settings `log_*`, `LOG_TO_FILES`). `docs/operations/LOGGING_GUIDE.md` and `LOGGING_AND_OBSERVABILITY.md` are the human guides.
* **Never-raising helpers:** `safe_log`, `safe_error`, `safe_count`, `safe_observe` — logging/metrics failures can never turn into business failures; `_ResilientStdout` drops and counts a failed write instead of raising (`logging.py` docstring).
* **Redaction:** `redaction.py` masks bearer-token path segments in access logs and error events (`/v1/public/onboarding/<token>/…` → `[REDACTED]`) and `redact_event` scrubs events; Nginx mirrors the list in its `map` — **keep both lists in sync** when adding a token-in-path route.
* **Levels:** `LOG_LEVEL` setting; security events `info/warning`; rate-limit trips once per window.
* **Business events:** `business_events.emit_after_commit` writes slim `business.audit_recorded` lines only after commit.
* **Security events:** `security_event(...)` (see doc 12 §11).
* **Log reader (platform console):** `core/observability/log_reader.py` + `platform/log_router.py` (`/v1/platform/logs/files|entries`) let operators read logs in the console.

## 5. Metrics (Prometheus) ✅
`core/observability/metrics.py` defines (names verified from the file): `HTTP_REQUESTS`, `HTTP_DURATION`, `HTTP_DENIALS`, `HTTP_UNHANDLED`, `ERRORS`, `OPERATIONS`/`OPERATION_DURATION` (via `@logged_operation`), `COMMITTED_EVENTS`, `SECURITY_EVENTS`, `LOG_EVENTS`, `LOG_DROPPED`, `DB_QUERY_DURATION`, `DB_ROLLBACKS`, `DB_CONNECTS`, `DEPENDENCY_CALLS/ERRORS/DURATION` (face providers etc.), and Celery: `CELERY_PUBLISHED/PUBLISH_FAILURES/STARTED/FINISHED/RETRIES/FAILURES/UNKNOWN/DURATION/QUEUE_WAIT/LAST_SUCCESS`. Exposed at `GET /metrics` guarded by `METRICS_TOKEN` (≥24 chars). **Multiprocess mode** (`PROMETHEUS_MULTIPROC_DIR=/app/metrics`, a volume shared by api, worker, beat) aggregates gunicorn workers and Celery (compose comments). `db_metrics.instrument_engine` hooks SQLAlchemy events.
Scrape config: `infra/monitoring/prometheus/prometheus.yml` (secret dir for the token); dashboards generated by `infra/monitoring/grafana/generate_dashboards.py`; optional stack `docker-compose.monitoring.yml` (Prometheus + node-exporter).

## 6. Alerting and monitoring ✅/⚠️
* `infra/monitoring/prometheus/alerts.yml` (+ `alerts.test.yml` for `promtool`): e.g. `HrmsApiDown` (scrape fails 2 min), `HrmsDatabaseDown`, `HrmsSchedulerHeartbeatStale` (>300 s), `HrmsSchedulerHeartbeatMissing`, `HrmsPayrollRunFailing` (≥2 failed payroll operations in 30 min) … every threshold "PROVISIONAL … not a calibrated value"; **"delivery is NOT configured"** (file header) — alerts fire in Prometheus but nothing emails/pages unless you wire Alertmanager.
* Host-level fallback: `infra/monitoring/hrms_monitor.sh` + systemd `hrms-monitor.service/.timer` + `hrms-alert@.service` + `hrms_notify_email.py` (e-mail when a check fails) ⚠️ not read line-by-line.
* Heartbeat: Beat task `health.scheduler_heartbeat` every 60 s writes a Redis key; `/health/ready` and the `hrms_celery_scheduler_heartbeat_age_seconds` gauge report age ("Beat stopped, broker not delivering, or no worker consuming").
* Health endpoints: `/health` (basic), `/health/live` (process only — deliberately **no** dependency checks so an outage never triggers restart storms; used by Docker HEALTHCHECK), `/health/ready` (PostgreSQL, Redis, storage configured; returns non-200 when not ready). Docs: `docs/operations/OBSERVABILITY_RUNBOOK.md`, `ALERTS_AND_RUNBOOKS.md`, `OBSERVABILITY_ALERT_CATALOG.md`.
* There is **no Sentry/APM/OpenTelemetry exporter** in dependencies; error reporting is the home-grown `/v1/client-errors` plus logs.

## 7. Frontend error handling ✅
* `lib/api/errors.ts`: `ApiError {status, code, message, details, reference, requestId}`, `NetworkError`, `offlineError`, `timeoutError(sentRequestId, isMutation)` — a **timeout on a mutation is flagged ambiguous** (the request may have succeeded) so the UI can say "check before retrying" and reuse the same `Idempotency-Key`.
* `client.ts` classifies 502/503/504 without an envelope as `SERVICE_UNAVAILABLE`, maps everything else to a generic message — never shows raw proxy HTML.
* React boundaries: `app/error.tsx`, `app/app/error.tsx`, `app/global-error.tsx`.
* **Client error reporter:** `components/common/client-error-listener.tsx` (mounted in `Providers`) + `lib/observability/report-client-error.ts` → `POST /v1/client-errors` (unauthenticated; body size capped; rate-limited ⚠️). `reportHandledError` is used where errors are swallowed on purpose (e.g. failed best-effort logout). Tests: `error-exposure-guard.test.ts` asserts raw errors aren't leaked to the UI.
* Mobile: `installGlobalErrorHandlers()` + `AppDiagnostics.instance.sink` posts to the same endpoint (`main.dart`); compile-time flag `CLIENT_ERROR_REPORTING` (default true); timeouts: connect 10 s, receive 30 s, send 60 s, transfer 120 s (`api_client.dart`).

## 8. Tracing an error from the UI to the exact backend function
1. User sees a toast: *"Something went wrong… Reference ERR-1A2B3C4D"* (web shows `error.reference`; for 4xx there is a `code`).
2. Get the **request id** (shown in the dev tools response header `X-Request-Id`, or `error.requestId` from the envelope; the client generates it so even a network failure has one).
3. Search logs: `docker compose logs api | grep <request_id>` (or the file sink under `logs/`, or the Platform console log viewer). The `http_request` event gives route template + status; the `unhandled_exception`/error event carries the traceback with file and function.
4. If the web response lacks an envelope (502): check Nginx JSON log (`request_id`, `upstream_status`) then api container health.
5. For business errors, `audit_log.request_id` ties the DB audit row to the same id: `SELECT * FROM audit_log WHERE request_id = '…'`.
6. Reproduce with the failing request via curl using the same body; run the service function in a test.

## 9. Debugging production issues — quick runbook table
| Symptom | First look | Command |
|---|---|---|
| All requests 5xx | api container, DB/Redis readiness | `curl -s https://API/health/ready`; `docker compose -f docker-compose.prod.yml ps`; `logs api --tail 200` |
| Scheduled jobs not running | heartbeat, beat container | `logs beat`; Prometheus `hrms_celery_scheduler_heartbeat_age_seconds`; `docker compose exec worker celery -A entrypoints.worker inspect ping` |
| E-mails not arriving | outbox rows | `SELECT status, attempts, last_error FROM email_outbox …` ❓ column names — see 07b; `logs worker | grep email_outbox` |
| Slow API | DB metrics | `hrms_db_query_duration_seconds` histogram, `pg_stat_activity` |
| Login storms / attacks | security events | grep `login.failed`, `rate_limited` |

## 10. Practice
1. Raise `NotFoundError("x")` from a service, call it, and confirm the envelope + `X-Request-Id` header; then force a 500 and find the `ERR-` code in logs.
2. Add a token-in-path route; list the two places you must update redaction (Python tuple and `nginx.conf` map).
