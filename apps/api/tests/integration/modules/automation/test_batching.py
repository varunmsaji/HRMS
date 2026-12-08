# ruff: noqa: F811 - `made` is a fixture imported by name, then requested as a parameter
"""Phase 1.2 Gate 1: a sweep of any size is delivered completely, in bounded runs, exactly once.

The engine reads a template's subjects page by page, delivers until a time budget (or a per-run
cap) is spent, and, if pages remain, leaves the sweep `PENDING` with `trace.phase = "continuing"`
for the next tick. These tests use a small page size and a per-run cap so continuation is
deterministic, and a stand-in clock so the time budget and the day boundary can be crossed without
waiting. Real-size runs (thousands of subjects) are in `test_batching_at_scale`, enabled with
`HRMS_AUTOMATION_SCALE_TESTS=1`. Every engine call runs as the real `hrms_app` runtime role.
"""

import asyncio
import os
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import Any, ClassVar
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from tests.integration.modules.automation.test_engine import (
    NOTE_TYPE,
    NOW,
    TODAY,
    FakeTemplate,
    Tenant,
    _count_notify,
    _execs,
    _make_rule,
    _notes,
    _subjects,
    made,  # noqa: F401 - a fixture, used by name
)

from hrms.core.db.session import session_scope
from hrms.modules.automation import engine, templates
from hrms.modules.automation.schemas import Visibility
from hrms.modules.automation.service import AutomationService
from hrms.modules.automation.templates import (
    Message,
    Subject,
    SubjectPage,
    TemplateParams,
)
from hrms.modules.notification import types as ntypes

pytestmark = pytest.mark.asyncio

LAST_ID = UUID("ffffffff-ffff-4fff-bfff-ffffffffffff")  # sorts after any generated id


class PagedFake(FakeTemplate):
    """A paged template over a list the test controls, in keyset order (by subject id), the way a
    real template pages: the cursor is the last id seen, never a position."""

    code: ClassVar[str] = "TEST_PAGED"
    paged: ClassVar[bool] = True
    on_page: ClassVar[Callable[[str | None], None] | None] = None
    on_message: ClassVar[Callable[[], None] | None] = None

    async def find_subject_page(
        self,
        session: AsyncSession,
        company_id: UUID,
        params: TemplateParams,
        business_date: date,
        cursor: str | None,
        limit: int,
    ) -> SubjectPage:
        if type(self).on_page is not None:
            type(self).on_page(cursor)
        ordered = sorted(type(self).subjects, key=lambda s: str(s.subject_id))
        chunk = [s for s in ordered if cursor is None or str(s.subject_id) > cursor][:limit]
        return SubjectPage(chunk, str(chunk[-1].subject_id) if len(chunk) == limit else None)

    def build_message(self, subject: Subject, params: TemplateParams) -> Message:
        if type(self).on_message is not None:
            type(self).on_message()
        return super().build_message(subject, params)


class PagedFakeB(PagedFake):
    code: ClassVar[str] = "TEST_PAGED_B"
    subjects: ClassVar[list[Subject]] = []


@pytest.fixture(autouse=True)
def _register_paged(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(ntypes.REGISTRY, NOTE_TYPE.code, NOTE_TYPE)
    for cls in (PagedFake, PagedFakeB):
        monkeypatch.setitem(templates.TEMPLATES, cls.code, cls())
        cls.subjects = []
        cls.on_page = None
        cls.on_message = None
    monkeypatch.setitem(templates.TEMPLATES, FakeTemplate.code, FakeTemplate())
    FakeTemplate.subjects = []
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", None)


async def _tick(
    t: Tenant, app: Any, *, now: datetime = NOW, budget: float | None = None
) -> engine.RunSummary:
    async with app():
        return await engine.run_company(t.company_id, now=now, budget_seconds=budget)


async def _sweep(admin: AsyncEngine, t: Tenant, day: date | None = None) -> Any:
    rows = [
        r
        for r in await _execs(admin, t.company_id, "RULE")
        if day is None or r["business_date"] == day
    ]
    return rows[-1]


async def _distinct_notes(admin: AsyncEngine, company_id: UUID) -> tuple[int, int]:
    async with admin.connect() as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT count(*), count(DISTINCT dedupe_key) FROM notification "
                    "WHERE company_id = :c AND type = 'AUTOMATION_TEST'"
                ),
                {"c": company_id},
            )
        ).one()
    return int(row[0]), int(row[1])


