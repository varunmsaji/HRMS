"""Who changed which punch, and when — the attendance change log.

Punches are append-only (WD-11), so every manual change already leaves a permanent row that says
who made it and why: an HR-entered punch (`source = ADMIN`, from a single punch or a whole-day
entry), a check-in taken without a face check because the face service was down (marked in
`raw_payload`), a regularization applied by an approver (`source = REGULARIZATION`, which can
*replace* a wrong punch via `supersedes_punch_id`), and an orphan punch HR dismissed
(`punch_dismissal`).
This module only reads those rows and puts names to the user ids; it writes nothing, and it does
not read `audit_log` (which also holds IP and user agent — those stay there, for platform
support, not for tenants).

Visibility is the caller's attendance scope: an employee sees the changes made to their own days,
a manager their team's, HR everyone's.
"""

from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from hrms.core.db.models.identity import User
from hrms.modules.attendance.models import AttendanceRegularizationRequest, Punch, PunchDismissal
from hrms.modules.attendance.muster_export import display_name
from hrms.modules.attendance.schemas import FACE_OUTAGE_MARKER, is_face_outage_punch
from hrms.modules.employee.models import Employee
from hrms.shared.pagination import PageParams
from hrms.shared.timezone import resolve_zoneinfo

#: Punch sources that mean a person (not the employee, a device or the face kiosk) wrote the time.
CHANGE_SOURCES = ("ADMIN", "REGULARIZATION")
_REGULARIZATION_REF = "regularization:"
#: Who a change is attributed to when the account has no name at all (e.g. the company admin).
_NEUTRAL = "Administrator"
_OUTAGE_REASON = "The face check service was not working"


class PunchChangeRead(BaseModel):
    #: The punch id for `ADDED`/`REPLACED`, the dismissal id for `DISMISSED`.
    id: UUID
    #: `UNVERIFIED` — the employee's own check-in, taken without a face check during an outage.
    #: `ADDED` — a punch put in by hand; `REPLACED` — a wrong punch corrected; `DISMISSED` — an
    #: orphan punch HR ruled is not attendance.
    kind: str
    employee_id: UUID
    employee_name: str | None
    punch_id: UUID
    direction: str
    punch_time: str
    source: str
    #: The reason the person gave (the punch `reference`, the regularization request's reason, or
    #: the dismissal reason).
    reason: str | None
    #: `REPLACED` only — the punch that no longer counts.
    replaced_punch_time: str | None = None
    replaced_direction: str | None = None
    #: A regularization-sourced change links its request; `requested_by_name` is who raised it,
    #: `changed_by_*` is who approved it.
    regularization_request_id: UUID | None = None
    requested_by_name: str | None = None
    changed_by_user_id: UUID | None
    changed_by_name: str | None
    changed_at: str


def _iso(value: datetime) -> str:
    return str(value.isoformat()).replace("+00:00", "Z")


def _regularization_id(reference: str | None) -> UUID | None:
    if not reference or not reference.startswith(_REGULARIZATION_REF):
        return None
    try:
        return UUID(reference[len(_REGULARIZATION_REF) :])
    except ValueError:
        return None


