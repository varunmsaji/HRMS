"""Automation Centre heartbeats and continuing-sweep markers.

`health.scheduler_heartbeat` proves Beat, the broker and a worker are alive. It does not prove that
`automation.run_due` ran, that it queued any company, or that a company's run finished. These two
keys do, one stage each, and `hrms.ops.job_health` reads them (so the host monitor and the
`/metrics` gauges see them too). A Redis problem here is logged and swallowed: monitoring must
never fail the task it observes.

**Continuing-sweep markers (Gate 2).** A large company's daily check is worked through over several
ticks and is stored as `PENDING` while it continues. That is healthy as long as each tick carries
it forward, and a problem when nothing does. The database cannot answer "which checks are
continuing, and when did one last move?" across companies without a bypass role, so the engine
leaves one small marker per rule in the application Redis, the same place the heartbeats live:
`hrms:automation:continuing:<rule id>` = `{"t": template, "first": iso, "last": iso}`. It is
written each time a run ends with the check still continuing, and removed when the check finishes,
expires or its rule is switched off; it expires by itself after two days. `hrms.ops.job_health`
turns the markers into per-template numbers (how many are continuing, the oldest, and the longest
since any moved) for `/metrics`. Ids are only in the key, never in a metric. If Redis is lost the
markers are lost and stalled-continuation detection is blind until the next continuing run: it
fails open, it never raises, and it is not the record of truth (the database is).
"""

import asyncio
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import redis

from hrms.core.celery_app import AUTOMATION_COMPLETION_KEY, AUTOMATION_TICK_KEY
from hrms.core.config.settings import get_settings
from hrms.core.observability.logging import get_logger, safe_error, safe_log

_logger = get_logger(__name__)
#: Kept for a week so a long outage still shows when the last good run was. A longer life only
#: postpones the day the completion gauge disappears; it does not replace
#: `AutomationCompletionMissing` (an `absent()` rule), which also covers a flushed Redis where
#: the key never comes back.
_TTL_SECONDS = 604_800
#: Key prefix of the continuing-sweep markers (see the module docstring), and how long one lives if
#: nothing refreshes or removes it.
CONTINUING_PREFIX = "hrms:automation:continuing:"
_CONTINUING_TTL_SECONDS = 172_800


def _write(key: str, value: str) -> None:
    try:
        client = redis.Redis.from_url(get_settings().redis_url, socket_timeout=5)
        try:
            client.set(key, value, ex=_TTL_SECONDS)
        finally:
            client.close()
    except Exception as exc:  # noqa: BLE001 - monitoring never fails the task it observes
        safe_log(_logger.warning, "automation.heartbeat_failed", key=key, **safe_error(exc))


def record_tick(dispatched: int) -> None:
    """`automation.run_due` ran and queued `dispatched` per-company tasks."""
    _write(AUTOMATION_TICK_KEY, f"{datetime.now(UTC).isoformat()}|{int(dispatched)}")


def record_completion() -> None:
    """One company's `automation.run_company` finished without raising."""
    _write(AUTOMATION_COMPLETION_KEY, datetime.now(UTC).isoformat())


def _client() -> "redis.Redis":
    return redis.Redis.from_url(get_settings().redis_url, socket_timeout=5)


def record_continuing(rule_id: UUID, template: str) -> None:
    """This rule's daily check ended a run still continuing: keep when it first did, and now."""
    key = f"{CONTINUING_PREFIX}{rule_id}"
    now = datetime.now(UTC).isoformat()
    try:
        client = _client()
        try:
            first = now
            raw: Any = client.get(key)
            if raw is not None:
                try:
                    first = str(json.loads(bytes(raw)).get("first") or now)
                except (ValueError, AttributeError):
                    first = now
            client.set(
                key,
                json.dumps({"t": template, "first": first, "last": now}),
                ex=_CONTINUING_TTL_SECONDS,
            )
        finally:
            client.close()
    except Exception as exc:  # noqa: BLE001 - monitoring never fails the work it observes
        safe_log(
            _logger.warning, "automation.heartbeat_failed", key="continuing", **safe_error(exc)
        )


def clear_continuing(rule_id: UUID) -> None:
    """The check finished, expired or its rule was switched off: it is no longer continuing."""
    try:
        client = _client()
        try:
            client.delete(f"{CONTINUING_PREFIX}{rule_id}")
        finally:
            client.close()
    except Exception as exc:  # noqa: BLE001
        safe_log(
            _logger.warning, "automation.heartbeat_failed", key="continuing", **safe_error(exc)
        )


async def arecord_continuing(rule_id: UUID, template: str) -> None:
    await asyncio.to_thread(record_continuing, rule_id, template)


async def aclear_continuing(rule_id: UUID) -> None:
    await asyncio.to_thread(clear_continuing, rule_id)