# ------------------------------------------------------------------------------------ boundaries


@pytest.mark.parametrize("n", [0, 1, 3, 4, 5, 12])
async def test_any_subject_count_is_delivered_completely_across_page_boundaries(
    n: int, made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    """Page size 4: counts either side of one page and of several pages, including empty."""
    monkeypatch.setattr(engine, "PAGE_SIZE", 4)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, n)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    summary = await _tick(t, app_as_runtime_role)
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "SUCCEEDED" and sweep["failure_code"] is None
    assert sweep["trace"]["pages"] == n // 4 + 1  # a full last page is followed by an empty one
    assert await _distinct_notes(admin_engine, t.company_id) == (n, n)
    assert summary.outcomes.get("succeeded", 0) == n


# ---------------------------------------------------------------------------------- continuation


async def test_a_large_sweep_continues_over_several_ticks_without_failing_or_repeating(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "PAGE_SIZE", 4)
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 3)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 10)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    seen = []
    for _ in range(4):
        await _tick(t, app_as_runtime_role)
        sweep = await _sweep(admin_engine, t)
        seen.append((sweep["status"], sweep["trace"].get("phase"), sweep["attempt"]))
        assert await _notes(admin_engine, t.company_id) == min(10, 3 * len(seen))
    # three bounded runs, each productive (so the attempt count never climbs), then the last page
    assert seen == [
        ("PENDING", "continuing", 1),
        ("PENDING", "continuing", 1),
        ("PENDING", "continuing", 1),
        ("SUCCEEDED", None, 1),
    ]
    assert await _distinct_notes(admin_engine, t.company_id) == (10, 10)
    sweep = await _sweep(admin_engine, t)
    assert sweep["trace"]["claims"] == 4 and sweep["trace"]["finished"] == 10
    again = await _tick(t, app_as_runtime_role)
    assert again.outcomes == {"sweep_not_claimed": 1}  # a finished sweep is never reopened


async def test_later_subjects_are_reached_however_many_are_already_done(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    """The starvation case: every tick rescans from the first page and skips finished subjects, so
    the ones past the early pages are still reached. Each rescan skips what was done before."""
    monkeypatch.setattr(engine, "PAGE_SIZE", 3)
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 2)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 9)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    skipped = []
    for _ in range(5):
        summary = await _tick(t, app_as_runtime_role)
        skipped.append(summary.outcomes.get("done", 0))
    assert skipped == [0, 2, 4, 6, 8]  # nothing finished is delivered again
    assert (await _sweep(admin_engine, t))["status"] == "SUCCEEDED"
    assert await _distinct_notes(admin_engine, t.company_id) == (9, 9)


async def test_a_healthy_continuing_sweep_is_not_a_problem_to_anyone(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 2)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 5)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role)
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "PENDING" and sweep["finished_at"] is None
    assert sweep["trace"]["phase"] == "continuing" and sweep["trace"]["stopped"] == "cap"
    async with app_as_runtime_role():
        async with session_scope(company_id=str(t.company_id)) as session:
            stats = await AutomationService(session).stats(t.company_id, visibility=Visibility.FULL)
    assert stats.rules_needing_attention == []  # in progress is not "needs attention"


# --------------------------------------------------------------------------------- budget, clock


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now


