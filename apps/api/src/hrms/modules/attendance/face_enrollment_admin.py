"""Face enrollment without HR clicking for each person: opening it when an employee sets up their
login, the list of people HR still has to open it for or decide on, opening it for several at
once, and the reminders: to the employee before it closes, to HR when photos keep waiting.

The rules for one window (who may have one, when it may be replaced, what the employee is told) stay
in `FaceEnrollmentService`; everything here goes through it."""

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import ColumnElement, and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.config.settings import Settings
from hrms.core.errors.base import AppError
from hrms.core.observability.logging import get_logger, safe_error, safe_log
from hrms.core.rbac.types import DataScope
from hrms.core.storage import DocumentStorageService
from hrms.modules.attendance.face_policy import FacePolicyService
from hrms.modules.attendance.face_service import FaceEnrollmentService
from hrms.modules.attendance.models import (
    EmployeeFaceProfile,
    FaceEnrollmentAttempt,
    FaceEnrollmentWindow,
)
from hrms.modules.attendance.muster_export import display_name
from hrms.modules.attendance.repository import ENROLLMENT_UNCOUNTED_DECISIONS
from hrms.modules.attendance.service import _ensure_employee_visible
from hrms.modules.employee.models import Employee, Employment
from hrms.shared.pagination import PageParams

_logger = get_logger(__name__)

#: Most people one bulk request may open enrollment for (one page of the list).
MAX_BULK_EMPLOYEES = 100

#: The reminder job runs once a day, so it looks two days ahead: everyone is reminded between one
#: and two days before their window closes, never only minutes before.
REMINDER_LOOKAHEAD = timedelta(hours=48)
#: A window opened this recently was only just announced; reminding about it again is noise.
REMINDER_MIN_AGE = timedelta(hours=24)

#: HR is told when photos arrive and reminded once if they are still waiting after this long.
APPROVAL_REMINDER_AFTER = timedelta(hours=48)

FaceRosterView = Literal["NEEDS_OPENING", "OPEN", "PENDING_APPROVAL"]


class FaceRosterEntry(BaseModel):
    """One employee whose enrollment is not finished. Ids, names and dates, nothing biometric."""

    employee_id: UUID
    employee_code: str
    employee_name: str
    enrollment_state: str
    """NOT_ENROLLED, REJECTED or REVOKED; ENROLLMENT_AVAILABLE while a window can still be used;
    PENDING_APPROVAL once photos are submitted."""
    has_login: bool
    """False until the employee has set up their login; nobody can enroll without one."""
    window_expires_at: str | None
    """When the current window closes, or when the last one lapsed. Null if there is none."""
    tries_used_up: bool
    """The window is open but its tries are gone, so HR has to open it again."""
    submitted_at: str | None = None
    """When the photos waiting for approval were submitted. Null in the other lists."""


class FaceBulkOpenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    employee_ids: list[UUID] = Field(min_length=1, max_length=MAX_BULK_EMPLOYEES)


class FaceBulkOpenItem(BaseModel):
    employee_id: UUID
    opened: bool
    code: str | None = None
    """Why it was not opened: the error code opening it for this one person would have given,
    NO_LOGIN, or FAILED for an unexpected problem."""
    message: str | None = None
    notification_status: str | None = None


class FaceBulkOpenRead(BaseModel):
    opened: int
    results: list[FaceBulkOpenItem]


def _tries_used(settings: Settings) -> ColumnElement[bool]:
    """The SQL form of `FaceEnrollmentService._tries_used_up`, for lists."""
    failed = (
        select(func.count())
        .select_from(FaceEnrollmentAttempt)
        .where(
            FaceEnrollmentAttempt.company_id == FaceEnrollmentWindow.company_id,
            FaceEnrollmentAttempt.employee_id == FaceEnrollmentWindow.employee_id,
            FaceEnrollmentAttempt.enrollment_window_id == FaceEnrollmentWindow.id,
            FaceEnrollmentAttempt.decision.not_in(ENROLLMENT_UNCOUNTED_DECISIONS),
        )
        .correlate(FaceEnrollmentWindow)
        .scalar_subquery()
    )
    return failed >= settings.face_enrollment_max_failed_attempts


def _still_employed() -> ColumnElement[bool]:
    """Not deactivated, and not left: ending an employment does not touch `Employee.status`, so the
    employment itself decides. Someone with no employment record yet still counts."""

    def employment(*extra: ColumnElement[bool]) -> ColumnElement[bool]:
        return exists().where(
            Employment.company_id == Employee.company_id,
            Employment.employee_id == Employee.id,
            Employment.deleted_at.is_(None),
            *extra,
        )

    return and_(
        Employee.is_active,
        Employee.deleted_at.is_(None),
        or_(employment(Employment.status == "ACTIVE"), ~employment()),
    )