class PunchChangeLogService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_changes(
        self,
        company_id: UUID,
        *,
        page: PageParams,
        visible_employee_ids: frozenset[UUID] | None,
        employee_id: UUID | None,
        date_from: date | None,
        date_to: date | None,
        tz_name: str,
    ) -> tuple[list[PunchChangeRead], int]:
        """Newest change first. `date_from`/`date_to` bound the *punch's* company-local date (the
        day that was changed), not when the change was made. `visible_employee_ids=None` is
        COMPANY scope."""
        if visible_employee_ids is not None and not visible_employee_ids:
            return [], 0

        def bounded(stmt: Any) -> Any:
            stmt = stmt.where(Punch.company_id == company_id)
            if visible_employee_ids is not None:
                stmt = stmt.where(Punch.employee_id.in_(visible_employee_ids))
            if employee_id is not None:
                stmt = stmt.where(Punch.employee_id == employee_id)
            zone = resolve_zoneinfo(tz_name)
            if date_from is not None:
                start = datetime.combine(date_from, datetime.min.time(), tzinfo=zone)
                stmt = stmt.where(Punch.punch_time >= start)
            if date_to is not None:
                end = datetime.combine(
                    date_to + timedelta(days=1), datetime.min.time(), tzinfo=zone
                )
                stmt = stmt.where(Punch.punch_time < end)
            return stmt

        replaced = aliased(Punch)
        added_stmt = bounded(
            select(Punch, replaced.punch_time, replaced.direction)
            .outerjoin(replaced, replaced.id == Punch.supersedes_punch_id)
            .where(
                or_(
                    Punch.source.in_(CHANGE_SOURCES),
                    Punch.raw_payload.contains(FACE_OUTAGE_MARKER),
                )
            )
        )
        dismissed_stmt = bounded(
            select(PunchDismissal, Punch).join(Punch, Punch.id == PunchDismissal.punch_id)
        ).where(PunchDismissal.company_id == company_id)

        added_total = int(
            (
                await self._session.execute(
                    select(func.count()).select_from(added_stmt.order_by(None).subquery())
                )
            ).scalar_one()
        )
        dismissed_total = int(
            (
                await self._session.execute(
                    select(func.count()).select_from(dismissed_stmt.order_by(None).subquery())
                )
            ).scalar_one()
        )

        # Each side is read to the end of the requested page and the two are merged: a change log
        # is read newest-first, so deep pages are rare and this stays bounded by `offset + limit`.
        take = page.offset + page.limit
        added_rows = (
            await self._session.execute(
                added_stmt.order_by(Punch.created_at.desc(), Punch.id.desc()).limit(take)
            )
        ).all()
        dismissed_rows = (
            await self._session.execute(
                dismissed_stmt.order_by(
                    PunchDismissal.dismissed_at.desc(), PunchDismissal.id.desc()
                ).limit(take)
            )
        ).all()

        entries: list[tuple[datetime, UUID, dict[str, Any]]] = []
        for punch, replaced_time, replaced_direction in added_rows:
            unverified = is_face_outage_punch(punch)
            entries.append(
                (
                    punch.created_at,
                    punch.id,
                    {
                        "id": punch.id,
                        "kind": (
                            "UNVERIFIED"
                            if unverified
                            else "REPLACED"
                            if punch.supersedes_punch_id
                            else "ADDED"
                        ),
                        "punch": punch,
                        "reason": _OUTAGE_REASON if unverified else punch.reference,
                        "user_id": punch.recorded_by_user_id,
                        "at": punch.created_at,
                        "replaced_time": replaced_time,
                        "replaced_direction": replaced_direction,
                    },
                )
            )
        for dismissal, punch in dismissed_rows:
            entries.append(
                (
                    dismissal.dismissed_at,
                    dismissal.id,
                    {
                        "id": dismissal.id,
                        "kind": "DISMISSED",
                        "punch": punch,
                        "reason": dismissal.reason,
                        "user_id": dismissal.dismissed_by,
                        "at": dismissal.dismissed_at,
                        "replaced_time": None,
                        "replaced_direction": None,
                    },
                )
            )
        entries.sort(key=lambda e: (e[0], str(e[1])), reverse=True)
        window = [e[2] for e in entries[page.offset : page.offset + page.limit]]
        return await self._to_reads(company_id, window), added_total + dismissed_total

    async def _to_reads(
        self, company_id: UUID, window: list[dict[str, Any]]
    ) -> list[PunchChangeRead]:
        request_ids = {
            rid for w in window if (rid := _regularization_id(w["punch"].reference)) is not None
        }
        requests = await self._regularization_requests(company_id, request_ids)
        user_ids = {w["user_id"] for w in window if w["user_id"] is not None}
        user_ids |= {r.submitted_by_user_id for r in requests.values() if r.submitted_by_user_id}
        employee_ids = {w["punch"].employee_id for w in window}
        user_names = await self._user_names(company_id, user_ids)
        employee_names = await self._employee_names(company_id, employee_ids)

        reads: list[PunchChangeRead] = []
        for w in window:
            punch: Punch = w["punch"]
            request = requests.get(_regularization_id(punch.reference) or UUID(int=0))
            reason = w["reason"]
            if punch.source == "REGULARIZATION":
                # The punch's own `reference` is only a pointer (`regularization:<id>`), never
                # something to show a person; the reason lives on the request.
                reason = request.reason if request is not None else None
            reads.append(
                PunchChangeRead(
                    id=w["id"],
                    kind=w["kind"],
                    employee_id=punch.employee_id,
                    employee_name=employee_names.get(punch.employee_id),
                    punch_id=punch.id,
                    direction=punch.direction,
                    punch_time=_iso(punch.punch_time),
                    source=punch.source,
                    reason=reason,
                    replaced_punch_time=(
                        _iso(w["replaced_time"]) if w["replaced_time"] is not None else None
                    ),
                    replaced_direction=w["replaced_direction"],
                    regularization_request_id=request.id if request is not None else None,
                    requested_by_name=(
                        user_names.get(request.submitted_by_user_id)
                        if request is not None and request.submitted_by_user_id
                        else None
                    ),
                    changed_by_user_id=w["user_id"],
                    changed_by_name=user_names.get(w["user_id"]) if w["user_id"] else None,
                    changed_at=_iso(w["at"]),
                )
            )
        return reads

    async def _regularization_requests(
        self, company_id: UUID, ids: set[UUID]
    ) -> dict[UUID, AttendanceRegularizationRequest]:
        if not ids:
            return {}
        rows = await self._session.execute(
            select(AttendanceRegularizationRequest).where(
                AttendanceRegularizationRequest.company_id == company_id,
                AttendanceRegularizationRequest.id.in_(ids),
            )
        )
        return {r.id: r for r in rows.scalars()}

    async def _employee_names(self, company_id: UUID, ids: set[UUID]) -> dict[UUID, str]:
        if not ids:
            return {}
        rows = await self._session.execute(
            select(
                Employee.id,
                Employee.first_name,
                Employee.middle_name,
                Employee.last_name,
                Employee.display_name,
            ).where(Employee.company_id == company_id, Employee.id.in_(ids))
        )
        return {
            r.id: display_name(r.first_name, r.middle_name, r.last_name, r.display_name)
            for r in rows
        }

    async def _user_names(self, company_id: UUID, user_ids: set[UUID]) -> dict[UUID, str]:
        """A person's employee name when they have one (the name HR knows them by), else the name
        on their login, else a neutral label — never a bare id, and never a login email, because
        the people who read this include the employees whose days were changed."""
        if not user_ids:
            return {}
        names: dict[UUID, str] = {}
        employees = await self._session.execute(
            select(
                Employee.user_id,
                Employee.first_name,
                Employee.middle_name,
                Employee.last_name,
                Employee.display_name,
            ).where(Employee.company_id == company_id, Employee.user_id.in_(user_ids))
        )
        for r in employees:
            if r.user_id is not None:
                names[r.user_id] = display_name(
                    r.first_name, r.middle_name, r.last_name, r.display_name
                )
        missing = user_ids - names.keys()
        if missing:
            users = await self._session.execute(
                select(User.id, User.first_name, User.last_name).where(User.id.in_(missing))
            )
            for u in users:
                names[u.id] = " ".join(p for p in (u.first_name, u.last_name) if p) or _NEUTRAL
        return names


__all__ = ["CHANGE_SOURCES", "PunchChangeLogService", "PunchChangeRead"]
