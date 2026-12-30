"""F-06 and F-10: a reassigned approver is reminded at the next daily check, in the same week,
without anyone being told twice, and the batched reviewer lookup answers exactly what the
per-request helper answers, in a fixed number of queries.

Each reviewer is its own subject (`catalogue.PendingApprovalTemplate`), so the idempotency identity
is request, ISO week and reviewer. A rule's check still runs once per business date (decision D5,
unchanged), so a reassignment made after today's check is acted on by tomorrow's: the delay a new
approver waits drops from up to a week to at most one business day. The test week starts on Monday
30 November 2026, so the days after it fall in the same ISO week.
"""

import time
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.branch_access_support import place_at_one_branch
from tests.integration.modules.automation import support as s

from hrms.core.db.session import session_scope
from hrms.modules.attendance.permissions import ATTENDANCE_PUNCH
from hrms.modules.automation import engine
from hrms.modules.automation.lookups import pending_reviewers
from hrms.modules.notification.approvals import OVERTIME_FLOW, REGULARIZATION_FLOW, _stage_reviewers

pytestmark = pytest.mark.asyncio

TYPE = "AUTOMATION_APPROVAL_PENDING"
RULE = {
    "local_time": "00:00",
    "min_age_days": 2,
    "include_leave": False,
    "include_overtime": False,
    "include_regularization": True,
}


@pytest.fixture
async def world(client: AsyncClient, admin_engine: AsyncEngine) -> AsyncIterator[s.World]:
    w = await s.make_world(client, admin_engine)
    try:
        yield w
    finally:
        await s.teardown(admin_engine, [w])


async def _approver(
    admin: AsyncEngine, w: s.World, name: str, *, login: bool = True
) -> tuple[UUID, UUID | None]:
    """An employee who can be a request's approver: (employee id, login id or None)."""
    user: UUID | None = None
    if login:
        _, user = await s.scoped_user(w, [ATTENDANCE_PUNCH], data_scope="SELF")
    return await s.add_employee(admin, w, name, user_id=user), user


async def _reassign(admin: AsyncEngine, request_id: UUID, approver_employee: UUID) -> None:
    async with admin.begin() as conn:
        await conn.execute(
            text(
                "UPDATE attendance_regularization_request "
                "SET resolved_approver_manager_id = :m WHERE id = :i"
            ),
            {"m": approver_employee, "i": request_id},
        )


async def _tick(w: s.World, role: Any, minutes: int = 0, days: int = 0) -> engine.RunSummary:
    async with role():
        return await engine.run_company(
            w.company_id, now=s.NOW + timedelta(minutes=minutes, days=days)
        )


async def _told(admin: AsyncEngine, w: s.World, request_id: UUID | None = None) -> dict[UUID, int]:
    out: dict[UUID, int] = {}
    for row in await s.notes(admin, w.company_id, TYPE):
        if request_id is None or row.entity_id == request_id:
            out[row.recipient_user_id] = out.get(row.recipient_user_id, 0) + 1
    return out


async def _waiting_request(admin: AsyncEngine, w: s.World, approver: UUID) -> UUID:
    await s.add_rule(admin, w, "PENDING_APPROVAL", RULE)
    return await s.add_regularization(
        admin, w, w.worker_id, age_days=5, stage="MANAGER", manager_id=approver
    )


