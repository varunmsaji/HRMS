"""Weekly operational schedule (shift coverage) and shift-swap requests.

The schedule is derived entirely from stored data: published `ShiftRoster` rows, each shift's
published `ShiftVersion` timings and `shift.min_staff` target, and the employee's current
assignment (department / branch). Nothing is computed from constants.

Who works which shift on a date follows the one precedence rule of `work_schedule.shift_id_for`
(RW-01): a PUBLISHED roster row for the date, else the shift on the employee assignment covering the
date, else none. A roster week-off removes the person from that day.
"""

from collections import defaultdict
from collections.abc import Collection, Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.audit.service import AuditService
from hrms.core.db.locks import lock_shift_swap_reference
from hrms.core.errors.base import ConflictError, NotFoundError, ValidationError
from hrms.core.rbac.types import DataScope
from hrms.modules.attendance.models import ShiftRoster, ShiftSwapRequest
from hrms.modules.attendance.permissions import ATTENDANCE_ROSTER_MANAGE
from hrms.modules.attendance.service import (
    _ensure_date_open,
    _ensure_employee_visible,
    _ensure_shift_usable_on,
    _resolve_visible_employee_ids,
)
from hrms.modules.attendance.work_schedule import shift_id_for
from hrms.modules.employee.models import Employee, EmployeeAssignment
from hrms.modules.notification.approvals import fmt_date
from hrms.modules.notification.producer import (
    employee_name,
    employee_user_id,
    notify,
    reviewer_user_ids_for_employee,
    settle,
)
from hrms.modules.notification.types import (
    SHIFT_SWAP_DECIDED,
    SHIFT_SWAP_REQUESTED,
    SHIFT_SWAPS_PATH,
)
from hrms.modules.organisation.calendar_resolution import (
    CalendarResolutionService,
    working_fraction_of,
)
from hrms.modules.organisation.models import Department, Shift, ShiftVersion
from hrms.shared.business_time import business_today

_LIVE_STATUSES = ("ACTIVE", "PROBATION", "ON_NOTICE")
_PEOPLE_PREVIEW = 4


class SchedulePerson(BaseModel):
    id: UUID
    name: str
    initials: str


class ScheduleCell(BaseModel):
    date: date
    count: int
    met: bool | None  # None when the shift has no target
    people: list[SchedulePerson]
    has_pending_swap: bool


class ScheduleShift(BaseModel):
    id: UUID
    name: str
    code: str | None
    start_time: time | None
    end_time: time | None
    is_night_shift: bool
    daily_hours: float
    weekly_hours: float
    min_staff: int | None
    peak_staff: int
    departments: list[str]
    days_below_target: int
    cells: list[ScheduleCell]


class ScheduleTotals(BaseModel):
    active_headcount: int
    rostered_staff: int
    coverage_pct: float | None
    shifts_with_target: int
    cells_below_target: int
    night_staff: int
    night_shift_count: int
    pending_swaps: int
    allocated_hours: float
    last_roster_update: datetime | None


class WeeklySchedule(BaseModel):
    week_start: date
    week_end: date
    days: list[date]
    shifts: list[ScheduleShift]
    totals: ScheduleTotals


class SwapParty(BaseModel):
    employee_id: UUID
    name: str
    code: str
    department: str | None
    shift_id: UUID
    shift_name: str
    shift_start: time | None
    shift_end: time | None


class SwapRequestRead(BaseModel):
    id: UUID
    reference: str
    swap_date: date
    status: str
    reason: str | None
    counterpart_consented: bool
    coverage_ok: bool
    requester: SwapParty
    counterpart: SwapParty
    created_at: datetime
    decided_at: datetime | None
    decision_note: str | None


class SwapRequestCreate(BaseModel):
    requester_employee_id: UUID
    counterpart_employee_id: UUID
    swap_date: date
    reason: str | None = None
    counterpart_consented: bool = False


class SwapDecision(BaseModel):
    note: str | None = None


class SwapRequestMine(BaseModel):
    """An employee asks a colleague to swap shifts on one date. The requester is the caller."""

    counterpart_employee_id: UUID
    swap_date: date
    reason: str | None = None


class SwapCandidate(BaseModel):
    employee_id: UUID
    name: str
    code: str
    department: str | None
    shift_id: UUID
    shift_name: str


def _initials(name: str) -> str:
    parts = [p for p in name.split() if p]
    return "".join(p[0] for p in parts[:2]).upper() or "?"


def _full_name(e: Employee) -> str:
    return e.display_name or " ".join(p for p in (e.first_name, e.last_name) if p)


def _duration_hours(start: time | None, end: time | None) -> float:
    if start is None or end is None:
        return 0.0
    s = start.hour * 60 + start.minute
    e = end.hour * 60 + end.minute
    if e <= s:
        e += 24 * 60
    return round((e - s) / 60, 2)


