# 12 — Background Jobs and Integrations Audit

**Commit:** `325f11a` · **Date:** 2026-12-13 · Source: `apps/api/src/hrms/core/celery_app.py`, module `tasks.py` files, `docker-compose.vps.yml`, `infra/monitoring/prometheus/alerts.yml`.

## 1. Execution model

| Item | Value | Evidence |
|---|---|---|
| Broker / backend | Redis (`settings.celery_broker`/`celery_backend`); JSON serialisation only | `celery_app.py` |
| Queues | `default`, `reports_exports` | same |
| Worker | `celery worker --concurrency=${CELERY_CONCURRENCY:-2}`, healthcheck `inspect ping` | `docker-compose.vps.yml` |
| Beat | **single instance**, `--schedule=/tmp/celerybeat-schedule` (lost on container recreate), **healthcheck disabled** | same |
| Timezone | `timezone=settings.app_timezone_default`, `enable_utc=True`; company timezones restricted to an allow-list (default Asia/Kolkata only) | `celery_app.py`; `tests/conftest.py` note SH-06 |
| Retry policy for idempotent tasks | `acks_late`, `reject_on_worker_lost`, autoretry on DB `OperationalError`/`InterfaceError`, exponential backoff 30→600 s with jitter, max 3 | `IDEMPOTENT_TASK_OPTIONS` |
| Time limits | per-company 1,500/1,800 s; fan-out 120/180 s; import 3,600 s | `COMPANY_TASK_LIMITS`, `FANOUT_TASK_LIMITS` |
| Tenant context | fan-out task lists companies, queues one task per company (`dispatch_per_company`); each opens `session_scope(company_id=…)` | `celery_app.py`, `core/db/session.py` |
| Per-task event loop | `run_task` disposes the engine inside each `asyncio.run` (fixes cross-loop pool reuse) | `core/db/session.py` |
| Metrics | started/finished/failed/retry/duration/queue-wait/last-success/publish failures | `celery_app.py` signal handlers |

## 2. Job catalogue

| Job | Schedule | Idempotency / overlap | Monitoring | Risk |
|---|---|---|---|---|
| leave.run_monthly_accrual | 01:00 daily | run window `leave_accrual_run_window_days=5` gives catch-up | `HrmsLeaveRunMonthlyAccrualMissed` | Low |
| leave.run_comp_off_credit_sweep | hourly | sweep (re-runnable) | task failures | Low |
| leave.run_comp_off_expiry_sweep | 01:30 | sweep | `HrmsLeaveRunCompOffExpirySweepMissed` | Low |
| leave.run_year_end_sweep | 02:00 | `leave_year_end_catchup_days=5` | `HrmsLeaveRunYearEndSweepMissed` | Low |
| attendance.run_daily_calculation | 09:30 | recalculation is idempotent per day | `HrmsAttendanceRunDailyCalculationMissed` | Low |
| attendance.run_recalc_requests | */5 min | durable queue | queue alerts | Low |
| employee.run_termination_access_sweep | hourly :15 | per-company isolation (security control) | task failures | Medium if beat is down (access revocation delayed, though the per-request membership check still applies) |
| attendance.run_incomplete_reminders | 10:00 | — | — | Duplicate reminders if run twice (not verified) |
| attendance.run_manager_daily_digest / hr_weekly_digest | Mon–Fri 11:00 / Mon 10:30 | `ATTENDANCE_DIGESTS_ENABLED` | — | Email delivery unverified |
| attendance.run_face_cleanup / face_deletions | 03:15 / */2 min | — | — | Low |
| email_outbox.sweep | 60 s | transactional outbox | `HrmsExternalProviderErrors` | Delivery unverified |
| automation.run_due / run_retention | */15 / 03:45 | leases and idempotency (automation audit) | rule-level monitoring | Low |
| health.scheduler_heartbeat | 60 s | — | `HrmsSchedulerHeartbeatStale/Missing` | Alerts exist; delivery not configured (see `14`) |

## 3. Failure modes

| Mode | Handling | Gap |
|---|---|---|
| Duplicate execution (beat restart, redelivery) | `acks_late` + idempotent bodies; time limits below Redis' default visibility timeout | Not every task is in the idempotent set (not inventoried) |
| Missed runs (beat down) | Catch-up windows for leave jobs; heartbeat alert | Beat schedule in `/tmp`, so a recreated container loses last-run state; other jobs have no catch-up (F-17) |
| Stuck jobs | hard time limits | — |
| Retry storms | max 3, jitter | — |
| Dead-letter | None (failures are logged and counted) | P3 |
| Partial fan-out | logged as ERROR, rest continue | — |
| Redis down | rate limiter returns 503 (fail closed) → login and refresh unavailable; broker down → tasks not queued (publish failures counted) | Redis is a hard dependency for authentication |

## 4. Integrations
- **Email:** SMTP / Mailtrap / Hostinger API via outbox. The production boot guard forbids the logging sender. Deliverability, SPF/DKIM and bounces are **not verified**.
- **Push:** FCM. **Not configured** (F-22).
- **Storage:** MinIO, private bucket, presigned URLs.
- **Face:** CompreFace stack optional; open-source in-process embeddings; MiniFASNet liveness off by default.
- **Payment / SMS:** none.

## 5. Findings
F-17 (beat single point of failure, schedule in `/tmp`), F-22 (push), F-14 (no error tracking for task exceptions beyond logs and metrics), no dead-letter queue (P3).