async def test_the_original_approver_is_reminded_once(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    a_emp, a_user = await _approver(admin_engine, world, "Ann Approver")
    request = await _waiting_request(admin_engine, world, a_emp)
    await _tick(world, app_as_runtime_role)
    again = await _tick(world, app_as_runtime_role, 15)  # same business date: not re-run
    assert again.outcomes == {"sweep_not_claimed": 1}
    for days in (1, 2, 3):  # the next business days, same ISO week: the same key, already done
        assert (await _tick(world, app_as_runtime_role, days=days)).outcomes == {"done": 1}
    assert await _told(admin_engine, world, request) == {a_user: 1}


async def test_a_reassigned_approver_is_reminded_the_same_week_and_the_old_one_is_not_told_again(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    a_emp, a_user = await _approver(admin_engine, world, "Ann Approver")
    b_emp, b_user = await _approver(admin_engine, world, "Ben Approver")
    request = await _waiting_request(admin_engine, world, a_emp)
    await _tick(world, app_as_runtime_role)
    assert await _told(admin_engine, world, request) == {a_user: 1}
    await _reassign(admin_engine, request, b_emp)  # after Ann was already reminded
    # Today's check is finished, so nothing changes until the next business date's check.
    assert (await _tick(world, app_as_runtime_role, 15)).outcomes == {"sweep_not_claimed": 1}
    assert await _told(admin_engine, world, request) == {a_user: 1}
    tomorrow = await _tick(world, app_as_runtime_role, days=1)
    assert tomorrow.outcomes == {"succeeded": 1}  # Ben; Ann's key for this week is already done
    assert await _told(admin_engine, world, request) == {a_user: 1, b_user: 1}
    await _tick(world, app_as_runtime_role, days=2)  # nothing more
    assert await _told(admin_engine, world, request) == {a_user: 1, b_user: 1}
    # Ann's earlier reminder is left as it was (unread); it is settled when the request is decided.
    rows = [
        r
        for r in await s.notes(admin_engine, world.company_id, TYPE)
        if r.recipient_user_id == a_user
    ]
    assert len(rows) == 1


async def test_several_reassignments_remind_each_new_approver_once_and_a_return_is_not_repeated(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    a_emp, a_user = await _approver(admin_engine, world, "Ann Approver")
    b_emp, b_user = await _approver(admin_engine, world, "Ben Approver")
    c_emp, c_user = await _approver(admin_engine, world, "Cy Approver")
    request = await _waiting_request(admin_engine, world, a_emp)
    await _tick(world, app_as_runtime_role)
    await _reassign(admin_engine, request, b_emp)
    await _tick(world, app_as_runtime_role, days=1)
    await _reassign(admin_engine, request, c_emp)
    await _tick(world, app_as_runtime_role, days=2)
    await _reassign(admin_engine, request, a_emp)  # back to the first approver
    await _tick(world, app_as_runtime_role, days=3)
    assert await _told(admin_engine, world, request) == {a_user: 1, b_user: 1, c_user: 1}


async def test_the_next_week_reminds_the_current_approver_again(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    a_emp, a_user = await _approver(admin_engine, world, "Ann Approver")
    request = await _waiting_request(admin_engine, world, a_emp)
    await _tick(world, app_as_runtime_role)
    await _tick(world, app_as_runtime_role, days=7)
    assert await _told(admin_engine, world, request) == {a_user: 2}


async def test_an_approver_without_a_login_falls_back_to_hr_and_a_lapsed_one_is_skipped(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    a_emp, _ = await _approver(admin_engine, world, "Ann Approver")
    nologin_emp, _ = await _approver(admin_engine, world, "Nina Nologin", login=False)
    lapsed_emp, lapsed_user = await _approver(admin_engine, world, "Lou Lapsed")
    request = await _waiting_request(admin_engine, world, a_emp)
    await _reassign(admin_engine, request, nologin_emp)
    await _tick(world, app_as_runtime_role)
    # The company administrator holds the approve permission company-wide: the HR fallback.
    assert await _told(admin_engine, world, request) == {world.admin_user_id: 1}
    # They cannot approve it themselves, so the reminder leads to the person to invite.
    async with admin_engine.connect() as conn:
        sent = (
            await conn.execute(
                text(
                    "SELECT title, action_url FROM notification "
                    "WHERE entity_id = :r AND recipient_user_id = :u"
                ),
                {"r": request, "u": world.admin_user_id},
            )
        ).one()
    assert sent.title.endswith("can't be approved yet")
    assert sent.action_url == f"/app/employees/{nologin_emp}"
    # An approver whose membership lapsed is no longer an active member: nothing is sent to them.
    await _reassign(admin_engine, request, lapsed_emp)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE user_company SET status = 'INACTIVE' WHERE user_id = :u"),
            {"u": lapsed_user},
        )
    again = await _tick(world, app_as_runtime_role, days=1)
    assert again.outcomes.get("skipped") == 1
    assert lapsed_user not in await _told(admin_engine, world, request)


async def test_the_requester_is_never_told_to_approve_their_own_request(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    request = await _waiting_request(admin_engine, world, world.worker_id)  # approver = requester
    await _tick(world, app_as_runtime_role)
    assert world.worker_user_id not in await _told(admin_engine, world, request)


# ----------------------------------------------------------- F-10: one answer, fewer queries


async def _requests(admin: AsyncEngine, w: s.World, count: int) -> list[UUID]:
    ids = []
    for i in range(count):
        who = await s.add_employee(admin, w, f"Req {i}", manager_id=w.manager_id)
        ids.append(who)
    return ids


async def _rows(session: Any, company_id: UUID, flow: Any, table: str, age: str) -> list[Any]:
    return list(
        (
            await session.execute(
                text(
                    f"SELECT id, employee_id, approval_stage, resolved_approver_manager_id, "  # noqa: S608
                    f"{flow.extra_columns} FROM {table} WHERE company_id = :c ORDER BY id"
                ),
                {"c": company_id},
            )
        ).all()
    )


async def test_pending_reviewers_match_the_per_request_helper(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    people = await _requests(admin_engine, world, 18)
    branch_a = await place_at_one_branch(world.company_id, people[:6])
    branch_b = await place_at_one_branch(world.company_id, people[6:12])  # people[12:]: no branch
    await s.hr_admin_user(admin_engine, world, branch_ids=(branch_a,))
    await s.hr_admin_user(admin_engine, world, branch_ids=(branch_b,))
    await s.hr_admin_user(admin_engine, world, branch_ids=(branch_a, branch_b))
    await s.hr_admin_user(admin_engine, world)  # no assignment: covers nobody
    await s.scoped_user(world, ["ATTENDANCE.REGULARIZATION_APPROVE"])  # company-wide approver
    a_emp, _ = await _approver(admin_engine, world, "Ann Approver")
    nologin, _ = await _approver(admin_engine, world, "Nina Nologin", login=False)
    # The stuck requests need someone who can invite Nina, who sits at another branch than most.
    ninas_branch = await place_at_one_branch(world.company_id, [nologin])
    await s.hr_admin_user(admin_engine, world, branch_ids=(ninas_branch,))
    for i, employee in enumerate(people):  # manager stage (login / no login), and HR stage
        kind = i % 3
        await s.add_regularization(
            admin_engine, world, employee, age_days=5,
            stage="HR" if kind == 2 else "MANAGER",
            manager_id=None if kind == 2 else (a_emp if kind == 0 else nologin),
        )  # fmt: skip
    async with app_as_runtime_role():
        async with session_scope(company_id=str(world.company_id)) as session:
            rows = await _rows(
                session, world.company_id, REGULARIZATION_FLOW,
                REGULARIZATION_FLOW.table, "submitted_at",
            )  # fmt: skip
            assert len(rows) == 18
            batched, blocked = await pending_reviewers(
                session, world.company_id, REGULARIZATION_FLOW, rows
            )
            for row in rows:
                stuck = (
                    row.approval_stage == "MANAGER" and row.resolved_approver_manager_id == nologin
                )
                assert blocked.get(row.id) == (nologin if stuck else None)
                single = await _stage_reviewers(session, REGULARIZATION_FLOW, world.company_id, row)
                assert set(batched[row.id]) == set(single), (row.id, row.approval_stage)
            assert any(len(v) > 1 for v in batched.values())  # the HR fallback really was exercised
            assert {len(v) for v in batched.values()} >= {1, 2}


async def test_pending_reviewers_use_a_fixed_number_of_queries(
    world: s.World,
    admin_engine: AsyncEngine,
    app_as_runtime_role: Any,
) -> None:
    """Before: `_stage_reviewers` per request (several queries each, and a scope lookup per HR user
    per request). After: `pending_reviewers` once. Printed with `-s` for the record."""
    people = await _requests(admin_engine, world, 40)
    branch_a = await place_at_one_branch(world.company_id, people[:20])
    branch_b = await place_at_one_branch(world.company_id, people[20:])
    await s.hr_admin_user(admin_engine, world, branch_ids=(branch_a,))
    await s.hr_admin_user(admin_engine, world, branch_ids=(branch_b,))
    await s.hr_admin_user(admin_engine, world, branch_ids=(branch_a, branch_b))
    await s.scoped_user(world, ["ATTENDANCE.OVERTIME_APPROVE"])
    for employee in people:
        await s.add_overtime(admin_engine, world, employee, age_days=5, stage="HR")

    async def measure(label: str, work: Any) -> tuple[int, float]:
        counted: list[str] = []
        async with app_as_runtime_role():
            async with session_scope(company_id=str(world.company_id)) as session:
                rows = await _rows(
                    session, world.company_id, OVERTIME_FLOW, OVERTIME_FLOW.table, "created_at"
                )
                assert len(rows) == 40
                sync_engine = session.bind.sync_engine  # type: ignore[union-attr]

                def count(*_a: Any, **_k: Any) -> None:
                    counted.append("q")

                event.listen(sync_engine, "before_cursor_execute", count)
                started = time.perf_counter()
                try:
                    await work(session, rows)
                finally:
                    elapsed = time.perf_counter() - started
                    event.remove(sync_engine, "before_cursor_execute", count)
        print(f"BENCH {label}: {len(counted)} queries, {elapsed * 1000:.0f} ms")  # noqa: T201
        return len(counted), elapsed

    async def before(session: Any, rows: list[Any]) -> None:
        for row in rows:
            await _stage_reviewers(session, OVERTIME_FLOW, world.company_id, row)

    async def after(session: Any, rows: list[Any]) -> None:
        await pending_reviewers(session, world.company_id, OVERTIME_FLOW, rows)

    old_queries, _ = await measure("per-request helper, 40 requests", before)
    new_queries, _ = await measure("batched helper, 40 requests", after)
    assert new_queries <= 30  # fixed by the number of reviewers, not of requests
    assert old_queries >= 3 * new_queries
