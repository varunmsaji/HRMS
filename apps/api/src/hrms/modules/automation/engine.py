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
* **Notify only.** There is one action, `notify_in_app`. A template's reads run in a read-only
  transaction, so no template can change attendance, leave, payroll or employment data.
"""

import json
import time as _time
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.audit.service import AuditService
from hrms.core.db.session import session_scope
from hrms.core.observability.logging import get_logger, safe_error, safe_log
from hrms.core.observability.metrics import (
    AUTOMATION_EXECUTIONS,
    AUTOMATION_RULE_SKIPS,
    AUTOMATION_SWEEP_SECONDS,
    AUTOMATION_SWEEPS,
)
from hrms.modules.automation.lookups import TimezoneUnavailableError
from hrms.modules.automation.templates import (
    DRY_RUN_LIMIT,
    MAX_SUBJECTS_PER_SWEEP,
    AutomationTemplate,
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
ACTION_NOTIFY = "notify_in_app"
#: Recorded on a rule's history when the company has no usable time zone, so "today" cannot be
#: decided and the rule cannot run. Never a success.
SKIP_NO_TIMEZONE = "no_valid_company_timezone"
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
    total: int
    truncated: bool
    items: list[DryRunItem]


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


async def run_company(company_id: UUID, *, now: datetime | None = None) -> RunSummary:
    """One scheduler tick for one company: runs every enabled rule that is due."""
    now = now or datetime.now(UTC)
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
    if not rules:
        return summary
    if zone is None:
        summary.skipped = SKIP_NO_TIMEZONE
        await _record_timezone_skips(company_id, rules, now, summary)
        return summary
    local_now = now.astimezone(zone)
    for rule in rules:
        try:
            await _run_rule(company_id, rule, local_now, summary)
        except Exception as exc:  # noqa: BLE001 - one rule never stops the others
            summary.count("rule_error")
            safe_log(
                _logger.error,
                "automation.rule_failed",
                company_id=str(company_id),
                rule_id=str(rule.id),
                **safe_error(exc),
            )
    return summary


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


async def _run_rule(
    company_id: UUID, rule: RuleSnapshot, local_now: datetime, summary: RunSummary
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
    token = await _claim_sweep(company_id, rule.id, business_date, template.version, template.code)
    if token is None:
        summary.count("sweep_not_claimed")
        return
    started = _time.monotonic()
    summary.rules_run += 1
    counts: dict[str, int] = {}
    failure: str | None = None
    total = 0
    try:
        async with session_scope(company_id=str(company_id)) as session:
            await _read_only(session)
            subjects = await template.find_subjects(session, company_id, params, business_date)
        total = len(subjects)
        if total > MAX_SUBJECTS_PER_SWEEP:
            # A rule that matches this many people is almost certainly a mistake. Fail closed:
            # send nothing, and let the administrator see it in the history.
            failure = "too_many_subjects"
            safe_log(
                _logger.error,
                "automation.too_many_subjects",
                company_id=str(company_id),
                rule_id=str(rule.id),
                subjects=total,
            )
        else:
            # Renew at once on the first subject: discovery may have used much of the lease.
            renewed = _time.monotonic() - LEASE_RENEW_SECONDS
            for subject in subjects:
                if _time.monotonic() - renewed >= LEASE_RENEW_SECONDS:
                    if not await _renew_lease(company_id, rule.id, token):
                        # Another worker owns the sweep now (this one stalled past its lease).
                        # Stop at once: it will finish the work, and each person is claimed per
                        # subject anyway, so nothing already done is repeated.
                        summary.count("sweep_lease_lost")
                        safe_log(
                            _logger.warning,
                            "automation.sweep_lease_lost",
                            company_id=str(company_id),
                            rule_id=str(rule.id),
                        )
                        return
                    renewed = _time.monotonic()
                outcome = await deliver_subject(
                    company_id, rule.id, template, params, subject, business_date
                )
                counts[outcome] = counts.get(outcome, 0) + 1
                summary.count(outcome)
    except Exception as exc:  # noqa: BLE001 - recorded on the sweep, retried next tick
        failure = "discovery_or_delivery_error"
        safe_log(
            _logger.error,
            "automation.sweep_error",
            company_id=str(company_id),
            rule_id=str(rule.id),
            **safe_error(exc),
        )
    if failure is not None:
        status = "FAILED"
    elif counts.get("failed", 0) or counts.get("busy", 0):
        status = "PARTIAL"
    else:
        status = "SUCCEEDED"
    trace = {"subjects": total, **counts, "template_version": template.version}
    await _finish_sweep(company_id, rule.id, token, status, failure, trace)
    AUTOMATION_SWEEPS.labels(template.code, status).inc()
    AUTOMATION_SWEEP_SECONDS.labels(template.code).observe(_time.monotonic() - started)
    if status != "SUCCEEDED":
        # One line the host monitor and the on-call can find. Company-safe fields only: ids and
        # counts, never an employee, a name or notification text.
        safe_log(
            _logger.error if status == "FAILED" else _logger.warning,
            "automation.sweep_unhealthy",
            company_id=str(company_id),
            rule_id=str(rule.id),
            template=template.code,
            status=status,
            failure=failure,
            subjects=total,
            failed=counts.get("failed", 0),
            busy=counts.get("busy", 0),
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


async def _claim_sweep(
    company_id: UUID,
    rule_id: UUID,
    business_date: date,
    template_version: int,
    template_code: str,
) -> str | None:
    """Returns a lease token when this worker now owns the rule's sweep for `business_date`."""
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
        # A sweep that has used all its attempts is finished for good, whatever state it died in.
        dead = await session.execute(
            text(
                "UPDATE automation_execution SET status = 'DEAD', finished_at = now(), "
                "locked_until = NULL, lease_token = NULL, updated_at = now() "
                "WHERE company_id = :cid AND idempotency_key = :key AND attempt >= :max "
                "AND (status IN ('PENDING', 'FAILED', 'PARTIAL') "
                "     OR (status = 'RUNNING' AND locked_until < now()))"
            ),
            {"cid": company_id, "key": key, "max": MAX_ATTEMPTS},
        )
        if dead.rowcount:  # type: ignore[attr-defined]
            # Counted once, on the transition: the row is DEAD afterwards and cannot match again.
            AUTOMATION_SWEEPS.labels(template_code, "DEAD").inc()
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
                    "UPDATE automation_execution SET status = 'RUNNING', attempt = attempt + 1, "
                    "lease_token = :tok, locked_until = now() + make_interval(secs => :lease), "
                    "started_at = COALESCE(started_at, now()), finished_at = NULL, "
                    "updated_at = now() "
                    "WHERE company_id = :cid AND idempotency_key = :key AND attempt < :max "
                    "AND (status IN ('PENDING', 'FAILED', 'PARTIAL') "
                    "     OR (status = 'RUNNING' AND locked_until < now())) "
                    "RETURNING id"
                ),
                {
                    "tok": token,
                    "lease": SWEEP_LEASE_SECONDS,
                    "cid": company_id,
                    "key": key,
                    "max": MAX_ATTEMPTS,
                },
            )
        ).first()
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
) -> None:
    async with session_scope(company_id=str(company_id)) as session:
        result = await session.execute(
            text(
                "UPDATE automation_execution SET status = :st, failure_code = :fc, "
                "trace = CAST(:trace AS jsonb), finished_at = now(), locked_until = NULL, "
                "lease_token = NULL, updated_at = now() "
                "WHERE company_id = :cid AND rule_id = :rid AND lease_token = :tok "
                "AND subject_type = 'RULE'"
            ),
            {
                "st": status,
                "fc": failure,
                "trace": json.dumps(trace),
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


async def retry_execution(
    company_id: UUID, execution_id: UUID, *, now: datetime | None = None
) -> str:
    """Manually retries one failed or dead subject execution and returns its new outcome.

    A fresh set of attempts is granted, but nothing finished is repeated: an action whose row says
    it succeeded is not sent again, and `notify`'s dedupe key covers the rest. If the subject no
    longer qualifies the execution is closed as skipped instead of notifying someone."""
    now = now or datetime.now(UTC)
    async with session_scope(company_id=str(company_id)) as session:
        row = (
            await session.execute(
                text(
                    "SELECT e.id, e.rule_id, e.status, e.idempotency_key, e.business_date, "
                    "e.subject_type, r.template_code, r.params, r.enabled "
                    "FROM automation_execution e JOIN automation_rule r "
                    "ON r.id = e.rule_id AND r.company_id = e.company_id "
                    "WHERE e.id = :id AND e.company_id = :cid FOR UPDATE OF e"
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
        await session.execute(
            text(
                "UPDATE automation_execution SET status = 'FAILED', attempt = 0, "
                "failure_code = NULL, finished_at = NULL, updated_at = now() WHERE id = :id"
            ),
            {"id": execution_id},
        )
    async with session_scope(company_id=str(company_id)) as session:
        await _read_only(session)
        subjects = await template.find_subjects(session, company_id, params, row.business_date)
    match = next(
        (s for s in subjects if subject_key(row.rule_id, s) == row.idempotency_key),
        None,
    )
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
    so the screen does not keep asking for attention until the next scheduler tick. A check that
    failed outright (it could not even find its people) is left alone."""
    async with session_scope(company_id=str(company_id)) as session:
        await session.execute(
            text(
                "UPDATE automation_execution s SET status = 'SUCCEEDED', failure_code = NULL, "
                "finished_at = now(), updated_at = now() "
                "WHERE s.company_id = :cid AND s.rule_id = :rid AND s.business_date = :d "
                "AND s.subject_type = 'RULE' AND s.status = 'PARTIAL' AND NOT EXISTS ("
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
    rather than recipient identities."""
    template = get_template(template_code)
    if template is None:
        raise TemplateUnavailableError(template_code)
    params = template.params_model.model_validate(raw_params)
    now = now or datetime.now(UTC)
    async with session_scope(company_id=str(company_id)) as session:
        await _read_only(session)
        zone = await _company_zone(session, company_id)
        if zone is None:
            raise TimezoneUnavailableError
        business_date = now.astimezone(zone).date()
        subjects = await template.find_subjects(session, company_id, params, business_date)
    items = [
        DryRunItem(
            subject_type=s.subject_type,
            subject_id=s.subject_id,
            period=s.period,
            recipient_count=len(set(s.recipient_user_ids)),
            title=(m := template.build_message(s, params)).title,
            body=m.body,
        )
        for s in subjects[:DRY_RUN_LIMIT]
    ]
    return DryRunResult(business_date, len(subjects), len(subjects) > DRY_RUN_LIMIT, items)


# --------------------------------------------------------------------------------------- retention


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
