"""Background-job health check for operators and the host monitor (mission Phases 7 and 10).

    docker compose -f docker-compose.prod.yml exec -T worker python -m hrms.ops.job_health

Prints one JSON document and exits 0 when every check passes, 1 when any check fails, and 2 when
the check itself could not run (Redis unreachable). It is strictly **read-only**: `LLEN` and
`LINDEX` never consume, move, or delete a message, so it is safe to run against a queue that
holds a backlog awaiting reconciliation (see the execution report, decision D-B).

Checks (thresholds are provisional until a production baseline exists; override by env):

* `scheduler_heartbeat` — age of the last `health.scheduler_heartbeat` run. Stale means Beat is
  not scheduling, the broker is not delivering, or no worker is consuming.
  `HRMS_HEARTBEAT_MAX_AGE_SECONDS` (default 300).
* `automation_tick`, `automation_dispatched`, `automation_completion` - the Automation Centre, one
  stage each, because a running Celery process is not proof that automation works: the last time
  `automation.run_due` ran, how many companies it queued (0 means it found none to run), and the
  last time any company's `automation.run_company` finished without raising.
  `HRMS_AUTOMATION_MAX_AGE_SECONDS` (default 1800: two missed 15-minute ticks). A key that has
  never been written reads as failing, which is expected for up to one tick after a deploy.
* `automation_continuing_idle` - a large company's daily check is worked through over several
  ticks (stored `PENDING`, "continuing"); the engine leaves a marker per such check (see
  `modules/automation/heartbeat.py`) refreshed on every tick that carries it forward. This is the
  longest time since any continuing check last moved: a healthy one is refreshed every 15 minutes,
  so a long idle time means a worker stopped carrying it. `HRMS_AUTOMATION_STALLED_SECONDS`
  (default 3600). Normal continuation never fails this check. The report also lists, per template,
  how many checks are continuing and the oldest, for `/metrics`.
* `queue_depth:<queue>` — messages waiting. `HRMS_QUEUE_MAX_DEPTH` (default 100).
* `queue_oldest_age:<queue>` — age of the oldest waiting message, from the `hrms_enqueued_at`
  header the publisher adds. Messages published before that header existed report `null` age
  and are counted under `unknown_age`. `HRMS_QUEUE_MAX_AGE_SECONDS` (default 600).
"""

import json
import os
import sys
import time
from collections.abc import Iterator
from datetime import datetime
from typing import Any, Protocol, cast

import redis

from hrms.core.celery_app import (
    AUTOMATION_COMPLETION_KEY,
    AUTOMATION_TICK_KEY,
    ENQUEUED_AT_HEADER,
    SCHEDULER_HEARTBEAT_KEY,
    celery_app,
)
from hrms.core.config.settings import get_settings


class _SyncRedis(Protocol):
    """The three read-only commands used here (redis-py's own stubs union every return type
    with `Awaitable`)."""

    def get(self, name: str) -> bytes | None: ...
    def scan_iter(self, match: str) -> Iterator[bytes]: ...
    def llen(self, name: str) -> int: ...
    def lindex(self, name: str, index: int) -> bytes | None: ...


