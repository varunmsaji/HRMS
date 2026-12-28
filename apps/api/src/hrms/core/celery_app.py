import sys
import time
from collections.abc import Iterable
from typing import Any
from uuid import UUID

import structlog
from celery import Celery
from celery.schedules import crontab
from celery.signals import (
    before_task_publish,
    setup_logging,
    task_failure,
    task_postrun,
    task_prerun,
    task_rejected,
    task_retry,
    task_unknown,
)
from kombu import Queue  # type: ignore[import-untyped]
from sqlalchemy.exc import InterfaceError, OperationalError

from hrms.core.config.settings import get_settings
from hrms.core.observability.logging import configure_logging, get_logger, safe_error, safe_log
from hrms.core.observability.metrics import (
    CELERY_DURATION,
    CELERY_FAILURES,
    CELERY_FINISHED,
    CELERY_LAST_SUCCESS,
    CELERY_PUBLISH_FAILURES,
    CELERY_PUBLISHED,
    CELERY_QUEUE_WAIT,
    CELERY_RETRIES,
    CELERY_STARTED,
    CELERY_UNKNOWN,
    safe_count,
    safe_observe,
)
from hrms.core.observability.trace_context import current_traceparent, start_context
from hrms.core.tenancy.context import current_request_id

_logger = get_logger(__name__)


