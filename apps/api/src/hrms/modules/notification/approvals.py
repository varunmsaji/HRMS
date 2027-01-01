"""Notifications for the staged approval workflows (leave, attendance regularization, overtime).

All three store a request the same way: `employee_id`, `status`, `approval_stage`
(`MANAGER` | `HOD` | `HR` | NULL once decided) and the reviewers snapshotted at submit time. So one
function, called by the owning service right after each state change, works out who to tell
from the row as it now stands:

* still awaiting a decision -> the reviewer(s) of the current stage: the snapshotted manager or
  department head, or for the HR stage everyone who can act on it: company-wide holders of the
  module's approve permission, and HR limited to assigned branches when the employee is in one
  of them (the same people the API lets act on it). When the named manager or head has no login
  nobody can decide, so the people who can remove the obstacle are told that instead;
* decided (approved / applied / rejected / cancelled) -> the employee.

Earlier "awaiting your approval" notifications for the request are marked read first, so the
previous stage's reviewer is not left with a stale call to action. Whoever performed the action
is never notified about their own action.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.modules.notification.producer import (
    employee_name,
    employee_user_id,
    notify,
    reviewer_user_ids_for_employee,
    settle,
)
from hrms.modules.notification.types import (
    AUTOMATION_APPROVAL_PENDING,
    LEAVE_APPROVAL_REQUESTED,
    LEAVE_DECIDED,
    OVERTIME_APPROVAL_REQUESTED,
    OVERTIME_DECIDED,
    REGULARIZATION_APPROVAL_REQUESTED,
    REGULARIZATION_DECIDED,
    NotificationType,
)

#: Status -> the word used in "Your leave request was ...". `APPLIED` is a regularization that
#: was approved and then written onto the attendance day.
_DECIDED = {
    "APPROVED": "approved",
    "APPLIED": "approved",
    "REJECTED": "rejected",
    "CANCELLED": "cancelled",
}


def fmt_date(value: date) -> str:
    return f"{value.day} {value.strftime('%b %Y')}"


def _days(value: Any) -> str:
    n = float(value)
    shown = f"{n:g}"
    return f"{shown} day" if n == 1 else f"{shown} days"


def _minutes(value: int) -> str:
    hours, minutes = divmod(int(value), 60)
    if hours and minutes:
        return f"{hours}h {minutes}m"
    return f"{hours}h" if hours else f"{minutes}m"


@dataclass(frozen=True)
class ApprovalFlow:
    #: Trusted table name (only ever one of the constants below), never user input.
    table: str
    entity_type: str
    noun: str
    path: str
    approve_permission: str
    pending: NotificationType
    decided: NotificationType
    extra_columns: str
    describe: Callable[[Any], str]
    #: When the stage's approver has no login: who can get it moving again, and how.
    unblock_permission: str
    unblock_hint: str
    #: The way forward is a login for the approver, so it takes access to them, not the employee.
    unblock_is_invite: bool = False
    has_hod: bool = False

    @property
    def blocked_title(self) -> str:
        return f"{self.noun[0].upper()}{self.noun[1:]} can't be approved yet"

    def link(self, request_id: Any, blocked_on: UUID | None) -> tuple[str, str]:
        """Where the alert leads, and its label: the approver to invite, else the request."""
        if blocked_on is not None and self.unblock_is_invite:
            return f"/app/employees/{blocked_on}", "Open manager"
        return f"{self.path}/{request_id}", "Review"


#: These requests cannot be handed to someone else, so the manager needs a login.
_INVITE_HINT = "The reporting manager has no login. Invite them so that they can decide."

LEAVE_FLOW = ApprovalFlow(
    table="leave_application",
    entity_type="leave_application",
    noun="leave request",
    path="/app/leave-applications",
    approve_permission="LEAVE.APPLICATION_APPROVE",
    unblock_permission="LEAVE.APPLICATION_REASSIGN",
    unblock_hint="The approver has no login. Assign another approver.",
    pending=LEAVE_APPROVAL_REQUESTED,
    decided=LEAVE_DECIDED,
    extra_columns="start_date, end_date, total_days",
    describe=lambda r: (
        f"{_days(r.total_days)} of leave on {fmt_date(r.start_date)}"
        if r.start_date == r.end_date
        else f"{_days(r.total_days)} of leave, {fmt_date(r.start_date)} to {fmt_date(r.end_date)}"
    ),
    has_hod=True,
)

REGULARIZATION_FLOW = ApprovalFlow(
    table="attendance_regularization_request",
    entity_type="attendance_regularization_request",
    noun="attendance correction",
    path="/app/regularizations",
    approve_permission="ATTENDANCE.REGULARIZATION_APPROVE",
    unblock_permission="EMPLOYEE.INVITE",
    unblock_hint=_INVITE_HINT,
    unblock_is_invite=True,
    pending=REGULARIZATION_APPROVAL_REQUESTED,
    decided=REGULARIZATION_DECIDED,
    extra_columns="attendance_date",
    describe=lambda r: f"Attendance correction for {fmt_date(r.attendance_date)}",
)

OVERTIME_FLOW = ApprovalFlow(
    table="overtime_record",
    entity_type="overtime_record",
    noun="overtime",
    path="/app/overtime",
    approve_permission="ATTENDANCE.OVERTIME_APPROVE",
    unblock_permission="EMPLOYEE.INVITE",
    unblock_hint=_INVITE_HINT,
    unblock_is_invite=True,
    pending=OVERTIME_APPROVAL_REQUESTED,
    decided=OVERTIME_DECIDED,
    extra_columns="attendance_date, minutes_detected",
    describe=lambda r: (
        f"{_minutes(r.minutes_detected)} of overtime on {fmt_date(r.attendance_date)}"
    ),
)


def named_approver(flow: ApprovalFlow, row: Any) -> UUID | None:
    """The one employee who can decide the current stage; None at the HR stage."""
    if row.approval_stage == "MANAGER":
        return row.resolved_approver_manager_id  # type: ignore[no-any-return]
    if row.approval_stage == "HOD" and flow.has_hod:
        return row.resolved_department_head_id  # type: ignore[no-any-return]
    return None


async def _reviewers_and_blocked(
    session: AsyncSession, flow: ApprovalFlow, company_id: UUID, row: Any
) -> tuple[list[UUID], UUID | None]:
    """Who to tell, and the approver the request is stuck on when that person has no login."""
    approver = named_approver(flow, row)
    if approver is not None and flow.unblock_is_invite:
        from hrms.modules.employee.service import EmployeeService

        if await EmployeeService(session).former_employee_ids(company_id, {approver}):
            approver = None  # the manager has left, so HR decides (`departed_approvers.py`)
    if approver is not None:
        user_id = await employee_user_id(session, company_id, approver)
        if user_id is not None:
            return [user_id], None
    # The people who can act on it: company-wide holders, and HR limited to the employee's branch.
    blocked = approver is not None
    subject = approver if approver is not None and flow.unblock_is_invite else row.employee_id
    people = await reviewer_user_ids_for_employee(
        session,
        company_id,
        flow.unblock_permission if blocked else flow.approve_permission,
        subject,
    )
    return people, approver


async def _stage_reviewers(
    session: AsyncSession, flow: ApprovalFlow, company_id: UUID, row: Any
) -> list[UUID]:
    return (await _reviewers_and_blocked(session, flow, company_id, row))[0]


async def notify_approval_change(
    session: AsyncSession,
    flow: ApprovalFlow,
    *,
    company_id: UUID,
    entity_id: UUID,
    actor_user_id: UUID | None,
    reassigned_version: int | None = None,
) -> None:
    """Call after every state change of a request in `flow` (submit, stage approval, final
    approval, rejection, cancellation, reviewer reassignment). A reassignment passes the request's
    new version: the stage stays the same, and a reviewer who gets the request back must be told
    again."""
    hod = ", resolved_department_head_id" if flow.has_hod else ""
    row = (
        await session.execute(
            text(
                f"SELECT employee_id, status, approval_stage, resolved_approver_manager_id{hod},"
                f" {flow.extra_columns} FROM {flow.table} WHERE id = :id AND company_id = :cid"
            ),
            {"id": entity_id, "cid": company_id},
        )
    ).first()
    if row is None:
        return

    await settle(
        session,
        company_id=company_id,
        entity_type=flow.entity_type,
        entity_id=entity_id,
        # The automation reminder about the same request goes stale at the same moment.
        types=(flow.pending, AUTOMATION_APPROVAL_PENDING),
    )
    employee_user = await employee_user_id(session, company_id, row.employee_id)
    summary = flow.describe(row)
    action_url = f"{flow.path}/{entity_id}"

    outcome = _DECIDED.get(row.status)
    if outcome is not None:
        await notify(
            session,
            company_id=company_id,
            recipients=[employee_user],
            exclude=[actor_user_id],
            type=flow.decided,
            title=f"Your {flow.noun} was {outcome}",
            body=f"{summary}.",
            dedupe_key=f"{flow.decided.code}:{entity_id}:{outcome}",
            entity_type=flow.entity_type,
            entity_id=entity_id,
            action_url=action_url,
            action_label="View",
            metadata={"status": row.status},
        )
        return

    if row.approval_stage is None:
        return
    reviewers, blocked_on = await _reviewers_and_blocked(session, flow, company_id, row)
    action_url, action_label = flow.link(entity_id, blocked_on)
    dedupe_key = f"{flow.pending.code}:{entity_id}:{row.approval_stage}"
    if reassigned_version is not None:
        dedupe_key += f":v{reassigned_version}"
    name = await employee_name(session, company_id, row.employee_id)
    await notify(
        session,
        company_id=company_id,
        recipients=reviewers,
        exclude=[actor_user_id, employee_user],
        type=flow.pending,
        title=(
            flow.blocked_title
            if blocked_on is not None
            else f"{flow.noun[0].upper()}{flow.noun[1:]} awaiting your approval"
        ),
        body=f"{name}: {summary}." + (f" {flow.unblock_hint}" if blocked_on is not None else ""),
        dedupe_key=dedupe_key,
        entity_type=flow.entity_type,
        entity_id=entity_id,
        action_url=action_url,
        action_label=action_label,
        metadata={"stage": row.approval_stage},
    )
