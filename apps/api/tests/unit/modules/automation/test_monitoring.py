"""F-05: the Automation Centre can be seen failing.

A running Celery process proves nothing about automation, so each stage writes its own heartbeat
(`run_due` ran, how many companies it queued, a company's run finished) and `job_health` reads
them. These tests use in-memory stand-ins for Redis and for the database-facing runner; the
engine's own metrics and the alert rules are tested elsewhere (`test_monitoring_signals.py`,
`infra/monitoring/prometheus/alerts.test.yml`).
"""

from datetime import UTC, datetime
from typing import Any

import pytest
import redis

from hrms.core.celery_app import AUTOMATION_COMPLETION_KEY, AUTOMATION_TICK_KEY
from hrms.modules.automation import engine, heartbeat, tasks
from hrms.ops import job_health

NOW = 1_800_000_000.0
BEAT = datetime.fromtimestamp(NOW - 20, UTC).isoformat().encode()


def _at(age: float, count: int | None = None) -> bytes:
    stamp = datetime.fromtimestamp(NOW - age, UTC).isoformat()
    return (stamp if count is None else f"{stamp}|{count}").encode()


class _Redis:
    """The three read-only commands `job_health` uses, over a dict."""

    def __init__(self, values: dict[str, bytes | None] | None = None) -> None:
        self.values = values or {}
        self.commands: list[str] = []

    def get(self, name: str) -> bytes | None:
        self.commands.append("GET")
        return self.values.get(name)

    def llen(self, name: str) -> int:
        self.commands.append("LLEN")
        return 0

    def lindex(self, name: str, index: int) -> bytes | None:
        self.commands.append("LINDEX")
        return None


def _report(tick: bytes | None, done: bytes | None) -> dict[str, dict[str, Any]]:
    from hrms.core.celery_app import SCHEDULER_HEARTBEAT_KEY

    client = _Redis(
        {SCHEDULER_HEARTBEAT_KEY: BEAT, AUTOMATION_TICK_KEY: tick, AUTOMATION_COMPLETION_KEY: done}
    )
    report = job_health.collect(app_client=client, broker_client=client, now=NOW)
    assert set(client.commands) <= {"GET", "LLEN", "LINDEX"}  # still read-only
    out = {c["name"]: c for c in report["checks"]}
    out["_ok"] = {"ok": report["ok"]}
    return out


@pytest.fixture(autouse=True)
def _defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HRMS_AUTOMATION_MAX_AGE_SECONDS", raising=False)


# ---------------------------------------------------------------------------------- job_health


def test_a_healthy_automation_passes_every_stage() -> None:
    r = _report(_at(300, 4), _at(200))
    assert r["automation_tick"]["ok"] and r["automation_tick"]["value"] == 300
    assert r["automation_dispatched"]["ok"] and r["automation_dispatched"]["value"] == 4
    assert r["automation_completion"]["ok"] and r["automation_completion"]["value"] == 200
    assert r["_ok"]["ok"] is True


def test_each_stage_fails_on_its_own() -> None:
    # Beat alive and a worker alive (scheduler heartbeat fresh), but run_due stopped.
    stale_tick = _report(_at(1801, 4), _at(200))
    assert stale_tick["automation_tick"]["ok"] is False
    assert stale_tick["automation_completion"]["ok"] and stale_tick["scheduler_heartbeat"]["ok"]
    assert stale_tick["_ok"]["ok"] is False
    # The tick runs but queues nothing.
    nothing = _report(_at(60, 0), _at(200))
    assert nothing["automation_dispatched"]["ok"] is False and nothing["automation_tick"]["ok"]
    # Ticks queue work but no company run finishes.
    no_completion = _report(_at(60, 4), _at(1801))
    assert no_completion["automation_completion"]["ok"] is False
    assert no_completion["automation_tick"]["ok"] and no_completion["automation_dispatched"]["ok"]


def test_never_written_and_unreadable_stamps_read_as_failing_not_fresh() -> None:
    never = _report(None, None)
    assert never["automation_tick"]["ok"] is False and never["automation_tick"]["value"] is None
    assert never["automation_completion"]["ok"] is False
    assert never["automation_dispatched"]["ok"] is True  # unknown is the tick check's failure
    junk = _report(b"not a time|3", b"garbage")
    assert junk["automation_tick"]["ok"] is False and junk["automation_completion"]["ok"] is False