def create_celery_app() -> Celery:
    settings = get_settings()
    app = Celery(
        "hrms",
        broker=settings.celery_broker,
        backend=settings.celery_backend,
    )
    app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone=settings.app_timezone_default,
        enable_utc=True,
        task_track_started=True,
        task_default_queue="default",
        # PRA-04 — every queue a task routes to must be declared here. A worker started without
        # `-Q` (docker-compose.prod.yml, apps/api/README.md) consumes exactly the queues in
        # `task_queues`; before this list existed it consumed only `default`, so
        # `employee_import.process_batch` (`queue="reports_exports"`) was never picked up and
        # every import batch stayed PENDING. Names match what Celery auto-created before, so
        # messages already waiting in Redis under `reports_exports` are consumed as-is.
        task_queues=(
            Queue("default", routing_key="default"),
            Queue("reports_exports", routing_key="reports_exports"),
        ),
        # docs/architecture/04_Background_Job_Architecture.md §5 — "Leave accrual | Monthly
        # cron | leave.run_monthly_accrual" is the only entry with a real task behind it so
        # far; Outbox sweep/Attendance lock are still unimplemented (planned-only in that doc).
        # LEAVE_DECISION_LOG.md LD-14 adds L5's comp-off sweep: credit runs hourly (comp-off is
        # earned continuously via approved overtime, not on a fixed cycle) while expiry runs
        # daily (a validity window can lapse on any calendar day) — both idempotent, so a missed
        # or repeated run is harmless.
        beat_schedule={
            # Daily, not day-1 only (PRA-07): `leave.accrue_company` acts during the first
            # `leave_accrual_run_window_days` days of a month, and later only to catch up months an
            # outage skipped. Every write is idempotent, so a missed firing is simply repaired.
            "leave-run-monthly-accrual": {
                "task": "leave.run_monthly_accrual",
                "schedule": crontab(minute=0, hour=1),
            },
            "leave-run-comp-off-credit-sweep": {
                "task": "leave.run_comp_off_credit_sweep",
                "schedule": crontab(minute=0),
            },
            "leave-run-comp-off-expiry-sweep": {
                "task": "leave.run_comp_off_expiry_sweep",
                "schedule": crontab(minute=30, hour=1),
            },
            # LD-21 — yearly accrual + carry-forward cap enforcement, gated on each employee's
            # own leave-year-start date (LD-20). Daily since ANNIVERSARY-type companies have a
            # different start date per employee; idempotent, so this costs nothing on the vast
            # majority of days where nothing is due.
            "leave-run-year-end-sweep": {
                "task": "leave.run_year_end_sweep",
                "schedule": crontab(minute=0, hour=2),
            },
            # `DEC-TZ-07`/`CD-4` (SELECTED, execution gate §16.3) — daily, trailing 3 days
            # (`attendance/tasks.py::TRAILING_DAYS`). 09:30 is past the outer edge of a
            # `22:00-06:00` shift's ±2h punch pad (08:00) *and* past the 05:30 UTC-date skew
            # boundary (`TZ-06`/`SR-05`) under this same `timezone` config — see
            # `attendance/tasks.py`'s module docstring before moving this earlier.
            "attendance-run-daily-calculation": {
                "task": "attendance.run_daily_calculation",
                "schedule": crontab(minute=30, hour=9),
            },
            # Invariant C (shift remediation) — recalculates days a shift, assignment, roster,
            # swap or policy change made stale. Each change kicks its own run after commit; this
            # only picks up a request whose kick was lost (the kick is at-most-once).
            "attendance-run-recalc-requests": {
                "task": "attendance.run_recalc_requests",
                "schedule": crontab(minute="*/5"),
            },
            # Decision 5 — ends login access once a future-dated termination's last working
            # day has passed. Hourly rather than once a day: the company-local day boundary
            # differs per company timezone, and the sweep is idempotent so extra runs cost
            # nothing. Each company's "today" comes from its own timezone, never the server's.
            "employee-run-termination-access-sweep": {
                "task": "employee.run_termination_access_sweep",
                "schedule": crontab(minute=15),
            },
            # PAY-006 — after the 09:30 calculation, so reminders reflect today's refresh.
            "attendance-run-incomplete-reminders": {
                "task": "attendance.run_incomplete_reminders",
                "schedule": crontab(minute=0, hour=10),
            },
            # Tells people whose face enrollment closes in the next two days. One reminder per
            # window whatever happens, so a missed or repeated firing is harmless.
            "attendance-run-face-enrollment-reminders": {
                "task": "attendance.run_face_enrollment_reminders",
                "schedule": crontab(minute=15, hour=10),
            },
            # Attendance digests (`attendance/digests.py`) - both no-ops unless
            # ATTENDANCE_DIGESTS_ENABLED. 11:00 is after the 09:30 calculation and the 10:00
            # reminders, so "not checked in" is read after the working day has begun; each run is
            # recorded per business date, so a repeated firing sends nothing twice.
            "attendance-run-manager-daily-digest": {
                "task": "attendance.run_manager_daily_digest",
                "schedule": crontab(minute=0, hour=11, day_of_week="mon-fri"),
            },
            "attendance-run-hr-weekly-digest": {
                "task": "attendance.run_hr_weekly_digest",
                "schedule": crontab(minute=30, hour=10, day_of_week="mon"),
            },
            # Face-record retention. A no-op until retention periods are configured (a privacy/legal
            # decision, none defaulted) and report-only until FACE_CLEANUP_DRY_RUN=false. Idempotent
            # and bounded per run, so a missed or repeated firing is harmless.
            "attendance-run-face-cleanup": {
                "task": "attendance.run_face_cleanup",
                "schedule": crontab(minute=15, hour=3),
            },
            # Deletes location attempts past GEOFENCE_ATTEMPT_RETENTION_DAYS. Idempotent, so a
            # missed or repeated firing is harmless.
            "attendance-run-geofence-retention": {
                "task": "attendance.run_geofence_retention",
                "schedule": crontab(minute=30, hour=3),
            },
            # Post-commit deletion of Face++ FaceSets / review photos queued by face approve,
            # reject and revoke. Idempotent; overlapping or repeated runs are harmless.
            "attendance-run-face-deletions": {
                "task": "attendance.run_face_deletions",
                "schedule": crontab(minute="*/2"),
            },
            # B13 — transactional e-mail outbox safety net: delivers committed messages whose
            # immediate dispatch was lost or failed, retries due ones, takes over from a dead
            # worker. Idempotent (claims are leased), so overlapping runs are harmless.
            "email-outbox-sweep": {
                "task": "email_outbox.sweep",
                "schedule": 60.0,
            },
            # Automation Centre: every 15 minutes, for every company. Each company's enabled rules
            # run only once that company's local time has passed the rule's configured time, and
            # at most once per rule per business date (`modules/automation/engine.py`). Beat has
            # no leader election; a second firing is a no-op by idempotency key and lease.
            "automation-run-due": {
                "task": "automation.run_due",
                "schedule": crontab(minute="*/15"),
            },
            # Drops automation execution history older than the retention period (180 days).
            "automation-run-retention": {
                "task": "automation.run_retention",
                "schedule": crontab(minute=45, hour=3),
            },
            # Mission Phase 7 — proves the whole scheduling path (Beat -> broker -> worker) is
            # alive. `python -m hrms.ops.job_health` alerts when its timestamp goes stale, which
            # is how a stopped Beat or a wedged worker becomes visible (nothing else watches
            # Beat: its container healthcheck is disabled).
            "health-scheduler-heartbeat": {
                "task": "health.scheduler_heartbeat",
                "schedule": 60.0,
            },
        },
    )
    return app


