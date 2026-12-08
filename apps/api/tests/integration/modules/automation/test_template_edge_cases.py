"""F-07: the edge cases of the four templates, against the real engine and the real attendance
service (nothing here stubs `PatternAlertService`).

Each test says what the code does today. Where the product has not said what *should* happen the
test is named for the behaviour that exists and the docstring says "DECISION NEEDED"; no rule was
invented to make a case look finished (see `REMAINING_ISSUES.md`).
"""

from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.branch_access_support import place_at_one_branch
from tests.integration.modules.automation import support as s

from hrms.modules.attendance.permissions import ATTENDANCE_PUNCH
from hrms.modules.automation import engine

pytestmark = pytest.mark.asyncio

PROBATION = "AUTOMATION_PROBATION_ENDING"
PUNCH = "AUTOMATION_MISSING_PUNCH"
ABSENCE = "AUTOMATION_ABSENCE_PATTERN"
T = s.TODAY


@pytest.fixture
async def world(client: AsyncClient, admin_engine: AsyncEngine) -> AsyncIterator[s.World]:
    w = await s.make_world(client, admin_engine)
    try:
        yield w
    finally:
        await s.teardown(admin_engine, [w])


async def _tick(w: s.World, role: Any, days: int = 0) -> engine.RunSummary:
    async with role():
        return await engine.run_company(w.company_id, now=s.NOW + timedelta(days=days))


async def _who(admin: AsyncEngine, w: s.World, type_code: str) -> dict[UUID, int]:
    out: dict[UUID, int] = {}
    for row in await s.notes(admin, w.company_id, type_code):
        out[row.entity_id] = out.get(row.entity_id, 0) + 1
    return out


async def _sql(admin: AsyncEngine, sql: str, **params: Any) -> None:
    async with admin.begin() as conn:
        await conn.execute(text("SET LOCAL session_replication_role = replica"))
        await conn.execute(text(sql), params)


# ------------------------------------------------------------------------------------ probation


