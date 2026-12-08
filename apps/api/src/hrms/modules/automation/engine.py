"""The Automation Centre runner.

Safety properties (each has a test in `tests/integration/modules/automation/test_engine.py`):

* **Tenant context.** Every database step runs inside `session_scope(company_id=...)`, which sets
  `app.company_id` for the transaction, as the application role. Nothing here uses a bypass role,
  and every query also names `company_id` explicitly.
* **Two schedulers.** Beat has no leader election, so two copies of `automation.run_due` can fire.
  A rule's sweep for one business date is claimed with a unique idempotency key plus a lease, and
  each subject is claimed with `FOR UPDATE SKIP LOCKED` on its own execution row. Whoever loses
  does nothing.
* **Atomic delivery.** A subject's notification, its action row and its execution status are
  written in one transaction. A crash rolls all three back together, so there is no state where a
  message was sent but not recorded, and nothing to repeat out of order.
* **Retries never repeat finished work.** A retry (the next tick, or a manual one) skips an
  execution that already succeeded, skips an action whose row says it succeeded, and `notify`'s own
  per-recipient dedupe key stops a duplicate notification even if both of those were lost.
* **Dry run writes nothing.** It runs in a read-only transaction and never reaches `notify`.
* **No subject cap, no starvation.** A sweep reads its subjects one page at a time in a stable
  order (`AutomationTemplate.find_subject_page`) and delivers until a time budget is spent. If
  pages remain it ends `PENDING` with `trace.phase = "continuing"`, which the next tick claims
  again; it rescans from the first page and skips what is already finished (one batched lookup per
  page), so there is no stored cursor to go stale. `SUCCEEDED` is written only after the last page.
  An attempt is spent only by a claim that made no progress since the one before it, so a long
  sweep (or a worker that dies after delivering some people) is never marked `DEAD` for working.
* **Notify only.** There is one action, `notify_in_app`. A template's reads run in a read-only
  transaction, so no template can change attendance, leave, payroll or employment data.
"""

import json
import time as _time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.audit.service import AuditService
from hrms.core.db.session import session_scope
from hrms.core.observability.classification import error_category
from hrms.core.observability.logging import get_logger, safe_error, safe_log
from hrms.core.observability.metrics import (
    AUTOMATION_DELIVERY_FAILURES,
    AUTOMATION_EXECUTIONS,
    AUTOMATION_RETRIES,
    AUTOMATION_RULE_ERRORS,
    AUTOMATION_RULE_SKIPS,
    AUTOMATION_RUN_EVENTS,
    AUTOMATION_SWEEP_ERRORS,
    AUTOMATION_SWEEP_SECONDS,
    AUTOMATION_SWEEPS,
    AUTOMATION_SWEEPS_UNFINISHED,
)
from hrms.modules.automation.lookups import TimezoneUnavailableError
from hrms.modules.automation.templates import (
    DRY_RUN_LIMIT,
    PAGE_SIZE,
    SINGLE_PAGE_LIMIT,
    AutomationTemplate,
    DiscoveryLimitExceededError,
    Subject,
    TemplateParams,
    get_template,
)
from hrms.modules.notification.producer import notify

_logger = get_logger(__name__)

MAX_ATTEMPTS = 3
#: How long a claimed sweep is treated as alive. A sweep that outlives it may be taken over by
#: another worker; that is safe because delivery is claimed per subject, not per sweep.
SWEEP_LEASE_SECONDS = 1200
#: A running sweep pushes its lease out at least this often, so a sweep that is alive and making
#: progress is never taken over, however long it runs (the task's own hard limit is 1800 s). A
#: worker that dies stops renewing and its lease lapses `SWEEP_LEASE_SECONDS` after the last
#: renewal, at which point the next tick retakes the sweep.
LEASE_RENEW_SECONDS = 30
#: Time one `run_company` task spends delivering, shared fairly across the company's rules.
#: Provisional and unvalidated (see SCALE_AND_BATCHING_DESIGN.md): below the 1200 s lease, the
#: 1500 s soft and 1800 s hard task limits, and below the 900 s tick, so a run ends before the next.
TASK_BUDGET_SECONDS = 600
#: A new page is not started this close to the end of the budget.
PAGE_MARGIN_SECONDS = 60
#: Scanning pages that need no delivery (everyone there is already finished) may run this long past
#: the delivery budget, so a tail of finished subjects, or an empty last page, is read to its end
#: and the sweep is not left "continuing" with nothing to do. The delivery budget and the date are
#: checked only when there is a real, undelivered subject in front of the run.
SCAN_GRACE_SECONDS = 60
#: How long after a sweep expired unfinished its rule stays under "needs attention".
EXPIRED_ATTENTION_HOURS = 24
FAIL_RULE_DISABLED = "rule_disabled"
#: A preview runs inside an HTTP request, so it reads at most this many pages and this long, and
#: every statement is cut off after `SCAN_STATEMENT_TIMEOUT_MS`. When it stops early its total is a
#: lower bound and is reported as one (`exact = False`, never presented as a total). Provisional.
DRY_RUN_MAX_PAGES = 20
DRY_RUN_MAX_SECONDS = 8.0
#: A manual retry looks one person up the same way, with more room (it is rare and deliberate).
RETRY_MAX_PAGES = 200
RETRY_MAX_SECONDS = 30.0
SCAN_STATEMENT_TIMEOUT_MS = 5_000
#: Optional cap on subjects delivered in one run, to pace push load. `None` = no cap.
MAX_SUBJECTS_PER_RUN: int | None = None
#: `trace.phase` of a sweep that stopped with pages still to scan. It is stored as `PENDING`, which
#: nothing reads as a problem; only a sweep that stays unfinished past its business date is.
PHASE_CONTINUING = "continuing"
FAIL_DISCOVERY_LIMIT = "discovery_limit"
FAIL_EXPIRED = "expired_unfinished"
ACTION_NOTIFY = "notify_in_app"
#: Recorded on a rule's history when the company has no usable time zone, so "today" cannot be
#: decided and the rule cannot run. Never a success.
SKIP_NO_TIMEZONE = "no_valid_company_timezone"
#: Company statuses the scheduler runs (`tasks._list_active_company_ids`).
SCHEDULED_COMPANY_STATUSES = ("TRIAL", "ACTIVE")
#: Other reasons a rule cannot run, each recorded as a visible `SKIPPED` marker on the rule's
#: history (one per rule, reason and day) and listed under "needs attention". The rule stays as it
#: is, except an unsupported template version, which also switches the rule off (see `_check_rule`).
SKIP_UNKNOWN_TEMPLATE = "unknown_template"
SKIP_UNSUPPORTED_VERSION = "unsupported_template_version"
SKIP_INVALID_PARAMS = "invalid_params"
SKIP_INVALID_CONFIGURATION = "invalid_configuration"
#: Every marker reason. Used to list a rule as needing attention and to label the date: only
#: `SKIP_NO_TIMEZONE` is dated with the UTC day it was noticed, because the company's own date is
#: unknowable then; the others carry the company-local business date.
MARKER_REASONS = (
    SKIP_NO_TIMEZONE,
    SKIP_UNKNOWN_TEMPLATE,
    SKIP_UNSUPPORTED_VERSION,
    SKIP_INVALID_PARAMS,
    SKIP_INVALID_CONFIGURATION,
)
RETENTION_DAYS = 180
_MAX_KEY_LENGTH = 190


