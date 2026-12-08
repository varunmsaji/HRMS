"""Phase 1.2 Gate 1 remediation: the real templates' keyset paging, at page boundaries.

`test_batching.py` proves the engine with a fake template. These tests walk the *real* templates'
`find_subject_page` with tiny page sizes, so the cursor code (phase and kind transitions, ties,
a full last page followed by an empty one) is exercised for real. Every walk is compared with a
walk at the default size: same subjects, same order, no repeats. Engine-level runs then show that
paging across ticks and executions never delivers a subject twice.
"""

from collections.abc import AsyncIterator
from datetime import date, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.modules.automation import support as s

from hrms.core.db.session import session_scope
from hrms.modules.automation import engine
from hrms.modules.automation.templates import PAGE_SIZE, Subject, get_template
from hrms.modules.notification.approvals import LEAVE_FLOW, OVERTIME_FLOW, REGULARIZATION_FLOW

pytestmark = pytest.mark.asyncio

DAY = s.TODAY  # the business date: 2026-11-30


@pytest.fixture
async def world(client: AsyncClient, admin_engine: AsyncEngine) -> AsyncIterator[s.World]:
    w = await s.make_world(client, admin_engine)
    try:
        yield w
    finally:
        await s.teardown(admin_engine, [w])


def _key(subject: Subject) -> tuple[str, UUID, str]:
    return (subject.subject_type, subject.subject_id, subject.period)


async def _walk(
    w: s.World, app: Any, code: str, params: dict[str, Any], limit: int
) -> list[list[Subject]]:
    """Every page of a real template, in order, exactly as the engine reads them."""
    template = get_template(code)
    assert template is not None
    parsed = template.params_model.model_validate(params)
    pages: list[list[Subject]] = []
    cursor: str | None = None
    async with app():
        async with session_scope(company_id=str(w.company_id)) as session:
            await session.execute(text("SET LOCAL transaction_read_only = on"))
            while True:
                page = await template.find_subject_page(
                    session, w.company_id, parsed, DAY, cursor, limit
                )
                pages.append(page.subjects)
                if page.next_cursor is None:
                    return pages
                cursor = page.next_cursor
                assert len(pages) < 200, "a cursor that never ends"


async def _same_at_every_size(
    w: s.World, app: Any, code: str, params: dict[str, Any], sizes: tuple[int, ...]
) -> list[Subject]:
    """The subjects at the default size, after proving every other size returns exactly them."""
    whole = [x for page in await _walk(w, app, code, params, PAGE_SIZE) for x in page]
    keys = [_key(x) for x in whole]
    assert len(keys) == len(set(keys)), "a subject appears twice"
    for size in sizes:
        paged = [x for page in await _walk(w, app, code, params, size) for x in page]
        assert [_key(x) for x in paged] == keys, f"page size {size} changed the result"
    return whole


# ------------------------------------------------------------------------------- missing punch


async def _punch_company(
    admin: AsyncEngine,
    w: s.World,
    managers: int,
    per_manager: int,
    *,
    manager_has_login: bool = True,
) -> list[UUID]:
    """`managers` managers, each with `per_manager` reports who each have one incomplete day."""
    employees: list[UUID] = []
    for m in range(managers):
        manager = await s.add_employee(
            admin, w, f"Mgr {m}", user_id=uuid4() if manager_has_login else None
        )
        for e in range(per_manager):
            emp = await s.add_employee(
                admin, w, f"Emp {m}-{e}", user_id=uuid4(), manager_id=manager
            )
            await s.add_incomplete_day(admin, w, emp, DAY - timedelta(days=1))
            employees.append(emp)
    return employees


