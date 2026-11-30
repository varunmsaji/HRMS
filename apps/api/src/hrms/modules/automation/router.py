"""HTTP routes for the Automation Centre. Thin layer: permission, tenant, call the service.

`AUTOMATION.VIEW` reads (library, rules, history, stats, dry run); `AUTOMATION.MANAGE` changes
rules and retries runs. Both are company-wide only: a caller limited to assigned branches is
refused, because a rule acts across the whole company and its history names people from every
branch.
"""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.auth.dependencies import get_current_user
from hrms.core.auth.types import AuthenticatedUser
from hrms.core.db.session import get_session
from hrms.core.errors.base import PermissionDeniedError
from hrms.core.rbac.dependencies import require_permission
from hrms.core.rbac.service import BRANCH_RESTRICTED_ROLE_CODES, RbacRepository
from hrms.core.rbac.types import DataScope
from hrms.core.tenancy.context import TenantContext, current_request_id
from hrms.core.tenancy.dependencies import get_tenant_context
from hrms.modules.automation.permissions import AUTOMATION_MANAGE, AUTOMATION_VIEW
from hrms.modules.automation.schemas import (
    DryRunRead,
    DryRunRequest,
    ExecutionRead,
    RuleRead,
    RuleSave,
    StatsRead,
    TemplateRead,
    Visibility,
)
from hrms.modules.automation.service import AutomationService
from hrms.modules.identity.schemas import build_meta
from hrms.shared.if_match import parse_if_match
from hrms.shared.pagination import (
    DataEnvelope,
    ListEnvelope,
    PageParams,
    ResponseMeta,
    build_pagination_meta,
    pagination_params,
)

router = APIRouter(tags=["automation"])


def _company_wide(scope: DataScope) -> DataScope:
    if scope.is_branch_restricted:
        raise PermissionDeniedError(
            "Automation is not available for branch-restricted access",
            code="BRANCH_RESTRICTED_AUTOMATION",
        )
    return scope


async def view_access(
    scope: Annotated[DataScope, Depends(require_permission(AUTOMATION_VIEW))],
) -> DataScope:
    return _company_wide(scope)


async def manage_access(
    scope: Annotated[DataScope, Depends(require_permission(AUTOMATION_MANAGE))],
) -> DataScope:
    return _company_wide(scope)


async def visibility_of(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session, scope="function")],
) -> Visibility:
    """How much of the runs the caller may see. Decided on the server for every request.

    * `FULL` (history, previews, counts, people): the company administrator, and a custom role
      holding the permission (honoured as granted, as RBAC does).
    * `STATUS` (each rule's last-run status only, no counts, history, preview or people): a
      company-wide HR administrator, meaning the system HR administrator with no branch
      assignment (`user_branch_access`).
    * `NONE` (rule settings only: no status, no counts, nothing about runs): a branch-limited
      HR administrator (one or more assigned branches) and every branch manager.

    The HR and branch-manager roles are limited to assigned branches everywhere else, but that
    narrowing is only applied to the EMPLOYEE., ATTENDANCE., LEAVE. and ONBOARDING. permissions,
    so an `AUTOMATION.VIEW` grant would otherwise show every branch's employees. Automation
    records are not attributed to a branch, so no branch-scoped figure exists either. A user who
    holds a restricted role is never promoted by also holding another role, except
    `COMPANY_ADMIN`."""
    repo = RbacRepository()
    held = {
        code: await repo.holds_role(
            session, user_id=user.user_id, company_id=user.company_id, role_code=code
        )
        for code in ("COMPANY_ADMIN", *sorted(BRANCH_RESTRICTED_ROLE_CODES))
    }
    if held["COMPANY_ADMIN"]:
        return Visibility.FULL
    if not any(held[c] for c in BRANCH_RESTRICTED_ROLE_CODES):
        return Visibility.FULL
    if held["BRANCH_MANAGER"]:
        return Visibility.NONE
    branches = await repo.list_live_branch_ids(
        session, user_id=user.user_id, company_id=user.company_id
    )
    return Visibility.NONE if branches else Visibility.STATUS


Seen = Annotated[Visibility, Depends(visibility_of)]


async def person_detail_access(visibility: Seen) -> None:
    """Refuses a caller who may not see run detail, before anything is read.

    A dependency, so it runs ahead of query-string and body validation and ahead of every lookup:
    a refusal is identical whatever filter, page, template code or execution id was sent, so none
    of them can be used to probe (no empty page that reveals "zero", no 404 versus 409 that
    reveals which ids exist)."""
    if visibility is not Visibility.FULL:
        raise PermissionDeniedError(
            "Run history and previews are not available for your access level",
            code="AUTOMATION_DETAILS_RESTRICTED",
        )


PersonDetail = Annotated[None, Depends(person_detail_access)]


def get_automation_service(
    session: Annotated[AsyncSession, Depends(get_session, scope="function")],
) -> AutomationService:
    return AutomationService(session)


Service = Annotated[AutomationService, Depends(get_automation_service)]
Tenant = Annotated[TenantContext, Depends(get_tenant_context)]


def _meta() -> ResponseMeta:
    return build_meta(current_request_id() or "unknown")


@router.get("/automation/templates", status_code=status.HTTP_200_OK)
async def list_templates(
    tenant: Tenant,
    _scope: Annotated[object, Depends(view_access)],
    service: Service,
    seen: Seen,
) -> DataEnvelope[list[TemplateRead]]:
    """The template library with this company's rule (if any) and last run for each."""
    return DataEnvelope(
        data=await service.list_templates(tenant.company_id, visibility=seen), meta=_meta()
    )


