"""The four Phase 1 templates. All notify-only, all reads.

Each reuses the owning module's own detector and never recomputes its rules:

* missing punch reads the `INCOMPLETE` status the attendance engine already stored;
* repeated absence calls `PatternAlertService`, the same service behind the attendance pattern
  alerts, with its existing thresholds;
* pending approval age reads the three approval tables and resolves the reviewer with the same
  function the "awaiting your approval" notification uses;
* probation lead time reads `employment.probation_end_date`.

None of them approves, rejects, confirms, reassigns or changes any status. A template's
`find_subjects` runs in a read-only transaction, so that is enforced by the database as well as
by this code.
"""

import hashlib
from collections import defaultdict
from datetime import date, timedelta
from typing import Any, ClassVar
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import Field, model_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.config.settings import get_settings
from hrms.modules.attendance.patterns import PatternAlertService, describe_alert
from hrms.modules.attendance.summary import SummaryFilters
from hrms.modules.automation.lookups import (
    company_tz_name,
    confirmers_by_employee,
    display_names,
    fmt_date,
    login_ids,
    openable_by,
    pending_reviewers,
    reporting_managers,
    short_list,
)
from hrms.modules.automation.templates import (
    LOCAL_TIME_PATTERN,
    AutomationTemplate,
    Message,
    Subject,
    TemplateParams,
    register_template,
)
from hrms.modules.employee.permissions import EMPLOYEE_CONFIRM
from hrms.modules.notification import types as ntypes
from hrms.modules.notification.approvals import (
    LEAVE_FLOW,
    OVERTIME_FLOW,
    REGULARIZATION_FLOW,
    ApprovalFlow,
)
from hrms.modules.notification.producer import permission_holder_user_ids

_MAX_DATES_SHOWN = 5


def _who(user_id: UUID) -> str:
    """A short, non-reversible tag for one recipient, for the idempotency period. The period shows
    in a preview, which shows recipient counts and never identities."""
    return hashlib.sha256(user_id.bytes).hexdigest()[:16]


def _week(d: date) -> str:
    iso = d.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


# ------------------------------------------------------------------------------------ missing punch


class MissingPunchParams(TemplateParams):
    local_time: str = Field(default="10:30", pattern=LOCAL_TIME_PATTERN)
    #: How many days back to look for incomplete days (today is never included).
    lookback_days: int = Field(default=3, ge=1, le=14)
    notify_employee: bool = True
    notify_manager: bool = True

    @model_validator(mode="after")
    def _someone(self) -> "MissingPunchParams":
        if not (self.notify_employee or self.notify_manager):
            raise ValueError("choose at least one of notify_employee and notify_manager")
        return self


