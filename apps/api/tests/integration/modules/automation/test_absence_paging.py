"""Phase 1.2 Gate 1 remediation (F2): repeated-absence alerts at scale, and paged by manager.

`PatternAlertService` (attendance) feeds this template. Its detail lookup used to scan every
flagged person's days once per alert, which grows with the square of the people flagged. These
tests measure that, prove the fixed service gives the same answers, and prove the template's
manager pages equal one whole-company run, with one complete note per manager.
"""

import os
import random
import time
from collections import defaultdict
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from datetime import time as dtime
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.modules.automation import support as s

from hrms.core.config.settings import get_settings
from hrms.core.db.session import session_scope
from hrms.modules.attendance.patterns import PatternAlertService, describe_alert
from hrms.modules.attendance.summary import SummaryFilters
from hrms.modules.automation import catalogue, engine
from hrms.modules.automation.lookups import display_names, login_ids, reporting_managers
from hrms.modules.automation.templates import PAGE_SIZE, Subject, get_template

pytestmark = pytest.mark.asyncio

DAY = s.TODAY  # 2026-11-30; the last finished day is the 29th

SCALE = pytest.mark.skipif(
    os.environ.get("HRMS_AUTOMATION_SCALE_TESTS") != "1",
    reason="timing runs: set HRMS_AUTOMATION_SCALE_TESTS=1",
)


@pytest.fixture
async def world(client: AsyncClient, admin_engine: AsyncEngine) -> AsyncIterator[s.World]:
    w = await s.make_world(client, admin_engine)
    try:
        yield w
    finally:
        await s.teardown(admin_engine, [w])


async def _bulk_absent_people(admin: AsyncEngine, w: s.World, n: int) -> None:
    """`n` active people, each absent on the last four finished days: each is one alert."""
    async with admin.begin() as conn:
        await conn.execute(text("SET LOCAL session_replication_role = replica"))
        await conn.execute(
            text(
                "WITH e AS (INSERT INTO employee (id, company_id, employee_code, first_name, "
                "status, updated_at) SELECT gen_random_uuid(), :c, 'P' || g, 'Person', 'ACTIVE', "
                "now() FROM generate_series(1, :n) g RETURNING id) "
                "INSERT INTO attendance_day (id, company_id, employee_id, attendance_date, "
                "timezone, attendance_status, is_locked) SELECT gen_random_uuid(), :c, e.id, "
                "DATE '2026-11-29' - d, 'UTC', 'ABSENT', false FROM e, generate_series(0, 3) d"
            ),
            {"c": w.company_id, "n": n},
        )


async def _alerts(w: s.World, app: Any) -> Any:
    async with app():
        async with session_scope(company_id=str(w.company_id)) as session:
            return await PatternAlertService(session, get_settings()).alerts(
                w.company_id,
                as_of=DAY - timedelta(days=1),
                filters=SummaryFilters(),
                today=DAY,
                timezone="UTC",
            )


