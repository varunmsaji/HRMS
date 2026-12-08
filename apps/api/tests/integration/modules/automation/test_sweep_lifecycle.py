# ruff: noqa: F811 - `made` and the autouse registration are fixtures imported by name
"""Phase 1.2 Gate 1 remediation: how an unfinished sweep ends, and what may close it.

An unfinished ("continuing") sweep is stored as `PENDING`. It must never stay that way after its
day has gone, after its rule was switched off, or when the company has nothing enabled; it must
never become `SUCCEEDED` until every subject was read and handled; and a manual retry of one
person must never close a sweep that stopped early (F1, F5 of the Gate 1 remediation plan).
"""

from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.modules.automation.test_batching import (
    PagedFake,
    _Clock,
    _distinct_notes,
    _register_paged,  # noqa: F401 - autouse fixture
    _sweep,
    _tick,
)
from tests.integration.modules.automation.test_engine import (
    NOW,
    Tenant,
    _count_notify,
    _execs,
    _make_rule,
    _notes,
    _subjects,
    made,  # noqa: F401 - a fixture, used by name
)

from hrms.core.db.session import session_scope
from hrms.modules.automation import engine
from hrms.modules.automation.schemas import Visibility
from hrms.modules.automation.service import AutomationService

pytestmark = pytest.mark.asyncio

TOMORROW = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


async def _set_enabled(admin: AsyncEngine, company_id: UUID, enabled: bool) -> None:
    async with admin.begin() as conn:
        await conn.execute(
            text("UPDATE automation_rule SET enabled = :e WHERE company_id = :c"),
            {"e": enabled, "c": company_id},
        )


async def _assert_succeeded_means_complete(admin: AsyncEngine, company_id: UUID) -> None:
    """The invariant: a SUCCEEDED sweep read its last page, and every subject it found is finished
    (read from the subject rows themselves, not from the sweep's own figures)."""
    for sweep in await _execs(admin, company_id, "RULE"):
        if sweep["status"] != "SUCCEEDED":
            continue
        assert sweep["trace"]["complete"] is True
        async with admin.connect() as conn:
            rows = (
                await conn.execute(
                    text(
                        "SELECT status, count(*) FROM automation_execution WHERE company_id = :c "
                        "AND rule_id = :r AND business_date = :d AND subject_type <> 'RULE' "
                        "GROUP BY status"
                    ),
                    {"c": company_id, "r": sweep["rule_id"], "d": sweep["business_date"]},
                )
            ).all()
        by_status = {r[0]: r[1] for r in rows}
        assert set(by_status) <= {"SUCCEEDED", "SKIPPED", "DEAD"}, by_status
        assert sum(by_status.values()) == sweep["trace"]["discovered"]


async def _stats(app: Any, company_id: UUID) -> Any:
    async with app():
        async with session_scope(company_id=str(company_id)) as session:
            return await AutomationService(session).stats(company_id, visibility=Visibility.FULL)


# -------------------------------------------- F1: a retry cannot close an unfinished sweep


async def test_retrying_the_last_failed_person_never_closes_an_expired_unfinished_sweep(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 2)
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 6)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    first = str(sorted(PagedFake.subjects, key=lambda s: str(s.subject_id))[0].subject_id)
    failing = {"on": True}
    _count_notify(monkeypatch, fail_for=lambda key: failing["on"] and first in key)
    await _tick(t, app_as_runtime_role)  # one person fails, one is told, four never reached
    assert (await _sweep(admin_engine, t))["status"] == "PENDING"
    await _set_enabled(admin_engine, t.company_id, False)  # nothing enabled: only expiry runs
    summary = await _tick(t, app_as_runtime_role, now=TOMORROW)
    assert summary.outcomes == {"sweep_expired_unfinished": 1}
    await _set_enabled(admin_engine, t.company_id, True)
    failing["on"] = False
    rows = await _execs(admin_engine, t.company_id, "EMPLOYEE")
    failed = [r for r in rows if r["status"] == "FAILED"]
    assert len(failed) == 1
    async with app_as_runtime_role():
        outcome = await engine.retry_execution(t.company_id, failed[0]["id"], now=TOMORROW)
    assert outcome == "succeeded"  # the one person is told
    old = (await _execs(admin_engine, t.company_id, "RULE"))[0]
    assert old["status"] == "PARTIAL" and old["failure_code"] == "expired_unfinished"
    assert await _notes(admin_engine, t.company_id) == 2  # and nobody else was swept in


