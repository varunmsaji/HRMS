"""Shadow face-provider comparison report and ground-truth labelling for FAR/FRR.

Served only by the platform console (`platform/face_comparison_router.py`, super admins): no tenant
role, HR included, can read it. The caller must have set the row-level-security company on the
session. Nothing here touches `employee_face_profile`, a punch or an attempt row."""

from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import Select, and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.sql.elements import ColumnElement

from hrms.core.errors.base import NotFoundError
from hrms.modules.attendance.models import FaceVerificationComparison
from hrms.modules.employee.models import Employee
from hrms.shared.pagination import PageParams


class ComparisonRead(BaseModel):
    id: UUID
    employee_id: UUID
    employee_code: str | None = None
    employee_name: str | None = None
    liveness_session_id: UUID | None
    primary_provider: str
    shadow_provider: str
    primary_result: str
    shadow_result: str
    primary_matched: bool
    shadow_matched: bool | None
    primary_score: Decimal | None
    shadow_score: Decimal | None
    primary_threshold: Decimal | None
    shadow_threshold: Decimal | None
    primary_latency_ms: int | None
    shadow_latency_ms: int | None
    results_agree: bool | None
    primary_error: str | None
    shadow_error: str | None
    shadow_timed_out: bool
    frames_compared: int
    liveness_score: Decimal | None
    ground_truth: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class LatencyStats(BaseModel):
    samples: int
    avg_ms: float | None
    p50_ms: float | None
    p95_ms: float | None
    p99_ms: float | None


class ErrorRates(BaseModel):
    """Out of all comparisons, how many the provider failed to produce a verdict for."""

    errors: int
    timeouts: int
    error_rate: float | None


class LabelledMetrics(BaseModel):
    """FAR/FRR over rows an admin labelled GENUINE / IMPOSTOR, per provider, on rows where that
    provider produced a verdict. FAR = impostor attempts accepted / impostor attempts. FRR =
    genuine attempts rejected / genuine attempts. None while there is nothing to divide by.
    Small samples give wide uncertainty; the counts are returned so that can be judged."""

    genuine_attempts: int
    impostor_attempts: int
    true_accepts: int
    false_rejects: int
    true_rejects: int
    false_accepts: int
    far: float | None
    frr: float | None


class ProviderReport(BaseModel):
    provider: str | None
    matched: int
    latency: LatencyStats
    failures: ErrorRates
    labelled: LabelledMetrics


class ComparisonSummary(BaseModel):
    total: int
    comparable: int
    """Rows where both providers produced a verdict (the only rows agreement is defined on)."""
    both_matched: int
    both_rejected: int
    primary_only_matched: int
    shadow_only_matched: int
    agreement_pct: float | None
    shadow_not_enrolled: int
    primary: ProviderReport
    shadow: ProviderReport


def _pct(part: int, whole: int) -> float | None:
    return round(100.0 * part / whole, 2) if whole else None