class AutomationError(Exception):
    """Base for errors the API maps to a response."""


class ExecutionNotFoundError(AutomationError):
    pass


class NotRetryableError(AutomationError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class TemplateUnavailableError(AutomationError):
    """The template code is not registered in this build."""


@dataclass(frozen=True)
class RuleSnapshot:
    id: UUID
    template_code: str
    #: `None` when the stored value is not a JSON object (a malformed configuration).
    params: dict[str, Any] | None
    #: The template version the rule was last saved or enabled under.
    template_version: int


@dataclass
class RunSummary:
    company_id: UUID
    skipped: str | None = None
    rules_considered: int = 0
    rules_run: int = 0
    outcomes: dict[str, int] = field(default_factory=dict)

    def count(self, outcome: str, n: int = 1) -> None:
        self.outcomes[outcome] = self.outcomes.get(outcome, 0) + n


@dataclass(frozen=True)
class DryRunItem:
    subject_type: str
    subject_id: UUID
    period: str
    recipient_count: int
    title: str
    body: str


@dataclass(frozen=True)
class DryRunResult:
    business_date: date
    #: People found. A lower bound when `exact` is false.
    total: int
    truncated: bool
    items: list[DryRunItem]
    #: `False` when the preview stopped before reading everyone: `total` is then "at least".
    exact: bool = True
    #: Why it stopped early: `pages`, `time` or `timeout`; `None` when it read everyone.
    stopped_because: str | None = None
    pages: int = 0


def _key(rule_id: UUID, kind: str, ident: object, period: str) -> str:
    """The identity of one unit of work: this rule, this kind of thing, this period.

    **The template version is deliberately not part of it.** A key that changed with the version
    would let a version bump re-send everything already sent for the same business date. The
    version is kept as metadata on the execution (`trace.template_version`) and gated separately:
    a rule saved under another version than the code supports does not run until an administrator
    turns it on again (`_check_rule`); see `IDEMPOTENCY_AND_VERSIONING.md` in the audit docs."""
    key = f"{rule_id}:{kind}:{ident}:{period}"
    if len(key) > _MAX_KEY_LENGTH:
        raise ValueError("idempotency key too long")
    return key


def sweep_key(rule_id: UUID, business_date: date) -> str:
    return _key(rule_id, "RULE", "-", business_date.isoformat())


def subject_key(rule_id: UUID, subject: Subject) -> str:
    return _key(rule_id, subject.subject_type, subject.subject_id, subject.period)


def _template_label(code: str) -> str:
    """A metric label for a stored template code: the code when this build registers it, otherwise
    `unknown`. The stored value is data, so it never becomes a label as it is."""
    return code if get_template(code) is not None else "unknown"


async def _mark_continuing(rule_id: UUID, template: str) -> None:
    """Leave (or refresh) this rule's continuing-sweep marker; never raises (see `heartbeat`)."""
    from hrms.modules.automation import heartbeat

    await heartbeat.arecord_continuing(rule_id, template)


async def _unmark_continuing(rule_id: UUID) -> None:
    from hrms.modules.automation import heartbeat

    await heartbeat.aclear_continuing(rule_id)


async def _read_only(session: AsyncSession) -> None:
    """Makes the rest of this transaction read only, enforced by Postgres."""
    await session.execute(text("SET LOCAL transaction_read_only = on"))


async def _company_zone(session: AsyncSession, company_id: UUID) -> ZoneInfo | None:
    raw = (
        await session.execute(
            text("SELECT timezone FROM company WHERE id = :cid"), {"cid": company_id}
        )
    ).scalar_one_or_none()
    if not raw or not isinstance(raw, str):
        return None
    try:
        return ZoneInfo(raw)
    except Exception:  # noqa: BLE001 - an unresolvable zone means "skip", never "use UTC"
        return None


def _due(local_now: datetime, local_time: str) -> bool:
    hh, mm = local_time.split(":")
    return local_now.time() >= time(int(hh), int(mm))


def _parse_params(template: AutomationTemplate, raw: dict[str, Any]) -> TemplateParams | None:
    try:
        return template.params_model.model_validate(raw)
    except ValidationError:
        return None


# ------------------------------------------------------------------------------------ run loop


async def run_company(
    company_id: UUID, *, now: datetime | None = None, budget_seconds: float | None = None
) -> RunSummary:
    """One scheduler tick for one company: runs every enabled rule that is due.

    `budget_seconds` is the whole task's delivery time, shared by the rules: each gets the time
    left divided by the rules still to run, so one large rule cannot starve the others and time a
    rule does not use passes to the next."""
    now = now or datetime.now(UTC)
    t0 = _time.monotonic()
    deadline = t0 + (TASK_BUDGET_SECONDS if budget_seconds is None else budget_seconds)
    summary = RunSummary(company_id)
    async with session_scope(company_id=str(company_id)) as session:
        await _read_only(session)
        zone = await _company_zone(session, company_id)
        rows = (
            await session.execute(
                text(
                    "SELECT id, template_code, template_version, params FROM automation_rule "
                    "WHERE company_id = :cid AND enabled ORDER BY created_at, id"
                ),
                {"cid": company_id},
            )
        ).all()
    rules = [
        RuleSnapshot(
            r.id,
            r.template_code,
            dict(r.params) if isinstance(r.params, dict) else None,
            int(r.template_version),
        )
        for r in rows
    ]
    summary.rules_considered = len(rules)
    # Whether or not any rule is enabled: a sweep left unfinished by a rule that was switched
    # off (or by a company that had nothing enabled since) must not look "in progress" for ever.
    # Without a usable time zone no sweep can be carried on, so every continuing one ends now (its
    # marker would otherwise read as a stalled check until it expired by itself).
    await _expire_unfinished(
        company_id, None if zone is None else now.astimezone(zone).date(), summary
    )
    if not rules:
        return summary
    if zone is None:
        summary.skipped = SKIP_NO_TIMEZONE
        await _record_timezone_skips(company_id, rules, now, summary)
        return summary
    local_now = now.astimezone(zone)

    def clock() -> datetime:
        """The company-local time now, moving with the run (so a test's fixed `now` still works)."""
        return local_now + timedelta(seconds=_time.monotonic() - t0)

    for index, rule in enumerate(rules):
        share = max(0.0, deadline - _time.monotonic()) / (len(rules) - index)
        try:
            await _run_rule(company_id, rule, local_now, summary, _time.monotonic() + share, clock)
        except Exception as exc:  # noqa: BLE001 - one rule never stops the others
            summary.count("rule_error")
            AUTOMATION_RULE_ERRORS.labels(
                _template_label(rule.template_code), error_category(exc)
            ).inc()
            safe_log(
                _logger.error,
                "automation.rule_failed",
                company_id=str(company_id),
                rule_id=str(rule.id),
                **safe_error(exc),
            )
    return summary


async def close_continuing_sweeps(
    session: AsyncSession, company_id: UUID, rule_id: UUID, template_code: str
) -> int:
    """A rule was switched off: its unfinished (continuing) sweep for today is closed as `PARTIAL`
    with `rule_disabled`, so History says what happened instead of "in progress" until tomorrow.
    Switching the rule on again the same day lets that sweep be claimed and carry on."""
    closed = await session.execute(
        text(
            "UPDATE automation_execution SET status = 'PARTIAL', failure_code = :why, "
            "finished_at = now(), locked_until = NULL, lease_token = NULL, updated_at = now() "
            "WHERE company_id = :cid AND rule_id = :rid AND subject_type = 'RULE' "
            "AND status = 'PENDING' AND trace ->> 'phase' = :phase"
        ),
        {"cid": company_id, "rid": rule_id, "why": FAIL_RULE_DISABLED, "phase": PHASE_CONTINUING},
    )
    count = int(closed.rowcount or 0)  # type: ignore[attr-defined]
    if count:
        AUTOMATION_SWEEPS_UNFINISHED.labels(
            _template_label(template_code), FAIL_RULE_DISABLED
        ).inc()
        await _unmark_continuing(rule_id)
    return count


async def _expire_unfinished(company_id: UUID, today: date | None, summary: RunSummary) -> None:
    """Ends, as visibly unfinished, a continuing sweep whose business date has passed.

    A sweep is only ever claimed for the company's current date, so one left `PENDING` from an
    earlier day would otherwise sit there looking healthy for ever. It becomes `PARTIAL` with
    `expired_unfinished`: that is listed under needs attention and counted as unhealthy.

    `today=None` is for a company that cannot carry a sweep on at all (no usable time zone, or one
    the scheduler no longer runs): the current date cannot be decided or will never come, so every
    continuing sweep of the company ends now instead of waiting for a day that is never calculated.
    Same terminal state and reason as above; a company put right the same day can still reclaim
    it."""
    date_filter = "" if today is None else "AND e.business_date < :today "
    params: dict[str, Any] = {"cid": company_id, "why": FAIL_EXPIRED, "phase": PHASE_CONTINUING}
    if today is not None:
        params["today"] = today
    async with session_scope(company_id=str(company_id)) as session:
        expired = (
            await session.execute(
                text(
                    "UPDATE automation_execution e SET status = 'PARTIAL', failure_code = :why, "
                    "finished_at = now(), locked_until = NULL, lease_token = NULL, "
                    "updated_at = now() FROM automation_rule r "
                    "WHERE e.company_id = :cid AND r.id = e.rule_id "
                    "AND r.company_id = e.company_id "
                    "AND e.subject_type = 'RULE' AND e.status = 'PENDING' "
                    "AND e.trace ->> 'phase' = :phase " + date_filter + "RETURNING e.rule_id, "
                    "r.template_code"
                ),
                params,
            )
        ).all()
    for row in expired:
        label = _template_label(row.template_code)  # a stored code is data, never a label as it is
        summary.count("sweep_expired_unfinished")
        AUTOMATION_SWEEPS.labels(label, "PARTIAL").inc()
        AUTOMATION_SWEEPS_UNFINISHED.labels(label, FAIL_EXPIRED).inc()
        await _unmark_continuing(row.rule_id)
        safe_log(
            _logger.warning,
            "automation.sweep_unhealthy",
            company_id=str(company_id),
            rule_id=str(row.rule_id),
            template=row.template_code,
            status="PARTIAL",
            failure=FAIL_EXPIRED,
        )


async def _record_marker(
    session: AsyncSession,
    *,
    company_id: UUID,
    rule_id: UUID,
    reason: str,
    day: date,
    summary: RunSummary,
) -> bool:
    """Writes the visible "this rule could not run" marker: a `SKIPPED` sweep carrying the reason.

    One row per rule, reason and day, however many 15-minute ticks find the same problem, so
    neither the history nor the log fills up. Its key kind (`SKIP-<reason>`) can never equal a real
    sweep's key, so correcting the problem lets the rule run normally for the same business date.
    It is never a success, sends nothing, and the rule is listed as needing attention."""
    inserted = (
        await session.execute(
            text(
                "INSERT INTO automation_execution (id, company_id, rule_id, idempotency_key, "
                "subject_type, subject_id, business_date, status, skip_reason, started_at, "
                "finished_at) VALUES (:id, :cid, :rid, :key, 'RULE', NULL, :bd, 'SKIPPED', "
                ":why, now(), now()) ON CONFLICT (company_id, idempotency_key) DO NOTHING"
            ),
            {
                "id": uuid4(),
                "cid": company_id,
                "rid": rule_id,
                "key": _key(rule_id, f"SKIP-{reason}", "-", day.isoformat()),
                "bd": day,
                "why": reason,
            },
        )
    ).rowcount  # type: ignore[attr-defined]
    if inserted:
        AUTOMATION_RULE_SKIPS.labels(reason).inc()
        summary.count("rule_skip_recorded")
        safe_log(
            _logger.warning,
            "automation.rule_skipped",
            company_id=str(company_id),
            rule_id=str(rule_id),
            reason=reason,
        )
    return bool(inserted)


async def _record_timezone_skips(
    company_id: UUID, rules: list[RuleSnapshot], now: datetime, summary: RunSummary
) -> None:
    """Makes "this company's rules cannot run" visible on each enabled rule's history.

    The business date is undecidable without a time zone, and UTC is never substituted for it. The
    marker is therefore dated with the UTC calendar day on which it was noticed (approved, and
    flagged to the screen as `date_is_utc_detection`); nothing about a rule's business dates is
    changed, and once the zone is fixed the rule runs normally."""
    day = now.astimezone(UTC).date()
    async with session_scope(company_id=str(company_id)) as session:
        for rule in rules:
            await _record_marker(
                session,
                company_id=company_id,
                rule_id=rule.id,
                reason=SKIP_NO_TIMEZONE,
                day=day,
                summary=summary,
            )


def _check_rule(rule: RuleSnapshot) -> tuple[str | None, AutomationTemplate | None, Any]:
    """Whether a stored rule can be run by this build: `(reason, template, params)`.

    `reason` is `None` for a runnable rule. Checked in this order: the template exists; the rule
    was saved under the version this build supports; the stored configuration is a JSON object;
    it validates against the template's parameters."""
    template = get_template(rule.template_code)
    if template is None:
        return SKIP_UNKNOWN_TEMPLATE, None, None
    if rule.template_version != template.version:
        return SKIP_UNSUPPORTED_VERSION, template, None
    if rule.params is None:
        return SKIP_INVALID_CONFIGURATION, template, None
    params = _parse_params(template, rule.params)
    if params is None:
        return SKIP_INVALID_PARAMS, template, None
    return None, template, params


async def _switch_off_outdated_rule(
    session: AsyncSession, company_id: UUID, rule: RuleSnapshot, supported: int
) -> None:
    """A rule saved under another template version is switched off and the change is audited.

    An administrator must turn it on again, which re-validates its settings against the current
    template and re-stamps the version. Idempotent: only the tick that actually flips it writes
    the audit row, and only an enabled rule is touched."""
    flipped = (
        await session.execute(
            text(
                "UPDATE automation_rule SET enabled = false, version = version + 1, "
                "updated_at = now() WHERE id = :id AND company_id = :cid AND enabled "
                "AND template_version = :stored RETURNING id"
            ),
            {"id": rule.id, "cid": company_id, "stored": rule.template_version},
        )
    ).first()
    if flipped is None:
        return
    # Same as an administrator's switch-off: today's continuing sweep is closed as `PARTIAL` /
    # `rule_disabled` and its marker cleared, so it cannot read as a stalled check afterwards.
    await close_continuing_sweeps(session, company_id, rule.id, rule.template_code)
    await AuditService().record(
        session,
        company_id=company_id,
        actor_user_id=None,
        action="AUTOMATION_RULE_DISABLED_TEMPLATE_VERSION",
        entity_type="automation_rule",
        entity_id=rule.id,
        before={"enabled": True, "template_version": rule.template_version},
        after={
            "enabled": False,
            "template_code": rule.template_code,
            "template_version": rule.template_version,
            "supported_template_version": supported,
        },
    )


async def _finished_keys(session: AsyncSession, company_id: UUID, keys: list[str]) -> set[str]:
    """Which of these subjects are already finished for good (`SUCCEEDED`, `SKIPPED`, `DEAD`).
    One query for a page, on the unique `(company_id, idempotency_key)` index."""
    if not keys:
        return set()
    rows = await session.execute(
        text(
            "SELECT idempotency_key FROM automation_execution WHERE company_id = :cid "
            "AND idempotency_key = ANY(:keys) AND status IN ('SUCCEEDED', 'SKIPPED', 'DEAD')"
        ),
        {"cid": company_id, "keys": keys},
    )
    return set(rows.scalars())


async def _run_rule(
    company_id: UUID,
    rule: RuleSnapshot,
    local_now: datetime,
    summary: RunSummary,
    deadline: float,
    clock: Callable[[], datetime],
) -> None:
    reason, template, params = _check_rule(rule)
    if reason is not None:
        # Counted under the reason's own name, kept for the run summary; and made visible.
        summary.count(reason)
        async with session_scope(company_id=str(company_id)) as session:
            await _record_marker(
                session,
                company_id=company_id,
                rule_id=rule.id,
                reason=reason,
                day=local_now.date(),
                summary=summary,
            )
            if reason == SKIP_UNSUPPORTED_VERSION and template is not None:
                await _switch_off_outdated_rule(session, company_id, rule, template.version)
        return
    assert template is not None and params is not None
    if not _due(local_now, params.local_time):
        summary.count("not_due")
        return
    business_date = local_now.date()
    if _time.monotonic() >= deadline - PAGE_MARGIN_SECONDS:
        # No time left this run. Nothing is claimed, so no attempt is spent.
        summary.count("deferred_no_budget")
        AUTOMATION_RUN_EVENTS.labels(template.code, "deferred_no_budget").inc()
        return
    token = await _claim_sweep(company_id, rule.id, business_date, template.version, template.code)
    if token is None:
        summary.count("sweep_not_claimed")
        return
    started = _time.monotonic()
    summary.rules_run += 1
    counts: dict[str, int] = {}
    failure: str | None = None
    scanned = pages = delivered_this_run = 0
    stopped: str | None = None
    try:
        cursor: str | None = None
        renewed = _time.monotonic() - LEASE_RENEW_SECONDS  # renew at once, before the first page
        while True:
            if pages and _time.monotonic() >= deadline + SCAN_GRACE_SECONDS:
                stopped = "budget"  # even finished pages have been scanned for too long
                break
            if _time.monotonic() - renewed >= LEASE_RENEW_SECONDS:
                if not await _renew_lease(company_id, rule.id, token):
                    _lease_lost(company_id, rule.id, template.code, summary)
                    return
                renewed = _time.monotonic()
            async with session_scope(company_id=str(company_id)) as session:
                await _read_only(session)
                page = await template.find_subject_page(
                    session, company_id, params, business_date, cursor, PAGE_SIZE
                )
                keys = [subject_key(rule.id, s) for s in page.subjects]
                finished = await _finished_keys(session, company_id, keys)
            pages += 1
            if not template.paged and len(page.subjects) > SINGLE_PAGE_LIMIT:
                raise DiscoveryLimitExceededError  # noqa: TRY301 - handled just below
            scanned += len(page.subjects)
            for subject, key in zip(page.subjects, keys, strict=True):
                if key in finished:
                    counts["done"] = counts.get("done", 0) + 1
                    summary.count("done")
                    continue
                if _time.monotonic() >= deadline:
                    stopped = "budget"
                    break
                if clock().date() != business_date:
                    # The company's day rolled over mid-run: date-based keys must not mix two days.
                    stopped = "date"
                    break
                if MAX_SUBJECTS_PER_RUN is not None and delivered_this_run >= MAX_SUBJECTS_PER_RUN:
                    stopped = "cap"
                    break
                if _time.monotonic() - renewed >= LEASE_RENEW_SECONDS:
                    if not await _renew_lease(company_id, rule.id, token):
                        # Another worker owns the sweep now (this one stalled past its lease).
                        # Stop at once: each person is claimed per subject, so nothing already
                        # done is repeated.
                        _lease_lost(company_id, rule.id, template.code, summary)
                        return
                    renewed = _time.monotonic()
                outcome = await deliver_subject(
                    company_id, rule.id, template, params, subject, business_date
                )
                delivered_this_run += 1
                counts[outcome] = counts.get(outcome, 0) + 1
                summary.count(outcome)
            if stopped is not None:
                break
            if page.next_cursor is None:
                break
            cursor = page.next_cursor
    except DiscoveryLimitExceededError:
        failure = FAIL_DISCOVERY_LIMIT
        AUTOMATION_SWEEP_ERRORS.labels(template.code, FAIL_DISCOVERY_LIMIT).inc()
        safe_log(
            _logger.error,
            "automation.discovery_limit",
            company_id=str(company_id),
            rule_id=str(rule.id),
            template=template.code,
            limit=SINGLE_PAGE_LIMIT,
        )
    except Exception as exc:  # noqa: BLE001 - recorded on the sweep, retried next tick
        failure = "discovery_or_delivery_error"
        AUTOMATION_SWEEP_ERRORS.labels(template.code, error_category(exc)).inc()
        safe_log(
            _logger.error,
            "automation.sweep_error",
            company_id=str(company_id),
            rule_id=str(rule.id),
            **safe_error(exc),
        )
    if failure == FAIL_DISCOVERY_LIMIT:
        status = "DEAD"  # deterministic: another attempt would find the same thing
    elif failure is not None:
        status = "FAILED"
    elif stopped is not None:
        status = "PENDING"  # more pages to scan: continues on the next tick, not a failure
    elif counts.get("failed", 0) or counts.get("busy", 0):
        status = "PARTIAL"
    else:
        status = "SUCCEEDED"
    # `complete`: this run read the last page. Only such a sweep may ever become SUCCEEDED, here or
    # through `_close_sweep_if_clear`; a sweep that stopped early (budget, date, error, limit) is
    # never complete, and `discovered` (how many subjects there were) is known only then.
    complete = status in ("SUCCEEDED", "PARTIAL")
    trace: dict[str, Any] = {
        "subjects": scanned,
        "pages": pages,
        **counts,
        "template_version": template.version,
        "complete": complete,
    }
    if complete:
        trace["discovered"] = scanned
    if status == "PENDING":
        trace["phase"] = PHASE_CONTINUING
        trace["stopped"] = stopped
    await _finish_sweep(company_id, rule.id, token, status, failure, trace, business_date)
    if status == "PENDING":
        await _mark_continuing(rule.id, template.code)  # still moving: when it last did, and since
    else:
        await _unmark_continuing(rule.id)
    AUTOMATION_SWEEPS.labels(
        _template_label(template.code), "CONTINUING" if status == "PENDING" else status
    ).inc()
    AUTOMATION_SWEEP_SECONDS.labels(template.code).observe(_time.monotonic() - started)
    if status in ("FAILED", "PARTIAL", "DEAD"):
        # One line the host monitor and the on-call can find. Company-safe fields only: ids and
        # counts, never an employee, a name or notification text.
        safe_log(
            _logger.error if status in ("FAILED", "DEAD") else _logger.warning,
            "automation.sweep_unhealthy",
            company_id=str(company_id),
            rule_id=str(rule.id),
            template=template.code,
            status=status,
            failure=failure,
            subjects=scanned,
            failed=counts.get("failed", 0),
            busy=counts.get("busy", 0),
        )


def _lease_lost(company_id: UUID, rule_id: UUID, template: str, summary: RunSummary) -> None:
    summary.count("sweep_lease_lost")
    AUTOMATION_RUN_EVENTS.labels(template, "lease_lost").inc()
    safe_log(
        _logger.warning,
        "automation.sweep_lease_lost",
        company_id=str(company_id),
        rule_id=str(rule_id),
    )


async def _ensure_execution(
    session: AsyncSession,
    *,
    company_id: UUID,
    rule_id: UUID,
    key: str,
    subject_type: str,
    subject_id: UUID | None,
    business_date: date,
    template_version: int,
) -> None:
    """Creates the execution if it does not exist. The template version in force is recorded in
    `trace` when the row is first made and never changed, so a historical row stays interpretable
    after the template moves on."""
    await session.execute(
        text(
            "INSERT INTO automation_execution "
            "(id, company_id, rule_id, idempotency_key, subject_type, subject_id, "
            " business_date, status, trace) "
            "VALUES (:id, :cid, :rid, :key, :st, :sid, :bd, 'PENDING', "
            "jsonb_build_object('template_version', CAST(:tv AS integer))) "
            "ON CONFLICT (company_id, idempotency_key) DO NOTHING"
        ),
        {
            "id": uuid4(),
            "cid": company_id,
            "rid": rule_id,
            "key": key,
            "st": subject_type,
            "sid": subject_id,
            "bd": business_date,
            "tv": template_version,
        },
    )


async def _finished_count(
    session: AsyncSession, company_id: UUID, rule_id: UUID, business_date: date
) -> int:
    """How many of this rule's subjects are finished well for `business_date`: the authoritative
    measure of progress, read from rows each delivery has already committed."""
    return int(
        (
            await session.execute(
                text(
                    "SELECT count(*) FROM automation_execution WHERE company_id = :cid "
                    "AND rule_id = :rid AND business_date = :bd AND subject_type <> 'RULE' "
                    "AND status IN ('SUCCEEDED', 'SKIPPED')"
                ),
                {"cid": company_id, "rid": rule_id, "bd": business_date},
            )
        ).scalar_one()
    )


async def _claim_sweep(
    company_id: UUID,
    rule_id: UUID,
    business_date: date,
    template_version: int,
    template_code: str,
) -> str | None:
    """Returns a lease token when this worker now owns the rule's sweep for `business_date`.

    `attempt` counts *consecutive claims that made no progress*. A claim is productive when more
    subjects are finished now than when the previous claim began (`trace.done_at_last_claim`); that
    is read from committed rows, so it holds even when the previous worker died mid-run without
    writing anything. A productive claim restarts the count at 1; an unproductive one adds 1; and a
    sweep that has used `MAX_ATTEMPTS` unproductive claims is `DEAD`. `trace.claims` keeps the
    total."""
    key = sweep_key(rule_id, business_date)
    token = uuid4().hex
    async with session_scope(company_id=str(company_id)) as session:
        await _ensure_execution(
            session,
            company_id=company_id,
            rule_id=rule_id,
            key=key,
            subject_type="RULE",
            subject_id=None,
            business_date=business_date,
            template_version=template_version,
        )
        done = await _finished_count(session, company_id, rule_id, business_date)
        # A claim is a RETRY when the previous run failed, was partial, or was abandoned (its lease
        # lapsed with the run unfinished). Taking up a healthy continuing check is not a retry.
        before = (
            await session.execute(
                text(
                    "SELECT status FROM automation_execution "
                    "WHERE company_id = :cid AND idempotency_key = :key"
                ),
                {"cid": company_id, "key": key},
            )
        ).first()
        is_retry = before is not None and before.status in ("FAILED", "PARTIAL", "RUNNING")
        # Only a recorded baseline can make a claim productive: a row without one (made before this
        # bookkeeping existed) keeps the plain "every claim spends an attempt" behaviour.
        productive = (
            "((trace -> 'done_at_last_claim') IS NOT NULL "
            "AND CAST(:done AS integer) > (trace ->> 'done_at_last_claim')::integer)"
        )
        claimable = (
            "AND (status IN ('PENDING', 'FAILED', 'PARTIAL') "
            "     OR (status = 'RUNNING' AND locked_until < now())) "
        )
        # A sweep that has used all its unproductive attempts is finished for good.
        dead = await session.execute(
            text(
                "UPDATE automation_execution SET status = 'DEAD', finished_at = now(), "
                "locked_until = NULL, lease_token = NULL, updated_at = now() "
                "WHERE company_id = :cid AND idempotency_key = :key AND attempt >= :max "
                f"AND NOT ({productive}) " + claimable
            ),
            {"cid": company_id, "key": key, "max": MAX_ATTEMPTS, "done": done},
        )
        if dead.rowcount:  # type: ignore[attr-defined]
            # Counted once, on the transition: the row is DEAD afterwards and cannot match again.
            AUTOMATION_SWEEPS.labels(_template_label(template_code), "DEAD").inc()
            safe_log(
                _logger.error,
                "automation.sweep_unhealthy",
                company_id=str(company_id),
                rule_id=str(rule_id),
                template=template_code,
                status="DEAD",
            )
        claimed = (
            await session.execute(
                text(
                    "UPDATE automation_execution SET status = 'RUNNING', "
                    f"attempt = CASE WHEN {productive} THEN 1 ELSE attempt + 1 END, "
                    "lease_token = :tok, locked_until = now() + make_interval(secs => :lease), "
                    "started_at = COALESCE(started_at, now()), finished_at = NULL, "
                    "trace = jsonb_set(jsonb_set(trace - 'phase' - 'stopped', "
                    "'{done_at_last_claim}', "
                    "to_jsonb(CAST(:done AS integer)), true), '{claims}', "
                    "to_jsonb(COALESCE((trace ->> 'claims')::integer, 0) + 1), true), "
                    "updated_at = now() "
                    "WHERE company_id = :cid AND idempotency_key = :key "
                    f"AND (attempt < :max OR {productive}) " + claimable + "RETURNING id"
                ),
                {
                    "tok": token,
                    "lease": SWEEP_LEASE_SECONDS,
                    "cid": company_id,
                    "key": key,
                    "max": MAX_ATTEMPTS,
                    "done": done,
                },
            )
        ).first()
    if claimed is not None and is_retry:
        AUTOMATION_RETRIES.labels(_template_label(template_code), "sweep_reclaim").inc()
    return token if claimed is not None else None


async def _renew_lease(company_id: UUID, rule_id: UUID, token: str) -> bool:
    """Extends this worker's lease on the rule's sweep. `False` when the lease is no longer ours."""
    async with session_scope(company_id=str(company_id)) as session:
        renewed = await session.execute(
            text(
                "UPDATE automation_execution SET locked_until = now() + make_interval(secs => :s), "
                "updated_at = now() WHERE company_id = :cid AND rule_id = :rid "
                "AND lease_token = :tok AND subject_type = 'RULE' AND status = 'RUNNING'"
            ),
            {"s": SWEEP_LEASE_SECONDS, "cid": company_id, "rid": rule_id, "tok": token},
        )
        return bool(renewed.rowcount)  # type: ignore[attr-defined]


async def _finish_sweep(
    company_id: UUID,
    rule_id: UUID,
    token: str,
    status: str,
    failure: str | None,
    trace: dict[str, Any],
    business_date: date,
) -> None:
    """Records how the run ended. `PENDING` (a continuing sweep) is left unfinished and claimable;
    every other status is final for this claim. The claim's own bookkeeping (`claims`,
    `done_at_last_claim`) is kept; this run's figures replace the previous run's."""
    async with session_scope(company_id=str(company_id)) as session:
        done = await _finished_count(session, company_id, rule_id, business_date)
        result = await session.execute(
            text(
                "UPDATE automation_execution SET status = CAST(:st AS varchar), "
                "failure_code = :fc, "
                "trace = jsonb_build_object('claims', trace -> 'claims', 'done_at_last_claim', "
                "trace -> 'done_at_last_claim') || CAST(:trace AS jsonb), "
                "finished_at = CASE WHEN CAST(:st AS varchar) = 'PENDING' "
                "THEN NULL ELSE now() END, "
                "locked_until = NULL, lease_token = NULL, updated_at = now() "
                "WHERE company_id = :cid AND rule_id = :rid AND lease_token = :tok "
                "AND subject_type = 'RULE'"
            ),
            {
                "st": status,
                "fc": failure,
                "trace": json.dumps({**trace, "finished": done}),
                "cid": company_id,
                "rid": rule_id,
                "tok": token,
            },
        )
        if result.rowcount == 0:  # type: ignore[attr-defined]
            safe_log(_logger.warning, "automation.sweep_lease_lost", rule_id=str(rule_id))


# ------------------------------------------------------------------------------- subject delivery


async def _active_members(
    session: AsyncSession, company_id: UUID, user_ids: tuple[UUID, ...]
) -> list[UUID]:
    if not user_ids:
        return []
    found = (
        await session.execute(
            text(
                'SELECT uc.user_id FROM user_company uc JOIN "user" u ON u.id = uc.user_id '
                "WHERE uc.company_id = :cid AND uc.user_id = ANY(:ids) "
                "AND uc.status = 'ACTIVE' AND u.status = 'ACTIVE' AND u.deleted_at IS NULL"
            ),
            {"cid": company_id, "ids": list(user_ids)},
        )
    ).scalars()
    wanted = set(found)
    return [u for u in dict.fromkeys(user_ids) if u in wanted]


async def deliver_subject(
    company_id: UUID,
    rule_id: UUID,
    template: AutomationTemplate,
    params: TemplateParams,
    subject: Subject,
    business_date: date,
) -> str:
    """Acts on one subject. Returns `succeeded`, `skipped`, `failed`, `dead`, `done` (already
    finished earlier) or `busy` (another worker holds it)."""
    key = subject_key(rule_id, subject)
    try:
        outcome = await _deliver_once(
            company_id, rule_id, template, params, subject, business_date, key
        )
    except Exception as exc:  # noqa: BLE001 - recorded, retried on a later tick
        safe_log(
            _logger.error,
            "automation.delivery_error",
            company_id=str(company_id),
            rule_id=str(rule_id),
            **safe_error(exc),
        )
        AUTOMATION_DELIVERY_FAILURES.labels(template.code, "delivery_error").inc()
        outcome = await _record_failure(
            company_id, rule_id, subject, business_date, key, "delivery_error", template.version
        )
    AUTOMATION_EXECUTIONS.labels(template.code, outcome).inc()
    return outcome


async def _deliver_once(
    company_id: UUID,
    rule_id: UUID,
    template: AutomationTemplate,
    params: TemplateParams,
    subject: Subject,
    business_date: date,
    key: str,
) -> str:
    async with session_scope(company_id=str(company_id)) as session:
        await _ensure_execution(
            session,
            company_id=company_id,
            rule_id=rule_id,
            key=key,
            subject_type=subject.subject_type,
            subject_id=subject.subject_id,
            business_date=business_date,
            template_version=template.version,
        )
        row = (
            await session.execute(
                text(
                    "SELECT id, status, attempt FROM automation_execution "
                    "WHERE company_id = :cid AND idempotency_key = :key "
                    "FOR UPDATE SKIP LOCKED"
                ),
                {"cid": company_id, "key": key},
            )
        ).first()
        if row is None:
            return "busy"
        if row.status in ("SUCCEEDED", "SKIPPED", "DEAD"):
            return "done"
        if row.attempt >= MAX_ATTEMPTS:
            await _set_status(session, company_id, row.id, "DEAD", failure="attempts_exhausted")
            return "dead"
        attempt = row.attempt + 1
        if row.attempt > 0:
            AUTOMATION_RETRIES.labels(template.code, "person_attempt").inc()
        recipients = await _active_members(session, company_id, subject.recipient_user_ids)
        if not recipients:
            await _set_status(
                session, company_id, row.id, "SKIPPED", attempt=attempt, skip="no_recipient"
            )
            return "skipped"
        await session.execute(
            text(
                "INSERT INTO automation_action_execution "
                "(id, company_id, execution_id, action_code) "
                "VALUES (:id, :cid, :eid, :code) "
                "ON CONFLICT (execution_id, action_code) DO NOTHING"
            ),
            {"id": uuid4(), "cid": company_id, "eid": row.id, "code": ACTION_NOTIFY},
        )
        action_row = (
            await session.execute(
                text(
                    "SELECT id, status FROM automation_action_execution "
                    "WHERE execution_id = :eid AND action_code = :code FOR UPDATE"
                ),
                {"eid": row.id, "code": ACTION_NOTIFY},
            )
        ).one()
        if action_row.status == "SUCCEEDED":
            # The message was already delivered; only the execution's own status was missing.
            await _set_status(session, company_id, row.id, "SUCCEEDED", attempt=attempt)
            return "succeeded"
        message = template.build_message(subject, params)
        dedupe = f"AUTO:{key}"
        await notify(
            session,
            company_id=company_id,
            recipients=recipients,
            type=template.notification_type,
            title=message.title,
            body=message.body,
            dedupe_key=dedupe,
            entity_type=message.entity_type,
            entity_id=message.entity_id,
            action_url=message.action_url,
            action_label=message.action_label,
            metadata={
                "source": "automation",
                "automation_code": template.code,
                **(message.metadata or {}),
            },
        )
        # `notify` swallows its own failures, so success is read back from the rows it should have
        # made (it returns 0 both for "failed" and for "already there").
        have = (
            await session.execute(
                text(
                    "SELECT id, recipient_user_id FROM notification "
                    "WHERE company_id = :cid AND dedupe_key = :dk "
                    "AND recipient_user_id = ANY(:rs) ORDER BY created_at, id"
                ),
                {"cid": company_id, "dk": dedupe, "rs": recipients},
            )
        ).all()
        missing = set(recipients) - {r.recipient_user_id for r in have}
        if missing:
            AUTOMATION_DELIVERY_FAILURES.labels(template.code, "delivery_incomplete").inc()
            await session.execute(
                text(
                    "UPDATE automation_action_execution SET status = 'FAILED', "
                    "failure_code = 'delivery_incomplete', updated_at = now() WHERE id = :id"
                ),
                {"id": action_row.id},
            )
            final = "DEAD" if attempt >= MAX_ATTEMPTS else "FAILED"
            await _set_status(
                session, company_id, row.id, final, attempt=attempt, failure="delivery_incomplete"
            )
            return "dead" if final == "DEAD" else "failed"
        await session.execute(
            text(
                "UPDATE automation_action_execution SET status = 'SUCCEEDED', failure_code = NULL, "
                "notification_id = :nid, updated_at = now() WHERE id = :id"
            ),
            {"id": action_row.id, "nid": have[0].id},
        )
        await _set_status(session, company_id, row.id, "SUCCEEDED", attempt=attempt)
        return "succeeded"


async def _set_status(
    session: AsyncSession,
    company_id: UUID,
    execution_id: UUID,
    status: str,
    *,
    attempt: int | None = None,
    failure: str | None = None,
    skip: str | None = None,
) -> None:
    await session.execute(
        text(
            "UPDATE automation_execution SET status = :st, "
            "attempt = COALESCE(:attempt, attempt), failure_code = :fc, skip_reason = :sk, "
            "started_at = COALESCE(started_at, now()), finished_at = now(), "
            "locked_until = NULL, lease_token = NULL, updated_at = now() "
            "WHERE id = :id AND company_id = :cid"
        ),
        {
            "st": status,
            "attempt": attempt,
            "fc": failure,
            "sk": skip,
            "id": execution_id,
            "cid": company_id,
        },
    )


async def _record_failure(
    company_id: UUID,
    rule_id: UUID,
    subject: Subject,
    business_date: date,
    key: str,
    code: str,
    template_version: int,
) -> str:
    """Records an unexpected error in a fresh transaction (the failed one was rolled back)."""
    async with session_scope(company_id=str(company_id)) as session:
        await _ensure_execution(
            session,
            company_id=company_id,
            rule_id=rule_id,
            key=key,
            subject_type=subject.subject_type,
            subject_id=subject.subject_id,
            business_date=business_date,
            template_version=template_version,
        )
        row = (
            await session.execute(
                text(
                    "SELECT id, status, attempt FROM automation_execution "
                    "WHERE company_id = :cid AND idempotency_key = :key FOR UPDATE SKIP LOCKED"
                ),
                {"cid": company_id, "key": key},
            )
        ).first()
        if row is None:
            return "busy"
        if row.status in ("SUCCEEDED", "SKIPPED", "DEAD"):
            return "done"
        attempt = row.attempt + 1
        final = "DEAD" if attempt >= MAX_ATTEMPTS else "FAILED"
        await _set_status(session, company_id, row.id, final, attempt=attempt, failure=code)
        return "dead" if final == "DEAD" else "failed"


# ----------------------------------------------------------------------------------- retry, dry run


def _is_statement_timeout(exc: BaseException) -> bool:
    return "statement timeout" in str(exc).lower()


async def _bounded_scan(
    session: AsyncSession,
    template: AutomationTemplate,
    company_id: UUID,
    params: TemplateParams,
    business_date: date,
    *,
    max_pages: int,
    max_seconds: float,
    on_page: Callable[[list[Subject]], bool],
) -> tuple[str | None, int]:
    """Reads a template's pages in order, handing each to `on_page` (which returns `True` to stop,
    e.g. a match was found). Returns `(why it stopped, pages read)`: `None` when every page was
    read, `"found"` when `on_page` stopped it, otherwise `"pages"`, `"time"` or `"timeout"` (a
    statement was cut off). The caller must never present a stopped-early result as complete."""
    started = _time.monotonic()
    await session.execute(text(f"SET LOCAL statement_timeout = {int(SCAN_STATEMENT_TIMEOUT_MS)}"))
    cursor: str | None = None
    pages = 0
    while True:
        if pages >= max_pages:
            return "pages", pages
        if _time.monotonic() - started >= max_seconds:
            return "time", pages
        try:
            page = await template.find_subject_page(
                session, company_id, params, business_date, cursor, PAGE_SIZE
            )
        except DBAPIError as exc:
            if not _is_statement_timeout(exc):
                raise
            await session.rollback()  # a cancelled statement leaves the transaction unusable
            return "timeout", pages
        pages += 1
        if on_page(page.subjects):
            return "found", pages
        if page.next_cursor is None:
            return None, pages
        cursor = page.next_cursor


async def retry_execution(
    company_id: UUID, execution_id: UUID, *, now: datetime | None = None
) -> str:
    """Manually retries one failed or dead subject execution and returns its new outcome.

    A fresh set of attempts is granted, but nothing finished is repeated: an action whose row says
    it succeeded is not sent again, and `notify`'s dedupe key covers the rest. If the subject no
    longer qualifies the execution is closed as skipped instead of notifying someone.

    The person is looked up *before* anything is changed, within a bound. If the lookup cannot
    finish (too many pages, too slow) nothing is touched and the retry is refused as
    `lookup_incomplete`: running out of time is never reported as "no longer applicable"."""
    now = now or datetime.now(UTC)
    async with session_scope(company_id=str(company_id)) as session:
        row = (
            await session.execute(
                text(
                    "SELECT e.id, e.rule_id, e.status, e.idempotency_key, e.business_date, "
                    "e.subject_type, r.template_code, r.params, r.enabled "
                    "FROM automation_execution e JOIN automation_rule r "
                    "ON r.id = e.rule_id AND r.company_id = e.company_id "
                    "WHERE e.id = :id AND e.company_id = :cid"
                ),
                {"id": execution_id, "cid": company_id},
            )
        ).first()
        if row is None:
            raise ExecutionNotFoundError
        if row.subject_type == "RULE":
            raise NotRetryableError("sweeps_retry_automatically")
        if row.status not in ("FAILED", "DEAD"):
            raise NotRetryableError("not_failed")
        if not row.enabled:
            raise NotRetryableError("rule_disabled")
        template = get_template(row.template_code)
        params = _parse_params(template, dict(row.params or {})) if template else None
        if template is None or params is None:
            raise NotRetryableError("template_unavailable")
    match: Subject | None = None

    def _is_it(subjects: list[Subject]) -> bool:
        nonlocal match
        match = next(
            (s for s in subjects if subject_key(row.rule_id, s) == row.idempotency_key), None
        )
        return match is not None

    async with session_scope(company_id=str(company_id)) as session:
        await _read_only(session)
        stopped, _pages = await _bounded_scan(
            session,
            template,
            company_id,
            params,
            row.business_date,
            max_pages=RETRY_MAX_PAGES,
            max_seconds=RETRY_MAX_SECONDS,
            on_page=_is_it,
        )
    if match is None and stopped is not None:
        raise NotRetryableError("lookup_incomplete")
    AUTOMATION_RETRIES.labels(template.code, "manual").inc()
    async with session_scope(company_id=str(company_id)) as session:
        reset = await session.execute(
            text(
                "UPDATE automation_execution SET status = 'FAILED', attempt = 0, "
                "failure_code = NULL, finished_at = NULL, updated_at = now() "
                "WHERE id = :id AND company_id = :cid AND status IN ('FAILED', 'DEAD')"
            ),
            {"id": execution_id, "cid": company_id},
        )
        if not reset.rowcount:  # type: ignore[attr-defined]
            raise NotRetryableError("not_failed")  # someone else got there first
    if match is None:
        async with session_scope(company_id=str(company_id)) as session:
            await _set_status(
                session, company_id, execution_id, "SKIPPED", skip="no_longer_applicable"
            )
        await _close_sweep_if_clear(company_id, row.rule_id, row.business_date)
        AUTOMATION_EXECUTIONS.labels(template.code, "skipped").inc()
        return "skipped"
    outcome = await deliver_subject(
        company_id, row.rule_id, template, params, match, row.business_date
    )
    await _close_sweep_if_clear(company_id, row.rule_id, row.business_date)
    return outcome


async def _close_sweep_if_clear(company_id: UUID, rule_id: UUID, business_date: date) -> None:
    """A manual retry that clears the last failing person closes that day's "partly done" check,
    so the screen does not keep asking for attention until the next scheduler tick.

    Only a check whose scan *finished* may be closed. One that failed outright, was given up, or
    stopped before reading every subject (`expired_unfinished`, `rule_disabled`) carries a
    `failure_code` and is left exactly as it is: subjects it never reached have no rows, so "no
    failing rows" does not mean "nothing left to do". A row from before `trace.complete` existed has
    no such key and no failure code, and was always a finished scan."""
    async with session_scope(company_id=str(company_id)) as session:
        await session.execute(
            text(
                "UPDATE automation_execution s SET status = 'SUCCEEDED', failure_code = NULL, "
                "finished_at = now(), updated_at = now() "
                "WHERE s.company_id = :cid AND s.rule_id = :rid AND s.business_date = :d "
                "AND s.subject_type = 'RULE' AND s.status = 'PARTIAL' "
                "AND s.failure_code IS NULL AND COALESCE(s.trace ->> 'complete', 'true') = 'true' "
                "AND NOT EXISTS ("
                " SELECT 1 FROM automation_execution e WHERE e.company_id = s.company_id "
                " AND e.rule_id = s.rule_id AND e.business_date = s.business_date "
                " AND e.subject_type <> 'RULE' AND e.status IN ('PENDING', 'RUNNING', 'FAILED'))"
            ),
            {"cid": company_id, "rid": rule_id, "d": business_date},
        )


async def dry_run(
    company_id: UUID,
    template_code: str,
    raw_params: dict[str, Any],
    *,
    now: datetime | None = None,
) -> DryRunResult:
    """What a rule would do today, without doing it.

    Runs in its own read-only transaction and never reaches `notify`, so it cannot send a
    notification or write a row. Returns at most `DRY_RUN_LIMIT` subjects, with recipient counts
    rather than recipient identities. It is bounded (pages, time, statement time): when it stops
    before reading everyone the result says so (`exact = False`) and `total` is "at least"."""
    template = get_template(template_code)
    if template is None:
        raise TemplateUnavailableError(template_code)
    params = template.params_model.model_validate(raw_params)
    now = now or datetime.now(UTC)
    items: list[DryRunItem] = []
    seen = 0

    def _collect(subjects: list[Subject]) -> bool:
        nonlocal seen
        for s in subjects:
            seen += 1
            if len(items) < DRY_RUN_LIMIT:
                m = template.build_message(s, params)
                items.append(
                    DryRunItem(
                        subject_type=s.subject_type,
                        subject_id=s.subject_id,
                        period=s.period,
                        recipient_count=len(set(s.recipient_user_ids)),
                        title=m.title,
                        body=m.body,
                    )
                )
        return False

    async with session_scope(company_id=str(company_id)) as session:
        await _read_only(session)
        zone = await _company_zone(session, company_id)
        if zone is None:
            raise TimezoneUnavailableError
        business_date = now.astimezone(zone).date()
        stopped, pages = await _bounded_scan(
            session,
            template,
            company_id,
            params,
            business_date,
            max_pages=DRY_RUN_MAX_PAGES,
            max_seconds=DRY_RUN_MAX_SECONDS,
            on_page=_collect,
        )
    return DryRunResult(
        business_date,
        seen,
        seen > DRY_RUN_LIMIT,
        items,
        exact=stopped is None,
        stopped_because=stopped,
        pages=pages,
    )


# --------------------------------------------------------------------------------------- retention


async def expire_stale_sweeps(company_id: UUID, *, now: datetime | None = None) -> int:
    """Ends, as visibly unfinished, any continuing sweep of this company that can no longer
    continue, for a company the scheduler no longer runs (suspended, closed). `run_company` does
    the same on every tick for active companies; without this a suspended company's unfinished
    check would read "in progress" until it was reactivated. Returns how many were expired.

    An active company with a time zone: sweeps whose business date has passed. A company the
    scheduler does not run, or one with no usable time zone, cannot continue anything today either,
    so all its continuing sweeps end (and their markers go) without waiting for a local-day
    calculation that is never made. Nothing else about a suspended company is changed."""
    now = now or datetime.now(UTC)
    async with session_scope(company_id=str(company_id)) as session:
        await _read_only(session)
        zone = await _company_zone(session, company_id)
        status = (
            await session.execute(
                text("SELECT status FROM company WHERE id = :cid"), {"cid": company_id}
            )
        ).scalar_one_or_none()
    scheduled = status in SCHEDULED_COMPANY_STATUSES
    today = now.astimezone(zone).date() if zone is not None and scheduled else None
    summary = RunSummary(company_id)
    await _expire_unfinished(company_id, today, summary)
    return summary.outcomes.get("sweep_expired_unfinished", 0)


async def housekeep_company(
    company_id: UUID, *, days: int = RETENTION_DAYS, now: datetime | None = None
) -> int:
    """The daily housekeeping of one company, whatever its status: expire stale unfinished sweeps,
    then drop history older than `days`. Returns the number of history rows dropped."""
    await expire_stale_sweeps(company_id, now=now)
    return await purge_company(company_id, days=days)


async def purge_company(company_id: UUID, *, days: int = RETENTION_DAYS) -> int:
    """Deletes this company's executions (and, by cascade, their actions) older than `days`."""
    async with session_scope(company_id=str(company_id)) as session:
        result = await session.execute(
            text(
                "DELETE FROM automation_execution WHERE company_id = :cid "
                "AND created_at < now() - make_interval(days => :days)"
            ),
            {"cid": company_id, "days": days},
        )
        return int(result.rowcount or 0)  # type: ignore[attr-defined]