async def test_a_finished_partly_done_check_is_still_closed_by_the_last_successful_retry(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 3)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    first = str(sorted(PagedFake.subjects, key=lambda s: str(s.subject_id))[0].subject_id)
    failing = {"on": True}
    _count_notify(monkeypatch, fail_for=lambda key: failing["on"] and first in key)
    await _tick(t, app_as_runtime_role)
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "PARTIAL" and sweep["trace"]["complete"] is True
    failing["on"] = False
    failed = [
        r for r in await _execs(admin_engine, t.company_id, "EMPLOYEE") if r["status"] == "FAILED"
    ]
    async with app_as_runtime_role():
        await engine.retry_execution(t.company_id, failed[0]["id"], now=NOW)
    assert (await _sweep(admin_engine, t))["status"] == "SUCCEEDED"
    await _assert_succeeded_means_complete(admin_engine, t.company_id)


async def test_a_partly_done_check_from_before_the_complete_marker_still_closes(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 2)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    first = str(sorted(PagedFake.subjects, key=lambda s: str(s.subject_id))[0].subject_id)
    failing = {"on": True}
    _count_notify(monkeypatch, fail_for=lambda key: failing["on"] and first in key)
    await _tick(t, app_as_runtime_role)
    async with admin_engine.begin() as conn:  # the shape an older row has: no `complete` key
        await conn.execute(
            text(
                "UPDATE automation_execution SET trace = trace - 'complete' - 'discovered' "
                "WHERE company_id = :c AND subject_type = 'RULE'"
            ),
            {"c": t.company_id},
        )
    failing["on"] = False
    failed = [
        r for r in await _execs(admin_engine, t.company_id, "EMPLOYEE") if r["status"] == "FAILED"
    ]
    async with app_as_runtime_role():
        await engine.retry_execution(t.company_id, failed[0]["id"], now=NOW)
    assert (await _sweep(admin_engine, t))["status"] == "SUCCEEDED"


# ----------------------------------------------------------------------------- F5: expiry edges


async def test_a_company_with_nothing_enabled_still_expires_a_sweep_left_unfinished(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 2)
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 5)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role)
    await _set_enabled(admin_engine, t.company_id, False)
    again = await _tick(t, app_as_runtime_role)  # same day: nothing to expire yet
    assert again.outcomes == {}
    assert (await _sweep(admin_engine, t))["status"] == "PENDING"
    await _tick(t, app_as_runtime_role, now=TOMORROW)
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "PARTIAL" and sweep["failure_code"] == "expired_unfinished"
    assert sweep["finished_at"] is not None


async def test_switching_a_rule_off_closes_its_continuing_sweep_and_on_again_resumes_it(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 3)
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 7)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role)
    assert (await _sweep(admin_engine, t))["status"] == "PENDING"
    async with app_as_runtime_role():
        async with session_scope(company_id=str(t.company_id)) as session:
            await AutomationService(session).set_enabled(
                t.company_id, "TEST_PAGED", False, expected_version=1, actor_user_id=t.user_id
            )
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "PARTIAL" and sweep["failure_code"] == "rule_disabled"
    assert await _notes(admin_engine, t.company_id) == 3
    async with app_as_runtime_role():
        async with session_scope(company_id=str(t.company_id)) as session:
            await AutomationService(session).set_enabled(
                t.company_id, "TEST_PAGED", True, expected_version=2, actor_user_id=t.user_id
            )
    for _ in range(3):
        await _tick(t, app_as_runtime_role)
    assert (await _sweep(admin_engine, t))["status"] == "SUCCEEDED"
    assert await _distinct_notes(admin_engine, t.company_id) == (7, 7)
    await _assert_succeeded_means_complete(admin_engine, t.company_id)


