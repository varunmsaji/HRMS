"""Small read-only lookups shared by the templates. Plain SQL over the owning modules' tables,
every query named by `company_id`; none of them writes."""

from collections.abc import Iterable
from datetime import date
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class TimezoneUnavailableError(Exception):
    """The company has no usable timezone, so "today" cannot be decided."""


async def company_tz_raw(session: AsyncSession, company_id: UUID) -> str:
    """The stored timezone text exactly as it is (possibly blank), for showing and diagnosing."""
    value = (
        await session.execute(
            text("SELECT timezone FROM company WHERE id = :cid"), {"cid": company_id}
        )
    ).scalar_one_or_none()
    return value if isinstance(value, str) else ""


async def company_tz_name(session: AsyncSession, company_id: UUID) -> str:
    """The company's IANA timezone name. Raises `TimezoneUnavailableError` when it is blank or not
    a zone this system knows: a business date is never decided by guessing (no fallback to UTC)."""
    value = await company_tz_raw(session, company_id)
    try:
        ZoneInfo(value)
    except Exception as exc:  # noqa: BLE001 - blank, malformed or unknown all mean "unusable"
        raise TimezoneUnavailableError(value) from exc
    return value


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


async def openable_by(
    session: AsyncSession,
    company_id: UUID,
    employee_ids: Iterable[UUID],
    user_ids: Iterable[UUID],
) -> dict[UUID, frozenset[UUID] | None]:
    """For each user, which of `employee_ids` they may open (`GET /employees/{id}`).

    The same rule the employee screen applies, not a second one: the user's `EMPLOYEE.VIEW` scope,
    turned into visible employee ids by `EmployeeService.resolve_visible_employee_ids` (company,
    admin-assigned branches, reportees, own record). A user without the permission, or whose scope
    reaches none of the employees, gets an empty set (fails closed). `None` means every employee
    (a company-wide grant). Read-only; two or three queries per user, however many employees."""
    from hrms.core.rbac.service import RbacService
    from hrms.modules.employee.service import EmployeeService
    from hrms.modules.identity.permissions import EMPLOYEE_VIEW

    wanted = frozenset(employee_ids)
    rbac, employees = RbacService(session), EmployeeService(session)
    out: dict[UUID, frozenset[UUID] | None] = {}
    for user_id in dict.fromkeys(user_ids):
        scope = await rbac.resolve_data_scope(user_id, company_id, EMPLOYEE_VIEW)
        caller = await employees.resolve_employee_id_for_user(company_id, user_id)
        visible = await employees.resolve_visible_employee_ids(company_id, scope, caller)
        out[user_id] = None if visible is None else wanted & visible
    return out


async def confirmers_by_employee(
    session: AsyncSession,
    company_id: UUID,
    employee_ids: Iterable[UUID],
    holders: Iterable[UUID],
    permission_code: str,
) -> dict[UUID, set[UUID]]:
    """employee id -> holders of `permission_code` who can act on that employee.

    The rule of `notification.producer.reviewer_user_ids_for_employee`, computed for all employees
    at once: a genuine company-wide grant covers everyone; an HR whose company grant was narrowed
    to assigned branches covers only employees currently placed at one of them; anyone else covers
    nobody. Without this, `permission_holder_user_ids` names every holder of the role's grant,
    including branch-limited HR for other branches."""
    from hrms.core.rbac.service import RbacService
    from hrms.core.rbac.types import DataScopeLevel
    from hrms.modules.employee.service import EmployeeService

    ids = list(dict.fromkeys(employee_ids))
    rbac, employees = RbacService(session), EmployeeService(session)
    covered: dict[UUID, set[UUID]] = {e: set() for e in ids}
    for user_id in dict.fromkeys(holders):
        scope = await rbac.resolve_data_scope(user_id, company_id, permission_code)
        if DataScopeLevel.COMPANY in scope.levels:
            reach: set[UUID] = set(ids)
        elif scope.company_grant_restricted:
            reach = await employees.employee_ids_in_assigned_branches(company_id, ids, scope)
        else:
            continue
        for employee_id in reach:
            covered[employee_id].add(user_id)
    return covered


async def pending_reviewers(
    session: AsyncSession, company_id: UUID, flow: Any, rows: list[Any]
) -> tuple[dict[UUID, list[UUID]], dict[UUID, UUID]]:
    """request id -> the people who can act on it now, for a whole batch of requests; and, for
    each request stuck because its approver has no login, that approver.

    The same answer `notification.approvals._stage_reviewers` gives one request at a time, in a
    fixed number of queries however many requests there are (that function costs several queries
    per request, and for the HR stage a scope lookup per HR user per request):

    * the MANAGER stage's resolved approver, or the HOD stage's resolved department head, when that
      person has a login;
    * otherwise the holders of the flow's approve permission (the HR stage) or of its unblock
      permission (a reviewer with no login) who can act on that employee - or on the reviewer,
      when the way forward is to invite them: a company-wide grant, or HR whose grant was narrowed
      to assigned branches and who covers that person's current branch.

    `test_pending_reviewers_match_the_per_request_helper` proves the two agree."""
    from hrms.modules.notification.approvals import named_approver

    snapshot_of = {row.id: named_approver(flow, row) for row in rows}
    logins = await login_ids(session, company_id, {s for s in snapshot_of.values() if s})
    out: dict[UUID, list[UUID]] = {}
    fallback: dict[
        str, dict[UUID, UUID]
    ] = {}  # permission -> request id -> whom it takes access to
    blocked: dict[UUID, UUID] = {}
    for row in rows:
        snapshot = snapshot_of[row.id]
        if snapshot is not None and snapshot in logins:
            out[row.id] = [logins[snapshot]]
            continue
        if snapshot is not None:
            blocked[row.id] = snapshot
        permission = flow.approve_permission if snapshot is None else flow.unblock_permission
        fallback.setdefault(permission, {})[row.id] = (
            snapshot if snapshot is not None and flow.unblock_is_invite else row.employee_id
        )
    for permission, requests in fallback.items():
        from hrms.modules.notification.producer import permission_holder_user_ids

        holders = await permission_holder_user_ids(session, company_id, permission)
        covered = await confirmers_by_employee(
            session, company_id, set(requests.values()), holders, permission
        )
        for request_id, employee_id in requests.items():
            out[request_id] = [u for u in holders if u in covered[employee_id]]
    return out, blocked
