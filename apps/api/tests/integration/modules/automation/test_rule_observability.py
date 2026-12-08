# ruff: noqa: F811 - the fixtures are imported and used as test parameters
"""Gate 2: a failing rule is visible in the metrics, whatever the overall heartbeat says.

Run through the real engine as `hrms_app`, against the scratch database and a throwaway Redis. The
counters are read from the in-process registry before and after, so what is asserted is the change
a run causes. Labels are only ever a template, a category, a reason, a kind or an event; no test
may find a company, a rule, a person or a notification in the exposition.
"""

import json
import re
import time
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
import redis
from prometheus_client import REGISTRY, generate_latest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.modules.automation.test_batching import (
    PagedFake,
    _register_paged,  # noqa: F401 - autouse fixture
    _tick,
)
from tests.integration.modules.automation.test_engine import (
    NOW,
    FakeTemplate,
    OtherTemplate,
    Tenant,
    _count_notify,
    _execs,
    _make_rule,
    _register,  # noqa: F401 - autouse fixture: registers the extra test templates
    _subjects,
    made,  # noqa: F401 - a fixture, used by name
)

from hrms.core.config.settings import get_settings
from hrms.core.db.session import session_scope
from hrms.modules.automation import engine, heartbeat
from hrms.modules.automation.service import AutomationService
from hrms.ops import job_health

pytestmark = pytest.mark.asyncio

TOMORROW = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
PAGED = "TEST_PAGED"


def _v(name: str, **labels: str) -> float:
    return REGISTRY.get_sample_value(name, labels) or 0.0


class _Delta:
    """What one block of work did to a set of series."""

    def __init__(self, *series: tuple[str, dict[str, str]]) -> None:
        self.series = series
        self.before = [_v(n, **lab) for n, lab in series]

    def after(self) -> list[float]:
        return [_v(n, **lab) - b for (n, lab), b in zip(self.series, self.before, strict=True)]


def _marker_client() -> Any:
    return redis.Redis.from_url(get_settings().redis_url, socket_timeout=5)


def _marker(rule_id: UUID) -> dict[str, str] | None:
    client = _marker_client()
    try:
        raw = client.get(f"{heartbeat.CONTINUING_PREFIX}{rule_id}")
        return json.loads(raw) if raw else None  # type: ignore[arg-type]
    finally:
        client.close()


@pytest.fixture(autouse=True)
def _clean_markers() -> Any:
    yield
    client = _marker_client()
    try:
        for key in client.scan_iter(match=f"{heartbeat.CONTINUING_PREFIX}*"):
            client.delete(key)
    finally:
        client.close()


# ------------------------------------------------------------------- success and rule-level failure


async def test_a_successful_check_is_counted_as_succeeded_and_nothing_failed(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 3)
    await _make_rule(admin_engine, t.company_id, PAGED)
    d = _Delta(
        ("hrms_automation_sweeps_total", {"template": PAGED, "status": "SUCCEEDED"}),
        ("hrms_automation_executions_total", {"template": PAGED, "outcome": "succeeded"}),
        ("hrms_automation_rule_errors_total", {"template": PAGED, "category": "unexpected"}),
        ("hrms_automation_sweep_errors_total", {"template": PAGED, "category": "unexpected"}),
        (
            "hrms_automation_delivery_failures_total",
            {"template": PAGED, "reason": "delivery_error"},
        ),
        ("hrms_automation_retries_total", {"template": PAGED, "kind": "sweep_reclaim"}),
    )
    await _tick(t, app_as_runtime_role)
    assert d.after() == [1, 3, 0, 0, 0, 0]