@router.get("/automation/templates/{code}", status_code=status.HTTP_200_OK)
async def get_template(
    code: str,
    tenant: Tenant,
    _scope: Annotated[object, Depends(view_access)],
    service: Service,
    seen: Seen,
) -> DataEnvelope[TemplateRead]:
    return DataEnvelope(
        data=await service.get_template(tenant.company_id, code, visibility=seen), meta=_meta()
    )


@router.put("/automation/rules/{code}", status_code=status.HTTP_200_OK)
async def save_rule(
    code: str,
    body: RuleSave,
    request: Request,
    tenant: Tenant,
    _scope: Annotated[object, Depends(manage_access)],
    service: Service,
    if_match: Annotated[str | None, Header(alias="If-Match")] = None,
) -> DataEnvelope[RuleRead]:
    """Creates the company's rule for this template (disabled) or changes its parameters.
    Changing an existing rule needs `If-Match`."""
    data = await service.save_rule(
        tenant.company_id,
        code,
        body.params,
        expected_version=parse_if_match(if_match) if if_match is not None else None,
        actor_user_id=tenant.user_id,
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    return DataEnvelope(data=data, meta=_meta())


async def _toggle(
    code: str,
    enabled: bool,
    request: Request,
    if_match: str,
    tenant: TenantContext,
    service: AutomationService,
) -> DataEnvelope[RuleRead]:
    data = await service.set_enabled(
        tenant.company_id,
        code,
        enabled,
        expected_version=parse_if_match(if_match),
        actor_user_id=tenant.user_id,
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    return DataEnvelope(data=data, meta=_meta())


@router.post("/automation/rules/{code}/enable", status_code=status.HTTP_200_OK)
async def enable_rule(
    code: str,
    request: Request,
    if_match: Annotated[str, Header(alias="If-Match")],
    tenant: Tenant,
    _scope: Annotated[object, Depends(manage_access)],
    service: Service,
) -> DataEnvelope[RuleRead]:
    return await _toggle(code, True, request, if_match, tenant, service)


@router.post("/automation/rules/{code}/disable", status_code=status.HTTP_200_OK)
async def disable_rule(
    code: str,
    request: Request,
    if_match: Annotated[str, Header(alias="If-Match")],
    tenant: Tenant,
    _scope: Annotated[object, Depends(manage_access)],
    service: Service,
) -> DataEnvelope[RuleRead]:
    return await _toggle(code, False, request, if_match, tenant, service)


@router.post("/automation/templates/{code}/dry-run", status_code=status.HTTP_200_OK)
async def dry_run(
    code: str,
    tenant: Tenant,
    _scope: Annotated[object, Depends(view_access)],
    service: Service,
    _detail: PersonDetail,
    body: DryRunRequest | None = None,
) -> DataEnvelope[DryRunRead]:
    """Shows who would be told today, and what they would be told. Sends and saves nothing;
    returns at most 50 people and only how many recipients each would have. Not available to a
    caller who may not see people (`person_detail_access`)."""
    data = await service.dry_run(tenant.company_id, code, body.params if body else None)
    return DataEnvelope(data=data, meta=_meta())


@router.get("/automation/executions", status_code=status.HTTP_200_OK)
async def list_executions(
    tenant: Tenant,
    _scope: Annotated[object, Depends(view_access)],
    service: Service,
    _detail: PersonDetail,
    page: Annotated[PageParams, Depends(pagination_params)],
    template_code: Annotated[str | None, Query(max_length=64)] = None,
    status_filter: Annotated[
        str | None,
        Query(
            alias="status",
            pattern="^(PENDING|RUNNING|SUCCEEDED|PARTIAL|FAILED|SKIPPED|DEAD)$",
        ),
    ] = None,
    kind: Annotated[str | None, Query(pattern="^(sweep|subject)$")] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
) -> ListEnvelope[ExecutionRead]:
    rows, total = await service.list_executions(
        tenant.company_id,
        page,
        template_code=template_code,
        status=status_filter,
        kind=kind,
        date_from=date_from,
        date_to=date_to,
    )
    return ListEnvelope(
        data=rows,
        pagination=build_pagination_meta(page, total=total),
        meta=_meta(),
    )


@router.post("/automation/executions/{execution_id}/retry", status_code=status.HTTP_200_OK)
async def retry_execution(
    execution_id: UUID,
    request: Request,
    tenant: Tenant,
    _scope: Annotated[object, Depends(manage_access)],
    _detail: PersonDetail,
    service: Service,
) -> DataEnvelope[ExecutionRead]:
    """Retries one failed run. Anything that already succeeded is not sent again."""
    data = await service.retry(
        tenant.company_id,
        execution_id,
        actor_user_id=tenant.user_id,
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    return DataEnvelope(data=data, meta=_meta())


@router.get("/automation/stats", status_code=status.HTTP_200_OK)
async def stats(
    tenant: Tenant,
    _scope: Annotated[object, Depends(view_access)],
    service: Service,
    seen: Seen,
    days: Annotated[int, Query(ge=1, le=180)] = 30,
) -> DataEnvelope[StatsRead]:
    return DataEnvelope(
        data=await service.stats(tenant.company_id, days=days, visibility=seen), meta=_meta()
    )