async def test_a_sweep_that_has_nothing_left_but_finished_people_ends_succeeded_not_continuing(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    """The budget ends exactly with the last person: the only page left is empty."""
    clock = _Clock()
    monkeypatch.setattr(engine, "_time", SimpleNamespace(monotonic=clock.monotonic))
    monkeypatch.setattr(engine, "PAGE_SIZE", 4)
    monkeypatch.setattr(engine, "PAGE_MARGIN_SECONDS", 0)
    PagedFake.on_message = lambda: setattr(clock, "now", clock.now + 1)
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 4)  # one full page, then an empty one
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role, budget=4)  # four seconds, one per person
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "SUCCEEDED" and sweep["trace"]["complete"] is True
    await _assert_succeeded_means_complete(admin_engine, t.company_id)


async def test_a_day_that_ends_after_the_last_person_does_not_leave_a_false_unfinished_sweep(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    clock = _Clock()
    monkeypatch.setattr(engine, "_time", SimpleNamespace(monotonic=clock.monotonic))
    monkeypatch.setattr(engine, "PAGE_SIZE", 3)
    PagedFake.on_message = lambda: setattr(clock, "now", clock.now + 3600)  # an hour per person
    late = datetime(2026, 11, 30, 21, 30, tzinfo=UTC)  # told at 22:30, 23:30 and 00:30 tomorrow
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 3)  # one full page, then an empty one
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role, now=late, budget=10**9)
    # Midnight passes only after the last person: nothing was left, so it is finished
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "SUCCEEDED" and sweep["trace"]["complete"] is True
    assert await _distinct_notes(admin_engine, t.company_id) == (3, 3)
    await _assert_succeeded_means_complete(admin_engine, t.company_id)


async def test_a_day_that_ends_between_two_people_stops_the_run_and_tomorrow_finishes_it(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    clock = _Clock()
    monkeypatch.setattr(engine, "_time", SimpleNamespace(monotonic=clock.monotonic))
    PagedFake.on_message = lambda: setattr(clock, "now", clock.now + 3600)
    late = datetime(
        2026, 11, 30, 22, 30, tzinfo=UTC
    )  # told at 22:30 and 23:30; the third, at 00:30, is not
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 3)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role, now=late, budget=10**9)
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "PENDING" and sweep["trace"]["stopped"] == "date"
    assert await _notes(admin_engine, t.company_id) == 2
    await _tick(t, app_as_runtime_role, now=TOMORROW)
    assert await _distinct_notes(admin_engine, t.company_id) == (3, 3)
    old = (await _execs(admin_engine, t.company_id, "RULE"))[0]
    assert old["status"] == "PARTIAL" and old["failure_code"] == "expired_unfinished"


async def test_an_expired_sweep_stays_under_needs_attention_for_a_day_and_no_longer(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 2)
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 4)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role)
    assert (await _stats(app_as_runtime_role, t.company_id)).rules_needing_attention == []
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", None)
    PagedFake.subjects = PagedFake.subjects + _subjects(t.user_id, 0)
    await _tick(t, app_as_runtime_role, now=TOMORROW)  # tomorrow's own check finishes everything
    day_two = await _execs(admin_engine, t.company_id, "RULE")
    assert [r["status"] for r in day_two] == ["PARTIAL", "SUCCEEDED"]
    attention = (await _stats(app_as_runtime_role, t.company_id)).rules_needing_attention
    assert attention == ["TEST_PAGED"]  # the latest check is fine, but yesterday's ran out of day
    async with admin_engine.begin() as conn:  # two days on, the marker is history, not a to-do
        await conn.execute(
            text(
                "UPDATE automation_execution SET updated_at = now() - interval '2 days' "
                "WHERE company_id = :c AND failure_code = 'expired_unfinished'"
            ),
            {"c": t.company_id},
        )
    assert (await _stats(app_as_runtime_role, t.company_id)).rules_needing_attention == []


