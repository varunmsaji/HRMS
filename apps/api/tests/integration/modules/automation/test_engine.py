"""G2: the Automation Centre engine, run as the real `hrms_app` runtime role.

A fake template stands in for the real ones (they arrive in G3), so these tests are about the
engine's guarantees only: tenant context, idempotency, two concurrent schedulers, retries that
never repeat finished work, a dry run that cannot write, and retention. Setup and assertions use
the admin role; every engine call runs inside `app_as_runtime_role()`.
"""

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any, ClassVar
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from tests.integration.modules.attendance.test_attendance_day import _register_tenant
from tests.integration.modules.organisation.test_registration_flow import _cleanup

from hrms.modules.automation import engine, templates
from hrms.modules.automation.templates import (
    AutomationTemplate,
    Message,
    Subject,
    TemplateParams,
)
from hrms.modules.notification import types as ntypes

pytestmark = pytest.mark.asyncio

NOTE_TYPE = ntypes.NotificationType("AUTOMATION_TEST", "SYSTEM")
NOW = datetime(2026, 11, 30, 10, 0, tzinfo=UTC)  # company zone is set to UTC: 10:00, after 09:00
EARLY = datetime(2026, 11, 30, 8, 0, tzinfo=UTC)
TODAY = date(2026, 11, 30)


class FakeTemplate(AutomationTemplate):
    code: ClassVar[str] = "TEST_FAKE"
    version: ClassVar[int] = 1
    title: ClassVar[str] = "Fake"
    description: ClassVar[str] = "Test double"
    notification_type: ClassVar[ntypes.NotificationType] = NOTE_TYPE
    subjects: ClassVar[list[Subject]] = []

    async def find_subjects(
        self, session: AsyncSession, company_id: UUID, params: TemplateParams, business_date: date
    ) -> list[Subject]:
        return list(type(self).subjects)

    def build_message(self, subject: Subject, params: TemplateParams) -> Message:
        return Message(
            title="Heads up",
            body=f"About {subject.subject_id}",
            action_url="/app/automation",
            entity_type="TEST",
            entity_id=subject.subject_id,
        )


class OtherTemplate(FakeTemplate):
    code: ClassVar[str] = "TEST_OTHER"
    subjects: ClassVar[list[Subject]] = []


class WritingTemplate(FakeTemplate):
    """A misbehaving template that tries to write while discovering its subjects."""

    code: ClassVar[str] = "TEST_WRITER"

    async def find_subjects(
        self, session: AsyncSession, company_id: UUID, params: TemplateParams, business_date: date
    ) -> list[Subject]:
        await session.execute(
            text(
                "INSERT INTO notification (id, company_id, recipient_user_id, type, category, "
                "title, body) SELECT gen_random_uuid(), :cid, user_id, 'AUTOMATION_TEST', "
                "'SYSTEM', 'x', 'y' FROM user_company WHERE company_id = :cid LIMIT 1"
            ),
            {"cid": company_id},
        )
        return []


@dataclass
class Tenant:
    company_id: UUID
    user_id: UUID
    rule_id: UUID


def _subjects(user_id: UUID, n: int = 2) -> list[Subject]:
    return [Subject("EMPLOYEE", uuid4(), TODAY.isoformat(), (user_id,), {}) for _ in range(n)]


async def _make_rule(
    admin: AsyncEngine,
    company_id: UUID,
    code: str = "TEST_FAKE",
    *,
    enabled: bool = True,
    params: dict[str, Any] | None = None,
) -> UUID:
    rule_id = uuid4()
    async with admin.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO automation_rule (id, company_id, template_code, enabled, params) "
                "VALUES (:id, :cid, :code, :en, CAST(:p AS jsonb))"
            ),
            {
                "id": rule_id,
                "cid": company_id,
                "code": code,
                "en": enabled,
                "p": json.dumps(params if params is not None else {"local_time": "09:00"}),
            },
        )
    return rule_id