class MissingPunchTemplate(AutomationTemplate):
    code: ClassVar[str] = "MISSING_PUNCH"
    title: ClassVar[str] = "Missing punch reminder"
    category: ClassVar[str] = "Attendance"
    description: ClassVar[str] = (
        "In-app reminder when a recent day is still incomplete (a punch is missing), to the "
        "employee and/or their reporting manager. The existing 10:00 reminder e-mail is "
        "unchanged and this adds no e-mail."
    )
    notification_type: ClassVar[ntypes.NotificationType] = ntypes.AUTOMATION_MISSING_PUNCH
    params_model: ClassVar[type[TemplateParams]] = MissingPunchParams

    async def find_subjects(
        self, session: AsyncSession, company_id: UUID, params: TemplateParams, business_date: date
    ) -> list[Subject]:
        assert isinstance(params, MissingPunchParams)
        first = business_date - timedelta(days=params.lookback_days)
        last = business_date - timedelta(days=1)
        rows = (
            await session.execute(
                text(
                    "SELECT d.employee_id, d.attendance_date FROM attendance_day d "
                    "JOIN employee e ON e.id = d.employee_id AND e.company_id = d.company_id "
                    "WHERE d.company_id = :cid AND d.attendance_status = 'INCOMPLETE' "
                    "AND NOT d.is_locked AND d.attendance_date BETWEEN :f AND :t "
                    "AND e.deleted_at IS NULL AND e.is_active "
                    "ORDER BY d.employee_id, d.attendance_date"
                ),
                {"cid": company_id, "f": first, "t": last},
            )
        ).all()
        dates: dict[UUID, list[date]] = defaultdict(list)
        for r in rows:
            dates[r.employee_id].append(r.attendance_date)
        if not dates:
            return []
        period = business_date.isoformat()
        subjects: list[Subject] = []
        logins = await login_ids(session, company_id, dates)
        if params.notify_employee:
            for emp, days in dates.items():
                if emp in logins:
                    subjects.append(
                        Subject("EMPLOYEE", emp, period, (logins[emp],), {"dates": days})
                    )
        if params.notify_manager:
            managers = await reporting_managers(session, company_id, dates, business_date)
            by_manager: dict[UUID, list[UUID]] = defaultdict(list)
            for emp, mgr in managers.items():
                by_manager[mgr].append(emp)
            mgr_logins = await login_ids(session, company_id, by_manager)
            for mgr, team in by_manager.items():
                if mgr in mgr_logins:
                    day_count = sum(len(dates[e]) for e in team)
                    subjects.append(
                        Subject(
                            "MANAGER",
                            mgr,
                            period,
                            (mgr_logins[mgr],),
                            {"people": len(team), "days": day_count},
                        )
                    )
        return subjects

    def build_message(self, subject: Subject, params: TemplateParams) -> Message:
        if subject.subject_type == "EMPLOYEE":
            days: list[date] = subject.facts["dates"]
            shown = ", ".join(fmt_date(d) for d in days[:_MAX_DATES_SHOWN])
            more = len(days) - _MAX_DATES_SHOWN
            if more > 0:
                shown += f" and {more} more"
            return Message(
                title="A punch is missing from your attendance",
                body=f"These days are incomplete: {shown}. Request a correction before the "
                "period closes.",
                action_url="/app/regularizations",
                action_label="Fix attendance",
            )
        people, days_n = subject.facts["people"], subject.facts["days"]
        who = "1 person" if people == 1 else f"{people} people"
        return Message(
            title="Missing punches on your team",
            body=f"{who} on your team ha{'s' if people == 1 else 've'} incomplete attendance "
            f"({days_n} day{'s' if days_n != 1 else ''} in total).",
            action_url="/app/attendance",
            action_label="Review",
        )


# ------------------------------------------------------------------------------- repeated absence


class AbsencePatternParams(TemplateParams):
    local_time: str = Field(default="10:30", pattern=LOCAL_TIME_PATTERN)
    #: Also alert on the same weekday being missed again and again (the Monday/Friday habit).
    include_same_weekday: bool = False


