# ruff: noqa: F811 - `made` and the autouse registration are fixtures imported by name
"""Phase 1.2 Gate 1 remediation (F4): a preview and a manual retry cannot run unbounded.

Both read a template's pages inside an HTTP request. They are bounded by pages, by time, and by a
per-statement timeout. A preview that stops early says so (`exact = False`: its total is "at
least"), and a retry whose lookup cannot finish refuses and changes nothing; neither ever reports
"ran out of room" as "nothing found" or as a total.
"""

from datetime import date
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from tests.integration.modules.automation.test_batching import (
    PagedFake,
    _Clock,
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
from hrms.core.errors.base import ConflictError
from hrms.modules.automation import engine
from hrms.modules.automation.service import AutomationService
from hrms.modules.automation.templates import SubjectPage, TemplateParams

pytestmark = pytest.mark.asyncio


async def _preview(t: Tenant, app: Any) -> engine.DryRunResult:
    async with app():
        return await engine.dry_run(t.company_id, "TEST_PAGED", {"local_time": "09:00"}, now=NOW)


# ---------------------------------------------------------------------------------------- dry run


async def test_a_preview_that_reads_everyone_is_exact(
    made: Any, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "PAGE_SIZE", 3)
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 10)
    result = await _preview(t, app_as_runtime_role)
    assert (result.total, result.exact, result.stopped_because) == (10, True, None)
    assert result.pages == 4 and result.truncated is False


async def test_a_preview_that_stops_at_its_page_limit_says_its_total_is_at_least(
    made: Any, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "PAGE_SIZE", 3)
    monkeypatch.setattr(engine, "DRY_RUN_MAX_PAGES", 2)
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 10)
    result = await _preview(t, app_as_runtime_role)
    assert result.exact is False and result.stopped_because == "pages"
    assert result.total == 6 and result.pages == 2  # what was read: a lower bound, not 10


async def test_a_preview_that_runs_out_of_time_says_so(
    made: Any, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    clock = _Clock()
    monkeypatch.setattr(engine, "_time", SimpleNamespace(monotonic=clock.monotonic))
    monkeypatch.setattr(engine, "PAGE_SIZE", 2)
    monkeypatch.setattr(engine, "DRY_RUN_MAX_SECONDS", 8.0)
    PagedFake.on_page = lambda _cursor: setattr(clock, "now", clock.now + 5)  # a slow page
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 10)
    result = await _preview(t, app_as_runtime_role)
    assert result.exact is False and result.stopped_because == "time" and result.pages == 2


