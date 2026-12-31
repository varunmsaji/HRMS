"""Which failed emails still matter, and sending one again (platform console, Emails page).

`email_log` holds one row per *attempt*. A failed attempt needs attention only while it is the
newest attempt of that email and the outbox is not still retrying it; "that email" means the same
recipient, kind and subject, because the log carries no message id.

The log never stores a working single-use link (`email_sender._mask_tokens`), so an email that had
one cannot be replayed from it: a fresh link is issued where the platform can do that (password
reset, address verification), and otherwise only the company can send a new invitation."""

from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Literal
from uuid import UUID

from sqlalchemy import ColumnElement, and_, exists, func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from hrms.core.config.settings import Settings
from hrms.core.db.repositories.identity import IdentityRepository
from hrms.core.tenancy.context import TenantContext, current_request_id, tenant_scope
from hrms.modules.identity.service import IdentityService
from hrms.modules.onboarding.email_outbox import enqueue_email
from hrms.modules.onboarding.email_sender import HIDDEN_TOKEN
from hrms.modules.platform.exceptions import (
    EmailLinkExpiredError,
    EmailNotFoundError,
    EmailNotResendableError,
)
from hrms.modules.platform.models import EmailLog, EmailOutbox
from hrms.modules.platform.repository import PlatformRepository
from hrms.modules.platform.security import PlatformPrincipal

#: How far back the dashboard warning and the "needs attention" filter look.
UNRESOLVED_WINDOW = timedelta(days=7)

PASSWORD_RESET_KIND = "identity.forgot_password"  # noqa: S105 - the name of an email, not a secret
VERIFICATION_KIND = "identity.send_verification_email"

ResendResult = Literal["QUEUED", "SENT", "FAILED", "LOGGED_ONLY"]


class FollowUp(StrEnum):
    """What happened after a failed attempt."""

    NEEDS_ATTENTION = "NEEDS_ATTENTION"
    RETRYING = "RETRYING"  # the outbox will try again by itself
    TRIED_AGAIN = "TRIED_AGAIN"  # a newer attempt exists and has its own row
    SENT_LATER = "SENT_LATER"


_Later = aliased(EmailLog)


def _later(*extra: ColumnElement[bool]) -> ColumnElement[bool]:
    """A newer real attempt exists. A LOGGED_ONLY row (development sender) sent nothing."""
    return exists().where(
        _Later.status != "LOGGED_ONLY",
        func.lower(_Later.recipient) == func.lower(EmailLog.recipient),
        _Later.kind.is_not_distinct_from(EmailLog.kind),
        _Later.subject == EmailLog.subject,
        tuple_(_Later.created_at, _Later.id) > tuple_(EmailLog.created_at, EmailLog.id),
        *extra,
    )


def _retrying() -> ColumnElement[bool]:
    return exists().where(
        EmailOutbox.status.in_(("PENDING", "SENDING")),
        func.lower(EmailOutbox.recipient) == func.lower(EmailLog.recipient),
        EmailOutbox.kind == EmailLog.kind,
        EmailOutbox.subject == EmailLog.subject,
    )


def unresolved_filter(now: datetime) -> ColumnElement[bool]:
    return and_(
        EmailLog.status == "FAILED",
        EmailLog.created_at >= now - UNRESOLVED_WINDOW,
        ~_later(),
        ~_retrying(),
    )


async def count_unresolved(session: AsyncSession) -> int:
    query = select(func.count()).select_from(EmailLog).where(unresolved_filter(datetime.now(UTC)))
    return int((await session.execute(query)).scalar_one())


async def follow_ups(session: AsyncSession, rows: list[EmailLog]) -> dict[UUID, FollowUp]:
    """The follow-up of every FAILED row in `rows`."""
    failed = [r.id for r in rows if r.status == "FAILED"]
    if not failed:
        return {}
    result = await session.execute(
        select(
            EmailLog.id,
            _later(_Later.status == "ACCEPTED").label("sent"),
            _retrying().label("retrying"),
            _later().label("tried"),
        ).where(EmailLog.id.in_(failed))
    )
    out = {}
    for row in result:
        if row.sent:
            out[row.id] = FollowUp.SENT_LATER
        elif row.retrying:
            out[row.id] = FollowUp.RETRYING
        elif row.tried:
            out[row.id] = FollowUp.TRIED_AGAIN
        else:
            out[row.id] = FollowUp.NEEDS_ATTENTION
    return out


def needs_company(row: EmailLog) -> bool:
    """The email held a single-use link that only the company can issue again (an invitation)."""
    return _has_hidden_link(row) and row.kind not in (PASSWORD_RESET_KIND, VERIFICATION_KIND)