celery_app = create_celery_app()

#: Mission Phase 7 — bounded runtime for every task (LOG-10). A per-company run and the cheap
#: fan-out that dispatches it; same values Leave already used. The soft limit raises
#: `SoftTimeLimitExceeded` inside the task so it can stop cleanly; the hard limit kills it.
COMPANY_TASK_LIMITS: dict[str, Any] = {"soft_time_limit": 1500, "time_limit": 1800}
FANOUT_TASK_LIMITS: dict[str, Any] = {"soft_time_limit": 120, "time_limit": 180}

#: EH-B-04 — options for a task that is safe to run twice with the same result (a full-row
#: recalculation, an outbox that only processes what is still pending, an enforcement sweep that
#: skips what it already did). Only such a task may use them: `acks_late` + `reject_on_worker_lost`
#: make a worker killed mid-run redeliver the task instead of losing it, and the retry covers only
#: connection-level database failures (`OperationalError`, `InterfaceError`) - never a logic error,
#: which would fail identically every time. Same policy Leave already applies to its own tasks.
#: A task with an outward side effect (e-mail, push, creating records) must NOT use this; it is
#: listed with its reason in `hrms.core.task_policy.NO_RETRY_TASKS`, and a test fails for any task
#: that is in neither place.
IDEMPOTENT_TASK_OPTIONS: dict[str, Any] = {
    "acks_late": True,
    "reject_on_worker_lost": True,
    "autoretry_for": (OperationalError, InterfaceError),
    "retry_backoff": 30,
    "retry_backoff_max": 600,
    "retry_jitter": True,
    "max_retries": 3,
}


def dispatch_per_company(task: Any, company_ids: Iterable[UUID], *args: Any) -> int:
    """Queues one per-company task each; one company's enqueue failing (a broker hiccup) is
    logged and does not stop the rest — before this, the attendance and termination fan-outs
    aborted at the first failure, silently skipping every later company (for the termination
    sweep, a security control). Returns how many were queued; a short fan-out is an ERROR."""
    queued = failed = 0
    name = getattr(task, "name", str(task))
    for company_id in company_ids:
        try:
            task.delay(str(company_id), *args)
            queued += 1
        except Exception as exc:  # noqa: BLE001 — isolate one company, see above
            failed += 1
            safe_count(CELERY_PUBLISH_FAILURES, name)
            safe_log(
                _logger.warning,
                "celery_task_dispatch_failed",
                task=name,
                company_id=str(company_id),
                **safe_error(exc),
            )
    if failed:
        safe_log(_logger.error, "celery_fanout_incomplete", task=name, queued=queued, failed=failed)
    return queued


@task_failure.connect  # type: ignore[untyped-decorator]
def _log_unhandled_task_failure(
    sender: Any = None,
    task_id: str | None = None,
    exception: BaseException | None = None,
    traceback: Any = None,
    einfo: Any = None,
    **_kwargs: Any,
) -> None:
    """FINDING-01 — a company-wide backstop so every task's failure leaves a structured,
    server-side trace even if its module defines no `on_failure` of its own (unlike Leave's
    `_LeaveTask`, §`leave/tasks.py`). Celery fires `task_failure` for any task that raises and is
    not retried (including retry exhaustion and `SoftTimeLimitExceeded`/`TimeLimitExceeded`),
    independent of a custom `on_failure`. Compact by design: Celery's own "Task ... raised
    unexpected" record carries the single (redacted) traceback. LOG-08 — no `str(exception)`."""
    request = getattr(sender, "request", None)
    safe_count(
        CELERY_FAILURES,
        getattr(sender, "name", "unknown"),
        safe_error(exception)["error_category"] if exception else "unexpected",
    )
    safe_log(
        _logger.error,
        "celery_task_failed",
        task=getattr(sender, "name", str(sender)),
        task_id=task_id,
        retries=getattr(request, "retries", None),
        **(safe_error(exception) if exception else {"exception_type": "unknown"}),
    )