def _ratio(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


class FaceComparisonAdminService:
    def __init__(
        self,
        session: AsyncSession,
    ) -> None:
        self._session = session

    # -- report ------------------------------------------------------------------------------

    def _filtered(
        self,
        stmt: Select,  # type: ignore[type-arg]
        company_id: UUID,
        *,
        date_from: datetime | None,
        date_to: datetime | None,
        employee_id: UUID | None,
        primary_provider: str | None,
        shadow_provider: str | None,
        agreement: Literal["agree", "disagree"] | None,
        errors_only: bool,
    ) -> Select:  # type: ignore[type-arg]
        c = FaceVerificationComparison
        stmt = stmt.where(c.company_id == company_id)
        if date_from is not None:
            stmt = stmt.where(c.created_at >= date_from)
        if date_to is not None:
            stmt = stmt.where(c.created_at < date_to)
        if employee_id is not None:
            stmt = stmt.where(c.employee_id == employee_id)
        if primary_provider is not None:
            stmt = stmt.where(c.primary_provider == primary_provider.upper())
        if shadow_provider is not None:
            stmt = stmt.where(c.shadow_provider == shadow_provider.upper())
        if agreement == "agree":
            stmt = stmt.where(c.results_agree.is_(True))
        elif agreement == "disagree":
            stmt = stmt.where(c.results_agree.is_(False))
        if errors_only:
            stmt = stmt.where((c.primary_error.is_not(None)) | (c.shadow_error.is_not(None)))
        return stmt

    async def list_comparisons(
        self,
        company_id: UUID,
        page: PageParams,
        **filters: object,
    ) -> tuple[list[ComparisonRead], int]:
        c = FaceVerificationComparison
        base = self._filtered(select(c), company_id, **filters)  # type: ignore[arg-type]
        total = (
            await self._session.execute(
                self._filtered(select(func.count()).select_from(c), company_id, **filters)  # type: ignore[arg-type]
            )
        ).scalar_one()
        rows = (
            (
                await self._session.execute(
                    base.order_by(c.created_at.desc(), c.id).limit(page.limit).offset(page.offset)
                )
            )
            .scalars()
            .all()
        )
        return await self._with_employees(company_id, rows), total

    async def summary(
        self,
        company_id: UUID,
        **filters: object,
    ) -> ComparisonSummary:
        c = FaceVerificationComparison

        def count(*conditions: ColumnElement[bool]) -> ColumnElement[int]:
            return func.count().filter(and_(*conditions)) if conditions else func.count()

        def latency(column: InstrumentedAttribute[int | None]) -> tuple[ColumnElement[Any], ...]:
            return (
                func.count(column),
                func.avg(column),
                func.percentile_cont(0.5).within_group(column),
                func.percentile_cont(0.95).within_group(column),
                func.percentile_cont(0.99).within_group(column),
            )

        gt, sm, pm = c.ground_truth, c.shadow_matched, c.primary_matched
        stmt = select(
            count(),
            count(c.results_agree.is_not(None)),
            count(pm.is_(True), sm.is_(True)),
            count(pm.is_(False), sm.is_(False)),
            count(pm.is_(True), sm.is_(False)),
            count(pm.is_(False), sm.is_(True)),
            count(c.shadow_result == "NOT_ENROLLED"),
            count(pm.is_(True)),
            count(sm.is_(True)),
            count(c.primary_error.is_not(None)),
            count(c.shadow_error.is_not(None)),
            count(c.shadow_timed_out.is_(True)),
            # labelled: genuine / impostor attempts, accepts, per provider
            count(gt == "GENUINE", c.primary_error.is_(None)),
            count(gt == "IMPOSTOR", c.primary_error.is_(None)),
            count(gt == "GENUINE", pm.is_(True)),
            count(gt == "IMPOSTOR", pm.is_(True)),
            count(gt == "GENUINE", sm.is_not(None)),
            count(gt == "IMPOSTOR", sm.is_not(None)),
            count(gt == "GENUINE", sm.is_(True)),
            count(gt == "IMPOSTOR", sm.is_(True)),
            *latency(c.primary_latency_ms),
            *latency(c.shadow_latency_ms),
            func.max(c.primary_provider),
            func.max(c.shadow_provider),
        )
        row = (
            await self._session.execute(
                self._filtered(stmt, company_id, **filters)  # type: ignore[arg-type]
            )
        ).one()
        (
            total,
            comparable,
            both_matched,
            both_rejected,
            primary_only,
            shadow_only,
            not_enrolled,
            primary_matched,
            shadow_matched,
            primary_errors,
            shadow_errors,
            shadow_timeouts,
            p_gen,
            p_imp,
            p_gen_acc,
            p_imp_acc,
            s_gen,
            s_imp,
            s_gen_acc,
            s_imp_acc,
            *rest,
        ) = row
        primary_latency, shadow_latency = tuple(rest[0:5]), tuple(rest[5:10])
        primary_name, shadow_name = rest[10], rest[11]

        def stats(values: tuple[Any, ...]) -> LatencyStats:
            n, avg, p50, p95, p99 = values
            return LatencyStats(
                samples=n,
                avg_ms=round(float(avg), 1) if avg is not None else None,
                p50_ms=round(float(p50), 1) if p50 is not None else None,
                p95_ms=round(float(p95), 1) if p95 is not None else None,
                p99_ms=round(float(p99), 1) if p99 is not None else None,
            )

        def labelled(gen: int, imp: int, gen_acc: int, imp_acc: int) -> LabelledMetrics:
            return LabelledMetrics(
                genuine_attempts=gen,
                impostor_attempts=imp,
                true_accepts=gen_acc,
                false_rejects=gen - gen_acc,
                true_rejects=imp - imp_acc,
                false_accepts=imp_acc,
                far=_ratio(imp_acc, imp),
                frr=_ratio(gen - gen_acc, gen),
            )

        return ComparisonSummary(
            total=total,
            comparable=comparable,
            both_matched=both_matched,
            both_rejected=both_rejected,
            primary_only_matched=primary_only,
            shadow_only_matched=shadow_only,
            agreement_pct=_pct(both_matched + both_rejected, comparable),
            shadow_not_enrolled=not_enrolled,
            primary=ProviderReport(
                provider=primary_name,
                matched=primary_matched,
                latency=stats(primary_latency),
                failures=ErrorRates(
                    errors=primary_errors, timeouts=0, error_rate=_ratio(primary_errors, total)
                ),
                labelled=labelled(p_gen, p_imp, p_gen_acc, p_imp_acc),
            ),
            shadow=ProviderReport(
                provider=shadow_name,
                matched=shadow_matched,
                latency=stats(shadow_latency),
                failures=ErrorRates(
                    errors=shadow_errors,
                    timeouts=shadow_timeouts,
                    error_rate=_ratio(shadow_errors, total),
                ),
                labelled=labelled(s_gen, s_imp, s_gen_acc, s_imp_acc),
            ),
        )

    async def label(
        self,
        company_id: UUID,
        comparison_id: UUID,
        ground_truth: Literal["GENUINE", "IMPOSTOR"] | None,
    ) -> ComparisonRead:
        c = FaceVerificationComparison
        row = (
            await self._session.execute(
                select(c).where(c.company_id == company_id, c.id == comparison_id)
            )
        ).scalar_one_or_none()
        if row is None:
            raise NotFoundError("Comparison not found")
        row.ground_truth = ground_truth
        await self._session.flush()
        return (await self._with_employees(company_id, [row]))[0]

    async def _with_employees(
        self, company_id: UUID, rows: Sequence[FaceVerificationComparison]
    ) -> list[ComparisonRead]:
        """Adds who each attempt was made as: a row cannot be judged genuine or not without it."""
        ids = {r.employee_id for r in rows}
        employees = (
            (
                await self._session.execute(
                    select(Employee).where(Employee.company_id == company_id, Employee.id.in_(ids))
                )
            )
            .scalars()
            .all()
        )
        names = {
            e.id: (
                e.employee_code,
                e.display_name or " ".join(p for p in (e.first_name, e.last_name) if p),
            )
            for e in employees
        }
        out = []
        for row in rows:
            code, name = names.get(row.employee_id, (None, None))
            out.append(
                ComparisonRead.model_validate(row).model_copy(
                    update={"employee_code": code, "employee_name": name}
                )
            )
        return out
