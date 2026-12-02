"""Gate 2: a continuing daily check can be seen moving, or not moving.

A large company's check is worked through over several ticks (stored `PENDING`, "continuing").
The engine leaves one marker per such check in the application Redis; `job_health` turns the
markers into per-template numbers and one check, and `/metrics` exposes them as gauges. These
tests use in-memory stand-ins for Redis: a healthy continuation must never fail the check, a
stalled one must, and nothing here can raise into the work being observed.
"""

import json
import re
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
import redis

from hrms.core.celery_app import (
    AUTOMATION_COMPLETION_KEY,
    AUTOMATION_TICK_KEY,
    SCHEDULER_HEARTBEAT_KEY,
)
from hrms.core.observability import scrape
from hrms.modules.automation import heartbeat
from hrms.modules.automation.heartbeat import CONTINUING_PREFIX
from hrms.ops import job_health

NOW = 1_800_000_000.0


def _iso(age: float) -> str:
    return datetime.fromtimestamp(NOW - age, UTC).isoformat()


def _marker(template: str, *, first_age: float, last_age: float) -> bytes:
    return json.dumps({"t": template, "first": _iso(first_age), "last": _iso(last_age)}).encode()


class _Redis:
    """The read commands `job_health` uses, over a dict; `scan_iter` as redis-py's."""

    def __init__(self, values: dict[str, bytes] | None = None, *, fail_scan: bool = False) -> None:
        self.values = dict(values or {})
        self.fail_scan = fail_scan

    def get(self, name: str) -> bytes | None:
        return self.values.get(name)

    def scan_iter(self, match: str) -> Any:
        if self.fail_scan:
            raise redis.ConnectionError("down")
        prefix = match.rstrip("*")
        return iter([k.encode() for k in self.values if k.startswith(prefix)])

    def llen(self, name: str) -> int:
        return 0

    def lindex(self, name: str, index: int) -> bytes | None:
        return None

    # the write side, for the marker functions
    def set(self, name: str, value: str, ex: int | None = None) -> None:
        self.values[name] = value.encode()

    def delete(self, name: str) -> None:
        self.values.pop(name, None)

    def close(self) -> None:
        pass


def _key(rule: UUID | None = None) -> str:
    return f"{CONTINUING_PREFIX}{rule or uuid4()}"


# -------------------------------------------------------------------------------- the markers


def test_a_marker_keeps_when_the_check_first_continued_and_when_it_last_moved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _Redis()
    monkeypatch.setattr(heartbeat, "_client", lambda: fake)
    rule = uuid4()
    heartbeat.record_continuing(rule, "MISSING_PUNCH")
    first = json.loads(fake.values[f"{CONTINUING_PREFIX}{rule}"])
    heartbeat.record_continuing(rule, "MISSING_PUNCH")
    again = json.loads(fake.values[f"{CONTINUING_PREFIX}{rule}"])
    assert first["t"] == again["t"] == "MISSING_PUNCH"
    assert again["first"] == first["first"]  # when it began is kept ...
    assert again["last"] >= first["last"]  # ... when it last moved is refreshed
    heartbeat.clear_continuing(rule)
    assert f"{CONTINUING_PREFIX}{rule}" not in fake.values


def test_the_marker_holds_no_person_and_only_ids_in_its_key() -> None:
    doc = json.loads(_marker("PENDING_APPROVAL", first_age=10, last_age=5))
    assert set(doc) == {"t", "first", "last"}


def test_a_redis_failure_never_raises_into_the_work_being_observed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Broken(_Redis):
        def get(self, name: str) -> bytes | None:
            raise redis.ConnectionError("down")

        def delete(self, name: str) -> None:
            raise redis.ConnectionError("down")

    monkeypatch.setattr(heartbeat, "_client", lambda: Broken())
    heartbeat.record_continuing(uuid4(), "PROBATION_ENDING")  # no exception
    heartbeat.clear_continuing(uuid4())  # no exception


def test_an_unreadable_earlier_marker_is_replaced_not_fatal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rule = uuid4()
    fake = _Redis({f"{CONTINUING_PREFIX}{rule}": b"not json"})
    monkeypatch.setattr(heartbeat, "_client", lambda: fake)
    heartbeat.record_continuing(rule, "MISSING_PUNCH")
    assert json.loads(fake.values[f"{CONTINUING_PREFIX}{rule}"])["t"] == "MISSING_PUNCH"


# ----------------------------------------------------------------------------- job_health reads


def test_markers_become_per_template_counts_oldest_and_idle_times() -> None:
    client = _Redis(
        {
            _key(): _marker("MISSING_PUNCH", first_age=7200, last_age=300),
            _key(): _marker("MISSING_PUNCH", first_age=1800, last_age=60),
            _key(): _marker("PENDING_APPROVAL", first_age=900, last_age=900),
        }
    )
    got = job_health._continuing(client, NOW)  # type: ignore[arg-type]
    assert got["MISSING_PUNCH"] == {"count": 2, "oldest_seconds": 7200.0, "idle_seconds": 300.0}
    assert got["PENDING_APPROVAL"] == {"count": 1, "oldest_seconds": 900.0, "idle_seconds": 900.0}