@task_retry.connect  # type: ignore[untyped-decorator]
def _log_task_retry(
    sender: Any = None, request: Any = None, reason: Any = None, **_kw: Any
) -> None:
    """A scheduled retry (`autoretry_for` or an explicit `self.retry`). WARNING, not ERROR: the
    task may still succeed; exhaustion surfaces as `celery_task_failed`."""
    safe_count(CELERY_RETRIES, getattr(sender, "name", "unknown"))
    safe_log(
        _logger.warning,
        "celery_task_retry",
        task=getattr(sender, "name", str(sender)),
        task_id=getattr(request, "id", None),
        retries=getattr(request, "retries", None),
        # `reason` is Celery's `Retry` wrapper; classify the failure that caused it.
        **(
            safe_error(cause)
            if isinstance(cause := getattr(reason, "exc", None) or reason, BaseException)
            else {}
        ),
    )


@task_unknown.connect  # type: ignore[untyped-decorator]
def _log_task_unknown(name: str | None = None, id: str | None = None, **_kw: Any) -> None:  # noqa: A002 — Celery's signal argument name
    """A message for a task name this worker does not have registered (version skew between the
    API and worker images, or a renamed task). Celery discards such a message. The name is
    attacker/skew-controlled, so it is a log field only, never a metric label."""
    safe_count(CELERY_UNKNOWN, "unknown_task")
    safe_log(_logger.error, "celery_task_unknown", task=name, task_id=id)


@task_rejected.connect  # type: ignore[untyped-decorator]
def _log_task_rejected(message: Any = None, **_kw: Any) -> None:
    """A message the worker could not accept (unknown content type / serializer)."""
    safe_count(CELERY_UNKNOWN, "rejected")
    headers = getattr(message, "headers", None) or {}
    safe_log(
        _logger.error,
        "celery_task_rejected",
        task=headers.get("task") if isinstance(headers, dict) else None,
        task_id=headers.get("id") if isinstance(headers, dict) else None,
    )


#: Message header carrying the API request id into a task it dispatched (LOG-03). Namespaced so
#: it can never collide with one of Celery's own protocol headers.
_REQUEST_ID_HEADER = "hrms_request_id"
#: W3C `traceparent` of the unit of work that dispatched the task (API request or parent task).
_TRACEPARENT_HEADER = "hrms_traceparent"
#: Epoch seconds at publish time, so `hrms.ops.job_health` can report the age of the oldest
#: message still waiting in a queue (Celery's Redis messages carry no timestamp of their own).
ENQUEUED_AT_HEADER = "hrms_enqueued_at"
#: Application-Redis key holding the last time `health.scheduler_heartbeat` ran on a worker
#: (ISO-8601, UTC). Written by that task, read by `hrms.ops.job_health`.
SCHEDULER_HEARTBEAT_KEY = "hrms:health:scheduler_heartbeat"
#: Automation Centre heartbeats in the application Redis. A running Celery process is not proof
#: that automation works, so each stage writes its own key: `automation.run_due` after it has
#: queued the per-company tasks (value `<iso time>|<companies queued>`), and
#: `automation.run_company` after any company's run finished without raising (value `<iso time>`).
#: Read by `hrms.ops.job_health`.
AUTOMATION_TICK_KEY = "hrms:automation:tick"
AUTOMATION_COMPLETION_KEY = "hrms:automation:completion"


@setup_logging.connect  # type: ignore[untyped-decorator]
def _configure_worker_logging(**_kwargs: Any) -> None:
    """LOG-03 — the worker and Beat used to run with structlog unconfigured (console-format
    lines, `LOG_LEVEL` ignored) while Celery configured its own plaintext stdlib handlers.
    Connecting this signal tells Celery not to configure logging itself; instead the same JSON
    contract the API uses is applied, including the stdlib tree, so Celery's own records (task
    received/succeeded, and "Task ... raised unexpected" with its traceback) become JSON lines
    too. That Celery record is the single traceback for a failed task; `celery_task_failed`
    below stays a compact, searchable summary without repeating it. The level comes from
    `LOG_LEVEL` (Settings), the same source the API uses, not the `--loglevel` CLI flag."""
    service = "beat" if "beat" in sys.argv else "worker"
    configure_logging(service, configure_stdlib=True)