async def test_a_continuing_sweep_is_never_succeeded_while_subjects_remain(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "PAGE_SIZE", 3)
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 2)
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 9)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    for _ in range(6):
        await _tick(t, app_as_runtime_role)
        sweep = await _sweep(admin_engine, t)
        told = await _notes(admin_engine, t.company_id)
        if sweep["status"] == "SUCCEEDED":
            assert told == 9 and sweep["trace"]["discovered"] == 9
        else:
            assert sweep["status"] == "PENDING" and told < 9 and sweep["trace"]["complete"] is False
        await _assert_succeeded_means_complete(admin_engine, t.company_id)
    assert date(2026, 11, 30) == (await _sweep(admin_engine, t))["business_date"]


# ------------------------------------------------------- F6: whole-day totals in History


async def _history(app: Any, company_id: UUID) -> list[Any]:
    from hrms.shared.pagination import PageParams

    async with app():
        async with session_scope(company_id=str(company_id)) as session:
            rows, _total = await AutomationService(session).list_executions(
                company_id, PageParams(page=1, per_page=50), kind="sweep"
            )
    return rows


async def test_history_totals_are_the_whole_days_people_not_the_last_runs_figures(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "PAGE_SIZE", 3)
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 4)
    t: Tenant = await made()
    other: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 10)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _make_rule(admin_engine, other.company_id, "TEST_PAGED", enabled=False)
    expected_running = [4, 8, 10]
    for finished in expected_running:
        await _tick(t, app_as_runtime_role)
        (row,) = await _history(app_as_runtime_role, t.company_id)
        assert row.totals is not None and row.totals.finished == finished
        assert row.totals.succeeded == finished and row.totals.failed == 0
    (row,) = await _history(app_as_runtime_role, t.company_id)
    assert row.status == "SUCCEEDED" and row.trace["discovered"] == 10
    # The last pass delivered only 2 people; the day's figure is 10, and that is what is reported
    assert row.trace.get("succeeded") == 2 and row.totals is not None and row.totals.succeeded == 10
    assert await _history(app_as_runtime_role, other.company_id) == []  # nothing crosses tenants
    await _assert_succeeded_means_complete(admin_engine, t.company_id)


async def test_history_totals_count_failed_and_dead_people_separately(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 4)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    first = str(sorted(PagedFake.subjects, key=lambda s: str(s.subject_id))[0].subject_id)
    _count_notify(monkeypatch, fail_for=lambda key: first in key)  # one person always fails
    await _tick(t, app_as_runtime_role)
    (row,) = await _history(app_as_runtime_role, t.company_id)
    assert row.status == "PARTIAL"
    assert (row.totals.succeeded, row.totals.failed, row.totals.dead) == (3, 1, 0)
    for _ in range(2):
        await _tick(t, app_as_runtime_role)
    (row,) = await _history(app_as_runtime_role, t.company_id)
    assert (row.totals.succeeded, row.totals.failed, row.totals.dead) == (3, 0, 1)
    assert row.totals.finished == 4  # three told and one that gave up are finished; none pending


# ------------------------------------------------- F5: a company the scheduler no longer runs


async def _suspend(admin: AsyncEngine, company_id: UUID) -> None:
    async with admin.begin() as conn:
        await conn.execute(
            text("UPDATE company SET status = 'SUSPENDED' WHERE id = :c"), {"c": company_id}
        )