@pytest.fixture(autouse=True)
def _register(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(ntypes.REGISTRY, NOTE_TYPE.code, NOTE_TYPE)
    for cls in (FakeTemplate, OtherTemplate, WritingTemplate):
        monkeypatch.setitem(templates.TEMPLATES, cls.code, cls())
    FakeTemplate.subjects = []
    OtherTemplate.subjects = []


@pytest.fixture
async def made(client: AsyncClient, admin_engine: AsyncEngine) -> AsyncIterator[list[Tenant]]:
    tenants: list[Tenant] = []
    created: list[tuple[UUID, UUID | None]] = []

    async def make() -> Tenant:
        _, company_id, user_id = await _register_tenant(client)
        assert user_id is not None
        created.append((company_id, user_id))
        async with admin_engine.begin() as conn:
            await conn.execute(
                text("UPDATE company SET timezone = 'UTC' WHERE id = :c"), {"c": company_id}
            )
        tenants.append(Tenant(company_id, user_id, uuid4()))
        return tenants[-1]

    make.tenants = tenants  # type: ignore[attr-defined]
    try:
        yield make  # type: ignore[misc]
    finally:
        async with admin_engine.begin() as conn:
            ids = [c for c, _ in created]
            for table in (
                "automation_action_execution",
                "automation_execution",
                "automation_rule",
            ):
                await conn.execute(
                    text(f"DELETE FROM {table} WHERE company_id = ANY(:i)"),  # noqa: S608
                    {"i": ids},
                )
        for company_id, user_id in created:
            await _cleanup(company_id=company_id, user_id=user_id)


async def _one(admin: AsyncEngine, sql: str, **p: Any) -> Any:
    async with admin.connect() as conn:
        return (await conn.execute(text(sql), p)).scalar_one()


async def _notes(admin: AsyncEngine, company_id: UUID) -> int:
    return int(
        await _one(
            admin,
            "SELECT count(*) FROM notification WHERE company_id = :c AND type = 'AUTOMATION_TEST'",
            c=company_id,
        )
    )


async def _execs(admin: AsyncEngine, company_id: UUID, kind: str | None = None) -> list[Any]:
    sql = (
        "SELECT * FROM automation_execution WHERE company_id = :c "
        + ("AND subject_type = :k " if kind else "")
        + "ORDER BY created_at"
    )
    async with admin.connect() as conn:
        return list((await conn.execute(text(sql), {"c": company_id, "k": kind})).mappings())


def _count_notify(monkeypatch: pytest.MonkeyPatch, fail_for: Callable[[str], bool] | None = None):
    """Wraps `engine.notify`, recording each call. `fail_for(dedupe_key)` True makes the call do
    nothing, like `notify` swallowing a failure."""
    real = engine.notify
    calls: list[str] = []

    async def wrapper(session: AsyncSession, **kw: Any) -> int:
        calls.append(kw["dedupe_key"])
        if fail_for is not None and fail_for(kw["dedupe_key"]):
            return 0
        return await real(session, **kw)

    monkeypatch.setattr(engine, "notify", wrapper)
    return calls


# ------------------------------------------------------------------------------------- the basics


async def test_a_tick_notifies_once_and_a_second_tick_repeats_nothing(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id)
    await _make_rule(admin_engine, t.company_id)
    async with app_as_runtime_role():
        first = await engine.run_company(t.company_id, now=NOW)
        second = await engine.run_company(t.company_id, now=NOW)
    assert first.outcomes == {"succeeded": 2}
    assert second.skipped is None and second.outcomes == {"sweep_not_claimed": 1}
    assert await _notes(admin_engine, t.company_id) == 2
    sweep = (await _execs(admin_engine, t.company_id, "RULE"))[0]
    assert sweep["status"] == "SUCCEEDED" and sweep["attempt"] == 1
    assert sweep["trace"]["subjects"] == 2 and sweep["trace"]["succeeded"] == 2
    subjects = await _execs(admin_engine, t.company_id, "EMPLOYEE")
    assert [s["status"] for s in subjects] == ["SUCCEEDED", "SUCCEEDED"]
    actions = await _one(
        admin_engine,
        "SELECT count(*) FROM automation_action_execution WHERE company_id = :c "
        "AND status = 'SUCCEEDED' AND action_code = 'notify_in_app' "
        "AND notification_id IS NOT NULL",
        c=t.company_id,
    )
    assert actions == 2


async def test_nothing_runs_before_the_company_local_time(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id)
    await _make_rule(admin_engine, t.company_id)
    async with app_as_runtime_role():
        summary = await engine.run_company(t.company_id, now=EARLY)
    assert summary.outcomes == {"not_due": 1}
    assert await _execs(admin_engine, t.company_id) == []
    assert await _notes(admin_engine, t.company_id) == 0


async def test_company_local_time_uses_the_company_zone_not_utc(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE company SET timezone = 'Asia/Kolkata' WHERE id = :c"), {"c": t.company_id}
        )
    FakeTemplate.subjects = _subjects(t.user_id, 1)
    await _make_rule(admin_engine, t.company_id, params={"local_time": "15:00"})
    async with app_as_runtime_role():
        # 09:30 UTC is 15:00 in Kolkata: due. 09:00 UTC is 14:30 there: not due.
        early = await engine.run_company(t.company_id, now=datetime(2026, 11, 30, 9, 0, tzinfo=UTC))
        due = await engine.run_company(t.company_id, now=datetime(2026, 11, 30, 9, 30, tzinfo=UTC))
    assert early.outcomes == {"not_due": 1}
    assert due.outcomes == {"succeeded": 1}


async def _break_timezone(admin: AsyncEngine, company_id: UUID, zone: str = "Not/AZone") -> None:
    async with admin.begin() as conn:
        await conn.execute(
            text("UPDATE company SET timezone = :z WHERE id = :c"), {"z": zone, "c": company_id}
        )


async def test_an_unusable_company_timezone_skips_instead_of_using_utc(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    await _break_timezone(admin_engine, t.company_id)
    FakeTemplate.subjects = _subjects(t.user_id)
    rule_id = await _make_rule(admin_engine, t.company_id)
    async with app_as_runtime_role():
        summary = await engine.run_company(t.company_id, now=NOW)
    assert summary.skipped == "no_valid_company_timezone"
    assert summary.outcomes == {"timezone_skip_recorded": 1}
    assert await _notes(admin_engine, t.company_id) == 0
    # Visible, and never a success: one SKIPPED marker on the rule, no per-person rows.
    rows = await _execs(admin_engine, t.company_id)
    assert len(rows) == 1
    assert rows[0]["rule_id"] == rule_id and rows[0]["subject_type"] == "RULE"
    assert rows[0]["status"] == "SKIPPED" and rows[0]["skip_reason"] == "no_valid_company_timezone"
    assert rows[0]["attempt"] == 0 and rows[0]["failure_code"] is None


async def test_a_blank_timezone_is_treated_like_an_invalid_one(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """`company.timezone` is NOT NULL, so "missing" means blank."""
    t = await made()
    await _break_timezone(admin_engine, t.company_id, "")
    await _make_rule(admin_engine, t.company_id)
    async with app_as_runtime_role():
        summary = await engine.run_company(t.company_id, now=NOW)
    assert summary.skipped == "no_valid_company_timezone"
    assert [r["status"] for r in await _execs(admin_engine, t.company_id)] == ["SKIPPED"]


async def test_the_timezone_warning_is_recorded_once_per_rule_per_day(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    await _break_timezone(admin_engine, t.company_id)
    await _make_rule(admin_engine, t.company_id, "TEST_FAKE")
    await _make_rule(admin_engine, t.company_id, "TEST_OTHER")
    async with app_as_runtime_role():
        first = await engine.run_company(t.company_id, now=NOW)
        # Every 15-minute tick for the rest of the day finds the same problem.
        again = [
            await engine.run_company(t.company_id, now=NOW + timedelta(minutes=15 * i))
            for i in range(1, 8)
        ]
        tomorrow = await engine.run_company(t.company_id, now=NOW + timedelta(days=1))
    assert first.outcomes == {"timezone_skip_recorded": 2}  # one per rule
    assert all(s.outcomes == {} and s.skipped for s in again)  # no storm
    assert tomorrow.outcomes == {"timezone_skip_recorded": 2}
    assert len(await _execs(admin_engine, t.company_id)) == 4  # 2 rules x 2 days


async def test_fixing_the_timezone_lets_the_rule_run_normally_that_same_day(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """The marker uses its own key kind, so it can never occupy the real sweep's key, and the
    rule's business date is still the company-local date."""
    t = await made()
    await _break_timezone(admin_engine, t.company_id)
    FakeTemplate.subjects = _subjects(t.user_id, 1)
    await _make_rule(admin_engine, t.company_id)
    async with app_as_runtime_role():
        await engine.run_company(t.company_id, now=NOW)
        await _break_timezone(admin_engine, t.company_id, "UTC")
        fixed = await engine.run_company(t.company_id, now=NOW + timedelta(minutes=15))
    assert fixed.outcomes == {"succeeded": 1}
    assert await _notes(admin_engine, t.company_id) == 1
    sweeps = await _execs(admin_engine, t.company_id, "RULE")
    assert sorted(r["status"] for r in sweeps) == ["SKIPPED", "SUCCEEDED"]
    real = next(r for r in sweeps if r["status"] == "SUCCEEDED")
    assert real["business_date"] == TODAY


async def test_the_timezone_skip_of_one_company_does_not_stop_another(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    broken, healthy = await made(), await made()
    await _break_timezone(admin_engine, broken.company_id)
    FakeTemplate.subjects = _subjects(healthy.user_id, 1)
    await _make_rule(admin_engine, broken.company_id)
    await _make_rule(admin_engine, healthy.company_id)
    async with app_as_runtime_role():
        a = await engine.run_company(broken.company_id, now=NOW)
        b = await engine.run_company(healthy.company_id, now=NOW)
    assert a.skipped and b.outcomes == {"succeeded": 1}
    assert await _notes(admin_engine, broken.company_id) == 0
    assert await _notes(admin_engine, healthy.company_id) == 1


async def test_independent_rules_run_on_their_own_schedules_without_blocking_each_other(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """One execution per rule per business date: two rules in one company have two sweeps a day
    with their own times, keys and outcomes."""
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 1)
    OtherTemplate.subjects = _subjects(t.user_id, 1)
    a = await _make_rule(admin_engine, t.company_id, "TEST_FAKE", params={"local_time": "09:00"})
    b = await _make_rule(admin_engine, t.company_id, "TEST_OTHER", params={"local_time": "15:00"})
    noon = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
    evening = datetime(2026, 11, 30, 16, 0, tzinfo=UTC)
    async with app_as_runtime_role():
        first = await engine.run_company(t.company_id, now=noon)
        second = await engine.run_company(t.company_id, now=evening)
        third = await engine.run_company(t.company_id, now=evening + timedelta(minutes=15))
    assert first.outcomes == {"succeeded": 1, "not_due": 1}  # A ran; B is not due yet
    assert second.outcomes == {"sweep_not_claimed": 1, "succeeded": 1}  # A done; B ran
    assert third.outcomes == {"sweep_not_claimed": 2}
    sweeps = await _execs(admin_engine, t.company_id, "RULE")
    assert {r["rule_id"] for r in sweeps} == {a, b} and len(sweeps) == 2
    assert {r["status"] for r in sweeps} == {"SUCCEEDED"}
    assert len({r["idempotency_key"] for r in sweeps}) == 2


async def test_a_failing_rule_does_not_block_a_healthy_one_in_the_same_company(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 1)
    OtherTemplate.subjects = _subjects(t.user_id, 1)
    await _make_rule(admin_engine, t.company_id, "TEST_FAKE")
    await _make_rule(admin_engine, t.company_id, "TEST_OTHER")

    async def boom(*_a: Any, **_k: Any) -> list[Subject]:
        raise RuntimeError("discovery failed")

    monkeypatch.setattr(templates.TEMPLATES["TEST_FAKE"], "find_subjects", boom)
    async with app_as_runtime_role():
        summary = await engine.run_company(t.company_id, now=NOW)
    sweeps = {
        r["idempotency_key"].split(":")[0]: r["status"]
        for r in await _execs(admin_engine, t.company_id, "RULE")
    }
    assert sorted(sweeps.values()) == ["FAILED", "SUCCEEDED"]
    assert summary.outcomes == {"succeeded": 1}


async def test_a_disabled_rule_does_nothing(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id)
    await _make_rule(admin_engine, t.company_id, enabled=False)
    async with app_as_runtime_role():
        summary = await engine.run_company(t.company_id, now=NOW)
    assert summary.rules_considered == 0
    assert await _notes(admin_engine, t.company_id) == 0


async def test_unknown_template_and_bad_params_do_not_stop_other_rules(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 1)
    await _make_rule(admin_engine, t.company_id, "NO_SUCH_TEMPLATE")
    await _make_rule(admin_engine, t.company_id, "TEST_OTHER", params={"surprise": 1})
    await _make_rule(admin_engine, t.company_id, "TEST_FAKE")
    async with app_as_runtime_role():
        summary = await engine.run_company(t.company_id, now=NOW)
    assert summary.outcomes["unknown_template"] == 1
    assert summary.outcomes["invalid_params"] == 1
    assert summary.outcomes["succeeded"] == 1
    assert await _notes(admin_engine, t.company_id) == 1


async def test_another_companys_rules_are_never_run(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    a, b = await made(), await made()
    FakeTemplate.subjects = _subjects(a.user_id, 1)
    await _make_rule(admin_engine, a.company_id)
    await _make_rule(admin_engine, b.company_id)
    async with app_as_runtime_role():
        await engine.run_company(a.company_id, now=NOW)
    assert len(await _execs(admin_engine, a.company_id)) == 2  # sweep + one subject
    assert await _execs(admin_engine, b.company_id) == []
    assert await _notes(admin_engine, b.company_id) == 0


# ------------------------------------------------------------------------------ two schedulers


async def test_concurrent_schedulers_deliver_exactly_once(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 3)
    await _make_rule(admin_engine, t.company_id)
    calls = _count_notify(monkeypatch)
    async with app_as_runtime_role():
        results = await asyncio.gather(
            *(engine.run_company(t.company_id, now=NOW) for _ in range(6))
        )
    assert await _notes(admin_engine, t.company_id) == 3
    assert len(calls) == 3 and len(set(calls)) == 3
    assert len(await _execs(admin_engine, t.company_id, "RULE")) == 1
    assert len(await _execs(admin_engine, t.company_id, "EMPLOYEE")) == 3
    assert sum(r.rules_run for r in results) == 1


async def test_concurrent_delivery_of_one_subject_sends_once(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    rule_id = await _make_rule(admin_engine, t.company_id)
    subject = _subjects(t.user_id, 1)[0]
    template = FakeTemplate()
    params = TemplateParams()
    calls = _count_notify(monkeypatch)
    async with app_as_runtime_role():
        outcomes = await asyncio.gather(
            *(
                engine.deliver_subject(t.company_id, rule_id, template, params, subject, TODAY)
                for _ in range(8)
            )
        )
    assert outcomes.count("succeeded") == 1
    assert set(outcomes) <= {"succeeded", "done", "busy"}
    assert len(calls) == 1
    assert await _notes(admin_engine, t.company_id) == 1


async def test_a_live_lease_is_respected_and_an_expired_one_is_taken_over(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 1)
    rule_id = await _make_rule(admin_engine, t.company_id)
    key = engine.sweep_key(rule_id, FakeTemplate(), TODAY)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO automation_execution (company_id, rule_id, idempotency_key, "
                "subject_type, business_date, status, attempt, lease_token, locked_until) "
                "VALUES (:c, :r, :k, 'RULE', :d, 'RUNNING', 1, 'other-worker', "
                "now() + interval '10 minutes')"
            ),
            {"c": t.company_id, "r": rule_id, "k": key, "d": TODAY},
        )
    async with app_as_runtime_role():
        held = await engine.run_company(t.company_id, now=NOW)
        assert held.outcomes == {"sweep_not_claimed": 1}
        assert await _notes(admin_engine, t.company_id) == 0
        async with admin_engine.begin() as conn:  # the other worker died: its lease runs out
            await conn.execute(
                text(
                    "UPDATE automation_execution SET locked_until = now() - interval '1 minute' "
                    "WHERE company_id = :c"
                ),
                {"c": t.company_id},
            )
        taken = await engine.run_company(t.company_id, now=NOW)
    assert taken.outcomes == {"succeeded": 1}
    sweep = (await _execs(admin_engine, t.company_id, "RULE"))[0]
    assert sweep["status"] == "SUCCEEDED" and sweep["attempt"] == 2


# ------------------------------------------------------------------- retries never repeat success


async def test_a_failed_subject_is_retried_without_repeating_the_one_that_succeeded(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = subs = _subjects(t.user_id, 2)
    await _make_rule(admin_engine, t.company_id)
    bad = str(subs[1].subject_id)
    failing = {"on": True}
    calls = _count_notify(monkeypatch, fail_for=lambda k: failing["on"] and bad in k)
    async with app_as_runtime_role():
        first = await engine.run_company(t.company_id, now=NOW)
        assert first.outcomes == {"succeeded": 1, "failed": 1}
        sweep = (await _execs(admin_engine, t.company_id, "RULE"))[0]
        assert sweep["status"] == "PARTIAL"
        failing["on"] = False
        second = await engine.run_company(t.company_id, now=NOW)
    assert second.outcomes == {"done": 1, "succeeded": 1}
    good_calls = [c for c in calls if str(subs[0].subject_id) in c]
    assert len(good_calls) == 1  # the success was never sent again
    assert len([c for c in calls if bad in c]) == 2
    assert await _notes(admin_engine, t.company_id) == 2
    assert (await _execs(admin_engine, t.company_id, "RULE"))[0]["status"] == "SUCCEEDED"


async def test_three_failures_end_in_dead_and_nothing_is_attempted_afterwards(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 1)
    await _make_rule(admin_engine, t.company_id)
    calls = _count_notify(monkeypatch, fail_for=lambda k: True)
    async with app_as_runtime_role():
        for _ in range(5):
            await engine.run_company(t.company_id, now=NOW)
    assert len(calls) == 3
    row = (await _execs(admin_engine, t.company_id, "EMPLOYEE"))[0]
    assert row["status"] == "DEAD" and row["attempt"] == 3
    assert row["failure_code"] == "delivery_incomplete"
    assert await _notes(admin_engine, t.company_id) == 0


async def test_an_action_that_already_succeeded_is_not_sent_again(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Execution open, but its action row already says SUCCEEDED (the status write was lost)."""
    t = await made()
    rule_id = await _make_rule(admin_engine, t.company_id)
    subject = _subjects(t.user_id, 1)[0]
    key = engine.subject_key(rule_id, FakeTemplate(), subject)
    exec_id = uuid4()
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO automation_execution (id, company_id, rule_id, idempotency_key, "
                "subject_type, subject_id, business_date, status, attempt) "
                "VALUES (:i, :c, :r, :k, 'EMPLOYEE', :s, :d, 'FAILED', 1)"
            ),
            {
                "i": exec_id,
                "c": t.company_id,
                "r": rule_id,
                "k": key,
                "s": subject.subject_id,
                "d": TODAY,
            },
        )
        await conn.execute(
            text(
                "INSERT INTO automation_action_execution (company_id, execution_id, action_code, "
                "status) VALUES (:c, :e, 'notify_in_app', 'SUCCEEDED')"
            ),
            {"c": t.company_id, "e": exec_id},
        )
    calls = _count_notify(monkeypatch)
    async with app_as_runtime_role():
        outcome = await engine.deliver_subject(
            t.company_id, rule_id, FakeTemplate(), TemplateParams(), subject, TODAY
        )
    assert outcome == "succeeded" and calls == []
    assert await _notes(admin_engine, t.company_id) == 0
    row = (await _execs(admin_engine, t.company_id, "EMPLOYEE"))[0]
    assert row["status"] == "SUCCEEDED"


async def test_a_crash_mid_delivery_leaves_no_half_state(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If building the message blows up after the claim, the notification, action and status roll
    back together; the failure is then recorded and the next tick delivers."""
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 1)
    await _make_rule(admin_engine, t.company_id)
    boom = {"on": True}
    real = FakeTemplate.build_message

    def flaky(self: FakeTemplate, subject: Subject, params: TemplateParams) -> Message:
        if boom["on"]:
            raise RuntimeError("template bug")
        return real(self, subject, params)

    monkeypatch.setattr(FakeTemplate, "build_message", flaky)
    async with app_as_runtime_role():
        first = await engine.run_company(t.company_id, now=NOW)
        assert first.outcomes == {"failed": 1}
        assert await _notes(admin_engine, t.company_id) == 0
        row = (await _execs(admin_engine, t.company_id, "EMPLOYEE"))[0]
        assert row["status"] == "FAILED" and row["failure_code"] == "delivery_error"
        boom["on"] = False
        await engine.run_company(t.company_id, now=NOW)
    assert await _notes(admin_engine, t.company_id) == 1


async def test_a_recipient_who_is_not_an_active_member_gets_nothing(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    FakeTemplate.subjects = [Subject("EMPLOYEE", uuid4(), TODAY.isoformat(), (uuid4(),), {})]
    await _make_rule(admin_engine, t.company_id)
    async with app_as_runtime_role():
        summary = await engine.run_company(t.company_id, now=NOW)
    assert summary.outcomes == {"skipped": 1}
    row = (await _execs(admin_engine, t.company_id, "EMPLOYEE"))[0]
    assert row["status"] == "SKIPPED" and row["skip_reason"] == "no_recipient"


async def test_a_rule_matching_too_many_people_sends_nothing(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 5)
    await _make_rule(admin_engine, t.company_id)
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_SWEEP", 4)
    async with app_as_runtime_role():
        await engine.run_company(t.company_id, now=NOW)
    sweep = (await _execs(admin_engine, t.company_id, "RULE"))[0]
    assert sweep["status"] == "FAILED" and sweep["failure_code"] == "too_many_subjects"
    assert await _notes(admin_engine, t.company_id) == 0


# --------------------------------------------------------------------------------- manual retry


async def test_manual_retry_redelivers_a_dead_execution_once_and_only_once(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 1)
    rule_id = await _make_rule(admin_engine, t.company_id)
    failing = {"on": True}
    calls = _count_notify(monkeypatch, fail_for=lambda k: failing["on"])
    async with app_as_runtime_role():
        for _ in range(3):
            await engine.run_company(t.company_id, now=NOW)
        dead = (await _execs(admin_engine, t.company_id, "EMPLOYEE"))[0]
        assert dead["status"] == "DEAD"
        failing["on"] = False
        outcome = await engine.retry_execution(t.company_id, dead["id"], now=NOW)
        assert outcome == "succeeded"
        with pytest.raises(engine.NotRetryableError) as again:
            await engine.retry_execution(t.company_id, dead["id"], now=NOW)
    assert again.value.reason == "not_failed"
    assert await _notes(admin_engine, t.company_id) == 1
    assert len(calls) == 4
    del rule_id


async def test_a_retry_that_clears_the_last_failure_closes_the_days_check(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = subs = _subjects(t.user_id, 2)
    await _make_rule(admin_engine, t.company_id)
    bad = str(subs[1].subject_id)
    failing = {"on": True}
    _count_notify(monkeypatch, fail_for=lambda k: failing["on"] and bad in k)
    async with app_as_runtime_role():
        await engine.run_company(t.company_id, now=NOW)
        assert (await _execs(admin_engine, t.company_id, "RULE"))[0]["status"] == "PARTIAL"
        failed = next(
            r
            for r in await _execs(admin_engine, t.company_id, "EMPLOYEE")
            if r["status"] == "FAILED"
        )
        # Still failing: the check stays open.
        assert await engine.retry_execution(t.company_id, failed["id"], now=NOW) == "failed"
        assert (await _execs(admin_engine, t.company_id, "RULE"))[0]["status"] == "PARTIAL"
        failing["on"] = False
        assert await engine.retry_execution(t.company_id, failed["id"], now=NOW) == "succeeded"
    sweep = (await _execs(admin_engine, t.company_id, "RULE"))[0]
    assert sweep["status"] == "SUCCEEDED" and sweep["failure_code"] is None


async def test_manual_retry_refusals(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    a, b = await made(), await made()
    FakeTemplate.subjects = subs = _subjects(a.user_id, 1)
    rule_id = await _make_rule(admin_engine, a.company_id)
    _count_notify(monkeypatch, fail_for=lambda k: True)
    async with app_as_runtime_role():
        for _ in range(3):
            await engine.run_company(a.company_id, now=NOW)
        dead = (await _execs(admin_engine, a.company_id, "EMPLOYEE"))[0]
        sweep = (await _execs(admin_engine, a.company_id, "RULE"))[0]
        with pytest.raises(engine.NotRetryableError) as e1:
            await engine.retry_execution(a.company_id, sweep["id"], now=NOW)
        assert e1.value.reason == "sweeps_retry_automatically"
        # Another company cannot see, let alone retry, this execution.
        with pytest.raises(engine.ExecutionNotFoundError):
            await engine.retry_execution(b.company_id, dead["id"], now=NOW)
        with pytest.raises(engine.ExecutionNotFoundError):
            await engine.retry_execution(a.company_id, uuid4(), now=NOW)
        # A disabled rule is not retried.
        async with admin_engine.begin() as conn:
            await conn.execute(
                text("UPDATE automation_rule SET enabled = false WHERE id = :r"), {"r": rule_id}
            )
        with pytest.raises(engine.NotRetryableError) as e2:
            await engine.retry_execution(a.company_id, dead["id"], now=NOW)
        assert e2.value.reason == "rule_disabled"
        # A subject that no longer qualifies is closed as skipped, not notified.
        async with admin_engine.begin() as conn:
            await conn.execute(
                text("UPDATE automation_rule SET enabled = true WHERE id = :r"), {"r": rule_id}
            )
        FakeTemplate.subjects = []
        assert await engine.retry_execution(a.company_id, dead["id"], now=NOW) == "skipped"
    row = (await _execs(admin_engine, a.company_id, "EMPLOYEE"))[0]
    assert row["status"] == "SKIPPED" and row["skip_reason"] == "no_longer_applicable"
    del subs


# ----------------------------------------------------------------------------------------- dry run


async def _row_counts(admin: AsyncEngine, company_id: UUID) -> tuple[int, ...]:
    out = []
    for table in (
        "automation_rule",
        "automation_execution",
        "automation_action_execution",
        "notification",
        "email_outbox",
    ):
        out.append(
            int(
                await _one(
                    admin,
                    f"SELECT count(*) FROM {table} WHERE company_id = :c",  # noqa: S608
                    c=company_id,
                )
            )
        )
    return tuple(out)


async def test_dry_run_sends_and_writes_nothing(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 3)
    await _make_rule(admin_engine, t.company_id)

    async def forbidden(*_a: Any, **_k: Any) -> int:
        raise AssertionError("dry run must never notify")

    monkeypatch.setattr(engine, "notify", forbidden)
    before = await _row_counts(admin_engine, t.company_id)
    async with app_as_runtime_role():
        result = await engine.dry_run(t.company_id, "TEST_FAKE", {"local_time": "09:00"}, now=NOW)
    assert await _row_counts(admin_engine, t.company_id) == before
    assert result.total == 3 and not result.truncated and len(result.items) == 3
    assert result.business_date == TODAY
    assert result.items[0].recipient_count == 1 and result.items[0].title == "Heads up"
    assert not hasattr(result.items[0], "recipient_user_ids")


async def test_dry_run_is_capped_at_fifty(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 60)
    async with app_as_runtime_role():
        result = await engine.dry_run(t.company_id, "TEST_FAKE", {}, now=NOW)
    assert result.total == 60 and result.truncated and len(result.items) == 50


async def test_dry_run_validates_parameters_and_template(
    made: Any, app_as_runtime_role: Any
) -> None:
    t = await made()
    async with app_as_runtime_role():
        with pytest.raises(Exception, match="local_time|extra"):
            await engine.dry_run(t.company_id, "TEST_FAKE", {"local_time": "25:99"}, now=NOW)
        with pytest.raises(Exception, match="surprise|extra"):
            await engine.dry_run(t.company_id, "TEST_FAKE", {"surprise": 1}, now=NOW)
        with pytest.raises(engine.TemplateUnavailableError):
            await engine.dry_run(t.company_id, "NOPE", {}, now=NOW)


async def test_a_template_cannot_write_during_dry_run_or_a_real_run(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    await _make_rule(admin_engine, t.company_id, "TEST_WRITER")
    before = await _row_counts(admin_engine, t.company_id)
    async with app_as_runtime_role():
        with pytest.raises(DBAPIError, match="read-only transaction"):
            await engine.dry_run(t.company_id, "TEST_WRITER", {}, now=NOW)
        await engine.run_company(t.company_id, now=NOW)
    assert await _notes(admin_engine, t.company_id) == 0
    sweep = (await _execs(admin_engine, t.company_id, "RULE"))[0]
    assert sweep["status"] == "FAILED"
    after = await _row_counts(admin_engine, t.company_id)
    assert after[3] == before[3] and after[4] == before[4]  # no notification, no e-mail


async def test_the_engine_never_enqueues_email(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 2)
    await _make_rule(admin_engine, t.company_id)
    before = await _row_counts(admin_engine, t.company_id)
    async with app_as_runtime_role():
        await engine.run_company(t.company_id, now=NOW)
    assert (await _row_counts(admin_engine, t.company_id))[4] == before[4]


# -------------------------------------------------------------------------------------- retention


async def test_retention_deletes_only_this_companys_old_history(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    a, b = await made(), await made()
    ids: dict[str, UUID] = {}
    for name, tenant, age in (("a_old", a, 200), ("a_new", a, 10), ("b_old", b, 200)):
        rule_id = await _make_rule(admin_engine, tenant.company_id, f"R_{name}")
        exec_id = uuid4()
        ids[name] = exec_id
        async with admin_engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO automation_execution (id, company_id, rule_id, idempotency_key, "
                    "subject_type, business_date, status, created_at) VALUES (:i, :c, :r, :k, "
                    "'EMPLOYEE', :d, 'SUCCEEDED', now() - make_interval(days => :age))"
                ),
                {
                    "i": exec_id,
                    "c": tenant.company_id,
                    "r": rule_id,
                    "k": name,
                    "d": TODAY,
                    "age": age,
                },
            )
            await conn.execute(
                text(
                    "INSERT INTO automation_action_execution (company_id, execution_id, "
                    "action_code, status) VALUES (:c, :e, 'notify_in_app', 'SUCCEEDED')"
                ),
                {"c": tenant.company_id, "e": exec_id},
            )
    async with app_as_runtime_role():
        deleted = await engine.purge_company(a.company_id)
    assert deleted == 1
    left = {
        n: int(
            await _one(admin_engine, "SELECT count(*) FROM automation_execution WHERE id = :i", i=i)
        )
        for n, i in ids.items()
    }
    assert left == {"a_old": 0, "a_new": 1, "b_old": 1}
    cascaded = int(
        await _one(
            admin_engine,
            "SELECT count(*) FROM automation_action_execution WHERE execution_id = :i",
            i=ids["a_old"],
        )
    )
    assert cascaded == 0
