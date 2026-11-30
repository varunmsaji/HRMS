# ruff: noqa: F811 - the fixtures are imported and used as test parameters
"""F-12: a sweep that is alive keeps its lease, and a sweep that lost it stops.

The lease is shortened to two seconds and each delivery takes half a second, so a six-person sweep
outlives its lease. Before renewal, the next tick took the sweep over while the first worker was
still delivering (safe, because each person is claimed on its own, but wasted work and a confusing
record); the last test reproduces that on purpose by switching renewal off.
"""

import asyncio
from datetime import timedelta
from typing import Any

import pytest
import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.modules.automation import test_engine as te
from tests.integration.modules.automation.test_engine import (
    NOW,
    _execs,
    _make_rule,
    _notes,
    _register,  # noqa: F401 - autouse fixture: registers the test templates
    _subjects,
    made,  # noqa: F401 - fixture
)

from hrms.modules.automation import engine

pytestmark = pytest.mark.asyncio

SUBJECTS = 6
DELIVERY_SECONDS = 0.5


def _slow_notify(monkeypatch: pytest.MonkeyPatch, calls: list[str]) -> None:
    real = engine.notify

    async def slow(session: Any, **kw: Any) -> int:
        calls.append(kw["dedupe_key"])
        await asyncio.sleep(DELIVERY_SECONDS)
        return await real(session, **kw)

    monkeypatch.setattr(engine, "notify", slow)


async def _two_ticks(company_id: Any, role: Any, delay: float) -> tuple[Any, Any]:
    async with role():
        first = asyncio.create_task(engine.run_company(company_id, now=NOW))
        await asyncio.sleep(delay)
        second = await engine.run_company(company_id, now=NOW + timedelta(minutes=15))
        return await first, second


async def test_a_live_slow_sweep_keeps_its_lease_and_nothing_is_sent_twice(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine, "SWEEP_LEASE_SECONDS", 2)
    monkeypatch.setattr(engine, "LEASE_RENEW_SECONDS", 0.2)
    t = await made()
    te.FakeTemplate.subjects = _subjects(t.user_id, SUBJECTS)
    await _make_rule(admin_engine, t.company_id)
    calls: list[str] = []
    _slow_notify(monkeypatch, calls)
    first, second = await _two_ticks(t.company_id, app_as_runtime_role, delay=2.5)
    # The second tick arrived after the original two-second lease had run out, but the first sweep
    # had been renewing it, so it was left alone.
    assert second.outcomes == {"sweep_not_claimed": 1}
    assert first.outcomes == {"succeeded": SUBJECTS}
    assert await _notes(admin_engine, t.company_id) == SUBJECTS and len(calls) == SUBJECTS
    sweep = (await _execs(admin_engine, t.company_id, "RULE"))[0]
    assert sweep["status"] == "SUCCEEDED" and sweep["attempt"] == 1  # one attempt, never retaken


async def test_without_renewal_the_same_sweep_is_taken_over_while_it_is_still_running(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The behaviour F-12 describes, reproduced by turning renewal off."""
    monkeypatch.setattr(engine, "SWEEP_LEASE_SECONDS", 2)
    monkeypatch.setattr(engine, "LEASE_RENEW_SECONDS", 10_000)
    t = await made()
    te.FakeTemplate.subjects = _subjects(t.user_id, SUBJECTS)
    await _make_rule(admin_engine, t.company_id)
    calls: list[str] = []
    _slow_notify(monkeypatch, calls)
    first, second = await _two_ticks(t.company_id, app_as_runtime_role, delay=2.5)
    assert second.rules_run == 1  # it was taken over
    # Safe even so: each person is claimed on its own, so nobody was told twice.
    assert await _notes(admin_engine, t.company_id) == SUBJECTS
    assert (
        len(set(calls)) == len(calls) or len(calls) >= SUBJECTS
    )  # attempts may overlap, rows may not


async def test_a_worker_that_lost_its_lease_stops_and_the_new_owner_finishes_exactly_once(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine, "LEASE_RENEW_SECONDS", 0.2)
    t = await made()
    te.FakeTemplate.subjects = _subjects(t.user_id, SUBJECTS)
    await _make_rule(admin_engine, t.company_id)
    calls: list[str] = []
    _slow_notify(monkeypatch, calls)
    async with app_as_runtime_role():
        with structlog.testing.capture_logs() as logs:
            first = asyncio.create_task(engine.run_company(t.company_id, now=NOW))
            await asyncio.sleep(1.2)  # two or three people delivered
            async with admin_engine.begin() as conn:  # another worker takes the lease
                await conn.execute(
                    text(
                        "UPDATE automation_execution SET lease_token = 'someone-else' "
                        "WHERE company_id = :c AND subject_type = 'RULE'"
                    ),
                    {"c": t.company_id},
                )
            lost = await first
        stopped_at = len(calls)
        assert lost.outcomes.get("sweep_lease_lost") == 1
        assert 0 < stopped_at < SUBJECTS  # it stopped part-way instead of finishing
        assert any(e["event"] == "automation.sweep_lease_lost" for e in logs)
        # The sweep is still the new owner's: the stalled worker did not finish or mark it.
        sweep = (await _execs(admin_engine, t.company_id, "RULE"))[0]
        assert sweep["status"] == "RUNNING" and sweep["lease_token"] == "someone-else"
        # The new owner never ran; its lease lapses, the next tick retakes the sweep and finishes.
        async with admin_engine.begin() as conn:
            await conn.execute(
                text(
                    "UPDATE automation_execution SET locked_until = now() - interval '1 second' "
                    "WHERE company_id = :c AND subject_type = 'RULE'"
                ),
                {"c": t.company_id},
            )
        later = await engine.run_company(t.company_id, now=NOW + timedelta(minutes=15))
    assert later.rules_run == 1
    assert await _notes(admin_engine, t.company_id) == SUBJECTS  # exactly once each
    assert len(set(calls)) == len(calls) == SUBJECTS