def _threshold(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


def _queue_names() -> list[str]:
    return sorted(q.name for q in (celery_app.conf.task_queues or ()))


def _oldest_age(client: _SyncRedis, queue: str, now: float) -> float | None:
    # kombu's Redis transport LPUSHes and BRPOPs, so the oldest message is the last element.
    raw = client.lindex(queue, -1)
    if raw is None:
        return None
    try:
        headers = json.loads(raw).get("headers") or {}
        enqueued = float(headers[ENQUEUED_AT_HEADER])
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    return round(max(0.0, now - enqueued), 1)


def _stamp(raw: bytes | None, now: float) -> tuple[float | None, int | None]:
    """`(age in seconds, count)` from `<iso time>` or `<iso time>|<count>`; `None` when unset or
    unreadable (an unreadable stamp must read as failing, never as fresh)."""
    if raw is None:
        return None, None
    head, _, tail = raw.decode(errors="replace").partition("|")
    try:
        age = round(now - datetime.fromisoformat(head).timestamp(), 1)
    except ValueError:
        return None, None
    try:
        count = int(tail) if tail else None
    except ValueError:
        count = None
    return age, count


def _continuing(client: _SyncRedis, now: float) -> dict[str, dict[str, float]]:
    """Per template: `count` of continuing checks, `oldest_seconds` since the first began
    continuing, and `idle_seconds`, the longest since any last moved. Read from the markers the
    engine leaves (`modules/automation/heartbeat.py`); a marker that cannot be read is skipped and
    a Redis failure reads as "none", never as an error, so this can only under-report."""
    from hrms.modules.automation.heartbeat import CONTINUING_PREFIX

    scan = getattr(client, "scan_iter", None)
    if scan is None:
        return {}
    out: dict[str, dict[str, float]] = {}
    try:
        for key in scan(match=f"{CONTINUING_PREFIX}*"):
            raw = client.get(key.decode() if isinstance(key, bytes) else str(key))
            if raw is None:
                continue
            try:
                doc = json.loads(raw)
                template = str(doc["t"])
                first = datetime.fromisoformat(doc["first"]).timestamp()
                last = datetime.fromisoformat(doc["last"]).timestamp()
            except (ValueError, KeyError, TypeError):
                continue
            row = out.setdefault(template, {"count": 0, "oldest_seconds": 0.0, "idle_seconds": 0.0})
            row["count"] += 1
            row["oldest_seconds"] = max(row["oldest_seconds"], round(max(0.0, now - first), 1))
            row["idle_seconds"] = max(row["idle_seconds"], round(max(0.0, now - last), 1))
    except (redis.RedisError, OSError):
        return {}
    return out


def collect(
    *,
    app_client: _SyncRedis,
    broker_client: _SyncRedis,
    now: float | None = None,
) -> dict[str, Any]:
    now = time.time() if now is None else now
    max_heartbeat = _threshold("HRMS_HEARTBEAT_MAX_AGE_SECONDS", 300)
    max_depth = _threshold("HRMS_QUEUE_MAX_DEPTH", 100)
    max_age = _threshold("HRMS_QUEUE_MAX_AGE_SECONDS", 600)
    checks: list[dict[str, Any]] = []

    raw_beat = app_client.get(SCHEDULER_HEARTBEAT_KEY)
    beat_age: float | None = None
    if raw_beat is not None:
        beat_age = round(now - datetime.fromisoformat(raw_beat.decode()).timestamp(), 1)
    checks.append({
        "name": "scheduler_heartbeat",
        "ok": beat_age is not None and beat_age <= max_heartbeat,
        "value": beat_age,
        "threshold": max_heartbeat,
    })  # fmt: skip

    max_automation = _threshold("HRMS_AUTOMATION_MAX_AGE_SECONDS", 1800)
    tick_age, dispatched = _stamp(app_client.get(AUTOMATION_TICK_KEY), now)
    done_age, _ = _stamp(app_client.get(AUTOMATION_COMPLETION_KEY), now)
    checks.append({
        "name": "automation_tick",
        "ok": tick_age is not None and tick_age <= max_automation,
        "value": tick_age,
        "threshold": max_automation,
    })  # fmt: skip
    checks.append({
        "name": "automation_dispatched",
        # Unknown (no tick yet) is the tick check's failure, not a second one.
        "ok": dispatched is None or dispatched > 0,
        "value": dispatched,
        "threshold": 1,
    })  # fmt: skip
    checks.append({
        "name": "automation_completion",
        "ok": done_age is not None and done_age <= max_automation,
        "value": done_age,
        "threshold": max_automation,
    })  # fmt: skip

    max_stalled = _threshold("HRMS_AUTOMATION_STALLED_SECONDS", 3600)
    continuing = _continuing(app_client, now)
    idle = max((row["idle_seconds"] for row in continuing.values()), default=None)
    checks.append({
        "name": "automation_continuing_idle",
        "ok": idle is None or idle <= max_stalled,
        "value": idle,
        "threshold": max_stalled,
    })  # fmt: skip

    queues: dict[str, Any] = {}
    for queue in _queue_names():
        depth = int(broker_client.llen(queue))
        oldest = _oldest_age(broker_client, queue, now) if depth else None
        queues[queue] = {
            "depth": depth,
            "oldest_age_seconds": oldest,
            "unknown_age": depth > 0 and oldest is None,
        }
        checks.append(
            {"name": f"queue_depth:{queue}", "ok": depth <= max_depth, "value": depth,
             "threshold": max_depth}
        )  # fmt: skip
        checks.append(
            {"name": f"queue_oldest_age:{queue}", "ok": oldest is None or oldest <= max_age,
             "value": oldest, "threshold": max_age}
        )  # fmt: skip

    return {
        "ok": all(c["ok"] for c in checks),
        "checked_at": datetime.fromtimestamp(now).astimezone().isoformat(),
        "checks": checks,
        "queues": queues,
        "continuing": continuing,
    }


def main() -> int:
    settings = get_settings()
    app_client = redis.Redis.from_url(settings.redis_url, socket_timeout=5)
    broker_client = redis.Redis.from_url(settings.celery_broker, socket_timeout=5)
    try:
        report = collect(
            app_client=cast(_SyncRedis, app_client), broker_client=cast(_SyncRedis, broker_client)
        )
    except (redis.RedisError, OSError) as exc:
        print(json.dumps({"ok": False, "error": "redis_unavailable", "type": type(exc).__name__}))
        return 2
    finally:
        app_client.close()
        broker_client.close()
    print(json.dumps(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