async def test_the_time_budget_stops_a_run_and_the_next_tick_finishes_the_work(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    clock = _Clock()
    monkeypatch.setattr(engine, "_time", SimpleNamespace(monotonic=clock.monotonic))
    monkeypatch.setattr(engine, "PAGE_MARGIN_SECONDS", 0)
    PagedFake.on_message = lambda: setattr(clock, "now", clock.now + 1)  # one second per person
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 12)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role, budget=5)
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "PENDING" and sweep["trace"]["stopped"] == "budget"
    assert await _notes(admin_engine, t.company_id) == 5
    await _tick(t, app_as_runtime_role, budget=5)
    await _tick(t, app_as_runtime_role, budget=5)
    assert (await _sweep(admin_engine, t))["status"] == "SUCCEEDED"
    assert await _distinct_notes(admin_engine, t.company_id) == (12, 12)


async def test_no_budget_left_claims_nothing_and_spends_no_attempt(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 3)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    summary = await _tick(t, app_as_runtime_role, budget=0)
    assert summary.outcomes == {"deferred_no_budget": 1}
    assert await _execs(admin_engine, t.company_id) == []  # not even a sweep row


async def test_rules_share_the_run_so_a_large_one_cannot_starve_another(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    clock = _Clock()
    monkeypatch.setattr(engine, "_time", SimpleNamespace(monotonic=clock.monotonic))
    monkeypatch.setattr(engine, "PAGE_MARGIN_SECONDS", 0)
    PagedFake.on_message = lambda: setattr(clock, "now", clock.now + 1)
    PagedFakeB.on_message = PagedFake.on_message
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 50)
    PagedFakeB.subjects = _subjects(t.user_id, 50)
    a = await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    b = await _make_rule(admin_engine, t.company_id, "TEST_PAGED_B")
    await _tick(t, app_as_runtime_role, budget=10)
    async with admin_engine.connect() as conn:
        per_rule = {
            rid: int(
                (
                    await conn.execute(
                        text("SELECT count(*) FROM notification WHERE dedupe_key LIKE :p"),
                        {"p": f"AUTO:{rid}:%"},
                    )
                ).scalar_one()
            )
            for rid in (a, b)
        }
    assert per_rule == {a: 5, b: 5}  # each got half of the ten seconds


async def test_a_run_that_crosses_midnight_stops_and_the_next_day_starts_clean(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    clock = _Clock()
    monkeypatch.setattr(engine, "_time", SimpleNamespace(monotonic=clock.monotonic))
    monkeypatch.setattr(engine, "PAGE_SIZE", 3)
    late = datetime(2026, 11, 30, 22, 0, tzinfo=UTC)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 9)
    PagedFake.on_page = lambda cursor: (
        setattr(clock, "now", clock.now + 3 * 3600) if cursor is not None else None
    )
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role, now=late, budget=10**9)
    first = await _sweep(admin_engine, t)
    assert first["status"] == "PENDING" and first["trace"]["stopped"] == "date"
    assert first["business_date"] == date(2026, 11, 30)
    PagedFake.on_page = None
    nxt = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
    summary = await _tick(t, app_as_runtime_role, now=nxt)
    assert summary.outcomes["sweep_expired_unfinished"] == 1
    rows = await _execs(admin_engine, t.company_id, "RULE")
    old, new = rows[0], rows[1]
    assert old["status"] == "PARTIAL" and old["failure_code"] == "expired_unfinished"
    assert new["business_date"] == date(2026, 12, 1) and new["status"] == "SUCCEEDED"
    assert await _distinct_notes(admin_engine, t.company_id) == (9, 9)  # nobody told twice


# ------------------------------------------------------------------------------- crashes, attempts


class _Crash(BaseException):
    """A worker killed mid-run. Not an `Exception`, so nothing in the engine catches it."""


def _crash_after(monkeypatch: pytest.MonkeyPatch, delivered: int) -> None:
    real = engine.deliver_subject
    count = {"n": 0}

    async def wrapper(*args: Any, **kwargs: Any) -> str:
        if count["n"] >= delivered:
            raise _Crash
        count["n"] += 1
        return await real(*args, **kwargs)

    monkeypatch.setattr(engine, "deliver_subject", wrapper)


