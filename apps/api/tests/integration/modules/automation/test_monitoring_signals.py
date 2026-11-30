# ruff: noqa: F811 - the fixtures are imported and used as test parameters
"""F-05: the engine's metrics and log events move when something goes wrong.

They also carry no personal data.

Run through the real engine as `hrms_app`. The counters are read from the in-process Prometheus
registry before and after, so what is asserted is the change a run causes.
"""

import re
from datetime import timedelta
from typing import Any

import pytest
import structlog
from prometheus_client import REGISTRY, generate_latest
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.modules.automation.test_engine import (
    NOW,
    FakeTemplate,
    _count_notify,
    _make_rule,
    _register,  # noqa: F401 - autouse fixture: registers the test templates
    _subjects,
    made,  # noqa: F401 - fixture
)

from hrms.core.observability import metrics as m
from hrms.modules.automation import engine, templates

pytestmark = pytest.mark.asyncio

CODE = "TEST_FAKE"


def _v(name: str, **labels: str) -> float:
    return REGISTRY.get_sample_value(name, labels) or 0.0


def _sweeps(status: str) -> float:
    return _v("hrms_automation_sweeps_total", template=CODE, status=status)


async def _boom(*_a: Any, **_k: Any) -> list[Any]:
    raise RuntimeError("discovery failed")


async def test_a_failed_sweep_moves_the_failed_counter_logs_it_and_times_it(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    await _make_rule(admin_engine, t.company_id)
    monkeypatch.setattr(templates.TEMPLATES[CODE], "find_subjects", _boom)
    failed, timed = (
        _sweeps("FAILED"),
        _v("hrms_automation_sweep_duration_seconds_count", template=CODE),
    )
    with structlog.testing.capture_logs() as logs:
        async with app_as_runtime_role():
            await engine.run_company(t.company_id, now=NOW)
    assert _sweeps("FAILED") == failed + 1
    assert _v("hrms_automation_sweep_duration_seconds_count", template=CODE) == timed + 1
    (event,) = [e for e in logs if e["event"] == "automation.sweep_unhealthy"]
    assert event["status"] == "FAILED" and event["template"] == CODE
    assert event["company_id"] == str(t.company_id) and event["log_level"] == "error"
    # Company-safe fields only: ids, a code and counts. No person, no message text.
    assert set(event) <= {
        "event", "log_level", "company_id", "rule_id", "template", "status", "failure",
        "subjects", "failed", "busy",
    }  # fmt: skip


async def test_a_dead_sweep_is_counted_once_when_it_dies_and_never_again(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    await _make_rule(admin_engine, t.company_id)
    monkeypatch.setattr(templates.TEMPLATES[CODE], "find_subjects", _boom)
    failed, dead = _sweeps("FAILED"), _sweeps("DEAD")
    with structlog.testing.capture_logs() as logs:
        async with app_as_runtime_role():
            for i in range(6):  # three attempts fail, the fourth tick finds it dead, then quiet
                await engine.run_company(t.company_id, now=NOW + timedelta(minutes=15 * i))
    assert _sweeps("FAILED") == failed + engine.MAX_ATTEMPTS
    assert _sweeps("DEAD") == dead + 1
    statuses = [e["status"] for e in logs if e["event"] == "automation.sweep_unhealthy"]
    assert statuses.count("DEAD") == 1 and statuses.count("FAILED") == engine.MAX_ATTEMPTS


async def test_a_healthy_run_counts_success_and_logs_no_alert(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 2)
    await _make_rule(admin_engine, t.company_id)
    ok, delivered = (
        _sweeps("SUCCEEDED"),
        _v("hrms_automation_executions_total", template=CODE, outcome="succeeded"),
    )
    with structlog.testing.capture_logs() as logs:
        async with app_as_runtime_role():
            await engine.run_company(t.company_id, now=NOW)
    assert _sweeps("SUCCEEDED") == ok + 1
    assert (
        _v("hrms_automation_executions_total", template=CODE, outcome="succeeded") == delivered + 2
    )
    assert not [e for e in logs if e["event"] == "automation.sweep_unhealthy"]


async def test_failed_deliveries_are_counted_by_outcome(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 2)
    await _make_rule(admin_engine, t.company_id)
    _count_notify(monkeypatch, fail_for=lambda key: True)
    before = _v("hrms_automation_executions_total", template=CODE, outcome="failed")
    partial = _sweeps("PARTIAL")
    async with app_as_runtime_role():
        await engine.run_company(t.company_id, now=NOW)
    assert _v("hrms_automation_executions_total", template=CODE, outcome="failed") == before + 2
    assert _sweeps("PARTIAL") == partial + 1


async def test_a_rule_that_cannot_run_is_counted_once_a_day_by_reason(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    await _make_rule(admin_engine, t.company_id, params={"local_time": "99:99"})
    before = _v("hrms_automation_rule_skips_total", reason="invalid_params")
    async with app_as_runtime_role():
        for i in range(4):
            await engine.run_company(t.company_id, now=NOW + timedelta(minutes=15 * i))
    assert _v("hrms_automation_rule_skips_total", reason="invalid_params") == before + 1


async def test_automation_metrics_carry_no_company_person_or_message_data(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 2)
    await _make_rule(admin_engine, t.company_id)
    async with app_as_runtime_role():
        await engine.run_company(t.company_id, now=NOW)
    allowed = {"template", "outcome", "status", "reason", "le"}
    for metric in (
        m.AUTOMATION_EXECUTIONS,
        m.AUTOMATION_SWEEPS,
        m.AUTOMATION_RULE_SKIPS,
        m.AUTOMATION_SWEEP_SECONDS,
    ):
        assert set(metric._labelnames) <= allowed, metric._name  # noqa: SLF001
    lines = [
        ln for ln in generate_latest().decode().splitlines() if ln.startswith("hrms_automation_")
    ]
    assert lines
    body = "\n".join(lines)
    assert not re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", body)
    assert "@" not in body and str(t.company_id) not in body and str(t.user_id) not in body