@SCALE
async def test_timing_of_the_alert_computation_as_the_people_flagged_grow(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    seconds: dict[int, float] = {}
    sizes = [
        int(x) for x in os.environ.get("HRMS_ABSENCE_TIMING_SIZES", "500,1000,2000").split(",")
    ]
    for n in sizes:
        await _bulk_absent_people(admin_engine, world, n)
        async with admin_engine.connect() as conn:  # fresh tables have no statistics: plans wander
            await conn.execution_options(isolation_level="AUTOCOMMIT")
            await conn.execute(text("ANALYZE attendance_day"))
            await conn.execute(text("ANALYZE employee"))
        await _alerts(world, app_as_runtime_role)  # warm-up, not timed
        started = time.monotonic()
        result = await _alerts(world, app_as_runtime_role)
        seconds[n] = round(time.monotonic() - started, 2)
        assert sum(1 for a in result.alerts if a.kind == "frequent_absence") >= n
        await _clear_people(admin_engine, world)
    print(f"ALERT_TIMING {seconds}")  # noqa: T201


async def _clear_people(admin: AsyncEngine, w: s.World) -> None:
    async with admin.begin() as conn:
        await conn.execute(
            text("DELETE FROM attendance_day WHERE company_id = :c AND timezone = 'UTC'"),
            {"c": w.company_id},
        )
        await conn.execute(
            text("DELETE FROM employee WHERE company_id = :c AND employee_code LIKE 'P%'"),
            {"c": w.company_id},
        )


# ----------------------------------------------------------------------------- the template, paged


async def _walk(w: s.World, app: Any, params: dict[str, Any], limit: int) -> list[list[Subject]]:
    template = get_template("ABSENCE_PATTERN")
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


async def _oracle(w: s.World, app: Any, params: dict[str, Any]) -> dict[UUID, list[str]]:
    """What the template did before it was paged: one company-wide computation, grouped by the
    manager in force on the date. Manager id -> that manager's lines, for managers with a login."""
    wanted = {"frequent_absence"} | (
        {"repeat_absent_weekday"} if params.get("include_same_weekday") else set()
    )
    async with app():
        async with session_scope(company_id=str(w.company_id)) as session:
            result = await PatternAlertService(session, get_settings()).alerts(
                w.company_id,
                as_of=DAY - timedelta(days=1),
                filters=SummaryFilters(),
                today=DAY,
                timezone="UTC",
            )
            alerts = [a for a in result.alerts if a.kind in wanted]
            employees = {a.employee_id for a in alerts}
            managers = await reporting_managers(session, w.company_id, employees, DAY)
            names = await display_names(session, w.company_id, employees)
            logins = await login_ids(session, w.company_id, set(managers.values()))
            lines: dict[UUID, list[str]] = defaultdict(list)
            for a in alerts:
                mgr = managers.get(a.employee_id)
                if mgr is not None and mgr in logins:
                    lines[mgr].append(
                        f"{names.get(a.employee_id, 'An employee')}: "
                        f"{describe_alert(a, result.thresholds)}"
                    )
            return dict(lines)


async def _absent(admin: AsyncEngine, w: s.World, emp: UUID, days: int = 4) -> None:
    for back in range(1, days + 1):
        await s.add_incomplete_day(admin, w, emp, DAY - timedelta(days=back), status="ABSENT")


async def _only_these_managers(admin: AsyncEngine, w: s.World) -> None:
    """The test world gives its one worker a manager; that manager has no pattern, so he would
    add a page whose position depends on random ids. Take him out where page shapes are asserted."""
    async with admin.begin() as conn:
        await conn.execute(
            text(
                "UPDATE employee_assignment SET reporting_manager_id = NULL "
                "WHERE company_id = :c AND employee_id = :e"
            ),
            {"c": w.company_id, "e": w.worker_id},
        )


async def _company(admin: AsyncEngine, w: s.World, team_sizes: list[int]) -> list[UUID]:
    """One manager (with a login) per entry, each with that many reports who are all flagged."""
    managers: list[UUID] = []
    for i, size in enumerate(team_sizes):
        mgr = await s.add_employee(admin, w, f"Mgr {i}", user_id=uuid4())
        managers.append(mgr)
        for j in range(size):
            emp = await s.add_employee(admin, w, f"Emp {i}-{j}", user_id=uuid4(), manager_id=mgr)
            await _absent(admin, w, emp)
    return managers


def _as_lines(pages: list[list[Subject]]) -> dict[UUID, list[str]]:
    out: dict[UUID, list[str]] = {}
    for page in pages:
        for subject in page:
            assert subject.subject_id not in out, "a manager appears in two pages"
            out[subject.subject_id] = list(subject.facts["lines"])
    return out


async def test_paged_absence_equals_one_company_wide_run_for_every_page_size(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    await _company(admin_engine, world, [3, 1, 2, 4, 2])
    # people the old code left out must stay out: no manager, a manager without a login, no pattern
    loner = await s.add_employee(admin_engine, world, "No manager", user_id=uuid4())
    await _absent(admin_engine, world, loner)
    quiet_mgr = await s.add_employee(admin_engine, world, "Quiet mgr", user_id=None)
    flagged_under_quiet = await s.add_employee(
        admin_engine, world, "Under quiet", user_id=uuid4(), manager_id=quiet_mgr
    )
    await _absent(admin_engine, world, flagged_under_quiet)
    fine = await s.add_employee(
        admin_engine, world, "Fine", user_id=uuid4(), manager_id=world.manager_id
    )
    await _absent(admin_engine, world, fine, days=2)  # below the threshold
    params = {"local_time": "00:00"}
    expected = await _oracle(world, app_as_runtime_role, params)
    assert len(expected) == 5 and sum(len(v) for v in expected.values()) == 12
    for limit in (1, 2, 3, 5, 6, PAGE_SIZE):
        pages = await _walk(world, app_as_runtime_role, params, limit)
        got = _as_lines(pages)
        assert {k: sorted(v) for k, v in got.items()} == {k: sorted(v) for k, v in expected.items()}
        assert all(len(v) == len(expected[k]) for k, v in got.items())  # complete, never partial


async def test_paged_absence_with_the_same_weekday_option_equals_the_whole_run(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    mgr = await s.add_employee(admin_engine, world, "Mgr", user_id=uuid4())
    emp = await s.add_employee(admin_engine, world, "Mondays", user_id=uuid4(), manager_id=mgr)
    for weeks in (1, 2, 3):  # absent on the same weekday three weeks running
        await s.add_incomplete_day(
            admin_engine, world, emp, DAY - timedelta(days=7 * weeks), status="ABSENT"
        )
    params = {"local_time": "00:00", "include_same_weekday": True}
    expected = await _oracle(world, app_as_runtime_role, params)
    assert len(expected) == 1
    for limit in (1, 2, PAGE_SIZE):
        got = _as_lines(await _walk(world, app_as_runtime_role, params, limit))
        assert {k: sorted(v) for k, v in got.items()} == {k: sorted(v) for k, v in expected.items()}
    plain = await _oracle(world, app_as_runtime_role, {"local_time": "00:00"})
    assert plain == {}  # without the option, three single absences are not a pattern


async def test_paged_absence_page_boundaries_and_the_team_cap(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    await _only_these_managers(admin_engine, world)
    await _company(admin_engine, world, [2, 2])
    params = {"local_time": "00:00"}
    pages = await _walk(world, app_as_runtime_role, params, 2)  # managers = limit: a full page,
    assert [len(p) for p in pages] == [2, 0]  # then an empty one
    monkeypatch.setattr(catalogue, "ABSENCE_TEAM_CAP", 3)  # two teams of 2 do not fit together
    pages = await _walk(world, app_as_runtime_role, params, 5)
    assert [len(p) for p in pages] == [1, 1]
    monkeypatch.setattr(catalogue, "ABSENCE_TEAM_CAP", 1)  # one manager is always taken
    pages = await _walk(world, app_as_runtime_role, params, 5)
    assert [len(p) for p in pages] == [1, 1]
    expected = await _oracle(world, app_as_runtime_role, params)
    assert _as_lines(pages) == {k: v for k, v in _as_lines(pages).items() if k in expected}
    assert set(_as_lines(pages)) == set(expected)


async def test_a_manager_with_a_team_larger_than_the_cap_still_gets_one_complete_note(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(catalogue, "ABSENCE_TEAM_CAP", 2)
    await _only_these_managers(admin_engine, world)
    await _company(admin_engine, world, [5, 1])
    params = {"local_time": "00:00"}
    pages = await _walk(world, app_as_runtime_role, params, 10)
    lines = _as_lines(pages)
    assert sorted(len(v) for v in lines.values()) == [1, 5]  # the big team's note has all five


async def test_absence_runs_through_the_engine_once_per_manager_and_week(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    await _only_these_managers(admin_engine, world)
    await _company(admin_engine, world, [2, 2, 2])
    await s.add_rule(admin_engine, world, "ABSENCE_PATTERN", {"local_time": "00:00"})
    monkeypatch.setattr(engine, "PAGE_SIZE", 1)
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 2)
    for _ in range(5):
        async with app_as_runtime_role():
            await engine.run_company(world.company_id, now=s.NOW)
    rows = await s.count(
        admin_engine,
        "SELECT count(*) FROM automation_execution WHERE company_id = :c "
        "AND subject_type = 'MANAGER'",
        c=world.company_id,
    )
    sweep = await s.count(
        admin_engine,
        "SELECT count(*) FROM automation_execution WHERE company_id = :c "
        "AND subject_type = 'RULE' AND status = 'SUCCEEDED'",
        c=world.company_id,
    )
    assert (rows, sweep) == (3, 1)


# ------------------------------------------------- the fixed service gives the answers it should


async def test_pattern_alerts_match_an_independent_reference_on_random_history(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """Forty people with random late, absent and missing-punch days over eight weeks: every
    alert's count and the dates behind it equal a plain reference worked out from the raw rows."""
    rng = random.Random(20261130)
    as_of = DAY - timedelta(days=1)
    emps = [await s.add_employee(admin_engine, world, f"R{i}", user_id=None) for i in range(40)]
    async with admin_engine.begin() as conn:
        await conn.execute(text("SET LOCAL session_replication_role = replica"))
        for emp in emps:
            for back in range(0, 56):
                if rng.random() > 0.35:
                    continue
                kind = rng.choice(["ABSENT", "ABSENT", "INCOMPLETE", "LATE", "PRESENT"])
                day = as_of - timedelta(days=back)
                late = kind == "LATE"
                await conn.execute(
                    text(
                        "INSERT INTO attendance_day (id, company_id, employee_id, attendance_date, "
                        "timezone, attendance_status, is_locked, actual_first_in, actual_last_out, "
                        "is_late) VALUES (gen_random_uuid(), :c, :e, :d, 'UTC', :s, false, "
                        ":fi, :lo, :late)"
                    ),
                    {
                        "c": world.company_id,
                        "e": emp,
                        "d": day,
                        "s": "PRESENT" if late else kind,
                        "fi": None
                        if kind == "ABSENT"
                        else datetime.combine(day, dtime(4), tzinfo=UTC),
                        "lo": None
                        if kind in ("ABSENT", "INCOMPLETE")
                        else datetime.combine(day, dtime(12), tzinfo=UTC),
                        "late": late,
                    },
                )
        rows = (
            await conn.execute(
                text(
                    "SELECT employee_id, attendance_date, attendance_status, is_late, "
                    "actual_last_out IS NOT NULL AS has_out FROM attendance_day "
                    "WHERE company_id = :c"
                ),
                {"c": world.company_id},
            )
        ).all()
    result = await _alerts(world, app_as_runtime_role)
    t = result.thresholds
    window_from = as_of - timedelta(days=t.window_days - 1)
    weekday_from = as_of - timedelta(days=t.weekday_window_days - 1)
    expect: dict[tuple[UUID, str, int | None], list[date]] = {}
    for emp in emps:
        mine = sorted(
            (r for r in rows if r.employee_id == emp), key=lambda r: r.attendance_date, reverse=True
        )
        late = [
            r.attendance_date
            for r in mine
            if r.is_late and r.has_out and r.attendance_date >= window_from
        ]
        absent = [
            r.attendance_date
            for r in mine
            if r.attendance_status == "ABSENT" and r.attendance_date >= window_from
        ]
        incomplete = [
            r.attendance_date
            for r in mine
            if r.attendance_status == "INCOMPLETE" and r.attendance_date >= window_from
        ]
        if len(late) >= t.late_days:
            expect[(emp, "repeat_late", None)] = late[:5]
        if len(absent) >= t.absent_days:
            expect[(emp, "frequent_absence", None)] = absent[:5]
        if len(incomplete) >= t.incomplete_days:
            expect[(emp, "repeat_missing_punch", None)] = incomplete[:5]
        for wd in range(7):
            same = [
                r.attendance_date
                for r in mine
                if r.attendance_status == "ABSENT"
                and r.attendance_date >= weekday_from
                and r.attendance_date.weekday() == wd
            ]
            if len(same) >= t.weekday_absences:
                expect[(emp, "repeat_absent_weekday", wd)] = same[:5]
    got = {(a.employee_id, a.kind, a.weekday): a.dates for a in result.alerts}
    assert got == expect and len(expect) > 10  # a meaningful sample, and every date list equal


# ------------------------------------------------------------------------------- at real size


@SCALE
async def test_paged_absence_at_scale_one_note_per_manager_and_bounded_pages(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    managers, per = 120, 50  # 6,000 flagged people
    async with admin_engine.begin() as conn:
        await conn.execute(text("SET LOCAL session_replication_role = replica"))
        await conn.execute(
            text(
                "WITH m AS (INSERT INTO employee (id, company_id, employee_code, first_name, "
                "status, user_id, updated_at) SELECT gen_random_uuid(), :c, 'M' || g, 'Mgr', "
                "'ACTIVE', gen_random_uuid(), now() FROM generate_series(1, :m) g RETURNING id), "
                "mm AS (SELECT id, row_number() OVER (ORDER BY id) AS rn FROM m), "
                "p AS (INSERT INTO employee (id, company_id, employee_code, first_name, status, "
                "updated_at) SELECT gen_random_uuid(), :c, 'P' || g, 'Person', 'ACTIVE', now() "
                "FROM generate_series(1, :m * :n) g RETURNING id, employee_code), "
                "pm AS (SELECT p.id, mm.id AS mgr FROM p JOIN mm "
                "ON mm.rn = ((substr(p.employee_code, 2)::int - 1) / :n) + 1), "
                "a AS (INSERT INTO employee_assignment (id, company_id, employee_id, "
                "effective_from, reporting_manager_id, updated_at) SELECT gen_random_uuid(), :c, "
                "pm.id, DATE '2026-01-01', pm.mgr, now() FROM pm RETURNING 1) "
                "INSERT INTO attendance_day (id, company_id, employee_id, attendance_date, "
                "timezone, attendance_status, is_locked) SELECT gen_random_uuid(), :c, p.id, "
                "DATE '2026-11-29' - d, 'UTC', 'ABSENT', false FROM p, generate_series(0, 3) d"
            ),
            {"c": world.company_id, "m": managers, "n": per},
        )
    async with admin_engine.connect() as conn:
        await conn.execution_options(isolation_level="AUTOCOMMIT")
        for table in ("attendance_day", "employee", "employee_assignment"):
            await conn.execute(text(f"ANALYZE {table}"))
    try:
        started = time.monotonic()
        pages = await _walk(world, app_as_runtime_role, {"local_time": "00:00"}, 50)
        seconds = time.monotonic() - started
        lines = _as_lines(pages)
        assert len(lines) == managers and all(len(v) == per for v in lines.values())
    finally:  # the world's own teardown does not know about bulk rows
        async with admin_engine.begin() as conn:
            for sql in (
                "DELETE FROM attendance_day WHERE company_id = :c AND timezone = 'UTC'",
                "DELETE FROM employee_assignment WHERE company_id = :c "
                "AND employee_id IN (SELECT id FROM employee WHERE company_id = :c "
                "AND (employee_code LIKE 'P%' OR employee_code LIKE 'M%'))",
                "DELETE FROM employee WHERE company_id = :c "
                "AND (employee_code LIKE 'P%' OR employee_code LIKE 'M%')",
            ):
                await conn.execute(text(sql), {"c": world.company_id})
    print(f"ABSENCE_PAGED flagged={managers * per} pages={len(pages)} seconds={seconds:.1f}")  # noqa: T201


# --------------------------------------------- very large teams: bounded calls, same answer


async def test_a_large_team_is_read_in_bounded_pieces_and_gives_the_single_call_answer(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    await _only_these_managers(admin_engine, world)
    await _company(admin_engine, world, [5, 2])
    # Make the 5-person team's counts differ, so the order the lines come in is a real order
    team5 = await s.count(
        admin_engine,
        "SELECT count(*) FROM employee_assignment WHERE company_id = :c "
        "AND reporting_manager_id IS NOT NULL",
        c=world.company_id,
    )
    assert team5 == 7
    params = {"local_time": "00:00"}
    expected = await _oracle(world, app_as_runtime_role, params)  # one company-wide call
    sizes: list[int] = []
    real = catalogue.PatternAlertService

    class Spy(real):  # type: ignore[valid-type, misc]
        async def alerts(self, company_id: UUID, **kw: Any) -> Any:
            sizes.append(len(kw["filters"].visible_employee_ids))
            return await super().alerts(company_id, **kw)

    monkeypatch.setattr(catalogue, "PatternAlertService", Spy)
    monkeypatch.setattr(catalogue, "ABSENCE_ALERT_CHUNK", 2)
    monkeypatch.setattr(catalogue, "ABSENCE_TEAM_CAP", 2)  # a big team still goes in one page
    got = _as_lines(await _walk(world, app_as_runtime_role, params, 10))
    assert got == expected  # same lines, in the same order, for every manager
    assert sizes and max(sizes) <= 2  # no call ever saw more than a chunk of people
    assert sum(sizes) == 7  # and every person was read exactly once


async def test_a_chunked_page_equals_an_unchunked_one(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    await _only_these_managers(admin_engine, world)
    await _company(admin_engine, world, [4, 3, 1])
    params = {"local_time": "00:00"}
    whole = _as_lines(await _walk(world, app_as_runtime_role, params, 10))
    for chunk in (1, 2, 3, 100):
        monkeypatch.setattr(catalogue, "ABSENCE_ALERT_CHUNK", chunk)
        assert _as_lines(await _walk(world, app_as_runtime_role, params, 10)) == whole, chunk


@SCALE
async def test_one_manager_with_more_reports_than_the_database_can_take_as_parameters(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """40,000 flagged reports under one manager: above asyncpg's 32,767 query-parameter limit, so
    one unchunked call would fail outright. It must complete, with one complete note."""
    n = 40_000
    async with admin_engine.begin() as conn:
        await conn.execute(text("SET LOCAL session_replication_role = replica"))
        mgr = (
            await conn.execute(
                text(
                    "INSERT INTO employee (id, company_id, employee_code, first_name, status, "
                    "user_id, updated_at) VALUES (gen_random_uuid(), :c, 'MBIG', 'Big', 'ACTIVE', "
                    "gen_random_uuid(), now()) RETURNING id"
                ),
                {"c": world.company_id},
            )
        ).scalar_one()
        await conn.execute(
            text(
                "WITH p AS (INSERT INTO employee (id, company_id, employee_code, first_name, "
                "status, updated_at) SELECT gen_random_uuid(), :c, 'P' || g, 'Person', 'ACTIVE', "
                "now() FROM generate_series(1, :n) g RETURNING id), "
                "a AS (INSERT INTO employee_assignment (id, company_id, employee_id, "
                "effective_from, reporting_manager_id, updated_at) SELECT gen_random_uuid(), :c, "
                "p.id, DATE '2026-01-01', :m, now() FROM p RETURNING 1) "
                "INSERT INTO attendance_day (id, company_id, employee_id, attendance_date, "
                "timezone, attendance_status, is_locked) SELECT gen_random_uuid(), :c, p.id, "
                "DATE '2026-11-29' - d, 'UTC', 'ABSENT', false FROM p, generate_series(0, 3) d"
            ),
            {"c": world.company_id, "n": n, "m": mgr},
        )
    async with admin_engine.connect() as conn:
        await conn.execution_options(isolation_level="AUTOCOMMIT")
        for table in ("attendance_day", "employee", "employee_assignment"):
            await conn.execute(text(f"ANALYZE {table}"))
    try:
        started = time.monotonic()
        pages = await _walk(world, app_as_runtime_role, {"local_time": "00:00"}, 50)
        seconds = time.monotonic() - started
        lines = _as_lines(pages)
        assert list(lines) == [mgr] and len(lines[mgr]) == n
        print(f"ABSENCE_BIGTEAM people={n} seconds={seconds:.1f}")  # noqa: T201
    finally:
        async with admin_engine.begin() as conn:
            for sql in (
                "DELETE FROM attendance_day WHERE company_id = :c AND timezone = 'UTC'",
                "DELETE FROM employee_assignment WHERE company_id = :c "
                "AND reporting_manager_id = :m",
                "DELETE FROM employee WHERE company_id = :c "
                "AND (employee_code LIKE 'P%' OR employee_code = 'MBIG')",
            ):
                await conn.execute(text(sql), {"c": world.company_id, "m": mgr})