class RosterScheduleService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._audit = AuditService()

    # -- shift timings -------------------------------------------------------------------------

    async def _shift_timings(
        self, company_id: UUID, on: date
    ) -> dict[UUID, tuple[time | None, time | None]]:
        """Published version covering `on`, else the master row's own timings."""
        rows = (
            await self._session.execute(
                select(ShiftVersion.shift_id, ShiftVersion.start_time, ShiftVersion.end_time)
                .where(
                    ShiftVersion.company_id == company_id,
                    ShiftVersion.status == "PUBLISHED",
                    ShiftVersion.deleted_at.is_(None),
                    ShiftVersion.effective_from <= on,
                    (ShiftVersion.effective_to.is_(None)) | (ShiftVersion.effective_to >= on),
                )
                .order_by(ShiftVersion.effective_from)
            )
        ).all()
        return {r.shift_id: (r.start_time, r.end_time) for r in rows}

    # -- effective shift (roster, else assignment) --------------------------------------------

    async def _off_day_flags(self, company_id: UUID, on: date) -> dict[UUID, tuple[bool, bool]]:
        """(operates on holidays, operates on weekly offs) of each shift's version covering `on`."""
        rows = (
            await self._session.execute(
                select(
                    ShiftVersion.shift_id,
                    ShiftVersion.operates_on_holiday,
                    ShiftVersion.operates_on_weekly_off,
                ).where(
                    ShiftVersion.company_id == company_id,
                    ShiftVersion.status == "PUBLISHED",
                    ShiftVersion.deleted_at.is_(None),
                    ShiftVersion.effective_from <= on,
                    or_(ShiftVersion.effective_to.is_(None), ShiftVersion.effective_to >= on),
                )
            )
        ).all()
        return {
            r.shift_id: (bool(r.operates_on_holiday), bool(r.operates_on_weekly_off)) for r in rows
        }

    async def _effective_shifts(
        self,
        company_id: UUID,
        employee_ids: Collection[UUID],
        days: Sequence[date],
        *,
        calendar_aware: bool = False,
    ) -> dict[tuple[UUID, date], UUID | None]:
        """The shift each employee works on each date: the engine's precedence
        (`work_schedule.shift_id_for`), resolved for many employees and dates in two queries.
        A date with no working shift (no shift, a rostered day off, or a week-off override) maps
        to None. Rows are filtered by `company_id`, so another company's data is never read.

        `calendar_aware` (RW-01): a person on their *default* shift is not working on a weekly
        off or holiday of their work calendar unless the shift operates on that kind of day, which
        is how the attendance engine reads it. A person with a published roster row for the date
        is working exactly as rostered, whatever the calendar says. The work calendar is resolved
        once per employee for the first date, so a calendar assignment that changes in the middle
        of the range is not followed; the engine, which resolves per date, remains the authority
        for attendance."""
        if not employee_ids or not days:
            return {}
        first, last = min(days), max(days)
        ids = list(employee_ids)
        assignments = (
            (
                await self._session.execute(
                    select(EmployeeAssignment).where(
                        EmployeeAssignment.company_id == company_id,
                        EmployeeAssignment.employee_id.in_(ids),
                        EmployeeAssignment.deleted_at.is_(None),
                        EmployeeAssignment.effective_from <= last,
                        or_(
                            EmployeeAssignment.effective_to.is_(None),
                            EmployeeAssignment.effective_to >= first,
                        ),
                    )
                )
            )
            .scalars()
            .all()
        )
        rosters = (
            (
                await self._session.execute(
                    select(ShiftRoster).where(
                        ShiftRoster.company_id == company_id,
                        ShiftRoster.employee_id.in_(ids),
                        ShiftRoster.status == "PUBLISHED",
                        ShiftRoster.deleted_at.is_(None),
                        ShiftRoster.roster_date >= first,
                        ShiftRoster.roster_date <= last,
                    )
                )
            )
            .scalars()
            .all()
        )
        by_employee: dict[UUID, list[EmployeeAssignment]] = defaultdict(list)
        for a in assignments:
            by_employee[a.employee_id].append(a)
        roster_by_cell = {(r.employee_id, r.roster_date): r for r in rosters}
        out: dict[tuple[UUID, date], UUID | None] = {}
        from_default: list[tuple[UUID, date]] = []
        for emp_id in ids:
            for d in days:
                assignment = next(
                    (
                        a
                        for a in by_employee.get(emp_id, ())
                        if a.effective_from <= d and (a.effective_to is None or a.effective_to >= d)
                    ),
                    None,
                )
                roster = roster_by_cell.get((emp_id, d))
                shift_id, source = shift_id_for(assignment, roster)
                if roster is not None and roster.is_week_off_override:
                    shift_id = None
                out[(emp_id, d)] = shift_id
                if shift_id is not None and source == "ASSIGNMENT":
                    from_default.append((emp_id, d))
        if calendar_aware and from_default:
            await self._drop_non_working_default_days(company_id, out, from_default, first, last)
        return out

    async def _drop_non_working_default_days(
        self,
        company_id: UUID,
        out: dict[tuple[UUID, date], UUID | None],
        default_cells: list[tuple[UUID, date]],
        first: date,
        last: date,
    ) -> None:
        resolver = CalendarResolutionService(self._session, memo={})
        flags = await self._off_day_flags(company_id, first)
        classified: dict[tuple[UUID, UUID | None], dict[date, tuple[str, bool]]] = {}
        per_employee: dict[UUID, dict[date, tuple[str, bool]] | None] = {}
        for emp_id, d in default_cells:
            if emp_id not in per_employee:
                choice = await resolver.resolve_calendar_choice(company_id, emp_id, first)
                if choice is None:
                    per_employee[emp_id] = None  # unresolved calendar: keep the person scheduled
                else:
                    key = (choice.work_calendar.id, choice.weekly_off_pattern_id)
                    if key not in classified:
                        rng = await resolver.classify_range_for_work_calendar(
                            company_id,
                            choice.work_calendar.id,
                            first,
                            last,
                            weekly_off_pattern_id_override=choice.weekly_off_pattern_id,
                            _weekly_off_override_present=True,
                        )
                        classified[key] = {
                            r.date: (r.day_type, working_fraction_of(r) > 0) for r in rng
                        }
                    per_employee[emp_id] = classified[key]
            by_date = per_employee[emp_id]
            if by_date is None or d not in by_date:
                continue
            day_type, works = by_date[d]
            if works:
                continue
            shift_id = out[(emp_id, d)]
            on_holiday, on_weekly_off = (
                flags.get(shift_id, (False, False)) if shift_id else (False, False)
            )
            operates = (day_type == "HOLIDAY" and on_holiday) or (
                day_type == "WEEKLY_OFF" and on_weekly_off
            )
            if not operates:
                out[(emp_id, d)] = None

    async def _effective_shift(self, company_id: UUID, employee_id: UUID, on: date) -> UUID | None:
        return (await self._effective_shifts(company_id, [employee_id], [on])).get(
            (employee_id, on)
        )

    # -- weekly schedule -----------------------------------------------------------------------

    async def weekly_schedule(
        self,
        company_id: UUID,
        *,
        week_start: date,
        branch_id: UUID | None,
        department_id: UUID | None,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
    ) -> WeeklySchedule:
        days = [week_start + timedelta(days=i) for i in range(7)]
        week_end = days[-1]
        visible = await _resolve_visible_employee_ids(
            self._session, company_id, scope, caller_employee_id
        )

        emp_stmt = (
            select(Employee, Department.name.label("dept"))
            .join(
                EmployeeAssignment,
                (EmployeeAssignment.employee_id == Employee.id)
                & (EmployeeAssignment.effective_to.is_(None))
                & (EmployeeAssignment.deleted_at.is_(None)),
            )
            .outerjoin(Department, Department.id == EmployeeAssignment.department_id)
            .where(Employee.company_id == company_id, Employee.status.in_(_LIVE_STATUSES))
        )
        if branch_id:
            emp_stmt = emp_stmt.where(EmployeeAssignment.branch_id == branch_id)
        if department_id:
            emp_stmt = emp_stmt.where(EmployeeAssignment.department_id == department_id)
        if visible is not None:
            emp_stmt = emp_stmt.where(Employee.id.in_(visible or {uuid4()}))
        emp_rows = (await self._session.execute(emp_stmt)).all()
        employees = {e.id: (e, dept) for e, dept in emp_rows}

        roster = (
            (
                await self._session.execute(
                    select(ShiftRoster).where(
                        ShiftRoster.company_id == company_id,
                        ShiftRoster.status == "PUBLISHED",
                        ShiftRoster.deleted_at.is_(None),
                        ShiftRoster.roster_date >= week_start,
                        ShiftRoster.roster_date <= week_end,
                        ShiftRoster.employee_id.in_(employees.keys() or {uuid4()}),
                    )
                )
            )
            .scalars()
            .all()
        )

        shifts = (
            (
                await self._session.execute(
                    select(Shift)
                    .where(
                        Shift.company_id == company_id,
                        Shift.deleted_at.is_(None),
                        Shift.is_active.is_(True),
                    )
                    .order_by(Shift.created_at)
                )
            )
            .scalars()
            .all()
        )
        timings = await self._shift_timings(company_id, week_start)

        pending = (
            (
                await self._session.execute(
                    select(ShiftSwapRequest).where(
                        ShiftSwapRequest.company_id == company_id,
                        ShiftSwapRequest.status == "PENDING",
                    )
                )
            )
            .scalars()
            .all()
        )
        swap_dates = {(s.swap_date, s.requester_shift_id) for s in pending} | {
            (s.swap_date, s.counterpart_shift_id) for s in pending
        }

        effective = await self._effective_shifts(
            company_id, list(employees), days, calendar_aware=True
        )
        by_cell: dict[tuple[UUID, date], list[UUID]] = defaultdict(list)
        for (emp_id, day), working_shift in effective.items():
            if working_shift is not None:
                by_cell[(working_shift, day)].append(emp_id)

        out_shifts: list[ScheduleShift] = []
        below_total = 0
        met_cells = 0
        target_cells = 0
        targeted = 0
        night_people: set[UUID] = set()
        night_shifts = 0
        allocated = 0.0
        rostered: set[UUID] = set()

        for sh in shifts:
            start, end = timings.get(sh.id, (sh.start_time, sh.end_time))
            daily = _duration_hours(start, end)
            cells: list[ScheduleCell] = []
            dept_counts: dict[str, int] = defaultdict(int)
            peak = 0
            people_in_shift: set[UUID] = set()
            operating = 0
            below = 0
            for d in days:
                ids = by_cell.get((sh.id, d), [])
                people_in_shift.update(ids)
                peak = max(peak, len(ids))
                if ids:
                    operating += 1
                    allocated += daily * len(ids)
                met: bool | None = None
                if sh.min_staff:
                    if ids:
                        met = len(ids) >= sh.min_staff
                        target_cells += 1
                        if met:
                            met_cells += 1
                        else:
                            below += 1
                ordered = sorted(ids, key=lambda i: _full_name(employees[i][0]))
                cells.append(
                    ScheduleCell(
                        date=d,
                        count=len(ids),
                        met=met,
                        people=[
                            SchedulePerson(
                                id=i,
                                name=_full_name(employees[i][0]),
                                initials=_initials(_full_name(employees[i][0])),
                            )
                            for i in ordered[:_PEOPLE_PREVIEW]
                        ],
                        has_pending_swap=(d, sh.id) in swap_dates,
                    )
                )
            if not people_in_shift and sh.id not in timings:
                continue  # never published and nobody rostered: not part of the schedule
            for i in people_in_shift:
                dept_counts[employees[i][1] or "Unassigned"] += 1
            rostered.update(people_in_shift)
            if sh.min_staff:
                targeted += 1
            if sh.is_night_shift:
                night_people.update(people_in_shift)
                night_shifts += 1
            below_total += below
            out_shifts.append(
                ScheduleShift(
                    id=sh.id,
                    name=sh.name,
                    code=sh.code,
                    start_time=start,
                    end_time=end,
                    is_night_shift=sh.is_night_shift,
                    daily_hours=daily,
                    weekly_hours=round(daily * operating, 2),
                    min_staff=sh.min_staff,
                    peak_staff=peak,
                    departments=[
                        n for n, _ in sorted(dept_counts.items(), key=lambda kv: (-kv[1], kv[0]))
                    ][:3],
                    days_below_target=below,
                    cells=cells,
                )
            )

        last_update = max((r.updated_at for r in roster), default=None)
        return WeeklySchedule(
            week_start=week_start,
            week_end=week_end,
            days=days,
            shifts=out_shifts,
            totals=ScheduleTotals(
                active_headcount=len(employees),
                rostered_staff=len(rostered),
                coverage_pct=round(100 * met_cells / target_cells, 1) if target_cells else None,
                shifts_with_target=targeted,
                cells_below_target=below_total,
                night_staff=len(night_people),
                night_shift_count=night_shifts,
                pending_swaps=len(pending),
                allocated_hours=round(allocated, 1),
                last_roster_update=last_update,
            ),
        )

    # -- swap requests -------------------------------------------------------------------------

    async def _party(
        self, company_id: UUID, employee_id: UUID, shift_id: UUID, on: date
    ) -> SwapParty:
        row = (
            await self._session.execute(
                select(Employee, Department.name)
                .outerjoin(
                    EmployeeAssignment,
                    (EmployeeAssignment.employee_id == Employee.id)
                    & (EmployeeAssignment.effective_to.is_(None))
                    & (EmployeeAssignment.deleted_at.is_(None)),
                )
                .outerjoin(Department, Department.id == EmployeeAssignment.department_id)
                .where(Employee.id == employee_id, Employee.company_id == company_id)
            )
        ).first()
        shift = (
            await self._session.execute(
                select(Shift).where(Shift.id == shift_id, Shift.company_id == company_id)
            )
        ).scalar_one()
        start, end = (await self._shift_timings(company_id, on)).get(
            shift_id, (shift.start_time, shift.end_time)
        )
        assert row is not None
        emp, dept = row
        return SwapParty(
            employee_id=employee_id,
            name=_full_name(emp),
            code=emp.employee_code,
            department=dept,
            shift_id=shift_id,
            shift_name=shift.name,
            shift_start=start,
            shift_end=end,
        )

    async def _coverage_ok(self, company_id: UUID, s: ShiftSwapRequest) -> bool:
        """Both shifts still meet their target on the date. A swap exchanges one person each way,
        so headcount per shift is unchanged: the check is that neither is already below target."""
        for shift_id in {s.requester_shift_id, s.counterpart_shift_id}:
            min_staff = (
                await self._session.execute(select(Shift.min_staff).where(Shift.id == shift_id))
            ).scalar_one()
            if not min_staff:
                continue
            count = (
                await self._session.execute(
                    select(func.count())
                    .select_from(ShiftRoster)
                    .where(
                        ShiftRoster.company_id == company_id,
                        ShiftRoster.shift_id == shift_id,
                        ShiftRoster.roster_date == s.swap_date,
                        ShiftRoster.status == "PUBLISHED",
                        ShiftRoster.deleted_at.is_(None),
                        ShiftRoster.is_week_off_override.is_(False),
                    )
                )
            ).scalar_one()
            if count < min_staff:
                return False
        return True

    async def _read(self, company_id: UUID, s: ShiftSwapRequest) -> SwapRequestRead:
        return SwapRequestRead(
            id=s.id,
            reference=s.reference,
            swap_date=s.swap_date,
            status=s.status,
            reason=s.reason,
            counterpart_consented=s.counterpart_consented,
            coverage_ok=await self._coverage_ok(company_id, s),
            requester=await self._party(
                company_id, s.requester_employee_id, s.requester_shift_id, s.swap_date
            ),
            counterpart=await self._party(
                company_id, s.counterpart_employee_id, s.counterpart_shift_id, s.swap_date
            ),
            created_at=s.created_at,
            decided_at=s.decided_at,
            decision_note=s.decision_note,
        )

    async def list_swaps(
        self,
        company_id: UUID,
        *,
        status: str | None,
        date_from: date | None,
        date_to: date | None,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
    ) -> list[SwapRequestRead]:
        await self._expire_stale(company_id, await self.company_today(company_id))
        visible = await _resolve_visible_employee_ids(
            self._session, company_id, scope, caller_employee_id
        )
        stmt = select(ShiftSwapRequest).where(ShiftSwapRequest.company_id == company_id)
        if status:
            stmt = stmt.where(ShiftSwapRequest.status == status)
        if date_from:
            stmt = stmt.where(ShiftSwapRequest.swap_date >= date_from)
        if date_to:
            stmt = stmt.where(ShiftSwapRequest.swap_date <= date_to)
        if visible is not None:
            stmt = stmt.where(
                ShiftSwapRequest.requester_employee_id.in_(visible or {uuid4()})
                | ShiftSwapRequest.counterpart_employee_id.in_(visible or {uuid4()})
            )
        rows = (
            (
                await self._session.execute(
                    stmt.order_by(ShiftSwapRequest.created_at.desc()).limit(100)
                )
            )
            .scalars()
            .all()
        )
        return [await self._read(company_id, r) for r in rows]

    async def _published(
        self, company_id: UUID, employee_id: UUID, on: date, *, for_update: bool = False
    ) -> ShiftRoster | None:
        stmt = select(ShiftRoster).where(
            ShiftRoster.company_id == company_id,
            ShiftRoster.employee_id == employee_id,
            ShiftRoster.roster_date == on,
            ShiftRoster.status == "PUBLISHED",
            ShiftRoster.deleted_at.is_(None),
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def company_today(self, company_id: UUID) -> date:
        """SH-17/SH-20 - "today" in the company's timezone, never the server's."""
        from hrms.modules.organisation.service import OrganisationService

        company = await OrganisationService(self._session).get_company_profile(company_id)
        return business_today(company.timezone)

    async def _expire_stale(self, company_id: UUID, today: date) -> None:
        """SH-20 - a pending swap whose date has passed can no longer happen; it was left PENDING
        for ever and could still be approved, rewriting a worked day's roster. Marked EXPIRED."""
        await self._session.execute(
            update(ShiftSwapRequest)
            .where(
                ShiftSwapRequest.company_id == company_id,
                ShiftSwapRequest.status == "PENDING",
                ShiftSwapRequest.swap_date < today,
            )
            .values(status="EXPIRED", updated_at=datetime.now(UTC))
        )

    async def create_swap(
        self,
        company_id: UUID,
        body: SwapRequestCreate,
        *,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
        actor_user_id: UUID | None,
    ) -> SwapRequestRead:
        if body.requester_employee_id == body.counterpart_employee_id:
            raise ValidationError("Choose two different employees to swap.")
        for emp_id in (body.requester_employee_id, body.counterpart_employee_id):
            await _ensure_employee_visible(
                self._session, company_id, emp_id, scope, caller_employee_id
            )
        return await self._create(
            company_id,
            requester_id=body.requester_employee_id,
            counterpart_id=body.counterpart_employee_id,
            swap_date=body.swap_date,
            reason=body.reason,
            consented=body.counterpart_consented,
            actor_user_id=actor_user_id,
        )

    async def create_my_swap(
        self,
        company_id: UUID,
        body: SwapRequestMine,
        *,
        caller_employee_id: UUID | None,
        actor_user_id: UUID | None,
    ) -> SwapRequestRead:
        """An employee's own request: the requester is the caller, the colleague must still consent
        and a manager still approves. The colleague need not be inside the caller's data scope."""
        if caller_employee_id is None:
            raise ValidationError("Your account is not linked to an employee record.")
        if body.counterpart_employee_id == caller_employee_id:
            raise ValidationError("Choose a colleague to swap with.")
        colleague = (
            await self._session.execute(
                select(Employee.id).where(
                    Employee.id == body.counterpart_employee_id,
                    Employee.company_id == company_id,
                    Employee.status.in_(_LIVE_STATUSES),
                )
            )
        ).scalar_one_or_none()
        if colleague is None:
            raise NotFoundError("Employee not found.")
        return await self._create(
            company_id,
            requester_id=caller_employee_id,
            counterpart_id=body.counterpart_employee_id,
            swap_date=body.swap_date,
            reason=body.reason,
            consented=False,
            actor_user_id=actor_user_id,
        )

    async def candidates(
        self,
        company_id: UUID,
        *,
        swap_date: date,
        caller_employee_id: UUID | None,
    ) -> list[SwapCandidate]:
        """Colleagues in the caller's department who work a different shift that day, whether it
        comes from a published roster row or from their default assignment (RW-01)."""
        if caller_employee_id is None:
            return []
        my_shift = await self._effective_shift(company_id, caller_employee_id, swap_date)
        if my_shift is None:
            return []
        my_department = (
            await self._session.execute(
                select(EmployeeAssignment.department_id).where(
                    EmployeeAssignment.employee_id == caller_employee_id,
                    EmployeeAssignment.effective_to.is_(None),
                    EmployeeAssignment.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        stmt = (
            select(Employee, Department.name)
            .outerjoin(
                EmployeeAssignment,
                (EmployeeAssignment.employee_id == Employee.id)
                & (EmployeeAssignment.effective_to.is_(None))
                & (EmployeeAssignment.deleted_at.is_(None)),
            )
            .outerjoin(Department, Department.id == EmployeeAssignment.department_id)
            .where(
                Employee.company_id == company_id,
                Employee.id != caller_employee_id,
                Employee.status.in_(_LIVE_STATUSES),
            )
            .order_by(Employee.first_name, Employee.employee_code)
            .limit(2000)
        )
        if my_department is not None:
            stmt = stmt.where(EmployeeAssignment.department_id == my_department)
        people = (await self._session.execute(stmt)).all()
        shift_of = await self._effective_shifts(
            company_id, [emp.id for emp, _dept in people], [swap_date], calendar_aware=True
        )
        chosen: list[tuple[Employee, str | None, UUID]] = []
        for emp, dept in people:
            their_shift = shift_of.get((emp.id, swap_date))
            if their_shift is not None and their_shift != my_shift:
                chosen.append((emp, dept, their_shift))
        chosen = chosen[:200]
        shift_names = {
            sid: name
            for sid, name in (
                await self._session.execute(
                    select(Shift.id, Shift.name).where(
                        Shift.company_id == company_id,
                        Shift.id.in_({sid for _e, _d, sid in chosen} or {uuid4()}),
                    )
                )
            ).all()
        }
        return [
            SwapCandidate(
                employee_id=emp.id,
                name=_full_name(emp),
                code=emp.employee_code,
                department=dept,
                shift_id=sid,
                shift_name=shift_names.get(sid, ""),
            )
            for emp, dept, sid in chosen
        ]

    async def _create(
        self,
        company_id: UUID,
        *,
        requester_id: UUID,
        counterpart_id: UUID,
        swap_date: date,
        reason: str | None,
        consented: bool,
        actor_user_id: UUID | None,
    ) -> SwapRequestRead:
        # SH-20 - in the company's timezone, for HR and self-service alike (before: the server's
        # date, and only on the self-service path).
        if swap_date < await self.company_today(company_id):
            raise ValidationError("You can only swap shifts that have not happened yet.")
        shifts_on_date = await self._effective_shifts(
            company_id, [requester_id, counterpart_id], [swap_date]
        )
        a_shift = shifts_on_date.get((requester_id, swap_date))
        b_shift = shifts_on_date.get((counterpart_id, swap_date))
        if a_shift is None or b_shift is None:
            raise ValidationError("Both employees need a shift on that date to swap.")
        if a_shift == b_shift:
            raise ValidationError("Both employees are already on the same shift that day.")
        already = (
            await self._session.execute(
                select(func.count())
                .select_from(ShiftSwapRequest)
                .where(
                    ShiftSwapRequest.company_id == company_id,
                    ShiftSwapRequest.swap_date == swap_date,
                    ShiftSwapRequest.status == "PENDING",
                    ShiftSwapRequest.requester_employee_id.in_([requester_id, counterpart_id])
                    | ShiftSwapRequest.counterpart_employee_id.in_([requester_id, counterpart_id]),
                )
            )
        ).scalar_one()
        if already:
            raise ConflictError("One of you already has a pending swap request for that day.")
        # SH-20 - numbered under a per-company lock: two requests created at once both read the
        # same count before, and took the same reference.
        await lock_shift_swap_reference(self._session, company_id)
        count = (
            await self._session.execute(
                select(func.count())
                .select_from(ShiftSwapRequest)
                .where(ShiftSwapRequest.company_id == company_id)
            )
        ).scalar_one()
        swap = ShiftSwapRequest(
            id=uuid4(),
            company_id=company_id,
            reference=f"SW-{200 + count + 1}",
            swap_date=swap_date,
            requester_employee_id=requester_id,
            counterpart_employee_id=counterpart_id,
            requester_shift_id=a_shift,
            counterpart_shift_id=b_shift,
            reason=reason,
            status="PENDING",
            counterpart_consented=consented,
        )
        self._session.add(swap)
        await self._session.flush()
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="SHIFT_SWAP_REQUESTED",
            entity_type="shift_swap_request",
            entity_id=swap.id,
            after={"reference": swap.reference, "swap_date": swap.swap_date.isoformat()},
        )
        await self._notify_swap(company_id, swap, "REQUESTED", actor_user_id)
        return await self._read(company_id, swap)

    async def _insert_swap_roster_row(
        self,
        company_id: UUID,
        *,
        employee_id: UUID,
        swap: ShiftSwapRequest,
        shift_id: UUID,
        now: datetime,
        actor_user_id: UUID | None,
    ) -> None:
        unpublished = (
            await self._session.execute(
                select(ShiftRoster.id).where(
                    ShiftRoster.company_id == company_id,
                    ShiftRoster.employee_id == employee_id,
                    ShiftRoster.roster_date == swap.swap_date,
                    ShiftRoster.deleted_at.is_(None),
                )
            )
        ).first()
        if unpublished is not None:
            raise ConflictError(
                "A draft roster entry exists for one of the employees on that date. "
                "Publish or delete it first."
            )
        row = ShiftRoster(
            id=uuid4(),
            company_id=company_id,
            employee_id=employee_id,
            roster_date=swap.swap_date,
            shift_id=shift_id,
            is_week_off_override=False,
            is_holiday_working_override=False,
            status="PUBLISHED",
            reason=f"Shift swap {swap.reference}",
            version=1,
            created_by=actor_user_id,
            updated_by=actor_user_id,
            created_at=now,
            updated_at=now,
        )
        try:
            async with self._session.begin_nested():
                self._session.add(row)
                await self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "The roster changed since this swap was requested. Decline it and raise a new one."
            ) from exc
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="SHIFT_ROSTER_CREATED",
            entity_type="shift_roster",
            entity_id=row.id,
            after={
                "employee_id": str(employee_id),
                "roster_date": swap.swap_date.isoformat(),
                "shift_id": str(shift_id),
                "status": "PUBLISHED",
                "reason": row.reason,
            },
        )

    async def decide(
        self,
        company_id: UUID,
        swap_id: UUID,
        *,
        approve: bool,
        note: str | None,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
        actor_user_id: UUID | None,
    ) -> SwapRequestRead:
        swap = (
            await self._session.execute(
                select(ShiftSwapRequest)
                .where(ShiftSwapRequest.id == swap_id, ShiftSwapRequest.company_id == company_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if swap is None:
            raise NotFoundError("Swap request not found.")
        for emp_id in (swap.requester_employee_id, swap.counterpart_employee_id):
            await _ensure_employee_visible(
                self._session, company_id, emp_id, scope, caller_employee_id
            )
        if swap.status != "PENDING":
            raise ConflictError("This swap request has already been decided.")

        now = datetime.now(UTC)
        if approve:
            if swap.swap_date < await self.company_today(company_id):
                raise ConflictError("This swap's date has passed, so it can no longer be approved.")
            if not swap.counterpart_consented:
                raise ConflictError("The colleague has not agreed to this swap yet.")
            await _ensure_date_open(self._session, company_id, swap.swap_date, employee_id=None)
            # SH-20 - both roster rows are locked before they are checked and rewritten, in a
            # fixed order (employee id), so a concurrent roster edit cannot slip in between and
            # two decisions on overlapping swaps cannot deadlock.
            locked = {
                emp_id: await self._published(company_id, emp_id, swap.swap_date, for_update=True)
                for emp_id in sorted(
                    (swap.requester_employee_id, swap.counterpart_employee_id), key=str
                )
            }
            a = locked[swap.requester_employee_id]
            b = locked[swap.counterpart_employee_id]
            # RW-01 - a person on their default shift has no roster row; what they work is the
            # assignment's shift. Same precedence as everywhere else.
            current = await self._effective_shifts(
                company_id,
                [swap.requester_employee_id, swap.counterpart_employee_id],
                [swap.swap_date],
            )
            if (
                current.get((swap.requester_employee_id, swap.swap_date)) != swap.requester_shift_id
                or current.get((swap.counterpart_employee_id, swap.swap_date))
                != swap.counterpart_shift_id
            ):
                raise ConflictError(
                    "The roster changed since this swap was requested. "
                    "Decline it and raise a new one."
                )
            # The swap writes published roster rows, so both shifts must still be active and
            # scheduled that day - either can be deactivated while the request waits.
            for shift_id in (swap.requester_shift_id, swap.counterpart_shift_id):
                await _ensure_shift_usable_on(self._session, company_id, shift_id, swap.swap_date)
            new_shift = {
                swap.requester_employee_id: swap.counterpart_shift_id,
                swap.counterpart_employee_id: swap.requester_shift_id,
            }
            for emp_id, row in ((swap.requester_employee_id, a), (swap.counterpart_employee_id, b)):
                if row is not None:
                    row.shift_id = new_shift[emp_id]
                    row.version += 1
                    row.updated_at = now
                    row.updated_by = actor_user_id
                    row.reason = f"Shift swap {swap.reference}"
                    continue
                # No published row: the person was on their default shift. Record the swapped
                # shift for this one date as a published roster row, which overrides the default
                # and leaves the assignment itself (and every other date) untouched.
                await self._insert_swap_roster_row(
                    company_id,
                    employee_id=emp_id,
                    swap=swap,
                    shift_id=new_shift[emp_id],
                    now=now,
                    actor_user_id=actor_user_id,
                )
            # Invariant C - both employees' day now runs on the other shift.
            from hrms.modules.attendance.recalc import request_recalc

            for emp_id in (swap.requester_employee_id, swap.counterpart_employee_id):
                await request_recalc(
                    self._session,
                    company_id=company_id,
                    employee_id=emp_id,
                    date_from=swap.swap_date,
                    date_to=swap.swap_date,
                    reason="SWAP_APPROVED",
                    source_entity_type="shift_swap_request",
                    source_entity_id=swap.id,
                    requested_by=actor_user_id,
                )
        swap.status = "APPROVED" if approve else "DECLINED"
        swap.decided_by = actor_user_id
        swap.decided_at = now
        swap.decision_note = note
        swap.updated_at = now
        await self._session.flush()
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="SHIFT_SWAP_APPROVED" if approve else "SHIFT_SWAP_DECLINED",
            entity_type="shift_swap_request",
            entity_id=swap.id,
            after={"reference": swap.reference, "status": swap.status},
        )
        await self._notify_swap(
            company_id, swap, "APPROVED" if approve else "DECLINED", actor_user_id
        )
        return await self._read(company_id, swap)

    async def _own_pending(self, company_id: UUID, swap_id: UUID) -> ShiftSwapRequest:
        swap = (
            await self._session.execute(
                select(ShiftSwapRequest)
                .where(ShiftSwapRequest.id == swap_id, ShiftSwapRequest.company_id == company_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if swap is None:
            raise NotFoundError("Swap request not found.")
        if swap.status != "PENDING":
            raise ConflictError("This swap request has already been decided.")
        return swap

    async def consent(
        self,
        company_id: UUID,
        swap_id: UUID,
        *,
        caller_employee_id: UUID | None,
        actor_user_id: UUID | None,
    ) -> SwapRequestRead:
        """The colleague agrees to swap. Only the counterpart may do this."""
        swap = await self._own_pending(company_id, swap_id)
        if caller_employee_id is None or swap.counterpart_employee_id != caller_employee_id:
            raise NotFoundError("Swap request not found.")
        swap.counterpart_consented = True
        swap.updated_at = datetime.now(UTC)
        await self._session.flush()
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="SHIFT_SWAP_CONSENTED",
            entity_type="shift_swap_request",
            entity_id=swap.id,
            after={"reference": swap.reference},
        )
        await self._notify_swap(company_id, swap, "CONSENTED", actor_user_id)
        return await self._read(company_id, swap)

    async def _notify_swap(
        self, company_id: UUID, swap: ShiftSwapRequest, event: str, actor_user_id: UUID | None
    ) -> None:
        """In-app notifications for a swap's lifecycle: the colleague is asked first, roster
        managers once the colleague has agreed, and both employees hear the outcome."""
        requester = await employee_user_id(self._session, company_id, swap.requester_employee_id)
        counterpart = await employee_user_id(
            self._session, company_id, swap.counterpart_employee_id
        )
        on = fmt_date(swap.swap_date)
        common: dict[str, Any] = {
            "company_id": company_id,
            "exclude": [actor_user_id],
            "entity_type": "shift_swap_request",
            "entity_id": swap.id,
            "action_url": SHIFT_SWAPS_PATH,
        }
        await settle(
            self._session,
            company_id=company_id,
            entity_type="shift_swap_request",
            entity_id=swap.id,
            types=(SHIFT_SWAP_REQUESTED,),
        )
        if event in ("REQUESTED", "CONSENTED"):
            name = await employee_name(self._session, company_id, swap.requester_employee_id)
            if not swap.counterpart_consented:
                await notify(
                    self._session,
                    **common,
                    recipients=[counterpart],
                    type=SHIFT_SWAP_REQUESTED,
                    title="Shift swap request",
                    body=f"{name} would like to swap shifts with you on {on}.",
                    dedupe_key=f"{SHIFT_SWAP_REQUESTED.code}:{swap.id}:COLLEAGUE",
                    action_label="Respond",
                )
            else:
                await notify(
                    self._session,
                    **common,
                    recipients=await reviewer_user_ids_for_employee(
                        self._session,
                        company_id,
                        ATTENDANCE_ROSTER_MANAGE,
                        swap.requester_employee_id,
                    ),
                    type=SHIFT_SWAP_REQUESTED,
                    title="Shift swap awaiting your approval",
                    body=f"{name} and a colleague agreed to swap shifts on {on}.",
                    dedupe_key=f"{SHIFT_SWAP_REQUESTED.code}:{swap.id}:MANAGER",
                    action_label="Review",
                )
            return
        outcome = {
            "APPROVED": "approved",
            "DECLINED": "declined",
            "WITHDRAWN": "withdrawn",
            "REFUSED": "declined by your colleague",
        }[event]
        await notify(
            self._session,
            **common,
            recipients=[requester, counterpart],
            type=SHIFT_SWAP_DECIDED,
            title=f"Shift swap {outcome}",
            body=f"The shift swap {swap.reference} for {on} was {outcome}.",
            dedupe_key=f"{SHIFT_SWAP_DECIDED.code}:{swap.id}",
            action_label="View schedule",
        )

    async def withdraw(
        self,
        company_id: UUID,
        swap_id: UUID,
        *,
        caller_employee_id: UUID | None,
        actor_user_id: UUID | None,
    ) -> SwapRequestRead:
        """The requester takes the request back, or the colleague turns it down."""
        swap = await self._own_pending(company_id, swap_id)
        is_requester = caller_employee_id == swap.requester_employee_id
        is_counterpart = caller_employee_id == swap.counterpart_employee_id
        if caller_employee_id is None or not (is_requester or is_counterpart):
            raise NotFoundError("Swap request not found.")
        now = datetime.now(UTC)
        swap.status = "DECLINED"
        swap.decided_by = actor_user_id
        swap.decided_at = now
        swap.decision_note = (
            "Withdrawn by the requester" if is_requester else "Declined by colleague"
        )
        swap.updated_at = now
        await self._session.flush()
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="SHIFT_SWAP_WITHDRAWN" if is_requester else "SHIFT_SWAP_REFUSED",
            entity_type="shift_swap_request",
            entity_id=swap.id,
            after={"reference": swap.reference, "status": swap.status},
        )
        await self._notify_swap(
            company_id, swap, "WITHDRAWN" if is_requester else "REFUSED", actor_user_id
        )
        return await self._read(company_id, swap)
