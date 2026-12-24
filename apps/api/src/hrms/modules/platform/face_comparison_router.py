"""Platform console: how the comparison (shadow) face engine did beside the official one
(`/v1/platform/face-comparisons/*`). Super admins only - it is deliberately not offered to any
tenant role. One company at a time: the tables are under row-level security, so `company_id` is
required and is what opens them. Nothing here can alter a punch or a face profile."""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.config.settings import get_settings
from hrms.core.db.session import get_session, set_rls_company_id
from hrms.core.observability.security_events import security_event
from hrms.core.tenancy.context import current_request_id
from hrms.modules.attendance.face_comparison_admin import (
    ComparisonRead,
    ComparisonSummary,
    FaceComparisonAdminService,
)
from hrms.modules.identity.schemas import build_meta
from hrms.modules.platform.security import PlatformPrincipal, require_super_admin
from hrms.shared.pagination import (
    DataEnvelope,
    ListEnvelope,
    PageParams,
    ResponseMeta,
    bounded_pagination_params,
    build_pagination_meta,
)

router = APIRouter(prefix="/platform/face-comparisons", tags=["platform"])
Principal = Annotated[PlatformPrincipal, Depends(require_super_admin)]
Session = Annotated[AsyncSession, Depends(get_session, scope="function")]
Provider = Literal["opensource", "facepp", "azure", "compreface"]


class GroundTruthInput(BaseModel):
    ground_truth: Literal["GENUINE", "IMPOSTOR"] | None


class ComparisonSetup(BaseModel):
    """What this server is set to right now (names only, never a credential)."""

    enabled: bool
    primary_provider: str
    shadow_provider: str


def _meta() -> ResponseMeta:
    return build_meta(current_request_id() or "unknown")


def _filters(
    date_from: Annotated[datetime | None, Query()] = None,
    date_to: Annotated[datetime | None, Query()] = None,
    employee_id: Annotated[UUID | None, Query()] = None,
    primary_provider: Annotated[Provider | None, Query()] = None,
    shadow_provider: Annotated[Provider | None, Query()] = None,
    agreement: Annotated[Literal["agree", "disagree"] | None, Query()] = None,
    errors_only: Annotated[bool, Query()] = False,
) -> dict[str, Any]:
    return {
        "date_from": date_from,
        "date_to": date_to,
        "employee_id": employee_id,
        "primary_provider": primary_provider,
        "shadow_provider": shadow_provider,
        "agreement": agreement,
        "errors_only": errors_only,
    }


Filters = Annotated[dict[str, Any], Depends(_filters)]


async def _service(session: AsyncSession, company_id: UUID) -> FaceComparisonAdminService:
    await set_rls_company_id(session, str(company_id))
    return FaceComparisonAdminService(session)


@router.get("/setup")
async def comparison_setup(_p: Principal) -> DataEnvelope[ComparisonSetup]:
    settings = get_settings()
    return DataEnvelope(
        data=ComparisonSetup(
            enabled=settings.face_provider_comparison_enabled,
            primary_provider=settings.face_verification_provider,
            shadow_provider=settings.face_verification_shadow_provider,
        ),
        meta=_meta(),
    )


@router.get("")
async def list_comparisons(
    _p: Principal,
    session: Session,
    company_id: UUID,
    filters: Filters,
    page: Annotated[PageParams, Depends(bounded_pagination_params)],
) -> ListEnvelope[ComparisonRead]:
    service = await _service(session, company_id)
    data, total = await service.list_comparisons(company_id, page, **filters)
    return ListEnvelope(
        data=data, pagination=build_pagination_meta(page, total=total), meta=_meta()
    )


@router.get("/summary")
async def comparison_summary(
    _p: Principal, session: Session, company_id: UUID, filters: Filters
) -> DataEnvelope[ComparisonSummary]:
    service = await _service(session, company_id)
    return DataEnvelope(data=await service.summary(company_id, **filters), meta=_meta())


@router.patch("/{comparison_id}/ground-truth")
async def label_comparison(
    comparison_id: UUID,
    body: GroundTruthInput,
    principal: Principal,
    session: Session,
    company_id: UUID,
) -> DataEnvelope[ComparisonRead]:
    service = await _service(session, company_id)
    data = await service.label(company_id, comparison_id, body.ground_truth)
    security_event(
        "platform.face_comparison_labelled",
        platform_admin=principal.username,
        company_id=str(company_id),
        comparison_id=str(comparison_id),
        ground_truth=body.ground_truth,
    )
    return DataEnvelope(data=data, meta=_meta())
