"""The Automation Centre's Celery wiring: Beat entries, task registration, fan-out."""

import entrypoints.worker  # noqa: F401 - registers every module's tasks
from celery.schedules import crontab

from hrms.core.celery_app import celery_app
from hrms.core.task_policy import NO_RETRY_TASKS
from hrms.modules.automation import tasks


def test_beat_runs_the_scheduler_every_fifteen_minutes() -> None:
    entry = celery_app.conf.beat_schedule["automation-run-due"]
    assert entry["task"] == "automation.run_due"
    assert entry["schedule"] == crontab(minute="*/15")


def test_retention_is_scheduled_daily() -> None:
    entry = celery_app.conf.beat_schedule["automation-run-retention"]
    assert entry["task"] == "automation.run_retention"


def test_every_automation_task_is_registered_and_classified() -> None:
    names = {n for n in celery_app.tasks if n.startswith("automation.")}
    assert names == {
        "automation.run_due",
        "automation.run_company",
        "automation.run_retention",
        "automation.purge_company",
    }
    for name in names:
        task = celery_app.tasks[name]
        assert bool(getattr(task, "autoretry_for", ())) != (name in NO_RETRY_TASKS), name


def test_the_message_sending_task_never_auto_retries() -> None:
    assert not getattr(celery_app.tasks["automation.run_company"], "autoretry_for", ())


def test_run_due_queues_one_task_per_active_company(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from uuid import uuid4

    ids = [uuid4(), uuid4(), uuid4()]
    queued: list[str] = []

    async def fake_ids() -> list:  # type: ignore[type-arg]
        return ids

    monkeypatch.setattr(tasks, "_list_active_company_ids", fake_ids)
    monkeypatch.setattr(tasks.run_company, "delay", lambda company_id: queued.append(company_id))
    assert tasks.run_due() == 3
    assert queued == [str(i) for i in ids]


def test_retention_housekeeps_every_company_not_only_active_ones(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from uuid import uuid4

    ids = [uuid4(), uuid4()]
    queued: list[str] = []

    async def fake_ids() -> list:  # type: ignore[type-arg]
        return ids

    async def never() -> list:  # type: ignore[type-arg]
        raise AssertionError("the active-company list must not decide who is housekept")

    monkeypatch.setattr(tasks, "_list_all_company_ids", fake_ids)
    monkeypatch.setattr(tasks, "_list_active_company_ids", never)
    monkeypatch.setattr(tasks.purge_company, "delay", lambda company_id: queued.append(company_id))
    assert tasks.run_retention() == 2
    assert queued == [str(i) for i in ids]
