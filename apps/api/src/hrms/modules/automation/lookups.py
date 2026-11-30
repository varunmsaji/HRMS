"""Small read-only lookups shared by the templates. Plain SQL over the owning modules' tables,
every query named by `company_id`; none of them writes."""

from collections.abc import Iterable
from datetime import date
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def company_tz_name(session: AsyncSession, company_id: UUID) -> str:
    value = (
        await session.execute(
            text("SELECT timezone FROM company WHERE id = :cid"), {"cid": company_id}
        )
    ).scalar_one_or_none()
    return str(value) if value else "UTC"


async def reporting_managers(
    session: AsyncSession, company_id: UUID, employee_ids: Iterable[UUID], on_date: date
) -> dict[UUID, UUID]:
    """employee id -> reporting manager's employee id, from the assignment in force on `on_date`."""
    ids = list(employee_ids)
    if not ids:
        return {}
    rows = await session.execute(
        text(
            "SELECT employee_id, reporting_manager_id FROM employee_assignment "
            "WHERE company_id = :cid AND employee_id = ANY(:ids) AND deleted_at IS NULL "
            "AND reporting_manager_id IS NOT NULL AND reporting_manager_id <> employee_id "
            "AND effective_from <= :d AND (effective_to IS NULL OR effective_to >= :d)"
        ),
        {"cid": company_id, "ids": ids, "d": on_date},
    )
    return {r.employee_id: r.reporting_manager_id for r in rows}


async def login_ids(
    session: AsyncSession, company_id: UUID, employee_ids: Iterable[UUID]
) -> dict[UUID, UUID]:
    """employee id -> login (user) id, for employees who have one."""
    ids = list(employee_ids)
    if not ids:
        return {}
    rows = await session.execute(
        text(
            "SELECT id, user_id FROM employee WHERE company_id = :cid AND id = ANY(:ids) "
            "AND user_id IS NOT NULL"
        ),
        {"cid": company_id, "ids": ids},
    )
    return {r.id: r.user_id for r in rows}


async def display_names(
    session: AsyncSession, company_id: UUID, employee_ids: Iterable[UUID]
) -> dict[UUID, str]:
    ids = list(employee_ids)
    if not ids:
        return {}
    rows = await session.execute(
        text(
            "SELECT id, display_name, first_name, last_name FROM employee "
            "WHERE company_id = :cid AND id = ANY(:ids)"
        ),
        {"cid": company_id, "ids": ids},
    )
    out: dict[UUID, str] = {}
    for r in rows:
        out[r.id] = (
            r.display_name or " ".join(p for p in (r.first_name, r.last_name) if p) or "An employee"
        )
    return out


def fmt_date(value: date) -> str:
    return f"{value.day} {value.strftime('%b %Y')}"


def short_list(names: list[str], limit: int = 5) -> str:
    if len(names) <= limit:
        return ", ".join(names)
    return f"{', '.join(names[:limit])} and {len(names) - limit} more"