def test_unreadable_markers_are_skipped_and_a_redis_error_reads_as_none() -> None:
    client = _Redis(
        {_key(): b"{", _key(): b'{"t": "X"}', _key(): _marker("A", first_age=5, last_age=5)}
    )
    assert list(job_health._continuing(client, NOW)) == ["A"]  # type: ignore[arg-type]
    assert job_health._continuing(_Redis(fail_scan=True), NOW) == {}  # type: ignore[arg-type]

    class NoScan:
        def get(self, name: str) -> bytes | None:
            return None

    assert job_health._continuing(NoScan(), NOW) == {}  # type: ignore[arg-type]


def _check(markers: dict[str, bytes], now: float = NOW) -> dict[str, Any]:
    client = _Redis(
        {
            SCHEDULER_HEARTBEAT_KEY: _iso(5).encode(),
            AUTOMATION_TICK_KEY: f"{_iso(5)}|3".encode(),
            AUTOMATION_COMPLETION_KEY: _iso(5).encode(),
            **markers,
        }
    )
    report = job_health.collect(app_client=client, broker_client=client, now=now)  # type: ignore[arg-type]
    return {"ok": report["ok"], **{c["name"]: c for c in report["checks"]}, "report": report}


def test_a_healthy_continuation_never_fails_the_check() -> None:
    # moved 10 minutes ago, continuing for five hours: slow, but moving
    got = _check({_key(): _marker("MISSING_PUNCH", first_age=18_000, last_age=600)})
    assert got["automation_continuing_idle"]["ok"] is True
    assert got["automation_continuing_idle"]["value"] == 600.0
    assert got["ok"] is True


def test_a_continuation_nobody_has_carried_forward_for_over_an_hour_fails_the_check() -> None:
    got = _check({_key(): _marker("MISSING_PUNCH", first_age=9000, last_age=7200)})
    assert got["automation_continuing_idle"]["ok"] is False
    assert got["automation_continuing_idle"]["value"] == 7200.0
    assert got["automation_continuing_idle"]["threshold"] == 3600
    assert got["ok"] is False


def test_the_longest_idle_check_decides_and_none_continuing_is_fine() -> None:
    got = _check(
        {
            _key(): _marker("A", first_age=100, last_age=60),
            _key(): _marker("B", first_age=9000, last_age=5000),
        }
    )
    assert got["automation_continuing_idle"]["value"] == 5000.0 and got["ok"] is False
    none = _check({})
    assert (
        none["automation_continuing_idle"]["ok"] is True
        and none["automation_continuing_idle"]["value"] is None
    )
    assert none["report"]["continuing"] == {}


def test_the_stalled_threshold_can_be_overridden(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HRMS_AUTOMATION_STALLED_SECONDS", "120")
    got = _check({_key(): _marker("A", first_age=900, last_age=600)})
    assert got["automation_continuing_idle"]["ok"] is False


# --------------------------------------------------------------------------- /metrics exposition


async def test_the_exposition_carries_the_continuing_gauges_without_any_identifier(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    report = {
        "ok": True,
        "checks": [],
        "queues": {},
        "continuing": {
            "MISSING_PUNCH": {"count": 2, "oldest_seconds": 7200.0, "idle_seconds": 300.0},
            "PENDING_APPROVAL": {"count": 1, "oldest_seconds": 900.0, "idle_seconds": 900.0},
        },
    }

    async def no_db() -> Any:
        return None, None

    monkeypatch.setattr(scrape, "_probe_database", no_db)
    monkeypatch.setattr(scrape, "_probe_redis_sync", lambda _url: None)
    monkeypatch.setattr(scrape, "_probe_jobs_sync", lambda: report)
    scrape.reset_cache()
    text = (await scrape.render_metrics()).decode()
    scrape.reset_cache()
    assert 'hrms_automation_continuing_sweeps{template="MISSING_PUNCH"} 2.0' in text
    assert 'hrms_automation_continuing_oldest_seconds{template="MISSING_PUNCH"} 7200.0' in text
    assert 'hrms_automation_continuing_idle_seconds{template="PENDING_APPROVAL"} 900.0' in text
    assert not re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", text)


async def test_without_any_continuing_check_the_gauges_are_absent_not_zero(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def no_db() -> Any:
        return None, None

    monkeypatch.setattr(scrape, "_probe_database", no_db)
    monkeypatch.setattr(scrape, "_probe_redis_sync", lambda _url: None)
    monkeypatch.setattr(
        scrape, "_probe_jobs_sync", lambda: {"ok": True, "checks": [], "queues": {}}
    )
    scrape.reset_cache()
    text = (await scrape.render_metrics()).decode()
    scrape.reset_cache()
    assert "hrms_automation_continuing" not in text