async def test_a_suspended_companys_unfinished_sweep_does_not_read_in_progress_for_ever(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    """F-3: a suspended company is not scheduled, so housekeeping ends continuing sweeps
    immediately — without waiting for a local-day calculation that will never be made."""
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 2)
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 5)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role)
    assert (await _sweep(admin_engine, t))["status"] == "PENDING"
    await _suspend(admin_engine, t.company_id)  # the scheduler no longer runs it
    async with app_as_runtime_role():
        assert await engine.expire_stale_sweeps(t.company_id, now=NOW) == 1
        assert await engine.expire_stale_sweeps(t.company_id, now=NOW) == 0  # once only
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "PARTIAL" and sweep["failure_code"] == "expired_unfinished"
    assert await _notes(admin_engine, t.company_id) == 2  # nothing more was sent on the way


async def test_daily_housekeeping_expires_and_then_purges_whatever_the_company_status(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 1)
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 3)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role)
    await _suspend(admin_engine, t.company_id)
    async with admin_engine.begin() as conn:  # a year-old history row, to be purged
        await conn.execute(
            text(
                "INSERT INTO automation_execution (company_id, rule_id, idempotency_key, "
                "subject_type, business_date, status, created_at) SELECT :c, id, 'old-key', "
                "'EMPLOYEE', DATE '2025-01-01', 'SUCCEEDED', now() - interval '400 days' "
                "FROM automation_rule WHERE company_id = :c"
            ),
            {"c": t.company_id},
        )
    async with app_as_runtime_role():
        purged = await engine.housekeep_company(t.company_id, now=TOMORROW)
    assert purged == 1
    assert (await _sweep(admin_engine, t))["status"] == "PARTIAL"


async def test_housekeeping_without_a_usable_time_zone_ends_continuing_sweeps(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    """F-3: blank timezone means no local day can be decided, so continuing sweeps end now
    (same terminal reason as day-boundary expiry) instead of sitting as stalled forever."""
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 1)
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 3)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE company SET timezone = '' WHERE id = :c"), {"c": t.company_id}
        )
    async with app_as_runtime_role():
        assert await engine.expire_stale_sweeps(t.company_id, now=NOW) == 1
        assert await engine.expire_stale_sweeps(t.company_id, now=NOW) == 0
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "PARTIAL" and sweep["failure_code"] == "expired_unfinished"


async def test_housekeeping_with_an_invalid_time_zone_ends_continuing_sweeps(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    """F-3: an unresolvable IANA zone is the same as blank — expire, do not guess UTC."""
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 1)
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 3)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE company SET timezone = 'Not/A_Zone' WHERE id = :c"), {"c": t.company_id}
        )
    async with app_as_runtime_role():
        assert await engine.expire_stale_sweeps(t.company_id, now=NOW) == 1
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "PARTIAL" and sweep["failure_code"] == "expired_unfinished"


async def test_housekeeping_lists_every_company_while_the_scheduler_lists_only_active_ones(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    from hrms.modules.automation import tasks

    active: Tenant = await made()
    suspended: Tenant = await made()
    await _suspend(admin_engine, suspended.company_id)
    async with app_as_runtime_role():
        scheduled = set(await tasks._list_active_company_ids())
        housekeeping = set(await tasks._list_all_company_ids())
    assert active.company_id in scheduled and suspended.company_id not in scheduled
    assert {active.company_id, suspended.company_id} <= housekeeping


async def test_a_sweep_of_a_company_with_tenant_data_is_expired_only_inside_its_own_tenant(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 1)
    a, b = await made(), await made()
    PagedFake.subjects = _subjects(a.user_id, 3)
    for t in (a, b):
        await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
        await _tick(t, app_as_runtime_role)
    async with app_as_runtime_role():
        await engine.expire_stale_sweeps(a.company_id, now=TOMORROW)
    assert (await _sweep(admin_engine, a))["status"] == "PARTIAL"
    assert (await _sweep(admin_engine, b))["status"] == "PENDING"  # the other company is untouched