async def test_a_statement_that_hangs_is_cut_off_and_reported_not_raised(
    made: Any, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    class Slow(PagedFake):
        async def find_subject_page(
            self,
            session: AsyncSession,
            company_id: UUID,
            params: TemplateParams,
            business_date: date,
            cursor: str | None,
            limit: int,
        ) -> SubjectPage:
            await session.execute(text("SELECT pg_sleep(5)"))
            return SubjectPage([], None)

    from hrms.modules.automation import templates

    monkeypatch.setitem(templates.TEMPLATES, "TEST_PAGED", Slow())
    monkeypatch.setattr(engine, "SCAN_STATEMENT_TIMEOUT_MS", 150)
    t: Tenant = await made()
    result = await _preview(t, app_as_runtime_role)
    assert result.exact is False and result.stopped_because == "timeout" and result.total == 0


async def test_the_api_carries_the_partial_flags_through(
    made: Any, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    monkeypatch.setattr(engine, "PAGE_SIZE", 3)
    monkeypatch.setattr(engine, "DRY_RUN_MAX_PAGES", 1)
    t: Tenant = await made()
    PagedFake.subjects = _subjects(t.user_id, 10)
    async with app_as_runtime_role():
        async with session_scope(company_id=str(t.company_id)) as session:
            read = await AutomationService(session).dry_run(t.company_id, "TEST_PAGED", None)
    assert read.total == 3 and read.total_exact is False
    assert read.stopped_because == "pages" and read.pages_scanned == 1


# ---------------------------------------------------------------------------------------- retry


async def _dead_last_person(
    t: Tenant, admin: AsyncEngine, app: Any, monkeypatch: Any
) -> tuple[UUID, str]:
    """A rule whose last person (by id, so on the last page) fails three times and goes DEAD."""
    PagedFake.subjects = _subjects(t.user_id, 7)
    await _make_rule(admin, t.company_id, "TEST_PAGED")
    last = str(sorted(PagedFake.subjects, key=lambda s: str(s.subject_id))[-1].subject_id)
    failing = {"on": True}
    _count_notify(monkeypatch, fail_for=lambda key: failing["on"] and last in key)
    for _ in range(3):
        await _tick(t, app)
    dead = [r for r in await _execs(admin, t.company_id, "EMPLOYEE") if r["status"] == "DEAD"]
    assert len(dead) == 1
    failing["on"] = False
    return dead[0]["id"], last


async def test_a_retry_whose_lookup_cannot_finish_refuses_and_changes_nothing(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    t: Tenant = await made()
    execution, _last = await _dead_last_person(t, admin_engine, app_as_runtime_role, monkeypatch)
    before = [
        r for r in await _execs(admin_engine, t.company_id, "EMPLOYEE") if r["id"] == execution
    ]
    monkeypatch.setattr(engine, "PAGE_SIZE", 2)  # the person is on page 4 of 4
    monkeypatch.setattr(engine, "RETRY_MAX_PAGES", 2)
    async with app_as_runtime_role():
        with pytest.raises(engine.NotRetryableError) as refused:
            await engine.retry_execution(t.company_id, execution, now=NOW)
    assert refused.value.reason == "lookup_incomplete"
    after = [
        r for r in await _execs(admin_engine, t.company_id, "EMPLOYEE") if r["id"] == execution
    ]
    assert (after[0]["status"], after[0]["attempt"]) == (before[0]["status"], before[0]["attempt"])
    assert after[0]["status"] == "DEAD" and after[0]["attempt"] == 3  # not resurrected, not skipped
    async with app_as_runtime_role():  # the same retry succeeds once the lookup has room
        monkeypatch.setattr(engine, "RETRY_MAX_PAGES", 10)
        assert await engine.retry_execution(t.company_id, execution, now=NOW) == "succeeded"


async def test_the_api_reports_an_incomplete_lookup_as_its_own_conflict_code(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    t: Tenant = await made()
    execution, _last = await _dead_last_person(t, admin_engine, app_as_runtime_role, monkeypatch)
    monkeypatch.setattr(engine, "PAGE_SIZE", 2)
    monkeypatch.setattr(engine, "RETRY_MAX_PAGES", 1)
    async with app_as_runtime_role():
        async with session_scope(company_id=str(t.company_id)) as session:
            with pytest.raises(ConflictError) as err:
                await AutomationService(session).retry(
                    t.company_id, execution, actor_user_id=t.user_id
                )
    assert err.value.code == "NOT_RETRYABLE_LOOKUP_INCOMPLETE"


async def test_a_person_who_no_longer_qualifies_is_skipped_only_after_a_complete_lookup(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: Any
) -> None:
    t: Tenant = await made()
    execution, last = await _dead_last_person(t, admin_engine, app_as_runtime_role, monkeypatch)
    PagedFake.subjects = [s for s in PagedFake.subjects if str(s.subject_id) != last]
    async with app_as_runtime_role():
        assert await engine.retry_execution(t.company_id, execution, now=NOW) == "skipped"
    row = [r for r in await _execs(admin_engine, t.company_id, "EMPLOYEE") if r["id"] == execution]
    assert row[0]["status"] == "SKIPPED" and row[0]["skip_reason"] == "no_longer_applicable"
    assert await _notes(admin_engine, t.company_id) == 6
    assert (await _sweep(admin_engine, t))["status"] in ("PARTIAL", "SUCCEEDED")