async def test_one_rule_raising_is_counted_while_another_in_the_same_company_succeeds(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The overall tick and the company's heartbeat stay healthy: only this series shows it."""
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 2)
    OtherTemplate.subjects = _subjects(t.user_id, 2)
    await _make_rule(admin_engine, t.company_id, "TEST_FAKE")
    await _make_rule(admin_engine, t.company_id, "TEST_OTHER")
    real = engine._run_rule

    async def flaky(company_id: UUID, rule: Any, *a: Any, **k: Any) -> None:
        if rule.template_code == "TEST_FAKE":
            raise RuntimeError("something outside the sweep's own handling")
        await real(company_id, rule, *a, **k)

    monkeypatch.setattr(engine, "_run_rule", flaky)
    d = _Delta(
        ("hrms_automation_rule_errors_total", {"template": "TEST_FAKE", "category": "unexpected"}),
        ("hrms_automation_rule_errors_total", {"template": "TEST_OTHER", "category": "unexpected"}),
        ("hrms_automation_sweeps_total", {"template": "TEST_OTHER", "status": "SUCCEEDED"}),
    )
    summary = await _tick(t, app_as_runtime_role)
    assert d.after() == [1, 0, 1]
    assert summary.outcomes["rule_error"] == 1 and summary.outcomes["succeeded"] == 2


async def test_a_stored_template_code_this_build_does_not_know_never_becomes_a_label(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    await _make_rule(admin_engine, t.company_id, "SOMEONE'S_TYPO_123")

    async def boom(*_a: Any, **_k: Any) -> None:
        raise RuntimeError("x")

    monkeypatch.setattr(engine, "_run_rule", boom)
    d = _Delta(
        ("hrms_automation_rule_errors_total", {"template": "unknown", "category": "unexpected"})
    )
    await _tick(t, app_as_runtime_role)
    assert d.after() == [1]
    assert "SOMEONE" not in generate_latest(REGISTRY).decode()


# -------------------------------------------------------------------------- discovery and delivery


async def test_a_discovery_error_is_counted_with_its_category_and_the_check_fails(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 2)
    await _make_rule(admin_engine, t.company_id, PAGED)

    def down(_cursor: str | None) -> None:
        raise RuntimeError("the source tables are unreachable")

    PagedFake.on_page = down
    d = _Delta(
        ("hrms_automation_sweep_errors_total", {"template": PAGED, "category": "unexpected"}),
        ("hrms_automation_sweeps_total", {"template": PAGED, "status": "FAILED"}),
    )
    await _tick(t, app_as_runtime_role)
    assert d.after() == [1, 1]


async def test_a_template_over_its_single_pass_limit_is_its_own_category(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine, "SINGLE_PAGE_LIMIT", 2)
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 5)
    await _make_rule(admin_engine, t.company_id, "TEST_FAKE")
    d = _Delta(
        (
            "hrms_automation_sweep_errors_total",
            {"template": "TEST_FAKE", "category": "discovery_limit"},
        ),
        ("hrms_automation_sweeps_total", {"template": "TEST_FAKE", "status": "DEAD"}),
    )
    await _tick(t, app_as_runtime_role)
    assert d.after() == [1, 1]


async def test_notification_creation_failures_are_counted_by_reason(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 4)
    await _make_rule(admin_engine, t.company_id, PAGED)
    ordered = sorted(PagedFake.subjects, key=lambda s: str(s.subject_id))
    not_stored, raises = str(ordered[0].subject_id), str(ordered[1].subject_id)
    real = engine.notify

    async def fussy(session: Any, **kw: Any) -> int:
        if raises in kw["dedupe_key"]:
            raise RuntimeError("the notification service failed")
        if not_stored in kw["dedupe_key"]:
            return 0  # `notify` swallowed its own failure: nothing was stored
        return await real(session, **kw)

    monkeypatch.setattr(engine, "notify", fussy)
    d = _Delta(
        (
            "hrms_automation_delivery_failures_total",
            {"template": PAGED, "reason": "delivery_incomplete"},
        ),
        (
            "hrms_automation_delivery_failures_total",
            {"template": PAGED, "reason": "delivery_error"},
        ),
        ("hrms_automation_executions_total", {"template": PAGED, "outcome": "failed"}),
    )
    await _tick(t, app_as_runtime_role)
    assert d.after() == [1, 1, 2]


# ------------------------------------------------------------------------------------------ retries


