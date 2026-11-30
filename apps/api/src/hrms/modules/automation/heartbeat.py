"""Automation Centre heartbeats.

`health.scheduler_heartbeat` proves Beat, the broker and a worker are alive. It does not prove that
`automation.run_due` ran, that it queued any company, or that a company's run finished. These two
keys do, one stage each, and `hrms.ops.job_health` reads them (so the host monitor and the
`/metrics` gauges see them too). A Redis problem here is logged and swallowed: monitoring must
never fail the task it observes.
"""

from datetime import UTC, datetime

import redis

from hrms.core.celery_app import AUTOMATION_COMPLETION_KEY, AUTOMATION_TICK_KEY
from hrms.core.config.settings import get_settings
from hrms.core.observability.logging import get_logger, safe_error, safe_log

_logger = get_logger(__name__)
#: Kept for a day so a long outage still shows when the last good run was.
_TTL_SECONDS = 86_400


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