@before_task_publish.connect  # type: ignore[untyped-decorator]
def _propagate_request_id(headers: dict[str, Any] | None = None, **_kwargs: Any) -> None:
    """A task enqueued while serving an HTTP request carries that request's (already validated)
    id, so the worker's log lines can be joined to the API's. Beat-scheduled tasks have none."""
    if headers is None:
        return
    task_name = headers.get("task")
    safe_count(CELERY_PUBLISHED, task_name if isinstance(task_name, str) else "unknown")
    headers.setdefault(ENQUEUED_AT_HEADER, round(time.time(), 3))
    traceparent = current_traceparent()
    if traceparent is not None:
        headers.setdefault(_TRACEPARENT_HEADER, traceparent)
    request_id = current_request_id()
    if request_id is not None:
        headers.setdefault(_REQUEST_ID_HEADER, request_id)


#: structlog contextvar tokens and start time per running task id, so `task_postrun` restores
#: exactly the context that existed before the task (relevant when a task runs eagerly inside a
#: request) and can report the run's duration.
_task_log_tokens: dict[str, tuple[Any, float]] = {}
_TASK_STATES = frozenset({"SUCCESS", "FAILURE", "RETRY", "REVOKED", "IGNORED", "REJECTED"})


@task_prerun.connect  # type: ignore[untyped-decorator]
def _bind_task_context(task_id: str | None = None, task: Any = None, **_kwargs: Any) -> None:
    request = getattr(task, "request", None)
    request_id = getattr(request, _REQUEST_ID_HEADER, None)
    # Continues the dispatching request's trace (new span id for this run); a Beat-scheduled task
    # has no inbound header and starts its own trace.
    inbound = getattr(request, _TRACEPARENT_HEADER, None)
    trace = start_context(inbound if isinstance(inbound, str) else None)
    tokens = structlog.contextvars.bind_contextvars(
        task_id=task_id,
        task_name=getattr(task, "name", None),
        trace_id=trace.trace_id,
        span_id=trace.span_id,
        **({"request_id": request_id} if isinstance(request_id, str) else {}),
    )
    name = getattr(task, "name", None) or "unknown"
    safe_count(CELERY_STARTED, name)
    enqueued = getattr(request, ENQUEUED_AT_HEADER, None)
    if isinstance(enqueued, (int, float)):
        safe_observe(CELERY_QUEUE_WAIT, max(0.0, time.time() - float(enqueued)), name)
    if task_id is not None:
        _task_log_tokens[task_id] = (tokens, time.monotonic())


@task_postrun.connect  # type: ignore[untyped-decorator]
def _restore_task_context(
    task_id: str | None = None, task: Any = None, state: str | None = None, **_kwargs: Any
) -> None:
    entry = _task_log_tokens.pop(task_id, None) if task_id is not None else None
    if entry is None:
        return
    tokens, started = entry
    name = getattr(task, "name", None) or "unknown"
    final_state = state if state in _TASK_STATES else "OTHER"
    elapsed = time.monotonic() - started
    safe_count(CELERY_FINISHED, name, final_state)
    safe_observe(CELERY_DURATION, elapsed, name)
    if final_state == "SUCCESS":
        try:
            CELERY_LAST_SUCCESS.labels(name).set(time.time())
        except Exception:  # noqa: BLE001 — metrics never fail a task
            pass
    # One lifecycle line per task run — the task's outcome (SUCCESS / FAILURE / RETRY) and
    # duration, still inside the task's log context so it carries task_id/request_id.
    safe_log(
        _logger.info,
        "celery_task_finished",
        task=getattr(task, "name", None),
        state=state,
        duration_ms=round((time.monotonic() - started) * 1000, 1),
    )
    if tokens:
        structlog.contextvars.reset_contextvars(**tokens)