async def test_retries_are_counted_and_a_healthy_continuation_is_not_one(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 2)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 6)
    await _make_rule(admin_engine, t.company_id, PAGED)
    reclaim = ("hrms_automation_retries_total", {"template": PAGED, "kind": "sweep_reclaim"})
    attempt = ("hrms_automation_retries_total", {"template": PAGED, "kind": "person_attempt"})
    d = _Delta(reclaim, attempt)
    for _ in range(3):  # three runs of one large check, each carrying it forward
        await _tick(t, app_as_runtime_role)
    assert d.after() == [0, 0]  # continuing is the normal way a large check is done


async def test_a_failed_person_tried_again_and_a_partial_check_claimed_again_are_retries(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 3)
    await _make_rule(admin_engine, t.company_id, PAGED)
    first = str(sorted(PagedFake.subjects, key=lambda s: str(s.subject_id))[0].subject_id)
    _count_notify(monkeypatch, fail_for=lambda key: first in key)
    d = _Delta(
        ("hrms_automation_retries_total", {"template": PAGED, "kind": "person_attempt"}),
        ("hrms_automation_retries_total", {"template": PAGED, "kind": "sweep_reclaim"}),
    )
    await _tick(t, app_as_runtime_role)  # one person fails: the check is partial
    assert d.after() == [0, 0]
    await _tick(t, app_as_runtime_role)  # the check is claimed again, the person tried again
    assert d.after() == [1, 1]
    await _tick(t, app_as_runtime_role)
    assert d.after() == [2, 2]


async def test_a_manual_retry_is_counted_separately_from_automatic_ones(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 2)
    await _make_rule(admin_engine, t.company_id, PAGED)
    first = str(sorted(PagedFake.subjects, key=lambda s: str(s.subject_id))[0].subject_id)
    failing = {"on": True}
    _count_notify(monkeypatch, fail_for=lambda key: failing["on"] and first in key)
    await _tick(t, app_as_runtime_role)
    failing["on"] = False
    failed = [
        r for r in await _execs(admin_engine, t.company_id, "EMPLOYEE") if r["status"] == "FAILED"
    ]
    d = _Delta(("hrms_automation_retries_total", {"template": PAGED, "kind": "manual"}))
    async with app_as_runtime_role():
        await engine.retry_execution(t.company_id, failed[0]["id"], now=NOW)
    assert d.after() == [1]


# ---------------------------------------------------------------- expired, disabled, run events


async def test_an_expired_unfinished_check_is_counted_once(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 1)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 4)
    await _make_rule(admin_engine, t.company_id, PAGED)
    await _tick(t, app_as_runtime_role)
    d = _Delta(
        (
            "hrms_automation_sweeps_unfinished_total",
            {"template": PAGED, "reason": "expired_unfinished"},
        )
    )
    async with app_as_runtime_role():
        await engine.expire_stale_sweeps(t.company_id, now=TOMORROW)
        await engine.expire_stale_sweeps(t.company_id, now=TOMORROW)  # again: nothing more to count
    assert d.after() == [1]


async def test_switching_a_rule_off_part_way_is_counted_as_unfinished(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 1)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 4)
    await _make_rule(admin_engine, t.company_id, PAGED)
    await _tick(t, app_as_runtime_role)
    d = _Delta(
        ("hrms_automation_sweeps_unfinished_total", {"template": PAGED, "reason": "rule_disabled"})
    )
    async with app_as_runtime_role():
        async with session_scope(company_id=str(t.company_id)) as session:
            await AutomationService(session).set_enabled(
                t.company_id, PAGED, False, expected_version=1, actor_user_id=t.user_id
            )
    assert d.after() == [1]