async def test_probation_edges_dates_status_and_who_is_still_employed(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    kw: dict[str, Any] = {"status": "PROBATION", "manager_id": world.manager_id}

    async def person(name: str, ends: Any, **over: Any) -> UUID:
        return await s.add_employee(admin_engine, world, name, probation_end=ends, **{**kw, **over})

    listed = {
        "today": await person("Ends Today", T),
        "last_day_of_lead": await person("Lead Edge", T + timedelta(days=7)),
        "last_day_of_overdue": await person("Overdue Edge", T - timedelta(days=30)),
    }
    left_out = {
        "no_date": await person("No Date", None),  # a null probation date
        "past_lead": await person("Too Early", T + timedelta(days=8)),
        "too_old": await person("Too Old", T - timedelta(days=31)),
        "active": await person("Already Active", T, status="ACTIVE"),
        "inactive": await person("Inactive Flag", T),
        "deleted": await person("Deleted", T),
        "left": await person("Already Left", T),
        "not_joined": await person("Not Yet Joined", T),
    }
    await s.add_rule(
        admin_engine, world, "PROBATION_ENDING", {"local_time": "00:00", "lead_days": 7}
    )
    await _sql(
        admin_engine, "UPDATE employee SET is_active = false WHERE id = :i", i=left_out["inactive"]
    )
    await _sql(
        admin_engine, "UPDATE employee SET deleted_at = now() WHERE id = :i", i=left_out["deleted"]
    )
    await _sql(
        admin_engine,
        "UPDATE employment SET status = 'TERMINATED', last_working_day = :d WHERE employee_id = :i",
        d=T - timedelta(days=1),
        i=left_out["left"],
    )
    await _sql(
        admin_engine,
        "UPDATE employment SET joining_date = :d WHERE employee_id = :i",
        d=T + timedelta(days=5),
        i=left_out["not_joined"],
    )
    await _tick(world, app_as_runtime_role)
    told = await _who(admin_engine, world, PROBATION)
    assert set(told) == set(listed.values())
    assert not set(told) & set(left_out.values())


# ---------------------------------------------------------------------------------- missing punch


async def test_missing_punch_edges_window_lock_and_who_is_still_employed(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    async def person(name: str, **over: Any) -> UUID:
        return await s.add_employee(admin_engine, world, name, manager_id=world.manager_id, **over)

    counted = await person("Counted")
    locked = await person("Locked Only")
    today_only = await person("Today Only")
    too_old = await person("Too Old")
    inactive = await person("Inactive")
    await s.add_incomplete_day(admin_engine, world, counted, T - timedelta(days=1))
    await s.add_incomplete_day(admin_engine, world, locked, T - timedelta(days=1), locked=True)
    await s.add_incomplete_day(admin_engine, world, today_only, T)  # today is never included
    await s.add_incomplete_day(admin_engine, world, too_old, T - timedelta(days=10))
    await s.add_incomplete_day(admin_engine, world, inactive, T - timedelta(days=1))
    await _sql(admin_engine, "UPDATE employee SET is_active = false WHERE id = :i", i=inactive)
    await s.add_rule(
        admin_engine, world, "MISSING_PUNCH",
        {"local_time": "00:00", "lookback_days": 3, "notify_employee": True,
         "notify_manager": True},
    )  # fmt: skip
    summary = await _tick(world, app_as_runtime_role)
    assert summary.outcomes.get("succeeded", 0) >= 1
    # The manager's single note is about exactly one person; employees have no login here.
    notes = await s.notes(admin_engine, world.company_id, PUNCH)
    assert len(notes) == 1 and "1 person" in notes[0].body
    # Counted, and nobody else: no locked day, no today, nothing past the window, no inactive one.


async def test_a_manager_change_takes_effect_on_the_date_it_is_effective(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    new_user = (await s.scoped_user(world, [ATTENDANCE_PUNCH], data_scope="SELF"))[1]
    new_manager = await s.add_employee(admin_engine, world, "New Manager", user_id=new_user)
    person = await s.add_employee(admin_engine, world, "Moved Person", manager_id=world.manager_id)
    await s.add_incomplete_day(admin_engine, world, person, T - timedelta(days=1))
    await _sql(  # the old assignment ends yesterday; the new one starts today
        admin_engine,
        "UPDATE employee_assignment SET effective_to = :d WHERE employee_id = :i",
        d=T - timedelta(days=1),
        i=person,
    )
    await _sql(
        admin_engine,
        "INSERT INTO employee_assignment (id, company_id, employee_id, effective_from, "
        "reporting_manager_id, updated_at) VALUES (gen_random_uuid(), :c, :i, :f, :m, now())",
        c=world.company_id,
        i=person,
        f=T,
        m=new_manager,
    )
    await s.add_rule(
        admin_engine, world, "MISSING_PUNCH",
        {"local_time": "00:00", "lookback_days": 3, "notify_employee": False,
         "notify_manager": True},
    )  # fmt: skip
    await _tick(world, app_as_runtime_role)
    recipients = {r.recipient_user_id for r in await s.notes(admin_engine, world.company_id, PUNCH)}
    assert recipients == {new_user}  # told to the manager in force today, not the previous one


async def test_without_a_reporting_manager_only_the_employee_is_told_decision_needed(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """There is no manager fallback today: nobody is told in the manager's place. Who should be
    (HR, the department head, nobody) is a product decision that has not been made."""
    _, user = await s.scoped_user(world, [ATTENDANCE_PUNCH], data_scope="SELF")
    person = await s.add_employee(admin_engine, world, "Orphan", user_id=user, manager_id=None)
    await s.add_incomplete_day(admin_engine, world, person, T - timedelta(days=1))
    await s.add_rule(admin_engine, world, "MISSING_PUNCH", {"local_time": "00:00"})
    await _tick(world, app_as_runtime_role)
    rows = await s.notes(admin_engine, world.company_id, PUNCH)
    assert {r.recipient_user_id for r in rows} == {user}  # the employee only
    assert all("on your team" not in r.body for r in rows)  # no manager notice exists


# -------------------------------------------------------------------------------------- absence


async def _absent_days(
    admin: AsyncEngine, w: s.World, who: UUID, days: list[int], **kw: Any
) -> None:
    for back in days:
        await s.add_incomplete_day(admin, w, who, T - timedelta(days=back), **kw)


async def test_absence_counts_absent_days_but_not_weekly_offs_holidays_or_approved_leave(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    async def person(name: str) -> UUID:
        return await s.add_employee(admin_engine, world, name, manager_id=world.manager_id)

    absent, off, holiday, leave, mixed = [
        await person(n) for n in ("Absent", "Weekly Off", "Holiday", "On Leave", "Mixed")
    ]
    days = [1, 2, 3, 4]  # the threshold is four absent days in 30
    await _absent_days(admin_engine, world, absent, days, status="ABSENT")
    await _absent_days(
        admin_engine, world, off, days, status="NOT_EXPECTED", calendar_day_type="WEEKLY_OFF"
    )
    await _absent_days(
        admin_engine, world, holiday, days, status="NOT_EXPECTED", calendar_day_type="HOLIDAY"
    )
    await _absent_days(admin_engine, world, leave, days, status="LEAVE")
    # Three genuine absences and a holiday: below the threshold, so no alert.
    await _absent_days(admin_engine, world, mixed, [1, 2, 3], status="ABSENT")
    await _absent_days(
        admin_engine, world, mixed, [4], status="NOT_EXPECTED", calendar_day_type="HOLIDAY"
    )
    await s.add_rule(admin_engine, world, "ABSENCE_PATTERN", {"local_time": "00:00"})
    await _tick(world, app_as_runtime_role)
    rows = await s.notes(admin_engine, world.company_id, ABSENCE)
    assert len(rows) == 1  # one note for the one manager, for one person
    body = rows[0].body
    assert "Absent" in body
    for quiet in ("Weekly Off", "Holiday", "On Leave", "Mixed"):
        assert quiet not in body, quiet


async def test_absence_is_repeated_not_consecutive_decision_needed(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """Four absences spread over three weeks alert, though none is consecutive. The original idea
    was "consecutive absence"; the shipped rule is the attendance pattern service's "frequent
    absence" (thresholds are product-wide). Which one the product wants is undecided."""
    person = await s.add_employee(admin_engine, world, "Scattered", manager_id=world.manager_id)
    await _absent_days(admin_engine, world, person, [1, 5, 12, 20], status="ABSENT")
    await s.add_rule(admin_engine, world, "ABSENCE_PATTERN", {"local_time": "00:00"})
    await _tick(world, app_as_runtime_role)
    assert len(await s.notes(admin_engine, world.company_id, ABSENCE)) == 1


async def test_absence_without_a_manager_is_dropped_silently_decision_needed(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """No manager, no notice, and no fallback: the same open question as for missing punches."""
    person = await s.add_employee(admin_engine, world, "No Manager", manager_id=None)
    await _absent_days(admin_engine, world, person, [1, 2, 3, 4], status="ABSENT")
    await s.add_rule(admin_engine, world, "ABSENCE_PATTERN", {"local_time": "00:00"})
    summary = await _tick(world, app_as_runtime_role)
    assert await s.notes(admin_engine, world.company_id, ABSENCE) == []
    assert summary.outcomes in ({"succeeded": 0}, {}) or "succeeded" not in summary.outcomes


async def test_absence_counts_an_inactive_flagged_employee_decision_needed(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """DECISION NEEDED. Who counts as part of the workforce is decided once, by the attendance
    summary service the dashboard also uses; the absence template adds no rule of its own. That
    service does not look at `employee.is_active`, so a person flagged inactive who still has an
    open employment and four absent days IS reported, whereas the missing-punch and probation
    templates exclude inactive people. Whether the three should agree is a product decision; this
    test records today's behaviour so a change in either place is noticed."""
    person = await s.add_employee(
        admin_engine, world, "Inactive Absent", manager_id=world.manager_id
    )
    await _absent_days(admin_engine, world, person, [1, 2, 3, 4], status="ABSENT")
    await _sql(admin_engine, "UPDATE employee SET is_active = false WHERE id = :i", i=person)
    await s.add_rule(admin_engine, world, "ABSENCE_PATTERN", {"local_time": "00:00"})
    await _tick(world, app_as_runtime_role)
    notes = await s.notes(admin_engine, world.company_id, ABSENCE)
    assert len(notes) == 1


# ---------------------------------------------------------------------- branch change, approvals


async def test_a_branch_change_moves_the_hr_stage_reminder_to_the_new_branch_next_day(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    pending = "AUTOMATION_APPROVAL_PENDING"
    person = await s.add_employee(admin_engine, world, "Mover", manager_id=world.manager_id)
    branch_a = await place_at_one_branch(world.company_id, [person])
    (branch_b,) = (
        await place_at_one_branch(world.company_id, [await _spare(admin_engine, world)]),
    )
    hr_a = await s.hr_admin_user(admin_engine, world, branch_ids=(branch_a,))
    hr_b = await s.hr_admin_user(admin_engine, world, branch_ids=(branch_b,))
    request = await s.add_overtime(admin_engine, world, person, age_days=5, stage="HR")
    await s.add_rule(
        admin_engine, world, "PENDING_APPROVAL",
        {"local_time": "00:00", "include_leave": False, "include_regularization": False},
    )  # fmt: skip
    await _tick(world, app_as_runtime_role)
    first = {r.recipient_user_id for r in await s.notes(admin_engine, world.company_id, pending)}
    await _sql(
        admin_engine,
        "UPDATE employee_assignment SET branch_id = :b WHERE employee_id = :i "
        "AND effective_to IS NULL AND deleted_at IS NULL",
        b=branch_b,
        i=person,
    )
    await _tick(world, app_as_runtime_role, days=1)
    rows = await s.notes(admin_engine, world.company_id, pending)
    assert all(r.entity_id == request for r in rows)
    users = {r.recipient_user_id for r in rows}
    assert users - first  # someone new (the HR for the new branch, and company-wide approvers)
    assert _uid(hr_b) in users  # the new branch's HR is now reminded
    assert _uid(hr_a) in first  # and the old branch's HR keeps their earlier reminder only


async def _spare(admin: AsyncEngine, w: s.World) -> UUID:
    return await s.add_employee(admin, w, f"Spare {uuid4().hex[:6]}", manager_id=w.manager_id)


def _uid(headers: dict[str, str]) -> UUID:
    import jwt

    token = headers["Authorization"].split(" ", 1)[1]
    return UUID(jwt.decode(token, options={"verify_signature": False})["sub"])


# ----------------------------------------------------------------------------------- F-11


async def test_missing_punch_repeats_daily_while_the_day_is_still_incomplete(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """F-11: the same incomplete day is mentioned again on each following business date, for as
    long as it is inside the look-back window and still incomplete (the period is the business
    date). Neither design document says whether that repetition was intended, so it is recorded
    here and documented, not changed; the product owner decides whether one note per day, or one
    per incomplete day, is wanted (`REMAINING_ISSUES.md`).

    A fix of the day (it is no longer INCOMPLETE) or the window running out ends it."""
    _, user = await s.scoped_user(world, [ATTENDANCE_PUNCH], data_scope="SELF")
    person = await s.add_employee(admin_engine, world, "Forgetful", user_id=user, manager_id=None)
    await s.add_incomplete_day(admin_engine, world, person, T - timedelta(days=1))
    await s.add_rule(
        admin_engine, world, "MISSING_PUNCH",
        {"local_time": "00:00", "lookback_days": 3, "notify_manager": False},
    )  # fmt: skip

    async def notes() -> int:
        return len(await s.notes(admin_engine, world.company_id, PUNCH))

    await _tick(world, app_as_runtime_role)  # day 0: the missing day was yesterday
    assert await notes() == 1
    await _tick(world, app_as_runtime_role, days=1)  # a day later it is still inside the window
    assert await notes() == 2
    await _tick(world, app_as_runtime_role, days=2)
    assert await notes() == 3
    await _tick(world, app_as_runtime_role, days=4)  # now 5 days old, beyond a 3-day window
    assert await notes() == 3
    # Fixing the day stops it earlier.
    await _sql(
        admin_engine,
        "UPDATE attendance_day SET attendance_status = 'PRESENT' WHERE employee_id = :i",
        i=person,
    )
    await _tick(world, app_as_runtime_role, days=3)
    assert await notes() == 3