def test_the_threshold_can_be_tuned(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HRMS_AUTOMATION_MAX_AGE_SECONDS", "600")
    assert _report(_at(601, 2), _at(60))["automation_tick"]["ok"] is False
    assert _report(_at(599, 2), _at(60))["automation_tick"]["ok"] is True


def test_recovery_clears_the_condition() -> None:
    assert _report(_at(5000, 3), _at(5000))["_ok"]["ok"] is False
    assert _report(_at(30, 3), _at(30))["_ok"]["ok"] is True


# ------------------------------------------------------------------------------- the heartbeats


class _Capture:
    def __init__(self) -> None:
        self.sets: dict[str, tuple[str, int | None]] = {}
        self.closed = 0

    def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.sets[key] = (value, ex)

    def close(self) -> None:
        self.closed += 1


def test_heartbeats_are_written_with_the_right_shape_and_expiry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cap = _Capture()
    monkeypatch.setattr(redis.Redis, "from_url", staticmethod(lambda *a, **k: cap))
    heartbeat.record_tick(7)
    heartbeat.record_completion()
    stamp, count = cap.sets[AUTOMATION_TICK_KEY][0].split("|")
    assert datetime.fromisoformat(stamp).tzinfo is not None and count == "7"
    assert cap.sets[AUTOMATION_TICK_KEY][1] == 604_800  # a week
    assert "|" not in cap.sets[AUTOMATION_COMPLETION_KEY][0]
    assert cap.closed == 2


def test_a_redis_problem_never_fails_the_task_it_observes(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_a: Any, **_k: Any) -> Any:
        raise redis.ConnectionError("down")

    monkeypatch.setattr(redis.Redis, "from_url", staticmethod(boom))
    heartbeat.record_tick(1)  # logs and returns
    heartbeat.record_completion()


def test_run_due_records_the_tick_with_the_number_of_companies_queued(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ticks: list[int] = []
    monkeypatch.setattr(tasks, "run_task", lambda coro: (coro.close(), ["a", "b", "c"])[1])
    monkeypatch.setattr(tasks, "dispatch_per_company", lambda task, ids: len(ids))
    monkeypatch.setattr(heartbeat, "record_tick", ticks.append)
    assert tasks.run_due() == 3
    assert ticks == [3]


def test_run_due_that_fails_leaves_no_tick(monkeypatch: pytest.MonkeyPatch) -> None:
    ticks: list[int] = []

    def boom(coro: Any) -> Any:
        coro.close()
        raise RuntimeError("database down")

    monkeypatch.setattr(tasks, "run_task", boom)
    monkeypatch.setattr(heartbeat, "record_tick", ticks.append)
    with pytest.raises(RuntimeError):
        tasks.run_due()
    assert ticks == []


def test_a_company_run_records_completion_only_when_it_finished(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    done: list[bool] = []
    monkeypatch.setattr(heartbeat, "record_completion", lambda: done.append(True))
    monkeypatch.setattr(
        tasks,
        "run_task",
        lambda coro: (coro.close(), engine.RunSummary(company_id=None))[1],  # type: ignore[arg-type]
    )
    tasks.run_company("11111111-1111-1111-1111-111111111111")
    assert done == [True]

    def boom(coro: Any) -> Any:
        coro.close()
        raise RuntimeError("worker lost the database")

    monkeypatch.setattr(tasks, "run_task", boom)
    with pytest.raises(RuntimeError):
        tasks.run_company("11111111-1111-1111-1111-111111111111")
    assert done == [True]  # unchanged: a run that raised is not "completed"


def test_a_failing_purge_surfaces_as_a_task_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """Retention failure is detectable: the task raises, so Celery's own failure counter
    (`hrms_celery_task_failures_total{task="automation.purge_company"}`, alerted on by
    `AutomationRetentionFailing`) moves; nothing swallows it."""

    def boom(coro: Any) -> Any:
        coro.close()
        raise RuntimeError("delete failed")

    monkeypatch.setattr(tasks, "run_task", boom)
    with pytest.raises(RuntimeError):
        tasks.purge_company("11111111-1111-1111-1111-111111111111")
