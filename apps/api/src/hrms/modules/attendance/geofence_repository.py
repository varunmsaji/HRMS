"""Persistence for geofencing: extra workplace authorisations and the attempt log.

Every query carries an explicit `company_id` filter in addition to row-level security."""

from collections.abc import Collection
from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, and_, delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.modules.attendance.models import EmployeeWorkplaceAuthorization, GeofenceAttempt


def in_force_on(day: date) -> ColumnElement[bool]:
    """The authorisation covers `day` (a company-local date; both ends inclusive)."""
    row = EmployeeWorkplaceAuthorization
    return and_(or_(row.effective_from.is_(None), row.effective_from <= day), not_expired_on(day))


def not_expired_on(day: date) -> ColumnElement[bool]:
    row = EmployeeWorkplaceAuthorization
    return or_(row.effective_to.is_(None), row.effective_to >= day)


class GeofenceRepository:
    # -- authorisations ----------------------------------------------------------------------

    async def list_authorizations(
        self,
        session: AsyncSession,
        *,
        company_id: UUID,
        visible_employee_ids: frozenset[UUID] | None = None,
        employee_id: UUID | None = None,
        branch_id: UUID | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> tuple[list[EmployeeWorkplaceAuthorization], int]:
        stmt = select(EmployeeWorkplaceAuthorization).where(
            EmployeeWorkplaceAuthorization.company_id == company_id
        )
        if visible_employee_ids is not None:
            stmt = stmt.where(EmployeeWorkplaceAuthorization.employee_id.in_(visible_employee_ids))
        if employee_id is not None:
            stmt = stmt.where(EmployeeWorkplaceAuthorization.employee_id == employee_id)
        if branch_id is not None:
            stmt = stmt.where(EmployeeWorkplaceAuthorization.branch_id == branch_id)
        total = (
            await session.execute(select(func.count()).select_from(stmt.subquery()))
        ).scalar_one()
        stmt = (
            stmt.order_by(
                EmployeeWorkplaceAuthorization.created_at, EmployeeWorkplaceAuthorization.id
            )
            .limit(limit)
            .offset(offset)
        )
        return list((await session.execute(stmt)).scalars()), total

    async def authorized_branch_ids(
        self,
        session: AsyncSession,
        *,
        company_id: UUID,
        employee_id: UUID,
        days: Collection[date],
    ) -> list[UUID]:
        """Extra workplaces in force on any of `days`."""
        stmt = select(EmployeeWorkplaceAuthorization.branch_id).where(
            EmployeeWorkplaceAuthorization.company_id == company_id,
            EmployeeWorkplaceAuthorization.employee_id == employee_id,
            or_(*(in_force_on(day) for day in days)),
        )
        return list((await session.execute(stmt)).scalars())

    async def get_authorization(
        self, session: AsyncSession, *, company_id: UUID, authorization_id: UUID
    ) -> EmployeeWorkplaceAuthorization | None:
        stmt = select(EmployeeWorkplaceAuthorization).where(
            EmployeeWorkplaceAuthorization.company_id == company_id,
            EmployeeWorkplaceAuthorization.id == authorization_id,
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    async def insert_authorization(
        self, session: AsyncSession, *, data: dict[str, Any]
    ) -> EmployeeWorkplaceAuthorization:
        row = EmployeeWorkplaceAuthorization(**data)
        session.add(row)
        await session.flush()
        return row

    async def set_authorization_dates(
        self,
        session: AsyncSession,
        *,
        row: EmployeeWorkplaceAuthorization,
        effective_from: date | None,
        effective_to: date | None,
    ) -> None:
        row.effective_from = effective_from
        row.effective_to = effective_to
        await session.flush()

    async def bulk_grant(
        self,
        session: AsyncSession,
        *,
        company_id: UUID,
        rows: list[dict[str, Any]],
        effective_from: date | None,
        effective_to: date | None,
        today: date,
    ) -> tuple[set[tuple[UUID, UUID]], set[tuple[UUID, UUID]]]:
        """Insert the missing (employee, branch) pairs and give expired ones the new dates.
        Returns the (created, renewed) pairs; a pair already current or upcoming is untouched."""
        table = EmployeeWorkplaceAuthorization
        employee_ids = {r["employee_id"] for r in rows}
        branch_ids = {r["branch_id"] for r in rows}
        renewed = await session.execute(
            update(table)
            .where(
                table.company_id == company_id,
                table.employee_id.in_(employee_ids),
                table.branch_id.in_(branch_ids),
                table.effective_to < today,
            )
            .values(effective_from=effective_from, effective_to=effective_to)
            .returning(table.employee_id, table.branch_id)
            .execution_options(synchronize_session=False)
        )
        renewed_pairs = {(e, b) for e, b in renewed.all()}
        created_pairs: set[tuple[UUID, UUID]] = set()
        for start in range(0, len(rows), 1000):
            created = await session.execute(
                pg_insert(table)
                .values(rows[start : start + 1000])
                .on_conflict_do_nothing(
                    index_elements=[table.company_id, table.employee_id, table.branch_id]
                )
                .returning(table.employee_id, table.branch_id)
            )
            created_pairs |= {(e, b) for e, b in created.all()}
        return created_pairs, renewed_pairs

    async def delete_authorization(
        self, session: AsyncSession, *, company_id: UUID, authorization_id: UUID
    ) -> None:
        await session.execute(
            delete(EmployeeWorkplaceAuthorization).where(
                EmployeeWorkplaceAuthorization.company_id == company_id,
                EmployeeWorkplaceAuthorization.id == authorization_id,
            )
        )

    async def authorization_counts_by_branch(
        self,
        session: AsyncSession,
        *,
        company_id: UUID,
        today: date,
        include_upcoming: bool,
        visible_employee_ids: frozenset[UUID] | None = None,
    ) -> dict[UUID, int]:
        """Authorisations per branch, never the expired ones. `include_upcoming` also counts those
        that have not started: they would be stranded if the branch were switched off."""
        in_scope = not_expired_on(today) if include_upcoming else in_force_on(today)
        stmt = (
            select(EmployeeWorkplaceAuthorization.branch_id, func.count())
            .where(EmployeeWorkplaceAuthorization.company_id == company_id, in_scope)
            .group_by(EmployeeWorkplaceAuthorization.branch_id)
        )
        if visible_employee_ids is not None:
            stmt = stmt.where(EmployeeWorkplaceAuthorization.employee_id.in_(visible_employee_ids))
        return {branch_id: count for branch_id, count in (await session.execute(stmt)).all()}

    # -- attempts ----------------------------------------------------------------------------

    async def insert_attempt(
        self, session: AsyncSession, *, data: dict[str, Any]
    ) -> GeofenceAttempt:
        row = GeofenceAttempt(**data)
        session.add(row)
        await session.flush()
        return row

    async def list_attempts(
        self,
        session: AsyncSession,
        *,
        company_id: UUID,
        employee_id: UUID | None = None,
        visible_employee_ids: frozenset[UUID] | None = None,
        accepted: bool | None = None,
        outcome: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[GeofenceAttempt], int]:
        conditions = [GeofenceAttempt.company_id == company_id]
        if employee_id is not None:
            conditions.append(GeofenceAttempt.employee_id == employee_id)
        if visible_employee_ids is not None:
            # None = COMPANY scope (no filter); an empty set sees nothing.
            conditions.append(GeofenceAttempt.employee_id.in_(visible_employee_ids))
        if accepted is not None:
            conditions.append(GeofenceAttempt.accepted == accepted)
        if outcome is not None:
            conditions.append(GeofenceAttempt.outcome == outcome)
        if since is not None:
            conditions.append(GeofenceAttempt.created_at >= since)
        if until is not None:
            conditions.append(GeofenceAttempt.created_at < until)
        base = select(GeofenceAttempt).where(and_(*conditions))
        total = (
            await session.execute(select(func.count()).select_from(base.subquery()))
        ).scalar_one()
        stmt = (
            base.order_by(GeofenceAttempt.created_at.desc(), GeofenceAttempt.id)
            .limit(limit)
            .offset(offset)
        )
        return list((await session.execute(stmt)).scalars()), total

    async def purge_attempts_before(
        self, session: AsyncSession, *, company_id: UUID, cutoff: datetime
    ) -> int:
        result = await session.execute(
            delete(GeofenceAttempt).where(
                GeofenceAttempt.company_id == company_id, GeofenceAttempt.created_at < cutoff
            )
        )
        return int(result.rowcount or 0)  # type: ignore[attr-defined]