async def _expire_lease(admin: AsyncEngine, company_id: UUID) -> None:
    async with admin.begin() as conn:
        await conn.execute(
            text(
                "UPDATE automation_execution SET locked_until = now() - interval '1 minute' "
                "WHERE company_id = :c AND status = 'RUNNING'"
            ),
            {"c": company_id},
        )


async def test_a_worker_killed_after_progress_is_not_penalised_and_work_resumes(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 8)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    real = engine.deliver_subject
    for _round in range(3):  # three crashes, each after delivering two people
        _crash_after(monkeypatch, 2)
        with pytest.raises(_Crash):
            await _tick(t, app_as_runtime_role)
        monkeypatch.setattr(engine, "deliver_subject", real)
        assert (await _sweep(admin_engine, t))["status"] == "RUNNING"
        await _expire_lease(admin_engine, t.company_id)
    # 6 delivered across three crashes; a fourth worker finishes. Productive claims never go DEAD.
    await _tick(t, app_as_runtime_role)
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "SUCCEEDED" and sweep["attempt"] == 1
    assert sweep["trace"]["claims"] == 4
    assert await _distinct_notes(admin_engine, t.company_id) == (8, 8)


async def test_repeated_crashes_with_no_progress_end_dead_and_send_nothing(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 4)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    real = engine.deliver_subject
    for _round in range(3):
        _crash_after(monkeypatch, 0)
        with pytest.raises(_Crash):
            await _tick(t, app_as_runtime_role)
        monkeypatch.setattr(engine, "deliver_subject", real)
        await _expire_lease(admin_engine, t.company_id)
    summary = await _tick(t, app_as_runtime_role)
    assert summary.outcomes == {"sweep_not_claimed": 1}
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "DEAD" and sweep["attempt"] == 3
    assert await _notes(admin_engine, t.company_id) == 0


async def test_a_sweep_that_keeps_failing_without_progress_ends_dead(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 2)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")

    def boom(_cursor: str | None) -> None:
        raise RuntimeError("discovery down")

    PagedFake.on_page = boom
    for _ in range(4):
        await _tick(t, app_as_runtime_role)
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "DEAD" and sweep["attempt"] == 3
    assert await _notes(admin_engine, t.company_id) == 0


# ------------------------------------------------------------------------------------- live data


async def test_subjects_added_or_removed_between_ticks_are_handled_exactly_once(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "PAGE_SIZE", 3)
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 3)
    t = await made()
    subjects = _subjects(t.user_id, 9)
    PagedFake.subjects = list(subjects)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    await _tick(t, app_as_runtime_role)  # the first three, in id order
    ordered = sorted(subjects, key=lambda s: str(s.subject_id))
    removed = ordered[5]  # not yet reached
    extra = Subject("EMPLOYEE", LAST_ID, TODAY.isoformat(), (t.user_id,), {})
    PagedFake.subjects = [s for s in subjects if s is not removed] + [extra]
    for _ in range(4):
        await _tick(t, app_as_runtime_role)
    assert (await _sweep(admin_engine, t))["status"] == "SUCCEEDED"
    assert await _distinct_notes(admin_engine, t.company_id) == (9, 9)  # 9 - 1 removed + 1 added
    async with admin_engine.connect() as conn:
        told = {
            str(r[0])
            for r in await conn.execute(
                text(
                    "SELECT entity_id FROM notification WHERE company_id = :c "
                    "AND type = 'AUTOMATION_TEST'"
                ),
                {"c": t.company_id},
            )
        }
    assert str(removed.subject_id) not in told and str(LAST_ID) in told


# ------------------------------------------------------------------------------- concurrency


