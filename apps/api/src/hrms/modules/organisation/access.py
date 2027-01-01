"""Who may *read* the company's structure and its dashboard, without being able to change it.

HR fills in every form with branches, departments, designations, grades, shifts and legal
entities, but the `ORG.*.MANAGE` codes that used to gate those lists also allow editing them, so HR
held none and every list came back 403. Reading is now also open to people who look after employee
records (`EMPLOYEE.VIEW_ALL`, held by HR and branch managers); every write keeps its `MANAGE` code.

The dashboard is the same: `DASHBOARD.COMPANY.VIEW` still opens it for the whole company, and HR
(`EMPLOYEE.CREATE`, the code that marks someone who runs HR rather than reads records) opens it for
the branches assigned to them. Neither needs a new grant, so existing companies are covered."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends

from hrms.core.auth.dependencies import get_current_user
from hrms.core.auth.types import AuthenticatedUser
from hrms.core.errors.base import NotFoundError, PermissionDeniedError
from hrms.core.observability.security_events import security_event
from hrms.core.rbac.dependencies import get_rbac_service
from hrms.core.rbac.service import RbacService
from hrms.core.rbac.types import DataScope, DataScopeLevel
from hrms.modules.employee.permissions import EMPLOYEE_CREATE, EMPLOYEE_VIEW_ALL
from hrms.modules.organisation.permissions import DASHBOARD_COMPANY_VIEW


@dataclass(frozen=True, slots=True)
class OrgReader:
    #: The caller holds the `MANAGE` code: nothing is narrowed or hidden.
    can_manage: bool
    #: The branches a reader is limited to; `None` means every branch. Empty means none at all.
    branch_ids: frozenset[UUID] | None


async def _first_held(
    user: AuthenticatedUser, rbac: RbacService, *codes: str
) -> tuple[str, DataScope]:
    for code in codes:
        scope = await rbac.resolve_data_scope(user.user_id, user.company_id, code)
        if scope.levels:
            return code, scope
    security_event(
        "authorization.denied",
        permission=codes[0],
        user_id=str(user.user_id),
        company_id=str(user.company_id),
    )
    raise PermissionDeniedError(f"Permission {codes[0]} is required", code="PERMISSION_DENIED")


def _branches(scope: DataScope) -> frozenset[UUID] | None:
    return None if DataScopeLevel.COMPANY in scope.levels else scope.branch_ids


def org_reader(manage_code: str) -> Callable[..., Awaitable[OrgReader]]:
    async def dependency(
        user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        rbac: Annotated[RbacService, Depends(get_rbac_service)],
    ) -> OrgReader:
        code, scope = await _first_held(user, rbac, manage_code, EMPLOYEE_VIEW_ALL)
        if code == manage_code:
            return OrgReader(can_manage=True, branch_ids=None)
        return OrgReader(can_manage=False, branch_ids=_branches(scope))

    return dependency


async def dashboard_branches(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    rbac: Annotated[RbacService, Depends(get_rbac_service)],
) -> frozenset[UUID] | None:
    """The branches whose figures the caller's dashboard may count; `None` is the whole company.
    An HR administrator with no branch gets the empty set, and so a dashboard of zeros."""
    code, scope = await _first_held(user, rbac, DASHBOARD_COMPANY_VIEW, EMPLOYEE_CREATE)
    return None if code == DASHBOARD_COMPANY_VIEW else _branches(scope)


def chosen_branches(
    allowed: frozenset[UUID] | None, branch_id: UUID | None
) -> frozenset[UUID] | None:
    """The dashboard's branch filter inside what the caller may see. A branch outside it is the
    same 404 as one that does not exist."""
    if branch_id is None:
        return allowed
    if allowed is not None and branch_id not in allowed:
        raise NotFoundError("Resource not found")
    return frozenset({branch_id})