async def test_missing_punch_pages_employees_then_managers_across_every_boundary(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    await _punch_company(admin_engine, world, managers=3, per_manager=2)  # 6 employees, 3 managers
    params = {"local_time": "00:00"}
    pages = await _walk(world, app_as_runtime_role, "MISSING_PUNCH", params, 2)
    # employees fill three pages exactly, then an empty page ends the phase; managers 2 + 1
    assert [len(p) for p in pages] == [2, 2, 2, 0, 2, 1]
    assert {x.subject_type for p in pages[:4] for x in p} == {"EMPLOYEE"}
    assert {x.subject_type for p in pages[4:] for x in p} == {"MANAGER"}
    whole = await _same_at_every_size(
        world, app_as_runtime_role, "MISSING_PUNCH", params, (1, 2, 3, 5, 6, 7)
    )
    assert len(whole) == 9
    managers = [x for x in whole if x.subject_type == "MANAGER"]
    assert all(x.facts == {"people": 2, "days": 2} for x in managers)


async def test_missing_punch_full_last_page_is_followed_by_an_empty_one_in_each_phase(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    await _punch_company(admin_engine, world, managers=2, per_manager=1)  # 2 employees, 2 managers
    pages = await _walk(world, app_as_runtime_role, "MISSING_PUNCH", {"local_time": "00:00"}, 2)
    assert [len(p) for p in pages] == [2, 0, 2, 0]
    await _same_at_every_size(
        world, app_as_runtime_role, "MISSING_PUNCH", {"local_time": "00:00"}, (1, 2, 3)
    )


async def test_missing_punch_one_audience_only(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    await _punch_company(admin_engine, world, managers=2, per_manager=2)
    only_staff = {"local_time": "00:00", "notify_manager": False}
    only_managers = {"local_time": "00:00", "notify_employee": False}
    staff = await _same_at_every_size(
        world, app_as_runtime_role, "MISSING_PUNCH", only_staff, (1, 2, 3)
    )
    managers = await _same_at_every_size(
        world, app_as_runtime_role, "MISSING_PUNCH", only_managers, (1, 2, 3)
    )
    assert {x.subject_type for x in staff} == {"EMPLOYEE"} and len(staff) == 4
    assert {x.subject_type for x in managers} == {"MANAGER"} and len(managers) == 2


async def test_missing_punch_skips_people_without_a_login_but_still_moves_on(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    await _punch_company(admin_engine, world, managers=2, per_manager=2, manager_has_login=False)
    nologin = await s.add_employee(admin_engine, world, "No login", user_id=None)
    await s.add_incomplete_day(admin_engine, world, nologin, DAY - timedelta(days=1))
    whole = await _same_at_every_size(
        world, app_as_runtime_role, "MISSING_PUNCH", {"local_time": "00:00"}, (1, 2, 3)
    )
    assert [x.subject_type for x in whole] == ["EMPLOYEE"] * 4  # no manager has a login
    assert nologin not in {x.subject_id for x in whole}


async def test_missing_punch_adds_a_persons_days_into_one_subject(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    emps = await _punch_company(admin_engine, world, managers=1, per_manager=2)
    await s.add_incomplete_day(admin_engine, world, emps[0], DAY - timedelta(days=2))
    await s.add_incomplete_day(admin_engine, world, emps[0], DAY - timedelta(days=3))
    whole = await _same_at_every_size(
        world, app_as_runtime_role, "MISSING_PUNCH", {"local_time": "00:00"}, (1, 2)
    )
    mine = [x for x in whole if x.subject_id == emps[0]]
    assert len(mine) == 1 and len(mine[0].facts["dates"]) == 3
    team = next(x for x in whole if x.subject_type == "MANAGER")
    assert team.facts == {"people": 2, "days": 4}  # one team summary, days summed in SQL


# ------------------------------------------------------------------------------------- probation


async def test_probation_pages_in_end_date_then_id_order_including_equal_dates(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    same, soon, overdue = DAY + timedelta(days=3), DAY + timedelta(days=5), DAY - timedelta(days=4)
    for ends in (same, same, same, same, soon, soon, overdue):
        await s.add_employee(
            admin_engine, world, "On probation", status="PROBATION", probation_end=ends
        )
    params = {"local_time": "00:00", "lead_days": 14}
    pages = await _walk(world, app_as_runtime_role, "PROBATION_ENDING", params, 3)
    assert [len(p) for p in pages] == [3, 3, 1]
    whole = await _same_at_every_size(
        world, app_as_runtime_role, "PROBATION_ENDING", params, (1, 2, 4, 7, 8)
    )
    assert len(whole) == 7
    order = [(x.facts["ends"], str(x.subject_id)) for x in whole]
    assert order == sorted(order)  # end date, then employee id: a total order, so ties cannot skip
    assert [x.facts["overdue"] for x in whole][0] is True


async def test_probation_full_last_page_is_followed_by_an_empty_one(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    for _ in range(4):
        await s.add_employee(
            admin_engine,
            world,
            "On probation",
            status="PROBATION",
            probation_end=DAY + timedelta(days=2),
        )
    pages = await _walk(world, app_as_runtime_role, "PROBATION_ENDING", {"local_time": "00:00"}, 4)
    assert [len(p) for p in pages] == [4, 0]
    assert (
        await _walk(world, app_as_runtime_role, "PROBATION_ENDING", {"local_time": "00:00"}, 5)
        != []
    )


async def test_probation_with_nobody_in_the_window_is_one_empty_page(
    world: s.World, app_as_runtime_role: Any
) -> None:
    pages = await _walk(world, app_as_runtime_role, "PROBATION_ENDING", {"local_time": "00:00"}, 2)
    assert pages == [[]]


# ------------------------------------------------------------------------------- pending approval


async def _approvals(
    admin: AsyncEngine, w: s.World, *, leave: int, overtime: int, regularization: int
) -> None:
    """Requests of all three kinds, all waiting the same age, so their timestamps are equal."""
    for _ in range(leave):
        emp = await s.add_employee(admin, w, "Leave requester")
        await s.add_leave(admin, w, emp, age_days=5, manager_id=w.manager_id)
    for _ in range(overtime):
        emp = await s.add_employee(admin, w, "Overtime requester")
        await s.add_overtime(admin, w, emp, age_days=5, stage="HR")
    for _ in range(regularization):
        emp = await s.add_employee(admin, w, "Correction requester")
        await s.add_regularization(admin, w, emp, age_days=5, stage="HR")


async def _second_reviewer(w: s.World) -> None:
    await s.scoped_user(
        w,
        [
            LEAVE_FLOW.approve_permission,
            OVERTIME_FLOW.approve_permission,
            REGULARIZATION_FLOW.approve_permission,
        ],
        "COMPANY",
    )


async def test_pending_approval_pages_across_kinds_ties_and_several_reviewers(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    await _second_reviewer(world)
    await _approvals(admin_engine, world, leave=3, overtime=3, regularization=4)
    params = {"local_time": "00:00"}
    whole = await _same_at_every_size(
        world, app_as_runtime_role, "PENDING_APPROVAL", params, (1, 2, 3, 4, 5, 7, 16, 17)
    )
    # leave: manager stage, 1 reviewer; overtime and corrections at the HR stage: 2 reviewers
    assert len(whole) == 3 * 1 + 3 * 2 + 4 * 2
    kinds = [x.subject_type for x in whole]
    assert (
        kinds == ["LEAVE"] * 3 + ["OVERTIME"] * 6 + ["REGULARIZATION"] * 8
    )  # kind to kind, in order
    ids = {k: [x.subject_id for x in whole if x.subject_type == k] for k in set(kinds)}
    for k, seq in ids.items():
        assert [str(i) for i in seq] == sorted(str(i) for i in seq), f"{k}: ties are ordered by id"
    assert (
        len({x.period for x in whole}) == 2
    )  # one per reviewer and week (two people), not per request


async def test_pending_approval_one_kind_at_a_time_and_full_last_page(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    await _approvals(admin_engine, world, leave=2, overtime=0, regularization=2)
    only_leave = {"local_time": "00:00", "include_overtime": False, "include_regularization": False}
    pages = await _walk(world, app_as_runtime_role, "PENDING_APPROVAL", only_leave, 2)
    assert [len(p) for p in pages] == [2, 0]  # a full last page, then an empty one
    both = {"local_time": "00:00", "include_overtime": False}
    pages = await _walk(world, app_as_runtime_role, "PENDING_APPROVAL", both, 2)
    assert [len(p) for p in pages] == [2, 0, 2, 0]  # leave, an empty page, then corrections
    await _same_at_every_size(world, app_as_runtime_role, "PENDING_APPROVAL", both, (1, 2, 3))


async def test_pending_approval_a_reviewer_change_between_pages_is_picked_up_without_repeats(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    await _approvals(admin_engine, world, leave=0, overtime=0, regularization=4)
    params = {"local_time": "00:00", "include_leave": False, "include_overtime": False}
    first = [
        x for p in await _walk(world, app_as_runtime_role, "PENDING_APPROVAL", params, 2) for x in p
    ]
    await _second_reviewer(world)  # a new HR approver appears: one more subject per request
    after = [
        x for p in await _walk(world, app_as_runtime_role, "PENDING_APPROVAL", params, 2) for x in p
    ]
    assert len(first) == 4 and len(after) == 8
    assert {_key(x) for x in first} <= {_key(x) for x in after}  # nobody already told is renamed


# ---------------------------------------------------------- through the engine, across ticks

# ------------------------------------------------------------ through the engine, across ticks


async def _subject_rows(admin: AsyncEngine, w: s.World) -> list[tuple[str, str]]:
    async with admin.connect() as conn:
        rows = await conn.execute(
            text(
                "SELECT idempotency_key, status FROM automation_execution WHERE company_id = :c "
                "AND subject_type <> 'RULE' ORDER BY idempotency_key"
            ),
            {"c": w.company_id},
        )
        return [(r[0], r[1]) for r in rows]


async def test_real_templates_deliver_each_subject_once_over_many_ticks_and_executions(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    await _second_reviewer(world)
    await _approvals(admin_engine, world, leave=2, overtime=2, regularization=3)
    await _punch_company(admin_engine, world, managers=2, per_manager=2)
    for _ in range(3):
        await s.add_employee(
            admin_engine,
            world,
            "On probation",
            status="PROBATION",
            probation_end=DAY + timedelta(days=1),
        )
    for code in ("PENDING_APPROVAL", "MISSING_PUNCH", "PROBATION_ENDING"):
        await s.add_rule(admin_engine, world, code, {"local_time": "00:00"})
    monkeypatch.setattr(engine, "PAGE_SIZE", 2)
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 3)
    for _ in range(40):  # tick until every sweep is finished
        async with app_as_runtime_role():
            await engine.run_company(world.company_id, now=s.NOW)
        async with admin_engine.connect() as conn:
            open_sweeps = (
                await conn.execute(
                    text(
                        "SELECT count(*) FROM automation_execution WHERE company_id = :c "
                        "AND subject_type = 'RULE' AND status <> 'SUCCEEDED'"
                    ),
                    {"c": world.company_id},
                )
            ).scalar_one()
        if open_sweeps == 0:
            break
    rows = await _subject_rows(admin_engine, world)
    keys = [k for k, _ in rows]
    assert len(keys) == len(set(keys))  # one execution per subject, whatever the paging
    # 2 leave x1 + 2 overtime x2 + 3 corrections x2, 4 employees + 2 managers, 3 probations
    assert len(keys) == (2 + 4 + 6) + (4 + 2) + 3
    assert {st for _, st in rows} <= {"SUCCEEDED", "SKIPPED"}
    before = len(rows)
    for _ in range(2):  # a second execution of every sweep delivers nothing new
        async with app_as_runtime_role():
            again = await engine.run_company(world.company_id, now=s.NOW)
        assert set(again.outcomes) <= {"sweep_not_claimed"}
    assert len(await _subject_rows(admin_engine, world)) == before


async def test_the_default_page_size_is_larger_than_these_fixtures() -> None:
    assert PAGE_SIZE > 17 and isinstance(DAY, date)


async def test_history_figures_for_a_weekly_reminder_found_again_the_next_day(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    """Monday's check tells each reviewer once for the week. Tuesday's check finds the same
    requests again, finds them already done, and so has no per-person rows of its own: the screen
    must be able to say "found 8, all done earlier", not "found 8, 0 notified"."""
    from datetime import UTC, datetime

    from hrms.modules.automation.service import AutomationService
    from hrms.shared.pagination import PageParams

    await _second_reviewer(world)
    await _approvals(admin_engine, world, leave=0, overtime=0, regularization=4)
    await s.add_rule(
        admin_engine,
        world,
        "PENDING_APPROVAL",
        {"local_time": "00:00", "include_leave": False, "include_overtime": False},
    )
    monkeypatch.setattr(engine, "PAGE_SIZE", 3)
    tuesday = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
    for now in (s.NOW, tuesday):
        async with app_as_runtime_role():
            await engine.run_company(world.company_id, now=now)
    async with app_as_runtime_role():
        async with session_scope(company_id=str(world.company_id)) as session:
            rows, _ = await AutomationService(session).list_executions(
                world.company_id, PageParams(page=1, per_page=50), kind="sweep"
            )
    by_day = {r.business_date.isoformat(): r for r in rows}
    monday, tues = by_day["2026-11-30"], by_day["2026-12-01"]
    assert monday.totals is not None and monday.totals.finished == 8  # 4 requests x 2 reviewers
    assert monday.trace["discovered"] == 8
    assert tues.trace["discovered"] == 8  # found again ...
    assert tues.totals is not None and tues.totals.finished == 0  # ... with nothing new of its own
    assert tues.status == "SUCCEEDED" and tues.trace["done"] == 8