async def test_a_run_with_no_time_left_and_a_lost_lease_are_run_events_not_failures(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 3)
    await _make_rule(admin_engine, t.company_id, PAGED)
    d = _Delta(
        ("hrms_automation_run_events_total", {"template": PAGED, "event": "deferred_no_budget"}),
        ("hrms_automation_run_events_total", {"template": PAGED, "event": "lease_lost"}),
        ("hrms_automation_sweeps_total", {"template": PAGED, "status": "FAILED"}),
    )
    await _tick(t, app_as_runtime_role, budget=0)
    assert d.after() == [1, 0, 0]

    async def lost(*_a: Any, **_k: Any) -> bool:
        return False

    monkeypatch.setattr(engine, "_renew_lease", lost)
    await _tick(t, app_as_runtime_role)
    assert d.after() == [1, 1, 0]


# ------------------------------------------------------------------- continuing markers end to end


async def test_a_continuing_check_leaves_a_marker_that_moves_and_goes_when_it_finishes(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 2)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 5)
    rule_id = await _make_rule(admin_engine, t.company_id, PAGED)
    assert _marker(rule_id) is None
    await _tick(t, app_as_runtime_role)
    one = _marker(rule_id)
    assert one is not None and one["t"] == PAGED
    time.sleep(0.01)
    await _tick(t, app_as_runtime_role)
    two = _marker(rule_id)
    assert two is not None and two["first"] == one["first"] and two["last"] > one["last"]
    await _tick(t, app_as_runtime_role)  # the last run: the check finishes
    assert (await _execs(admin_engine, t.company_id, "RULE"))[0]["status"] == "SUCCEEDED"
    assert _marker(rule_id) is None


async def test_the_marker_goes_when_the_check_expires_or_its_rule_is_switched_off(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 1)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 4)
    rule_id = await _make_rule(admin_engine, t.company_id, PAGED)
    await _tick(t, app_as_runtime_role)
    assert _marker(rule_id) is not None
    async with app_as_runtime_role():
        await engine.expire_stale_sweeps(t.company_id, now=TOMORROW)
    assert _marker(rule_id) is None
    # and by being switched off
    u: Tenant = await made()
    PagedFake.subjects = _subjects(u.user_id, 4)
    other = await _make_rule(admin_engine, u.company_id, PAGED)
    await _tick(u, app_as_runtime_role)
    assert _marker(other) is not None
    async with app_as_runtime_role():
        async with session_scope(company_id=str(u.company_id)) as session:
            await AutomationService(session).set_enabled(
                u.company_id, PAGED, False, expected_version=1, actor_user_id=u.user_id
            )
    assert _marker(other) is None


async def test_f3_template_version_switch_off_closes_continuing_and_clears_the_marker(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F-3: a template-version bump that disables the rule must close the continuing sweep
    and clear its Redis marker the same way an administrator's switch-off does."""
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 1)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 4)
    rule_id = await _make_rule(admin_engine, t.company_id, PAGED)
    await _tick(t, app_as_runtime_role)
    assert _marker(rule_id) is not None
    pending = [
        r for r in await _execs(admin_engine, t.company_id, "RULE") if r["status"] == "PENDING"
    ]
    assert len(pending) == 1
    monkeypatch.setattr(PagedFake, "version", 2)
    await _tick(t, app_as_runtime_role)
    closed = [
        r
        for r in await _execs(admin_engine, t.company_id, "RULE")
        if r["status"] == "PARTIAL" and r["failure_code"] == "rule_disabled"
    ]
    assert len(closed) == 1
    assert _marker(rule_id) is None
    client = _marker_client()
    try:
        later = job_health.collect(app_client=client, broker_client=client, now=time.time() + 7200)
    finally:
        client.close()
    assert PAGED not in (later.get("continuing") or {})


async def test_f3_suspended_company_clears_the_continuing_marker_immediately(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 1)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 4)
    rule_id = await _make_rule(admin_engine, t.company_id, PAGED)
    await _tick(t, app_as_runtime_role)
    assert _marker(rule_id) is not None
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE company SET status = 'SUSPENDED' WHERE id = :c"), {"c": t.company_id}
        )
    async with app_as_runtime_role():
        assert await engine.expire_stale_sweeps(t.company_id, now=NOW) == 1
    assert _marker(rule_id) is None
    sweep = (await _execs(admin_engine, t.company_id, "RULE"))[0]
    assert sweep["status"] == "PARTIAL" and sweep["failure_code"] == "expired_unfinished"


