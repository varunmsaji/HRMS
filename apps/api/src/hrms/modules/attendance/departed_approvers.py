"""Attendance corrections and overtime must not wait for a manager who has left.

Both keep the manager they were raised for, and only that person can decide the manager step, so a
departure used to leave them open for good: nobody else was accepted, not even the Company Admin.
When the named manager has left, the request goes to the employee's present manager, or to HR when
there is none. That happens

* when a request is raised (`working_approver`);
* when someone leaves, and every night for anything still open (`reroute_departed_approvers`);
* at the moment of deciding, for a request neither of those has reached yet
  (`approver_has_left`, used by the two review services).

A manager who still works here but has no login is a different case and keeps its own path: HR is
told to invite them."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.modules.attendance.models import AttendanceRegularizationRequest, OvertimeRecord
from hrms.modules.attendance.repository import (
    AttendanceRegularizationActionRepository,
    AttendanceRegularizationRequestRepository,
    OvertimeActionRepository,
    OvertimeRecordRepository,
)
from hrms.modules.notification.approvals import (
    OVERTIME_FLOW,
    REGULARIZATION_FLOW,
    notify_approval_change,
)


async def _former(session: AsyncSession, company_id: UUID, ids: set[UUID]) -> set[UUID]:
    from hrms.modules.employee.service import EmployeeService

    return await EmployeeService(session).former_employee_ids(company_id, ids)


async def approver_has_left(
    session: AsyncSession, company_id: UUID, manager_id: UUID | None
) -> bool:
    return manager_id is not None and manager_id in await _former(session, company_id, {manager_id})


async def working_approver(
    session: AsyncSession, company_id: UUID, employee_id: UUID, manager_id: UUID | None
) -> UUID | None:
    """`manager_id` if they still work here, else the employee's manager today, else `None` (the
    request is for HR)."""
    if manager_id is None or not await approver_has_left(session, company_id, manager_id):
        return manager_id
    from hrms.modules.employee.service import EmployeeService

    current = await EmployeeService(session).reporting_manager_today(company_id, employee_id)
    if (
        current is None
        or current in (manager_id, employee_id)
        or await approver_has_left(session, company_id, current)
    ):
        return None
    return current


async def reroute_departed_approvers(session: AsyncSession, company_id: UUID) -> int:
    """Moves every open manager-step request whose manager has left. Safe to run repeatedly: a
    request moved once no longer names a former employee. Returns how many were moved."""
    regularization, overtime = AttendanceRegularizationRequest, OvertimeRecord
    moved = 0
    for model, status, flow in (
        (regularization, "SUBMITTED", REGULARIZATION_FLOW),
        (overtime, "PENDING", OVERTIME_FLOW),
    ):
        rows: list[Any] = list(
            (
                await session.execute(
                    select(model).where(
                        model.company_id == company_id,
                        model.status == status,
                        model.approval_stage == "MANAGER",
                        model.resolved_approver_manager_id.is_not(None),
                    )
                )
            )
            .scalars()
            .all()
        )
        former = await _former(
            session, company_id, {row.resolved_approver_manager_id for row in rows}
        )
        for row in rows:
            if row.resolved_approver_manager_id not in former:
                continue
            approver = await working_approver(
                session, company_id, row.employee_id, row.resolved_approver_manager_id
            )
            if await _move(session, company_id, row, approver):
                moved += 1
                await notify_approval_change(
                    session,
                    flow,
                    company_id=company_id,
                    entity_id=row.id,
                    actor_user_id=None,
                    reassigned_version=row.version,
                )
    return moved


async def _move(session: AsyncSession, company_id: UUID, row: Any, approver: UUID | None) -> bool:
    is_overtime = isinstance(row, OvertimeRecord)
    values = {
        "approval_stage": "MANAGER" if approver is not None else "HR",
        "resolved_approver_manager_id": approver,
    }
    now = datetime.now(UTC)
    if is_overtime:
        updated: Any = await OvertimeRecordRepository().update(
            session,
            company_id=company_id,
            record_id=row.id,
            values=values,
            expected_version=row.version,
            now=now,
        )
    else:
        updated = await AttendanceRegularizationRequestRepository().update(
            session,
            company_id=company_id,
            request_id=row.id,
            values=values,
            expected_version=row.version,
            now=now,
        )
    if updated is None:  # decided by someone in the meantime
        return False
    action = {
        "id": uuid4(),
        "company_id": company_id,
        "action": "APPROVER_UNRESOLVED",
        "actor_user_id": None,
        "actor_employee_id": None,
        "stage": "MANAGER",
        "comment": "The manager has left; moved to "
        + ("their current manager" if approver is not None else "HR"),
    }
    if is_overtime:
        await OvertimeActionRepository().insert(
            session, data={**action, "overtime_record_id": row.id}
        )
    else:
        await AttendanceRegularizationActionRepository().insert(
            session, data={**action, "request_id": row.id}
        )
    return True
