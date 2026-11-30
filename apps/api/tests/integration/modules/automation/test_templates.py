"""G3: the four Phase 1 templates, run through the real engine as the `hrms_app` runtime role.

Each template is notify-only. These tests check who is told, that a second tick repeats nothing,
and - the point of "notify-only" - that no status anywhere changes and no e-mail is queued.
"""

from collections.abc import AsyncIterator
from datetime import date, timedelta
from typing import Any
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.modules.automation import support as s

from hrms.core.db.session import session_scope
from hrms.modules.attendance.patterns import PatternAlertRead, PatternAlertsRead, PatternThresholds
from hrms.modules.automation import catalogue, engine
from hrms.modules.notification.approvals import REGULARIZATION_FLOW, notify_approval_change

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def world(client: AsyncClient, admin_engine: AsyncEngine) -> AsyncIterator[s.World]:
    w = await s.make_world(client, admin_engine)
    try:
        yield w
    finally:
        await s.teardown(admin_engine, [w])


async def _snapshot(admin: AsyncEngine, w: s.World) -> dict[str, Any]:
    """Every status the automations must leave alone, plus the e-mail queue."""
    async with admin.connect() as conn:
        out: dict[str, Any] = {}
        for name, sql in {
            "employees": "SELECT id, status FROM employee WHERE company_id = :c ORDER BY id",
            "days": "SELECT id, attendance_status, is_locked FROM attendance_day "
            "WHERE company_id = :c ORDER BY id",
            "regs": "SELECT id, status, approval_stage FROM attendance_regularization_request "
            "WHERE company_id = :c ORDER BY id",
            "ot": "SELECT id, status, approval_stage FROM overtime_record "
            "WHERE company_id = :c ORDER BY id",
            "leave": "SELECT id, status, approval_stage FROM leave_application "
            "WHERE company_id = :c ORDER BY id",
            "outbox": "SELECT id FROM email_outbox WHERE company_id = :c ORDER BY id",
        }.items():
            out[name] = [tuple(r) for r in (await conn.execute(text(sql), {"c": w.company_id}))]
        return out


async def _tick(w: s.World, app_as_runtime_role: Any) -> engine.RunSummary:
    async with app_as_runtime_role():
        return await engine.run_company(w.company_id, now=s.NOW)


# ------------------------------------------------------------------------------------- probation


