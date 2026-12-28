"""The scheduled face enrollment reminder, without a database."""

from typing import Any

import pytest

from hrms.core.celery_app import celery_app
from hrms.modules.attendance import tasks


def test_beat_schedule_contains_the_reminder() -> None:
    entry = celery_app.conf.beat_schedule["attendance-run-face-enrollment-reminders"]
    assert entry["task"] == "attendance.run_face_enrollment_reminders"


def test_the_reminder_fans_out_per_company(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    async def fake_ids() -> list[str]:
        return ["c1", "c2"]

    monkeypatch.setattr(tasks, "_list_active_company_ids", fake_ids)
    monkeypatch.setattr(
        tasks,
        "dispatch_per_company",
        lambda task, ids, *a: seen.update(task=task.name, ids=list(ids)) or len(seen["ids"]),
    )

    assert tasks.run_face_enrollment_reminders() == 2
    assert seen == {
        "task": "attendance.send_face_enrollment_reminders_company",
        "ids": ["c1", "c2"],
    }
