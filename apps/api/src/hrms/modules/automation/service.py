"""Automation Centre application service: rules, run history and statistics.

The runner (`engine.py`) does the sending; this layer only manages what a company configured and
shows what happened. It never sends anything itself. Every change to a rule, and every manual
retry, is written to the audit log with the rule's parameters (never the people it acted on).
"""

from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID, uuid4

from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.audit.service import AuditService
from hrms.core.errors.base import ConflictError, NotFoundError, ValidationError
from hrms.modules.automation import (
    catalogue,  # noqa: F401 - registers the templates
    engine,
)
from hrms.modules.automation.lookups import (
    TimezoneUnavailableError,
    company_tz_name,
    company_tz_raw,
    display_names,
)
from hrms.modules.automation.schemas import (
    DryRunItemRead,
    DryRunRead,
    ExecutionRead,
    ExecutionTotals,
    LastRunRead,
    RuleRead,
    StatsRead,
    TemplateRead,
    Visibility,
)
from hrms.modules.automation.templates import TEMPLATES, AutomationTemplate, TemplateParams
from hrms.shared.pagination import PageParams

_RULE_COLUMNS = (
    "id, template_code, template_version, enabled, params, version, updated_at, created_at"
)
_NAMED_SUBJECTS = ("EMPLOYEE", "MANAGER")
#: Fixed client-facing codes for each reason the engine can refuse a retry.
_NOT_RETRYABLE_CODES = {
    "sweeps_retry_automatically": "NOT_RETRYABLE_SWEEPS_RETRY_AUTOMATICALLY",
    "not_failed": "NOT_RETRYABLE_NOT_FAILED",
    "rule_disabled": "NOT_RETRYABLE_RULE_DISABLED",
    "template_unavailable": "NOT_RETRYABLE_TEMPLATE_UNAVAILABLE",
    "lookup_incomplete": "NOT_RETRYABLE_LOOKUP_INCOMPLETE",
}


def _template_or_404(code: str) -> AutomationTemplate:
    template = TEMPLATES.get(code)
    if template is None:
        raise NotFoundError("Resource not found")
    return template


def validate_params(template: AutomationTemplate, raw: dict[str, Any]) -> TemplateParams:
    """The same validation on save and on dry run, so what was tried is what can be saved."""
    try:
        return template.params_model.model_validate(raw)
    except PydanticValidationError as exc:
        details = [
            {
                "field": ".".join(str(p) for p in err["loc"]) or "params",
                "code": "INVALID_PARAMETER",
                "message": str(err["msg"]),
            }
            for err in exc.errors()
        ]
        raise ValidationError(
            "The rule's parameters are not valid", code="INVALID_PARAMETERS", details=details
        ) from None


def _is_outdated(row: Any) -> bool:
    template = TEMPLATES.get(row.template_code)
    return template is not None and int(row.template_version) != template.version


def _rule_read(row: Any) -> RuleRead:
    return RuleRead(
        id=row.id,
        template_code=row.template_code,
        template_version=row.template_version,
        enabled=row.enabled,
        params=dict(row.params or {}),
        version=row.version,
        updated_at=row.updated_at,
        outdated=_is_outdated(row),
    )


class AutomationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ------------------------------------------------------------------------------------ reads

    async def list_templates(
        self, company_id: UUID, *, visibility: Visibility = Visibility.FULL
    ) -> list[TemplateRead]:
        rules = {
            r.template_code: r
            for r in (
                await self._session.execute(
                    text(f"SELECT {_RULE_COLUMNS} FROM automation_rule WHERE company_id = :cid"),  # noqa: S608
                    {"cid": company_id},
                )
            ).all()
        }
        last = {
            r.template_code: r
            for r in (
                await self._session.execute(
                    text(
                        "SELECT DISTINCT ON (r.template_code) r.template_code, e.status, "
                        "e.business_date, e.finished_at, e.trace, e.skip_reason "
                        "FROM automation_execution e JOIN automation_rule r "
                        "ON r.id = e.rule_id AND r.company_id = e.company_id "
                        "WHERE e.company_id = :cid AND e.subject_type = 'RULE' "
                        "ORDER BY r.template_code, e.created_at DESC, e.id"
                    ),
                    {"cid": company_id},
                )
            ).all()
        }
        try:
            company_tz, tz_valid = await company_tz_name(self._session, company_id), True
        except TimezoneUnavailableError:
            # Shown as stored (possibly blank) and flagged; never replaced by a guess.
            company_tz, tz_valid = await company_tz_raw(self._session, company_id), False
        out: list[TemplateRead] = []
        for template in sorted(TEMPLATES.values(), key=lambda t: (t.category, t.title)):
            rule = rules.get(template.code)
            run = last.get(template.code)
            out.append(
                TemplateRead(
                    code=template.code,
                    version=template.version,
                    title=template.title,
                    description=template.description,
                    category=template.category,
                    notification_type=template.notification_type.code,
                    param_schema=template.params_model.model_json_schema(),
                    defaults=template.params_model().model_dump(),
                    company_timezone=company_tz,
                    company_timezone_valid=tz_valid,
                    rule=_rule_read(rule) if rule is not None else None,
                    last_run=LastRunRead(
                        status=run.status,
                        business_date=run.business_date,
                        finished_at=run.finished_at,
                        summary=dict(run.trace or {}) if visibility is Visibility.FULL else {},
                        skip_reason=run.skip_reason,
                        date_is_utc_detection=run.skip_reason == engine.SKIP_NO_TIMEZONE,
                    )
                    if run is not None and visibility is not Visibility.NONE
                    else None,
                )
            )
        return out

    async def get_template(
        self, company_id: UUID, code: str, *, visibility: Visibility = Visibility.FULL
    ) -> TemplateRead:
        _template_or_404(code)
        for item in await self.list_templates(company_id, visibility=visibility):
            if item.code == code:
                return item
        raise NotFoundError("Resource not found")

    async def list_executions(
        self,
        company_id: UUID,
        page: PageParams,
        *,
        template_code: str | None = None,
        status: str | None = None,
        kind: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> tuple[list[ExecutionRead], int]:
        where = ["e.company_id = :cid"]
        args: dict[str, Any] = {"cid": company_id, "lim": page.limit, "off": page.offset}
        if template_code:
            where.append("r.template_code = :code")
            args["code"] = template_code
        if status:
            where.append("e.status = :status")
            args["status"] = status
        if kind == "sweep":
            where.append("e.subject_type = 'RULE'")
        elif kind == "subject":
            where.append("e.subject_type <> 'RULE'")
        if date_from is not None:
            where.append("e.business_date >= :df")
            args["df"] = date_from
        if date_to is not None:
            where.append("e.business_date <= :dt")
            args["dt"] = date_to
        clause = " AND ".join(where)
        base = (  # the clause is built from the fixed fragments above; values are bound
            "FROM automation_execution e JOIN automation_rule r "
            f"ON r.id = e.rule_id AND r.company_id = e.company_id WHERE {clause}"
        )
        total = (await self._session.execute(text(f"SELECT count(*) {base}"), args)).scalar_one()  # noqa: S608
        rows = (
            await self._session.execute(
                text(
                    "SELECT e.id, e.rule_id, r.template_code, e.subject_type, e.subject_id, "  # noqa: S608
                    "e.business_date, e.status, e.attempt, e.skip_reason, e.failure_code, e.trace, "
                    f"e.started_at, e.finished_at, e.created_at {base} "
                    "ORDER BY e.created_at DESC, e.id LIMIT :lim OFFSET :off"
                ),
                args,
            )
        ).all()
        ids = {r.subject_id for r in rows if r.subject_type in _NAMED_SUBJECTS and r.subject_id}
        names = await display_names(self._session, company_id, ids)
        totals = await self._sweep_totals(company_id, rows)
        return (
            [
                ExecutionRead(
                    id=r.id,
                    template_code=r.template_code,
                    subject_type=r.subject_type,
                    subject_id=r.subject_id,
                    subject_name=names.get(r.subject_id) if r.subject_id else None,
                    business_date=r.business_date,
                    status=r.status,
                    attempt=r.attempt,
                    skip_reason=r.skip_reason,
                    failure_code=r.failure_code,
                    trace=dict(r.trace or {}),
                    started_at=r.started_at,
                    finished_at=r.finished_at,
                    created_at=r.created_at,
                    date_is_utc_detection=r.skip_reason == engine.SKIP_NO_TIMEZONE,
                    totals=totals.get((r.rule_id, r.business_date))
                    if r.subject_type == "RULE"
                    else None,
                )
                for r in rows
            ],
            int(total),
        )

    async def _sweep_totals(
        self, company_id: UUID, rows: Sequence[Any]
    ) -> dict[tuple[UUID, date], ExecutionTotals]:
        """The people behind each daily check on this page, in one grouped query. The checks'
        own `trace` only describes their last run; these come from the per-person rows."""
        wanted = {(r.rule_id, r.business_date) for r in rows if r.subject_type == "RULE"}
        if not wanted:
            return {}
        counted = await self._session.execute(
            text(
                "SELECT rule_id, business_date, status, count(*) AS n FROM automation_execution "
                "WHERE company_id = :cid AND subject_type <> 'RULE' "
                "AND rule_id = ANY(:rules) AND business_date = ANY(:days) "
                "GROUP BY rule_id, business_date, status"
            ),
            {
                "cid": company_id,
                "rules": list({rule for rule, _ in wanted}),
                "days": list({day for _, day in wanted}),
            },
        )
        out: dict[tuple[UUID, date], ExecutionTotals] = {key: ExecutionTotals() for key in wanted}
        for r in counted:
            key = (r.rule_id, r.business_date)
            if key not in out:
                continue
            t = out[key]
            n = int(r.n)
            if r.status == "SUCCEEDED":
                t.succeeded += n
            elif r.status == "SKIPPED":
                t.skipped += n
            elif r.status == "DEAD":
                t.dead += n
            elif r.status == "FAILED":
                t.failed += n
            else:
                t.pending += n
        for t in out.values():
            t.finished = t.succeeded + t.skipped + t.dead
        return out

    async def stats(
        self, company_id: UUID, *, days: int = 30, visibility: Visibility = Visibility.FULL
    ) -> StatsRead:
        # What is not visible to the caller is not computed: no counts unless `FULL`, and no
        # run status of any kind (the attention list is derived from it) when `NONE` (see
        # `router.visibility_of` and the policy in docs/audits/automation-centre/).
        by_status = {
            r.status: int(r.n)
            for r in (
                await self._session.execute(
                    text(
                        "SELECT status, count(*) AS n FROM automation_execution "
                        "WHERE company_id = :cid AND subject_type <> 'RULE' "
                        "AND created_at >= now() - make_interval(days => :d) GROUP BY status"
                    ),
                    {"cid": company_id, "d": days},
                )
                if visibility is Visibility.FULL
                else []
            )
        }
        attention = [
            r.template_code
            for r in (
                []
                if visibility is Visibility.NONE
                else await self._session.execute(
                    text(
                        "SELECT t.template_code FROM ("
                        " SELECT DISTINCT ON (r.id) r.template_code, e.status, e.skip_reason, "
                        " e.created_at >= r.updated_at AS current_marker "
                        " FROM automation_rule r "
                        " JOIN automation_execution e ON e.rule_id = r.id"
                        " AND e.company_id = r.company_id"
                        " AND e.subject_type = 'RULE' WHERE r.company_id = :cid AND r.enabled "
                        " ORDER BY r.id, e.created_at DESC, e.id) t "
                        "WHERE t.status IN ('FAILED', 'PARTIAL', 'DEAD') "
                        "OR (t.status = 'SKIPPED' AND t.skip_reason = ANY(:why) "
                        "AND t.current_marker) "
                        "ORDER BY 1"
                    ),
                    {"cid": company_id, "why": list(engine.MARKER_REASONS)},
                )
            )
        ]
        if visibility is not Visibility.NONE:
            expired = (
                await self._session.execute(
                    text(
                        "SELECT DISTINCT r.template_code FROM automation_rule r "
                        "JOIN automation_execution e ON e.rule_id = r.id "
                        "AND e.company_id = r.company_id WHERE r.company_id = :cid AND r.enabled "
                        "AND e.subject_type = 'RULE' AND e.failure_code = :why "
                        "AND e.updated_at >= now() - make_interval(hours => :h)"
                    ),
                    {
                        "cid": company_id,
                        "why": engine.FAIL_EXPIRED,
                        "h": engine.EXPIRED_ATTENTION_HOURS,
                    },
                )
            ).scalars()
            attention.extend(code for code in expired if code not in attention)
            for rule in (
                await self._session.execute(
                    text(
                        f"SELECT {_RULE_COLUMNS} FROM automation_rule "  # noqa: S608
                        "WHERE company_id = :cid"
                    ),
                    {"cid": company_id},
                )
            ).all():
                if _is_outdated(rule) and rule.template_code not in attention:
                    attention.append(rule.template_code)
            attention.sort()
        return StatsRead(
            days=days,
            by_status=by_status,
            rules_needing_attention=attention,
            visibility=visibility,
        )

    # --------------------------------------------------------------------------------- dry run

    async def dry_run(
        self,
        company_id: UUID,
        code: str,
        raw_params: dict[str, Any] | None,
    ) -> DryRunRead:
        template = _template_or_404(code)
        if raw_params is None:
            saved = (
                await self._session.execute(
                    text(
                        "SELECT params FROM automation_rule "
                        "WHERE company_id = :cid AND template_code = :code"
                    ),
                    {"cid": company_id, "code": code},
                )
            ).scalar_one_or_none()
            raw_params = dict(saved or {})
        params = validate_params(template, raw_params)
        try:
            result = await engine.dry_run(company_id, code, params.model_dump())
        except TimezoneUnavailableError:
            raise ValidationError(
                "The company's time zone is not set, so today's date cannot be decided",
                code="COMPANY_TIMEZONE_UNAVAILABLE",
            ) from None
        return DryRunRead(
            business_date=result.business_date,
            total=result.total,
            truncated=result.truncated,
            items=[DryRunItemRead(**vars(i)) for i in result.items],
            total_exact=result.exact,
            stopped_because=result.stopped_because,
            pages_scanned=result.pages,
        )

    # ---------------------------------------------------------------------------------- writes

    async def save_rule(
        self,
        company_id: UUID,
        code: str,
        raw_params: dict[str, Any],
        *,
        expected_version: int | None,
        actor_user_id: UUID | None,
        ip: str | None = None,
        user_agent: str | None = None,
    ) -> RuleRead:
        template = _template_or_404(code)
        params = validate_params(template, raw_params).model_dump()
        row = await self._lock_rule(company_id, code)
        now = datetime.now(UTC)
        if row is None:
            try:
                async with self._session.begin_nested():
                    await self._session.execute(
                        text(
                            "INSERT INTO automation_rule (id, company_id, template_code, "
                            "template_version, enabled, params, version, created_by_user_id, "
                            "updated_by_user_id, created_at, updated_at) VALUES (:id, :cid, "
                            ":code, :tv, false, CAST(:params AS jsonb), 1, :actor, :actor, "
                            ":now, :now)"
                        ),
                        {
                            "id": uuid4(),
                            "cid": company_id,
                            "code": code,
                            "tv": template.version,
                            "params": _json(params),
                            "actor": actor_user_id,
                            "now": now,
                        },
                    )
            except IntegrityError:
                raise ConflictError(
                    "This rule was just created by someone else", code="VERSION_CONFLICT"
                ) from None
            action, before = "AUTOMATION_RULE_CREATED", None
        else:
            if expected_version is None:
                raise ValidationError(
                    "If-Match is required when changing an existing rule", code="IF_MATCH_REQUIRED"
                )
            self._check_version(row, expected_version)
            before = {"enabled": row.enabled, "params": dict(row.params or {})}
            await self._session.execute(
                text(
                    "UPDATE automation_rule SET params = CAST(:params AS jsonb), "
                    "template_version = :tv, version = version + 1, updated_by_user_id = :actor, "
                    "updated_at = :now WHERE id = :id AND company_id = :cid"
                ),
                {
                    "params": _json(params),
                    "tv": template.version,
                    "actor": actor_user_id,
                    "now": now,
                    "id": row.id,
                    "cid": company_id,
                },
            )
            action = "AUTOMATION_RULE_UPDATED"
        fresh = await self._fetch_rule(company_id, code)
        await AuditService().record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type="automation_rule",
            entity_id=fresh.id,
            before=before,
            after={"template_code": code, "enabled": fresh.enabled, "params": params},
            ip=ip,
            user_agent=user_agent,
        )
        return _rule_read(fresh)

    async def set_enabled(
        self,
        company_id: UUID,
        code: str,
        enabled: bool,
        *,
        expected_version: int,
        actor_user_id: UUID | None,
        ip: str | None = None,
        user_agent: str | None = None,
    ) -> RuleRead:
        template = _template_or_404(code)
        row = await self._lock_rule(company_id, code)
        if row is None:
            raise NotFoundError("Resource not found")
        self._check_version(row, expected_version)
        if row.enabled == enabled:
            return _rule_read(row)
        if enabled:
            validate_params(template, dict(row.params or {}))
        await self._session.execute(
            text(
                "UPDATE automation_rule SET enabled = :en, template_version = :tv, "
                "version = version + 1, updated_by_user_id = :actor, updated_at = now() "
                "WHERE id = :id AND company_id = :cid"
            ),
            {
                "en": enabled,
                "tv": template.version,
                "actor": actor_user_id,
                "id": row.id,
                "cid": company_id,
            },
        )
        if not enabled:
            await engine.close_continuing_sweeps(self._session, company_id, row.id, code)
        await AuditService().record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="AUTOMATION_RULE_ENABLED" if enabled else "AUTOMATION_RULE_DISABLED",
            entity_type="automation_rule",
            entity_id=row.id,
            before={"enabled": row.enabled, "template_version": row.template_version},
            after={
                "enabled": enabled,
                "template_code": code,
                "template_version": template.version,
                "params": dict(row.params or {}),
            },
            ip=ip,
            user_agent=user_agent,
        )
        return _rule_read(await self._fetch_rule(company_id, code))

    async def retry(
        self,
        company_id: UUID,
        execution_id: UUID,
        *,
        actor_user_id: UUID | None,
        ip: str | None = None,
        user_agent: str | None = None,
    ) -> ExecutionRead:
        try:
            outcome = await engine.retry_execution(company_id, execution_id)
        except engine.ExecutionNotFoundError:
            raise NotFoundError("Resource not found") from None
        except engine.NotRetryableError as exc:
            code = _NOT_RETRYABLE_CODES.get(exc.reason, "NOT_RETRYABLE")
            raise ConflictError("This run cannot be retried", code=code) from None
        await AuditService().record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="AUTOMATION_EXECUTION_RETRIED",
            entity_type="automation_execution",
            entity_id=execution_id,
            before=None,
            after={"outcome": outcome},
            ip=ip,
            user_agent=user_agent,
        )
        rows = (
            await self._session.execute(
                text(
                    "SELECT e.id, r.template_code, e.subject_type, e.subject_id, e.business_date, "
                    "e.status, e.attempt, e.skip_reason, e.failure_code, e.trace, e.started_at, "
                    "e.finished_at, e.created_at "
                    "FROM automation_execution e JOIN automation_rule r "
                    "ON r.id = e.rule_id AND r.company_id = e.company_id "
                    "WHERE e.id = :id AND e.company_id = :cid"
                ),
                {"id": execution_id, "cid": company_id},
            )
        ).all()
        r = rows[0]
        return ExecutionRead(
            id=r.id,
            template_code=r.template_code,
            subject_type=r.subject_type,
            subject_id=r.subject_id,
            business_date=r.business_date,
            status=r.status,
            attempt=r.attempt,
            skip_reason=r.skip_reason,
            failure_code=r.failure_code,
            trace=dict(r.trace or {}),
            started_at=r.started_at,
            finished_at=r.finished_at,
            created_at=r.created_at,
            date_is_utc_detection=r.skip_reason == engine.SKIP_NO_TIMEZONE,
        )

    # --------------------------------------------------------------------------------- helpers

    async def _lock_rule(self, company_id: UUID, code: str) -> Any:
        return (
            await self._session.execute(
                text(
                    f"SELECT {_RULE_COLUMNS} FROM automation_rule "  # noqa: S608
                    "WHERE company_id = :cid AND template_code = :code FOR UPDATE"
                ),
                {"cid": company_id, "code": code},
            )
        ).first()

    async def _fetch_rule(self, company_id: UUID, code: str) -> Any:
        return (
            await self._session.execute(
                text(
                    f"SELECT {_RULE_COLUMNS} FROM automation_rule "  # noqa: S608
                    "WHERE company_id = :cid AND template_code = :code"
                ),
                {"cid": company_id, "code": code},
            )
        ).one()

    @staticmethod
    def _check_version(row: Any, expected: int) -> None:
        if row.version != expected:
            raise ConflictError(
                "This rule was changed by someone else. Reload and try again.",
                code="VERSION_CONFLICT",
            )


def _json(value: dict[str, Any]) -> str:
    import json

    return json.dumps(value)
