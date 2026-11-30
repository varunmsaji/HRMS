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
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from prometheus_client import Counter
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.db.session import session_scope
from hrms.core.observability.logging import get_logger, safe_error, safe_log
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
ACTION_NOTIFY = "notify_in_app"
#: Recorded on a rule's history when the company has no usable time zone, so "today" cannot be
#: decided and the rule cannot run. Never a success.
SKIP_NO_TIMEZONE = "no_valid_company_timezone"
RETENTION_DAYS = 180
_MAX_KEY_LENGTH = 190

AUTOMATION_EXECUTIONS = Counter(
    "hrms_automation_executions_total",
    "Automation subject executions by template and outcome.",
    ["template", "outcome"],
)
AUTOMATION_SWEEPS = Counter(
    "hrms_automation_sweeps_total",
    "Automation rule sweeps by template and final status.",
    ["template", "status"],
)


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


class TimezoneUnavailableError(AutomationError):
    """The company has no usable timezone, so "today" cannot be decided."""


@dataclass(frozen=True)
class RuleSnapshot:
    id: UUID
    template_code: str
    params: dict[str, Any]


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


def _key(rule_id: UUID, template: AutomationTemplate, kind: str, ident: object, period: str) -> str:
    key = f"{rule_id}:{template.version}:{kind}:{ident}:{period}"
    if len(key) > _MAX_KEY_LENGTH:
        raise ValueError("idempotency key too long")
    return key


def sweep_key(rule_id: UUID, template: AutomationTemplate, business_date: date) -> str:
    return _key(rule_id, template, "RULE", "-", business_date.isoformat())


def subject_key(rule_id: UUID, template: AutomationTemplate, subject: Subject) -> str:
    return _key(rule_id, template, subject.subject_type, subject.subject_id, subject.period)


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
                    "SELECT id, template_code, params FROM automation_rule "
                    "WHERE company_id = :cid AND enabled ORDER BY created_at, id"
                ),
                {"cid": company_id},
            )
        ).all()
    rules = [RuleSnapshot(r.id, r.template_code, dict(r.params or {})) for r in rows]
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


async def _record_timezone_skips(
    company_id: UUID, rules: list[RuleSnapshot], now: datetime, summary: RunSummary
) -> None:
    """Makes "this company's rules cannot run" visible on each enabled rule's history.

    The business date is undecidable without a time zone, and UTC is never substituted for it. The
    history row is therefore only an operational marker: a `SKIPPED` sweep carrying the reason,
    dated with the UTC calendar day on which it was noticed, under its own key kind (`TZSKIP`) so
    it can never occupy a real sweep's key. One row per rule per day, however many 15-minute ticks
    find the same problem, so neither the history nor the log fills up. It is not a success, and
    the stats screen lists the rule as needing attention. Once the zone is fixed the rule runs
    normally; nothing about its business dates is changed."""
    day = now.astimezone(UTC).date()
    async with session_scope(company_id=str(company_id)) as session:
        for rule in rules:
            template = get_template(rule.template_code)
            if template is None:
                continue
            key = _key(rule.id, template, "TZSKIP", "-", day.isoformat())
            inserted = (
                await session.execute(
                    text(
                        "INSERT INTO automation_execution (id, company_id, rule_id, "
                        "idempotency_key, subject_type, subject_id, business_date, status, "
                        "skip_reason, started_at, finished_at) "
                        "VALUES (:id, :cid, :rid, :key, 'RULE', NULL, :bd, 'SKIPPED', :why, "
                        "now(), now()) ON CONFLICT (company_id, idempotency_key) DO NOTHING"
                    ),
                    {
                        "id": uuid4(),
                        "cid": company_id,
                        "rid": rule.id,
                        "key": key,
                        "bd": day,
                        "why": SKIP_NO_TIMEZONE,
                    },
                )
            ).rowcount  # type: ignore[attr-defined]
            if inserted:
                summary.count("timezone_skip_recorded")
                safe_log(
                    _logger.warning,
                    "automation.skipped_no_timezone",
                    company_id=str(company_id),
                    rule_id=str(rule.id),
                )


async def _run_rule(
    company_id: UUID, rule: RuleSnapshot, local_now: datetime, summary: RunSummary
) -> None:
    template = get_template(rule.template_code)
    if template is None:
        summary.count("unknown_template")
        return
    params = _parse_params(template, rule.params)
    if params is None:
        summary.count("invalid_params")
        safe_log(_logger.warning, "automation.invalid_params", rule_id=str(rule.id))
        return
    if not _due(local_now, params.local_time):
        summary.count("not_due")
        return
    business_date = local_now.date()
    token = await _claim_sweep(company_id, rule.id, template, business_date)
    if token is None:
        summary.count("sweep_not_claimed")
        return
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
            for subject in subjects:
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
    trace = {"subjects": total, **counts}
    await _finish_sweep(company_id, rule.id, token, status, failure, trace)
    AUTOMATION_SWEEPS.labels(template.code, status).inc()


async def _ensure_execution(
    session: AsyncSession,
    *,
    company_id: UUID,
    rule_id: UUID,
    key: str,
    subject_type: str,
    subject_id: UUID | None,
    business_date: date,
) -> None:
    await session.execute(
        text(
            "INSERT INTO automation_execution "
            "(id, company_id, rule_id, idempotency_key, subject_type, subject_id, "
            " business_date, status) "
            "VALUES (:id, :cid, :rid, :key, :st, :sid, :bd, 'PENDING') "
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
        },
    )


async def _claim_sweep(
    company_id: UUID, rule_id: UUID, template: AutomationTemplate, business_date: date
) -> str | None:
    """Returns a lease token when this worker now owns the rule's sweep for `business_date`."""
    key = sweep_key(rule_id, template, business_date)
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
        )
        # A sweep that has used all its attempts is finished for good, whatever state it died in.
        await session.execute(
            text(
                "UPDATE automation_execution SET status = 'DEAD', finished_at = now(), "
                "locked_until = NULL, lease_token = NULL, updated_at = now() "
                "WHERE company_id = :cid AND idempotency_key = :key AND attempt >= :max "
                "AND (status IN ('PENDING', 'FAILED', 'PARTIAL') "
                "     OR (status = 'RUNNING' AND locked_until < now()))"
            ),
            {"cid": company_id, "key": key, "max": MAX_ATTEMPTS},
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
    key = subject_key(rule_id, template, subject)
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
            company_id, rule_id, subject, business_date, key, "delivery_error"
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
        (s for s in subjects if subject_key(row.rule_id, template, s) == row.idempotency_key),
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