async def test_two_workers_on_a_continuing_sweep_deliver_everyone_once(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "PAGE_SIZE", 4)
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 5)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 17)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    for _ in range(6):  # duplicate dispatch every tick
        async with app_as_runtime_role():
            await asyncio.gather(
                engine.run_company(t.company_id, now=NOW), engine.run_company(t.company_id, now=NOW)
            )
    assert (await _sweep(admin_engine, t))["status"] == "SUCCEEDED"
    assert await _distinct_notes(admin_engine, t.company_id) == (17, 17)


# ----------------------------------------------------------------- manual retry, failures, limits


async def test_a_manual_retry_never_closes_a_sweep_that_is_still_continuing(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 2)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 6)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    first = str(sorted(PagedFake.subjects, key=lambda s: str(s.subject_id))[0].subject_id)
    failing = {"on": True}
    _count_notify(monkeypatch, fail_for=lambda key: failing["on"] and first in key)
    await _tick(t, app_as_runtime_role)  # the first person fails, the second is told
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "PENDING" and await _notes(admin_engine, t.company_id) == 1
    failed = [
        r for r in await _execs(admin_engine, t.company_id, "EMPLOYEE") if r["status"] == "FAILED"
    ]
    assert len(failed) == 1
    failing["on"] = False
    async with app_as_runtime_role():
        outcome = await engine.retry_execution(t.company_id, failed[0]["id"], now=NOW)
    assert outcome == "succeeded"
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "PENDING" and sweep["trace"]["phase"] == "continuing"
    for _ in range(3):
        await _tick(t, app_as_runtime_role)
    assert (await _sweep(admin_engine, t))["status"] == "SUCCEEDED"
    assert await _distinct_notes(admin_engine, t.company_id) == (6, 6)


async def test_an_unpaged_template_over_its_limit_ends_dead_with_a_clear_reason(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "SINGLE_PAGE_LIMIT", 3)
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 4)
    await _make_rule(admin_engine, t.company_id, "TEST_FAKE")
    await _tick(t, app_as_runtime_role)
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "DEAD" and sweep["failure_code"] == "discovery_limit"
    assert await _notes(admin_engine, t.company_id) == 0
    again = await _tick(t, app_as_runtime_role)  # deterministic: not retried
    assert again.outcomes == {"sweep_not_claimed": 1}


async def test_an_unpaged_template_exactly_at_its_limit_is_delivered(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "SINGLE_PAGE_LIMIT", 3)
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 3)
    await _make_rule(admin_engine, t.company_id, "TEST_FAKE")
    await _tick(t, app_as_runtime_role)
    assert (await _sweep(admin_engine, t))["status"] == "SUCCEEDED"
    assert await _notes(admin_engine, t.company_id) == 3


async def test_a_database_failure_while_notifying_is_recorded_and_recovered_next_tick(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 4)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    broken = {"on": True}
    real = engine.notify

    async def flaky(session: AsyncSession, **kw: Any) -> int:
        if broken["on"]:
            raise RuntimeError("database went away")
        return await real(session, **kw)

    monkeypatch.setattr(engine, "notify", flaky)
    await _tick(t, app_as_runtime_role)
    assert (await _sweep(admin_engine, t))["status"] == "PARTIAL"
    assert await _notes(admin_engine, t.company_id) == 0
    broken["on"] = False
    await _tick(t, app_as_runtime_role)
    assert (await _sweep(admin_engine, t))["status"] == "SUCCEEDED"
    assert await _distinct_notes(admin_engine, t.company_id) == (4, 4)


async def test_another_company_is_untouched_by_a_continuing_sweep(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 2)
    a, b = await made(), await made()
    PagedFake.subjects = _subjects(a.user_id, 5)
    await _make_rule(admin_engine, a.company_id, "TEST_PAGED")
    await _make_rule(admin_engine, b.company_id, "TEST_PAGED", enabled=False)
    for _ in range(3):
        await _tick(a, app_as_runtime_role)
        await _tick(b, app_as_runtime_role)
    assert await _distinct_notes(admin_engine, a.company_id) == (5, 5)
    assert await _execs(admin_engine, b.company_id) == []
    assert await _notes(admin_engine, b.company_id) == 0