class FaceEnrollmentRosterService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings

    async def list_people(
        self,
        company_id: UUID,
        *,
        view: FaceRosterView,
        page: PageParams,
        visible_employee_ids: frozenset[UUID] | None,
    ) -> tuple[list[FaceRosterEntry], int]:
        """`NEEDS_OPENING`: people who cannot enroll until HR opens it. `OPEN`: they can enroll now
        and have not yet. Both by name, and neither includes anyone enrolled or waiting for
        approval. `PENDING_APPROVAL`: photos submitted, waiting for HR's decision, longest wait
        first. `visible_employee_ids=None` is COMPANY scope."""
        if visible_employee_ids is not None and not visible_employee_ids:
            return [], 0
        now = datetime.now(UTC)
        used_up = _tries_used(self._settings)
        has_window = FaceEnrollmentWindow.id.is_not(None)
        usable = and_(has_window, FaceEnrollmentWindow.expires_at > now, ~used_up)
        where = [
            Employee.company_id == company_id,
            _still_employed(),
        ]
        if view == "PENDING_APPROVAL":
            where.append(EmployeeFaceProfile.status == "PENDING_APPROVAL")
        else:
            where += [
                or_(
                    EmployeeFaceProfile.id.is_(None),
                    EmployeeFaceProfile.status.in_(("REJECTED", "REVOKED")),
                ),
                usable if view == "OPEN" else ~func.coalesce(usable, False),
            ]
        if visible_employee_ids is not None:
            where.append(Employee.id.in_(visible_employee_ids))
        joined = (
            select(Employee.id)
            .outerjoin(
                EmployeeFaceProfile,
                and_(
                    EmployeeFaceProfile.employee_id == Employee.id,
                    EmployeeFaceProfile.company_id == Employee.company_id,
                ),
            )
            # At most one OPEN row per employee (unique index); one past its expiry has lapsed.
            .outerjoin(
                FaceEnrollmentWindow,
                and_(
                    FaceEnrollmentWindow.employee_id == Employee.id,
                    FaceEnrollmentWindow.company_id == Employee.company_id,
                    FaceEnrollmentWindow.status == "OPEN",
                ),
            )
            .where(*where)
        )
        total = int(
            (
                await self._session.execute(select(func.count()).select_from(joined.subquery()))
            ).scalar_one()
        )
        rows = await self._session.execute(
            joined.with_only_columns(
                Employee.id,
                Employee.employee_code,
                Employee.first_name,
                Employee.middle_name,
                Employee.last_name,
                Employee.display_name,
                Employee.user_id,
                EmployeeFaceProfile.status,
                EmployeeFaceProfile.enrolled_at,
                FaceEnrollmentWindow.expires_at,
                used_up,
            )
            .order_by(
                *([EmployeeFaceProfile.enrolled_at] if view == "PENDING_APPROVAL" else []),
                func.lower(Employee.first_name),
                Employee.employee_code,
                Employee.id,
            )
            .limit(page.limit)
            .offset(page.offset)
        )
        return [
            FaceRosterEntry(
                employee_id=row_id,
                employee_code=code,
                employee_name=display_name(first, middle, last, shown),
                enrollment_state=(
                    "ENROLLMENT_AVAILABLE" if view == "OPEN" else profile_status or "NOT_ENROLLED"
                ),
                has_login=user_id is not None,
                window_expires_at=(
                    expires_at.isoformat().replace("+00:00", "Z") if expires_at else None
                ),
                tries_used_up=bool(expires_at and expires_at > now and spent),
                submitted_at=(
                    submitted.isoformat().replace("+00:00", "Z")
                    if view == "PENDING_APPROVAL"
                    else None
                ),
            )
            for (
                row_id,
                code,
                first,
                middle,
                last,
                shown,
                user_id,
                profile_status,
                submitted,
                expires_at,
                spent,
            ) in rows
        ], total

    async def open_many(
        self,
        company_id: UUID,
        body: FaceBulkOpenRequest,
        *,
        enrollment: FaceEnrollmentService,
        scope: DataScope,
        caller_employee_id: UUID | None,
        actor_user_id: UUID | None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> FaceBulkOpenRead:
        """Opens enrollment for each person, by exactly the rules of opening it for one. Each is on
        its own: someone who cannot be opened is reported and the others still go through."""
        enrollment.require_provider()
        # Sorted, so two overlapping requests take their row locks in the same order.
        wanted = sorted(set(body.employee_ids))
        with_login = set(
            (
                await self._session.execute(
                    select(Employee.id).where(
                        Employee.company_id == company_id,
                        Employee.id.in_(wanted),
                        Employee.user_id.is_not(None),
                    )
                )
            ).scalars()
        )
        results: list[FaceBulkOpenItem] = []
        for employee_id in wanted:
            try:
                async with self._session.begin_nested():
                    # First, so nothing below says anything about a person the caller cannot see.
                    await _ensure_employee_visible(
                        self._session, company_id, employee_id, scope, caller_employee_id
                    )
                    if employee_id not in with_login:
                        results.append(
                            FaceBulkOpenItem(
                                employee_id=employee_id,
                                opened=False,
                                code="NO_LOGIN",
                                message="They have not set up their login yet.",
                            )
                        )
                        continue
                    window = await enrollment.open_window(
                        company_id,
                        employee_id,
                        scope=scope,
                        caller_employee_id=caller_employee_id,
                        actor_user_id=actor_user_id,
                        ip_address=ip_address,
                        user_agent=user_agent,
                    )
            except AppError as exc:
                results.append(
                    FaceBulkOpenItem(
                        employee_id=employee_id,
                        opened=False,
                        code=exc.code,
                        message=exc.client_message,
                    )
                )
            except Exception as exc:  # noqa: BLE001 - one person must not undo the others
                safe_log(
                    _logger.error,
                    "face.enrollment.bulk_open_failed",
                    exc_info=exc,
                    company_id=str(company_id),
                    employee_id=str(employee_id),
                    **safe_error(exc),
                )
                results.append(
                    FaceBulkOpenItem(
                        employee_id=employee_id,
                        opened=False,
                        code="FAILED",
                        message="Something went wrong. Please try again.",
                    )
                )
            else:
                results.append(
                    FaceBulkOpenItem(
                        employee_id=employee_id,
                        opened=True,
                        notification_status=window.notification_status,
                    )
                )
        return FaceBulkOpenRead(opened=sum(r.opened for r in results), results=results)


async def auto_open_for_new_login(
    session: AsyncSession,
    settings: Settings,
    company_id: UUID,
    employee_id: UUID,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """Opens face enrollment for an employee who has just set up their login, when their company
    requires it.

    Runs in the account set-up's own transaction, inside a savepoint. Whatever goes wrong is logged
    and HR can still open enrollment by hand; it never stops the person getting their account."""
    from hrms.modules.attendance import dependencies

    ids = {"company_id": str(company_id), "employee_id": str(employee_id)}
    try:
        async with session.begin_nested():
            if await FacePolicyService(session).is_required(company_id):
                await FaceEnrollmentService(
                    session,
                    dependencies.get_face_provider(),
                    settings,
                    DocumentStorageService(settings),
                ).open_for_new_login(
                    company_id, employee_id, ip_address=ip_address, user_agent=user_agent
                )
    except AppError as exc:
        # An expected outcome, e.g. no face service is configured.
        safe_log(_logger.warning, "face.enrollment.auto_open_skipped", **ids, **safe_error(exc))
    except Exception as exc:  # noqa: BLE001 - must not undo the account set-up
        safe_log(
            _logger.error,
            "face.enrollment.auto_open_failed",
            exc_info=exc,
            **ids,
            **safe_error(exc),
        )


async def remind_company(
    session: AsyncSession, settings: Settings, company_id: UUID, *, now: datetime | None = None
) -> int:
    """Reminds everyone whose open window closes within `REMINDER_LOOKAHEAD` and who can still use
    it. Safe to run any number of times: each window is reminded about once. Returns how many
    windows were due a reminder."""
    now = now or datetime.now(UTC)
    windows = (
        (
            await session.execute(
                select(FaceEnrollmentWindow)
                .join(
                    Employee,
                    and_(
                        Employee.id == FaceEnrollmentWindow.employee_id,
                        Employee.company_id == FaceEnrollmentWindow.company_id,
                    ),
                )
                .where(
                    FaceEnrollmentWindow.company_id == company_id,
                    FaceEnrollmentWindow.status == "OPEN",
                    FaceEnrollmentWindow.expires_at > now,
                    FaceEnrollmentWindow.expires_at <= now + REMINDER_LOOKAHEAD,
                    FaceEnrollmentWindow.opened_at <= now - REMINDER_MIN_AGE,
                    ~_tries_used(settings),
                    Employee.user_id.is_not(None),
                    _still_employed(),
                )
                .order_by(FaceEnrollmentWindow.expires_at, FaceEnrollmentWindow.id)
            )
        )
        .scalars()
        .all()
    )
    # No face provider: reminding only writes notifications.
    service = FaceEnrollmentService(session, None, settings, DocumentStorageService(settings))
    for window in windows:
        await service.remind_before_expiry(window)
    return len(windows)


async def remind_reviewers(
    session: AsyncSession, settings: Settings, company_id: UUID, *, now: datetime | None = None
) -> int:
    """Reminds HR of photos that have waited `APPROVAL_REMINDER_AFTER` for a decision. Safe to run
    any number of times: each submission is reminded about once. Returns how many are waiting."""
    now = now or datetime.now(UTC)
    waiting = (
        (
            await session.execute(
                select(EmployeeFaceProfile)
                .join(
                    Employee,
                    and_(
                        Employee.id == EmployeeFaceProfile.employee_id,
                        Employee.company_id == EmployeeFaceProfile.company_id,
                    ),
                )
                .where(
                    EmployeeFaceProfile.company_id == company_id,
                    EmployeeFaceProfile.status == "PENDING_APPROVAL",
                    EmployeeFaceProfile.enrolled_at <= now - APPROVAL_REMINDER_AFTER,
                    _still_employed(),
                )
                .order_by(EmployeeFaceProfile.enrolled_at, EmployeeFaceProfile.id)
            )
        )
        .scalars()
        .all()
    )
    service = FaceEnrollmentService(session, None, settings, DocumentStorageService(settings))
    for profile in waiting:
        await service.notify_reviewers(session, profile, reminder=True)
    return len(waiting)
