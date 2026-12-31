"""Platform console: every email the application sent, and sending a failed one again
(`/v1/platform/emails/*`).

Backed by the append-only `email_log` table. Opening an email's body is recorded as a
`security.platform.email_viewed` event so access to message content is traceable."""

from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.config.settings import get_settings
from hrms.core.db.models.identity import Company
from hrms.core.db.session import get_session
from hrms.core.observability.security_events import security_event
from hrms.core.tenancy.context import current_request_id
from hrms.modules.identity.schemas import build_meta
from hrms.modules.platform.email_log_service import (
    EmailResendService,
    FollowUp,
    ResendResult,
    follow_ups,
    needs_company,
    unresolved_filter,
)
from hrms.modules.platform.exceptions import EmailNotFoundError
from hrms.modules.platform.models import EmailLog
from hrms.modules.platform.security import PlatformPrincipal, require_super_admin
from hrms.shared.pagination import (
    DataEnvelope,
    ListEnvelope,
    PageParams,
    build_pagination_meta,
    pagination_params,
)

router = APIRouter(prefix="/platform/emails", tags=["platform"])
Principal = Annotated[PlatformPrincipal, Depends(require_super_admin)]
Session = Annotated[AsyncSession, Depends(get_session, scope="function")]


class EmailLogItem(BaseModel):
    id: UUID
    created_at: datetime
    kind: str | None
    provider: str
    status: str
    recipient: str
    sender: str | None
    subject: str
    company_id: UUID | None
    company_name: str | None = None
    request_id: str | None
    failure_class: str | None
    error_type: str | None
    status_code: int | None
    retryable: bool | None
    duration_ms: int | None
    #: What happened after a failed attempt; null when it did not fail.
    follow_up: FollowUp | None = None
    #: The email held a link only the company can issue again, so it cannot be resent from here.
    needs_company: bool = False


class EmailLogDetail(EmailLogItem):
    text_body: str | None
    html_body: str | None


class EmailResendOut(BaseModel):
    #: QUEUED: handed to the sending queue. The others were tried at once (emails with a new link);
    #: LOGGED_ONLY means the development sender wrote it to the log and sent nothing.
    result: ResendResult


def _meta() -> object:
    return build_meta(current_request_id() or "unknown")


async def _describe(session: AsyncSession, rows: list[EmailLog]) -> list[dict[str, Any]]:
    """The rows as dicts, with the company name and what happened after a failure."""
    ids = {r.company_id for r in rows if r.company_id}
    names: dict[UUID, str] = {}
    if ids:
        found = await session.execute(select(Company.id, Company.name).where(Company.id.in_(ids)))
        names = {row.id: row.name for row in found}
    after = await follow_ups(session, rows)
    return [
        {column.key: getattr(r, column.key) for column in EmailLog.__table__.columns}
        | {
            "company_name": names.get(r.company_id) if r.company_id else None,
            "follow_up": after.get(r.id),
            "needs_company": r.status == "FAILED" and needs_company(r),
        }
        for r in rows
    ]


@router.get("")
async def list_emails(
    _p: Principal,
    session: Session,
    page: Annotated[PageParams, Depends(pagination_params)],
    status: Annotated[
        str | None, Query(pattern=r"^(ACCEPTED|FAILED|LOGGED_ONLY|NEEDS_ATTENTION)$")
    ] = None,
    kind: Annotated[str | None, Query(max_length=80)] = None,
    company_id: UUID | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
) -> ListEnvelope[EmailLogItem]:
    conditions: list[ColumnElement[bool]] = []
    if status == FollowUp.NEEDS_ATTENTION:
        conditions.append(unresolved_filter(datetime.now(UTC)))
    elif status:
        conditions.append(EmailLog.status == status)
    if kind:
        conditions.append(EmailLog.kind == kind)
    if company_id:
        conditions.append(EmailLog.company_id == company_id)
    if q:
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{escaped}%"
        conditions.append(
            EmailLog.recipient.ilike(like, escape="\\") | EmailLog.subject.ilike(like, escape="\\")
        )
    total = (
        await session.execute(select(func.count()).select_from(EmailLog).where(*conditions))
    ).scalar_one()
    rows = (
        (
            await session.execute(
                select(EmailLog)
                .where(*conditions)
                .order_by(EmailLog.created_at.desc(), EmailLog.id)
                .limit(page.limit)
                .offset(page.offset)
            )
        )
        .scalars()
        .all()
    )
    return ListEnvelope(
        data=[EmailLogItem.model_validate(d) for d in await _describe(session, list(rows))],
        pagination=build_pagination_meta(page, total=int(total)),
        meta=_meta(),  # type: ignore[arg-type]
    )


@router.get("/{email_id}")
async def get_email(
    email_id: UUID, principal: Principal, session: Session
) -> DataEnvelope[EmailLogDetail]:
    row = await session.get(EmailLog, email_id)
    if row is None:
        raise EmailNotFoundError()
    security_event(
        "platform.email_viewed", platform_admin=principal.username, email_id=str(email_id)
    )
    return DataEnvelope(
        data=EmailLogDetail.model_validate((await _describe(session, [row]))[0]),
        meta=_meta(),  # type: ignore[arg-type]
    )


@router.post("/{email_id}/resend")
async def resend_email(
    email_id: UUID, principal: Principal, session: Session, request: Request
) -> DataEnvelope[EmailResendOut]:
    result = await EmailResendService(session, get_settings()).resend(
        email_id,
        principal,
        ip=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    return DataEnvelope(data=EmailResendOut(result=result), meta=_meta())  # type: ignore[arg-type]