class AbsencePatternTemplate(AutomationTemplate):
    code: ClassVar[str] = "ABSENCE_PATTERN"
    title: ClassVar[str] = "Repeated absence alert"
    category: ClassVar[str] = "Attendance"
    description: ClassVar[str] = (
        "Tells a manager when someone in their team has been absent on several days lately. Uses "
        "the same pattern rules as the attendance pattern alerts (their thresholds are set for the "
        "whole product, not per company), so it never disagrees with that screen. At most one "
        "note per manager per week."
    )
    notification_type: ClassVar[ntypes.NotificationType] = ntypes.AUTOMATION_ABSENCE_PATTERN
    params_model: ClassVar[type[TemplateParams]] = AbsencePatternParams

    async def find_subjects(
        self, session: AsyncSession, company_id: UUID, params: TemplateParams, business_date: date
    ) -> list[Subject]:
        assert isinstance(params, AbsencePatternParams)
        tz = await company_tz_name(session, company_id)
        service = PatternAlertService(session, get_settings())
        # Yesterday is the latest finished day; today is still in progress.
        result = await service.alerts(
            company_id,
            as_of=business_date - timedelta(days=1),
            filters=SummaryFilters(),
            today=business_date,
            timezone=tz,
        )
        wanted = {"frequent_absence"} | (
            {"repeat_absent_weekday"} if params.include_same_weekday else set()
        )
        alerts = [a for a in result.alerts if a.kind in wanted]
        if not alerts:
            return []
        employees = {a.employee_id for a in alerts}
        managers = await reporting_managers(session, company_id, employees, business_date)
        names = await display_names(session, company_id, employees)
        by_manager: dict[UUID, list[str]] = defaultdict(list)
        for a in alerts:
            mgr = managers.get(a.employee_id)
            if mgr is not None:
                by_manager[mgr].append(
                    f"{names.get(a.employee_id, 'An employee')}: "
                    f"{describe_alert(a, result.thresholds)}"
                )
        mgr_logins = await login_ids(session, company_id, by_manager)
        period = _week(business_date)
        return [
            Subject("MANAGER", mgr, period, (mgr_logins[mgr],), {"lines": lines})
            for mgr, lines in by_manager.items()
            if mgr in mgr_logins
        ]

    def build_message(self, subject: Subject, params: TemplateParams) -> Message:
        lines: list[str] = subject.facts["lines"]
        n = len(lines)
        return Message(
            title="Repeated absence in your team",
            body=(short_list(lines, 3) + ".") if n else "",
            action_url="/app/attendance",
            action_label="Review",
        )


# ------------------------------------------------------------------------- pending approval age

_FLOWS: dict[str, tuple[ApprovalFlow, str, str, str]] = {
    # key -> (flow, pending status, age column, subject type)
    "leave": (LEAVE_FLOW, "SUBMITTED", "submitted_at", "LEAVE"),
    "overtime": (OVERTIME_FLOW, "PENDING", "created_at", "OVERTIME"),
    "regularization": (REGULARIZATION_FLOW, "SUBMITTED", "submitted_at", "REGULARIZATION"),
}


class PendingApprovalParams(TemplateParams):
    local_time: str = Field(default="09:30", pattern=LOCAL_TIME_PATTERN)
    #: A request must have been waiting at least this many days.
    min_age_days: int = Field(default=2, ge=1, le=30)
    include_leave: bool = True
    include_overtime: bool = True
    include_regularization: bool = True

    @model_validator(mode="after")
    def _something(self) -> "PendingApprovalParams":
        if not (self.include_leave or self.include_overtime or self.include_regularization):
            raise ValueError("choose at least one kind of request")
        return self