# --------------------------------------------------------------------------- real-size runs


@pytest.mark.skipif(
    os.environ.get("HRMS_AUTOMATION_SCALE_TESTS") != "1",
    reason="real-size runs take minutes: set HRMS_AUTOMATION_SCALE_TESTS=1",
)
@pytest.mark.parametrize(
    "n",
    [int(x) for x in os.environ.get("HRMS_AUTOMATION_SCALE_N", "2000,2001,5000").split(",")],
)
async def test_batching_at_scale(
    n: int, made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """Default page size and no cap: one long run. Counts either side of the old 2000 limit."""
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, n)
    await _make_rule(admin_engine, t.company_id, "TEST_PAGED")
    started = datetime.now(UTC)
    await _tick(t, app_as_runtime_role, budget=10**6)
    seconds = (datetime.now(UTC) - started).total_seconds()
    sweep = await _sweep(admin_engine, t)
    assert sweep["status"] == "SUCCEEDED" and sweep["trace"]["finished"] == n
    assert await _distinct_notes(admin_engine, t.company_id) == (n, n)
    print(f"SCALE n={n} seconds={seconds:.1f} per_second={n / seconds:.1f}")  # noqa: T201


@pytest.mark.skipif(
    os.environ.get("HRMS_AUTOMATION_SCALE_TESTS") != "1",
    reason="real-size runs take minutes: set HRMS_AUTOMATION_SCALE_TESTS=1",
)
async def test_a_thousand_pending_approvals_with_several_reviewers_lose_no_reminder(
    client: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """1,000 requests x 3 reviewers = 3,000 subjects: above the old 2000 cap, which would have
    sent nothing. Every reviewer is reminded of every request, exactly once."""
    from tests.integration.modules.automation import support as s

    from hrms.modules.notification.approvals import REGULARIZATION_FLOW

    w = await s.make_world(client, admin_engine)
    try:
        for _ in range(2):
            await s.scoped_user(w, [REGULARIZATION_FLOW.approve_permission], "COMPANY")
        async with admin_engine.begin() as conn:
            await conn.execute(text("SET LOCAL session_replication_role = replica"))
            await conn.execute(
                text(
                    "INSERT INTO attendance_regularization_request (id, company_id, employee_id, "
                    "attendance_date, request_type, approval_chain, "
                    "regularization_policy_version_id, submitted_at, status, approval_stage, "
                    "updated_at) SELECT gen_random_uuid(), :c, gen_random_uuid(), "
                    "DATE '2026-01-01' + (g % 300), 'MISSING_PUNCH', 'MANAGER', "
                    "gen_random_uuid(), CAST(:sub AS timestamptz) + (g * interval '1 second'), "
                    "'SUBMITTED', 'HR', "
                    "now() FROM generate_series(1, 1000) g"
                ),
                {"c": w.company_id, "sub": s.NOW - timedelta(days=5)},
            )
        await s.add_rule(
            admin_engine,
            w,
            "PENDING_APPROVAL",
            {"local_time": "00:00", "include_leave": False, "include_overtime": False},
        )
        async with app_as_runtime_role():
            await engine.run_company(w.company_id, now=s.NOW, budget_seconds=10**6)
        rows = await s.notes(admin_engine, w.company_id, "AUTOMATION_APPROVAL_PENDING")
        per_user: dict[UUID, int] = {}
        for r in rows:
            per_user[r.recipient_user_id] = per_user.get(r.recipient_user_id, 0) + 1
        assert sorted(per_user.values()) == [1000, 1000, 1000]
        async with app_as_runtime_role():
            again = await engine.run_company(w.company_id, now=s.NOW, budget_seconds=10**6)
        assert again.outcomes == {"sweep_not_claimed": 1}
        assert len(await s.notes(admin_engine, w.company_id, "AUTOMATION_APPROVAL_PENDING")) == 3000
    finally:
        await s.teardown(admin_engine, [w])