async def test_probation_reminders_go_to_the_manager_and_confirmers_once(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = s.TODAY
    soon = await s.add_employee(
        admin_engine,
        world,
        "Sam Soon",
        status="PROBATION",
        probation_end=t + timedelta(days=5),
        manager_id=world.manager_id,
    )
    await s.add_employee(  # beyond the 7-day lead
        admin_engine,
        world,
        "Lena Later",
        status="PROBATION",
        probation_end=t + timedelta(days=20),
        manager_id=world.manager_id,
    )
    overdue = await s.add_employee(
        admin_engine,
        world,
        "Olga Overdue",
        status="PROBATION",
        probation_end=t - timedelta(days=10),
        manager_id=world.manager_id,
    )
    await s.add_employee(  # long overdue: history, not news
        admin_engine,
        world,
        "Hank Historic",
        status="PROBATION",
        probation_end=t - timedelta(days=60),
        manager_id=world.manager_id,
    )
    await s.add_employee(  # already confirmed
        admin_engine,
        world,
        "Cora Confirmed",
        status="ACTIVE",
        probation_end=t + timedelta(days=3),
        manager_id=world.manager_id,
    )
    await s.add_rule(
        admin_engine, world, "PROBATION_ENDING", {"local_time": "00:00", "lead_days": 7}
    )
    before = await _snapshot(admin_engine, world)

    first = await _tick(world, app_as_runtime_role)
    assert first.outcomes == {"succeeded": 2}
    rows = await s.notes(admin_engine, world.company_id, "AUTOMATION_PROBATION_ENDING")
    assert {r.entity_id for r in rows} == {soon, overdue}
    assert all(r.recipient_user_id == world.admin_user_id for r in rows)
    bodies = " ".join(r.body for r in rows)
    assert "Sam Soon" in bodies and "in 5 days" in bodies and "has passed" not in bodies
    assert any("Olga Overdue" in r.body and "ended on" in r.body for r in rows)
    assert all(r.action_url == f"/app/employees/{r.entity_id}" for r in rows)

    again = await _tick(world, app_as_runtime_role)
    assert again.outcomes == {"sweep_not_claimed": 1}
    assert len(await s.notes(admin_engine, world.company_id, "AUTOMATION_PROBATION_ENDING")) == 2
    assert await _snapshot(admin_engine, world) == before  # nobody was confirmed, nothing queued


async def test_an_employee_is_never_told_about_their_own_probation(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """The company administrator can confirm people, and here is on probation themself: they are
    the only confirmer, and they must not be told about their own probation."""
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE employee SET status = 'PROBATION' WHERE id = :e"), {"e": world.manager_id}
        )
        await conn.execute(
            text("UPDATE employment SET probation_end_date = :d WHERE employee_id = :e"),
            {"d": s.TODAY + timedelta(days=3), "e": world.manager_id},
        )
    await s.add_rule(admin_engine, world, "PROBATION_ENDING", {"local_time": "00:00"})
    await _tick(world, app_as_runtime_role)
    assert await s.notes(admin_engine, world.company_id, "AUTOMATION_PROBATION_ENDING") == []


async def test_a_changed_probation_date_gets_a_fresh_reminder(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    emp = await s.add_employee(
        admin_engine,
        world,
        "Sam Soon",
        status="PROBATION",
        probation_end=s.TODAY + timedelta(days=5),
        manager_id=world.manager_id,
    )
    await s.add_rule(admin_engine, world, "PROBATION_ENDING", {"local_time": "00:00"})
    await _tick(world, app_as_runtime_role)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE employment SET probation_end_date = :d WHERE employee_id = :e"),
            {"d": s.TODAY + timedelta(days=3), "e": emp},
        )
        await conn.execute(  # a new day's sweep, as the next morning would be
            text(
                "DELETE FROM automation_execution WHERE subject_type = 'RULE' AND company_id = :c"
            ),
            {"c": world.company_id},
        )
    await _tick(world, app_as_runtime_role)
    assert len(await s.notes(admin_engine, world.company_id, "AUTOMATION_PROBATION_ENDING")) == 2


# ---------------------------------------------------------------------------------- missing punch


async def test_missing_punch_tells_the_employee_and_manager_and_queues_no_email(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    for d in (date(2026, 11, 27), date(2026, 11, 28)):
        await s.add_incomplete_day(admin_engine, world, world.worker_id, d)
    await s.add_incomplete_day(admin_engine, world, world.worker_id, date(2026, 11, 20))  # too old
    await s.add_incomplete_day(
        admin_engine, world, world.worker_id, date(2026, 11, 29), locked=True
    )
    await s.add_incomplete_day(
        admin_engine, world, world.worker_id, s.TODAY
    )  # today is never judged
    await s.add_incomplete_day(
        admin_engine, world, world.manager_id, date(2026, 11, 28), status="PRESENT"
    )
    await s.add_rule(admin_engine, world, "MISSING_PUNCH", {"local_time": "00:00"})
    before = await _snapshot(admin_engine, world)

    summary = await _tick(world, app_as_runtime_role)
    assert summary.outcomes == {"succeeded": 2}
    rows = await s.notes(admin_engine, world.company_id, "AUTOMATION_MISSING_PUNCH")
    by_user = {r.recipient_user_id: r for r in rows}
    assert set(by_user) == {world.worker_user_id, world.admin_user_id}
    assert "27 Nov 2026" in by_user[world.worker_user_id].body
    assert "28 Nov 2026" in by_user[world.worker_user_id].body
    assert "20 Nov" not in by_user[world.worker_user_id].body
    assert "1 person" in by_user[world.admin_user_id].body
    assert "2 days" in by_user[world.admin_user_id].body

    await _tick(world, app_as_runtime_role)
    assert len(await s.notes(admin_engine, world.company_id, "AUTOMATION_MISSING_PUNCH")) == 2
    after = await _snapshot(admin_engine, world)
    assert after == before  # D1: no employee e-mail, and no attendance day was touched
    assert after["outbox"] == []


async def test_missing_punch_can_be_limited_to_the_manager(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    await s.add_incomplete_day(admin_engine, world, world.worker_id, date(2026, 11, 28))
    await s.add_rule(
        admin_engine, world, "MISSING_PUNCH", {"local_time": "00:00", "notify_employee": False}
    )
    await _tick(world, app_as_runtime_role)
    rows = await s.notes(admin_engine, world.company_id, "AUTOMATION_MISSING_PUNCH")
    assert [r.recipient_user_id for r in rows] == [world.admin_user_id]


async def test_missing_punch_params_need_someone_to_tell() -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        catalogue.MissingPunchParams(notify_employee=False, notify_manager=False)


# ------------------------------------------------------------------------------ repeated absence


def _alert(emp: Any, kind: str, count: int) -> PatternAlertRead:
    return PatternAlertRead(
        employee_id=emp,
        kind=kind,
        count=count,
        dates=[date(2026, 11, 24)],
        weekday=0,  # type: ignore[arg-type]
    )


async def test_absence_pattern_goes_to_the_manager_once_a_week(
    world: s.World,
    admin_engine: AsyncEngine,
    app_as_runtime_role: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    th = PatternThresholds(
        window_days=30,
        weekday_window_days=90,
        late_days=5,
        absent_days=3,
        incomplete_days=3,
        weekday_absences=3,
    )
    seen: dict[str, Any] = {}

    class FakeService:
        def __init__(self, session: Any, settings: Any) -> None: ...

        async def alerts(self, company_id: Any, **kw: Any) -> PatternAlertsRead:
            seen.update(kw)
            return PatternAlertsRead(
                as_of=kw["as_of"],
                thresholds=th,
                alerts=[
                    _alert(world.worker_id, "frequent_absence", 4),
                    _alert(world.worker_id, "repeat_late", 9),
                    _alert(world.worker_id, "repeat_absent_weekday", 3),
                    _alert(
                        world.manager_id, "frequent_absence", 5
                    ),  # has no manager: no one to tell
                ],
            )

    monkeypatch.setattr(catalogue, "PatternAlertService", FakeService)
    await s.add_rule(admin_engine, world, "ABSENCE_PATTERN", {"local_time": "00:00"})
    summary = await _tick(world, app_as_runtime_role)
    assert summary.outcomes == {"succeeded": 1}
    assert seen["as_of"] == s.TODAY - timedelta(days=1) and seen["today"] == s.TODAY
    rows = await s.notes(admin_engine, world.company_id, "AUTOMATION_ABSENCE_PATTERN")
    assert len(rows) == 1 and rows[0].recipient_user_id == world.admin_user_id
    assert "Wanda Worker" in rows[0].body and "absent on 4 days" in rows[0].body
    assert "late" not in rows[0].body and "Monday" not in rows[0].body
    await _tick(world, app_as_runtime_role)
    assert len(await s.notes(admin_engine, world.company_id, "AUTOMATION_ABSENCE_PATTERN")) == 1


async def test_absence_pattern_can_include_the_same_weekday_habit(
    world: s.World,
    admin_engine: AsyncEngine,
    app_as_runtime_role: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    th = PatternThresholds(
        window_days=30,
        weekday_window_days=90,
        late_days=5,
        absent_days=3,
        incomplete_days=3,
        weekday_absences=3,
    )

    class FakeService:
        def __init__(self, session: Any, settings: Any) -> None: ...

        async def alerts(self, company_id: Any, **kw: Any) -> PatternAlertsRead:
            return PatternAlertsRead(
                as_of=kw["as_of"],
                thresholds=th,
                alerts=[_alert(world.worker_id, "repeat_absent_weekday", 3)],
            )

    monkeypatch.setattr(catalogue, "PatternAlertService", FakeService)
    await s.add_rule(
        admin_engine,
        world,
        "ABSENCE_PATTERN",
        {"local_time": "00:00", "include_same_weekday": True},
    )
    await _tick(world, app_as_runtime_role)
    rows = await s.notes(admin_engine, world.company_id, "AUTOMATION_ABSENCE_PATTERN")
    assert len(rows) == 1 and "Monday" in rows[0].body


# ------------------------------------------------------------------------------ pending approvals


async def test_pending_approvals_remind_the_current_reviewer_and_change_nothing(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    old_reg = await s.add_regularization(
        admin_engine, world, world.worker_id, age_days=5, manager_id=world.manager_id
    )
    await s.add_regularization(  # too fresh
        admin_engine, world, world.worker_id, age_days=0, manager_id=world.manager_id
    )
    await s.add_regularization(  # already decided
        admin_engine,
        world,
        world.worker_id,
        age_days=9,
        status="APPROVED",
        stage=None,
        manager_id=world.manager_id,
    )
    old_leave = await s.add_leave(
        admin_engine, world, world.worker_id, age_days=4, manager_id=world.manager_id
    )
    old_ot = await s.add_overtime(admin_engine, world, world.worker_id, age_days=6, stage="HR")
    await s.add_rule(admin_engine, world, "PENDING_APPROVAL", {"local_time": "00:00"})
    before = await _snapshot(admin_engine, world)

    summary = await _tick(world, app_as_runtime_role)
    assert summary.outcomes == {"succeeded": 3}
    rows = await s.notes(admin_engine, world.company_id, "AUTOMATION_APPROVAL_PENDING")
    assert {r.entity_id for r in rows} == {old_reg, old_leave, old_ot}
    assert all(r.recipient_user_id == world.admin_user_id for r in rows)  # not the requester
    text_ = " ".join(r.body for r in rows)
    assert "Wanda Worker" in text_ and "Waiting" in text_
    assert any(r.action_url == f"/app/leave-applications/{old_leave}" for r in rows)

    await _tick(world, app_as_runtime_role)
    assert len(await s.notes(admin_engine, world.company_id, "AUTOMATION_APPROVAL_PENDING")) == 3
    assert await _snapshot(admin_engine, world) == before  # every request is still pending


async def test_kinds_can_be_switched_off(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    await s.add_regularization(
        admin_engine, world, world.worker_id, age_days=5, manager_id=world.manager_id
    )
    await s.add_leave(admin_engine, world, world.worker_id, age_days=5, manager_id=world.manager_id)
    await s.add_rule(
        admin_engine,
        world,
        "PENDING_APPROVAL",
        {"local_time": "00:00", "include_leave": False, "include_overtime": False},
    )
    await _tick(world, app_as_runtime_role)
    rows = await s.notes(admin_engine, world.company_id, "AUTOMATION_APPROVAL_PENDING")
    assert len(rows) == 1 and "/regularizations/" in rows[0].action_url


async def test_the_reminder_is_marked_read_when_the_request_is_decided(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    rid = await s.add_regularization(
        admin_engine, world, world.worker_id, age_days=5, manager_id=world.manager_id
    )
    await s.add_rule(admin_engine, world, "PENDING_APPROVAL", {"local_time": "00:00"})
    await _tick(world, app_as_runtime_role)
    assert (await s.notes(admin_engine, world.company_id, "AUTOMATION_APPROVAL_PENDING"))[
        0
    ].read_at is None
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE attendance_regularization_request SET status = 'APPROVED', "
                "approval_stage = NULL WHERE id = :i"
            ),
            {"i": rid},
        )
    async with app_as_runtime_role():
        async with session_scope(company_id=str(world.company_id)) as session:
            await notify_approval_change(
                session,
                REGULARIZATION_FLOW,
                company_id=world.company_id,
                entity_id=rid,
                actor_user_id=world.admin_user_id,
            )
    rows = await s.notes(admin_engine, world.company_id, "AUTOMATION_APPROVAL_PENDING")
    assert rows[0].read_at is not None


# ----------------------------------------------------------------------------------- shared rules


async def test_every_template_is_registered_with_its_own_notification_type() -> None:
    from hrms.modules.automation.templates import TEMPLATES
    from hrms.modules.notification.types import REGISTRY

    codes = {"MISSING_PUNCH", "ABSENCE_PATTERN", "PENDING_APPROVAL", "PROBATION_ENDING"}
    assert codes <= set(TEMPLATES)
    types = [TEMPLATES[c].notification_type.code for c in codes]
    assert len(set(types)) == 4 and all(t in REGISTRY for t in types)
    for c in codes:
        params = TEMPLATES[c].params_model()
        assert params.local_time  # every template has a default run time
        schema = TEMPLATES[c].params_model.model_json_schema()
        assert schema.get("additionalProperties") is False  # unknown keys are rejected


async def test_dry_run_of_a_real_template_sends_nothing(
    world: s.World,
    admin_engine: AsyncEngine,
    app_as_runtime_role: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await s.add_employee(
        admin_engine,
        world,
        "Sam Soon",
        status="PROBATION",
        probation_end=s.TODAY + timedelta(days=2),
        manager_id=world.manager_id,
    )

    async def forbidden(*_a: Any, **_k: Any) -> int:
        raise AssertionError("dry run must never notify")

    monkeypatch.setattr(engine, "notify", forbidden)
    before = await _snapshot(admin_engine, world)
    async with app_as_runtime_role():
        result = await engine.dry_run(world.company_id, "PROBATION_ENDING", {}, now=s.NOW)
    assert result.total == 1 and "Sam Soon" in result.items[0].body
    assert result.items[0].recipient_count >= 1
    assert await _snapshot(admin_engine, world) == before
    assert (
        await s.count(
            admin_engine,
            "SELECT count(*) FROM notification WHERE company_id = :c",
            c=world.company_id,
        )
        == 0
    )


_ = uuid4