def _has_hidden_link(row: EmailLog) -> bool:
    return HIDDEN_TOKEN in (row.text_body or "") or HIDDEN_TOKEN in (row.html_body or "")


class EmailResendService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings

    async def resend(
        self,
        email_id: UUID,
        principal: PlatformPrincipal,
        *,
        ip: str | None,
        user_agent: str | None,
    ) -> ResendResult:
        row = await self._session.get(EmailLog, email_id)
        if row is None:
            raise EmailNotFoundError()
        if row.status != "FAILED":
            raise EmailNotResendableError("Only an email that failed can be sent again")
        # One resend of an email at a time, held until this transaction ends. The next one then sees
        # the queued message or its log row: the outbox writes the log before it leaves SENDING, and
        # `follow_ups` reads both in one statement.
        await self._session.execute(
            select(func.pg_advisory_xact_lock(func.hashtextextended(f"email_resend:{row.id}", 0)))
        )
        follow_up = (await follow_ups(self._session, [row]))[row.id]
        if follow_up is FollowUp.SENT_LATER:
            raise EmailNotResendableError("This email was already sent after this failure")
        if follow_up is FollowUp.RETRYING:
            raise EmailNotResendableError("This email is already waiting to be sent")
        if follow_up is FollowUp.TRIED_AGAIN:
            raise EmailNotResendableError("There is a newer attempt. Send that one again instead")
        if needs_company(row):
            raise EmailLinkExpiredError()

        link_kind = row.kind if _has_hidden_link(row) else None
        if link_kind is not None:
            await self._ensure_account_can_receive(row, link_kind)
        await PlatformRepository().add_audit(
            self._session,
            actor_platform_admin_id=principal.admin_id,
            actor_username=principal.username,
            action="EMAIL_RESENT",
            company_id=row.company_id,
            details={"email_id": str(row.id), "kind": row.kind},
            ip=ip,
            user_agent=(user_agent or "")[:255] or None,
            request_id=current_request_id(),
        )
        if link_kind is not None:
            return await self._send_fresh_link(row, link_kind)
        await self._enqueue_copy(row)
        return "QUEUED"

    async def _ensure_account_can_receive(self, row: EmailLog, kind: str) -> None:
        """`IdentityService` stays silent about these cases (its callers are public)."""
        user = await IdentityRepository().get_user_by_email(self._session, row.recipient.lower())
        if user is None or user.deleted_at is not None or user.status != "ACTIVE":
            raise EmailNotResendableError("There is no active account with this email address")
        if kind == VERIFICATION_KIND and user.email_verified_at is not None:
            raise EmailNotResendableError("This email address is already verified")

    async def _send_fresh_link(self, row: EmailLog, kind: str) -> ResendResult:
        identity = IdentityService(self._session, self._settings)
        scope = TenantContext(company_id=row.company_id) if row.company_id else None
        with tenant_scope(scope):
            if kind == PASSWORD_RESET_KIND:
                await identity.forgot_password(row.recipient)
            else:
                await identity.resend_verification_email(row.recipient)
        # The send is best-effort and hides its failure; the log row it just wrote does not.
        newest = await self._session.execute(
            select(EmailLog.status)
            .where(
                func.lower(EmailLog.recipient) == row.recipient.lower(),
                EmailLog.kind == kind,
                EmailLog.id != row.id,
                EmailLog.created_at >= row.created_at,
            )
            .order_by(EmailLog.created_at.desc())
            .limit(1)
        )
        status = newest.scalar_one_or_none()
        if status == "ACCEPTED":
            return "SENT"
        return "LOGGED_ONLY" if status == "LOGGED_ONLY" else "FAILED"

    async def _enqueue_copy(self, row: EmailLog) -> None:
        # Numbered, because an earlier resend may have ended without leaving a log row (a failure
        # that is not a delivery error) and the outbox stores one message per key.
        prefix = f"platform_resend:{row.id}:"
        earlier = (
            await self._session.execute(
                select(func.count())
                .select_from(EmailOutbox)
                .where(EmailOutbox.message_id.startswith(prefix, autoescape=True))
            )
        ).scalar_one()
        context = {"email_id": str(row.id)}
        if row.company_id:
            context["company_id"] = str(row.company_id)
        await enqueue_email(
            self._session,
            message_id=f"{prefix}{earlier}",
            kind=row.kind or "platform.resend",
            failure_kind="platform_resend",
            to=row.recipient,
            subject=row.subject,
            html_body=row.html_body or "",
            text_body=row.text_body or "",
            company_id=row.company_id,
            context=context,
            settings=self._settings,
        )
