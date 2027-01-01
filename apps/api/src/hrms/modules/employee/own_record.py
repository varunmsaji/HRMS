"""Nobody in HR changes their own pay, bank account, leave balance or job placement.

Those writes check that the caller may make the change and that the person is inside their scope.
An HR administrator is usually an employee of a branch they look after, so both were true of
their own record. A second person now has to do it: another HR administrator, or the Company
Admin. The Company Admin is exempt, since a sole owner on their own payroll has nobody above
them."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.errors.base import PermissionDeniedError
from hrms.core.rbac.service import RbacRepository
from hrms.modules.employee.models import Employee

_COMPANY_ADMIN = "COMPANY_ADMIN"


class OwnRecordChangeError(PermissionDeniedError):
    def __init__(self) -> None:
        super().__init__(
            "You cannot change your own pay, bank, leave balance or job details. "
            "Ask another HR administrator or the Company Admin.",
            code="OWN_RECORD_CHANGE_NOT_ALLOWED",
        )


async def is_own_record(
    session: AsyncSession, *, company_id: UUID, employee_id: UUID, actor_user_id: UUID | None
) -> bool:
    """True when `actor_user_id` may not make a pay-affecting change for `employee_id` because it
    is themselves. Compared through the employee's login, not the `employee_id` in the session
    token, which can predate the link. `actor_user_id=None` is the system acting."""
    if actor_user_id is None:
        return False
    linked_user_id = await session.scalar(
        select(Employee.user_id).where(
            Employee.company_id == company_id, Employee.id == employee_id
        )
    )
    if linked_user_id is None or linked_user_id != actor_user_id:
        return False
    return not await RbacRepository().holds_role(
        session, user_id=actor_user_id, company_id=company_id, role_code=_COMPANY_ADMIN
    )


async def refuse_own_record_change(
    session: AsyncSession, *, company_id: UUID, employee_id: UUID, actor_user_id: UUID | None
) -> None:
    if await is_own_record(
        session, company_id=company_id, employee_id=employee_id, actor_user_id=actor_user_id
    ):
        raise OwnRecordChangeError()