async def test_f3_blank_and_invalid_timezone_clear_the_continuing_marker(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 1)
    for zone in ("", "Not/A_Zone"):
        t = await made()
        PagedFake.subjects = _subjects(t.user_id, 4)
        rule_id = await _make_rule(admin_engine, t.company_id, PAGED)
        await _tick(t, app_as_runtime_role)
        assert _marker(rule_id) is not None
        async with admin_engine.begin() as conn:
            await conn.execute(
                text("UPDATE company SET timezone = :z WHERE id = :c"),
                {"z": zone, "c": t.company_id},
            )
        async with app_as_runtime_role():
            assert await engine.expire_stale_sweeps(t.company_id, now=NOW) == 1
        assert _marker(rule_id) is None
        sweep = (await _execs(admin_engine, t.company_id, "RULE"))[0]
        assert sweep["status"] == "PARTIAL" and sweep["failure_code"] == "expired_unfinished"


async def test_f4_expiring_an_unknown_stored_template_labels_the_counter_unknown(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F-4: a stored template code that this build does not register becomes `unknown`, never
    the raw string, on both the sweep and unfinished counters."""
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 1)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 4)
    rule_id = await _make_rule(admin_engine, t.company_id, PAGED)
    await _tick(t, app_as_runtime_role)
    gone = "REMOVED_TEMPLATE_CODE"
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE automation_rule SET template_code = :c WHERE id = :i"),
            {"c": gone, "i": rule_id},
        )
    d = _Delta(
        ("hrms_automation_sweeps_total", {"template": "unknown", "status": "PARTIAL"}),
        (
            "hrms_automation_sweeps_unfinished_total",
            {"template": "unknown", "reason": "expired_unfinished"},
        ),
        ("hrms_automation_sweeps_total", {"template": gone, "status": "PARTIAL"}),
    )
    async with app_as_runtime_role():
        await engine.expire_stale_sweeps(t.company_id, now=TOMORROW)
    assert d.after() == [1, 1, 0]
    body = generate_latest(REGISTRY).decode()
    assert 'template="unknown"' in body
    assert gone not in body


async def test_job_health_reads_the_real_markers_and_tells_healthy_from_stalled(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 1)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 4)
    await _make_rule(admin_engine, t.company_id, PAGED)
    await _tick(t, app_as_runtime_role)
    client = _marker_client()
    try:
        soon = job_health.collect(app_client=client, broker_client=client, now=time.time() + 600)
        later = job_health.collect(app_client=client, broker_client=client, now=time.time() + 7200)
    finally:
        client.close()
    by = lambda r: {c["name"]: c for c in r["checks"]}  # noqa: E731
    assert by(soon)["automation_continuing_idle"]["ok"] is True  # moved ten minutes ago: healthy
    assert (
        by(later)["automation_continuing_idle"]["ok"] is False
    )  # nobody has moved it for two hours
    assert soon["continuing"][PAGED]["count"] == 1


async def test_no_metric_in_the_exposition_names_a_company_a_rule_or_a_person(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine, "MAX_SUBJECTS_PER_RUN", 1)
    t = await made()
    PagedFake.subjects = _subjects(t.user_id, 3)
    rule_id = await _make_rule(admin_engine, t.company_id, PAGED)
    await _tick(t, app_as_runtime_role)
    body = generate_latest(REGISTRY).decode()
    automation = "\n".join(line for line in body.splitlines() if "hrms_automation" in line)
    assert automation
    for secret in (str(t.company_id), str(rule_id), str(t.user_id)):
        assert secret not in body
    assert not re.search(
        r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", automation
    )
    async with admin_engine.connect() as conn:  # and the rows themselves are of course there
        n = (await conn.execute(text("SELECT count(*) FROM automation_execution"))).scalar_one()
    assert n > 0
