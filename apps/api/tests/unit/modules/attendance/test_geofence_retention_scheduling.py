"""The scheduled location-attempt purge, without a database."""

from typing import Any

import pytest

from hrms.core.celery_app import celery_app
from hrms.modules.attendance import face_cleanup, tasks


def test_beat_schedule_contains_the_purge() -> None:
    entry = celery_app.conf.beat_schedule["attendance-run-geofence-retention"]
    assert entry["task"] == "attendance.run_geofence_retention"


def test_the_purge_fans_out_per_company(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    async def fake_ids() -> list[str]:
        return ["c1", "c2"]

    monkeypatch.setattr(face_cleanup, "_all_company_ids", fake_ids)
    monkeypatch.setattr(
        tasks,
        "dispatch_per_company",
        lambda task, ids, *a: seen.update(task=task.name, ids=list(ids)) or len(seen["ids"]),
    )

    assert tasks.run_geofence_retention() == 2
    assert seen == {"task": "attendance.purge_geofence_attempts_company", "ids": ["c1", "c2"]}