class PendingApprovalTemplate(AutomationTemplate):
    code: ClassVar[str] = "PENDING_APPROVAL"
    title: ClassVar[str] = "Pending approval reminder"
    category: ClassVar[str] = "Approvals"
    description: ClassVar[str] = (
        "Reminds the current reviewer about a leave, overtime or attendance-correction request "
        "that has been waiting. It only reminds: it never approves, rejects or reassigns "
        "anything. At most one reminder per request per week."
    )
    notification_type: ClassVar[ntypes.NotificationType] = ntypes.AUTOMATION_APPROVAL_PENDING
    params_model: ClassVar[type[TemplateParams]] = PendingApprovalParams

    async def find_subjects(
        self, session: AsyncSession, company_id: UUID, params: TemplateParams, business_date: date
    ) -> list[Subject]:
        assert isinstance(params, PendingApprovalParams)
        tz = await company_tz_name(session, company_id)
        zone = ZoneInfo(tz)
        cutoff = business_date - timedelta(days=params.min_age_days)
        chosen = [
            key
            for key, on in (
                ("leave", params.include_leave),
                ("overtime", params.include_overtime),
                ("regularization", params.include_regularization),
            )
            if on
        ]
        subjects: list[Subject] = []
        period = _week(business_date)
        for key in chosen:
            flow, pending_status, age_col, subject_type = _FLOWS[key]
            hod = ", resolved_department_head_id" if flow.has_hod else ""
            # Table and column names are the trusted constants above, never user input.
            rows = (
                await session.execute(
                    text(
                        "SELECT id, employee_id, approval_stage,"  # noqa: S608
                        f" resolved_approver_manager_id{hod}, {flow.extra_columns},"
                        f" {age_col} AS waiting_since"
                        f" FROM {flow.table} WHERE company_id = :cid AND status = :st"
                        f" AND approval_stage IS NOT NULL"
                        f" AND ({age_col} AT TIME ZONE :tz)::date <= :cutoff"
                        f" ORDER BY {age_col}, id LIMIT 2001"
                    ),
                    {"cid": company_id, "st": pending_status, "tz": tz, "cutoff": cutoff},
                )
            ).all()
            employee_ids = {row.employee_id for row in rows}
            requesters = await login_ids(session, company_id, employee_ids)
            names = await display_names(session, company_id, employee_ids)
            reviewers_of = await pending_reviewers(session, company_id, flow, list(rows))
            for row in rows:
                requester = requesters.get(row.employee_id)
                name = names.get(row.employee_id, "An employee")
                waiting_days = (business_date - row.waiting_since.astimezone(zone).date()).days
                facts = {
                    "flow": key,
                    "summary": f"{name}: {flow.describe(row)}",
                    "waiting_days": max(waiting_days, params.min_age_days),
                }
                # One subject per reviewer, so each person is reminded at most once a week for a
                # request and a reviewer who is reassigned part-way through the week is still
                # reminded this week, without telling anyone twice.
                for reviewer in reviewers_of[row.id]:
                    if reviewer == requester:
                        continue
                    subjects.append(
                        Subject(
                            subject_type,
                            row.id,
                            f"{period}:{_who(reviewer)}",
                            (reviewer,),
                            facts,
                        )
                    )
        return subjects

    def build_message(self, subject: Subject, params: TemplateParams) -> Message:
        flow = _FLOWS[subject.facts["flow"]][0]
        days = subject.facts["waiting_days"]
        return Message(
            title=f"{flow.noun[0].upper()}{flow.noun[1:]} still awaiting your approval",
            body=f"{subject.facts['summary']}. Waiting {days} day{'s' if days != 1 else ''}.",
            action_url=f"{flow.path}/{subject.subject_id}",
            action_label="Review",
            entity_type=flow.entity_type,
            entity_id=subject.subject_id,
        )


# ------------------------------------------------------------------------------- probation ending

#: A probation end date this many days in the past still gets its one "has passed" note. Older
#: ones are historical data, not something to announce on the day a company turns the rule on.
_OVERDUE_WINDOW_DAYS = 30


def _may_open(
    can_open: dict[UUID, frozenset[UUID] | None], user_id: UUID, employee_id: UUID
) -> bool:
    visible = can_open.get(user_id, frozenset())
    return visible is None or employee_id in visible


class ProbationParams(TemplateParams):
    local_time: str = Field(default="09:00", pattern=LOCAL_TIME_PATTERN)
    lead_days: int = Field(default=7, ge=1, le=90)


class ProbationEndingTemplate(AutomationTemplate):
    code: ClassVar[str] = "PROBATION_ENDING"
    title: ClassVar[str] = "Probation ending reminder"
    category: ClassVar[str] = "Employee lifecycle"
    description: ClassVar[str] = (
        "Tells the reporting manager and the people who can confirm employees that a probation "
        "period is about to end, and once more if the end date has passed and the employee is "
        "still on probation. It never confirms anyone: confirmation stays a person's decision."
    )
    notification_type: ClassVar[ntypes.NotificationType] = ntypes.AUTOMATION_PROBATION_ENDING
    params_model: ClassVar[type[TemplateParams]] = ProbationParams

    async def find_subjects(
        self, session: AsyncSession, company_id: UUID, params: TemplateParams, business_date: date
    ) -> list[Subject]:
        assert isinstance(params, ProbationParams)
        rows = (
            await session.execute(
                text(
                    "SELECT e.id AS employee_id, m.probation_end_date AS ends "
                    "FROM employee e JOIN employment m "
                    "ON m.employee_id = e.id AND m.company_id = e.company_id "
                    "WHERE e.company_id = :cid AND e.status = 'PROBATION' "
                    "AND e.deleted_at IS NULL AND e.is_active AND m.deleted_at IS NULL "
                    "AND m.probation_end_date IS NOT NULL AND m.joining_date <= :bd "
                    "AND (m.last_working_day IS NULL OR m.last_working_day >= :bd) "
                    "AND m.probation_end_date BETWEEN :f AND :t "
                    "ORDER BY m.probation_end_date, e.id"
                ),
                {
                    "cid": company_id,
                    "bd": business_date,
                    "f": business_date - timedelta(days=_OVERDUE_WINDOW_DAYS),
                    "t": business_date + timedelta(days=params.lead_days),
                },
            )
        ).all()
        if not rows:
            return []
        employees = [r.employee_id for r in rows]
        managers = await reporting_managers(session, company_id, employees, business_date)
        manager_logins = await login_ids(session, company_id, set(managers.values()))
        names = await display_names(session, company_id, employees)
        holders = await permission_holder_user_ids(session, company_id, EMPLOYEE_CONFIRM)
        # Only people who can act on the employee (the approvals' branch rule) AND can open the
        # record the notification links to (the employee screen's own visibility rule) are told:
        # the message carries the employee's name and probation date.
        confirmers = await confirmers_by_employee(
            session, company_id, employees, holders, EMPLOYEE_CONFIRM
        )
        candidates = set(holders) | set(manager_logins.values())
        can_open = await openable_by(session, company_id, employees, candidates)
        own_logins = await login_ids(session, company_id, employees)
        subjects: list[Subject] = []
        for r in rows:
            recipients = [u for u in holders if u in confirmers[r.employee_id]]
            mgr_id = managers.get(r.employee_id)
            mgr_login = manager_logins.get(mgr_id) if mgr_id is not None else None
            if mgr_login is not None:
                recipients.append(mgr_login)
            own = own_logins.get(r.employee_id)
            recipients = [
                u
                for u in dict.fromkeys(recipients)
                if u != own and _may_open(can_open, u, r.employee_id)
            ]
            if not recipients:
                continue
            overdue = r.ends < business_date
            subjects.append(
                Subject(
                    "EMPLOYEE",
                    r.employee_id,
                    f"{r.ends.isoformat()}:{'overdue' if overdue else 'upcoming'}",
                    tuple(recipients),
                    {
                        "name": names.get(r.employee_id, "An employee"),
                        "ends": r.ends,
                        "days_left": (r.ends - business_date).days,
                        "overdue": overdue,
                    },
                )
            )
        return subjects

    def build_message(self, subject: Subject, params: TemplateParams) -> Message:
        f: dict[str, Any] = subject.facts
        if f["overdue"]:
            title = "A probation end date has passed"
            body = (
                f"{f['name']}'s probation ended on {fmt_date(f['ends'])} and they are still on "
                "probation. Review and confirm when ready."
            )
        else:
            n = f["days_left"]
            when = "today" if n == 0 else f"in {n} day{'s' if n != 1 else ''}"
            title = "Probation ending soon"
            body = (
                f"{f['name']}'s probation ends on {fmt_date(f['ends'])} ({when}). Review and "
                "confirm when ready."
            )
        return Message(
            title=title,
            body=body,
            action_url=f"/app/employees/{subject.subject_id}",
            action_label="Review",
            entity_type="employee",
            entity_id=subject.subject_id,
        )


for _template in (
    MissingPunchTemplate(),
    AbsencePatternTemplate(),
    PendingApprovalTemplate(),
    ProbationEndingTemplate(),
):
    register_template(_template)
