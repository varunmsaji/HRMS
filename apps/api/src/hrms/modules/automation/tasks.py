"""Celery tasks for the Automation Centre.

Same two-tier shape as the attendance and leave jobs: one no-argument Beat entry point lists the
active companies and queues one per-company task each, so one company's failure never blocks
another's. `automation.run_due` runs every 15 minutes; the company-local time check is in
`engine.py`. Beat has no leader election, so every task here tolerates being fired twice: the
engine's idempotency keys, leases and row locks make the second run a no-op.
"""

from uuid import UUID

from sqlalchemy import select

from hrms.core.celery_app import (
    COMPANY_TASK_LIMITS,
    FANOUT_TASK_LIMITS,
    IDEMPOTENT_TASK_OPTIONS,
    celery_app,
    dispatch_per_company,
)
from hrms.core.db.models.identity import Company
from hrms.core.db.session import run_task, session_scope
from hrms.modules.automation import (
    catalogue,  # noqa: F401 - registers the templates
    engine,
    heartbeat,
)


async def _list_active_company_ids() -> list[UUID]:
    async with session_scope() as session:
        stmt = select(Company.id).where(Company.status.in_(("TRIAL", "ACTIVE")))
        return list((await session.execute(stmt)).scalars().all())


@celery_app.task(name="automation.run_company", **COMPANY_TASK_LIMITS)  # type: ignore[untyped-decorator]
def run_company(company_id: str) -> dict[str, object]:
    summary = run_task(engine.run_company(UUID(company_id)))
    heartbeat.record_completion()  # reached only when the run finished without raising
    return {
        "rules_considered": summary.rules_considered,
        "rules_run": summary.rules_run,
        "skipped": summary.skipped,
        "outcomes": summary.outcomes,
    }


@celery_app.task(name="automation.run_due", **FANOUT_TASK_LIMITS)  # type: ignore[untyped-decorator]
def run_due() -> int:
    """Beat-scheduled every 15 minutes."""
    queued = dispatch_per_company(run_company, run_task(_list_active_company_ids()))
    heartbeat.record_tick(queued)
    return queued


@celery_app.task(  # type: ignore[untyped-decorator]
    name="automation.purge_company", **COMPANY_TASK_LIMITS, **IDEMPOTENT_TASK_OPTIONS
)
def purge_company(company_id: str) -> int:
    return run_task(engine.purge_company(UUID(company_id)))


@celery_app.task(name="automation.run_retention", **FANOUT_TASK_LIMITS)  # type: ignore[untyped-decorator]
def run_retention() -> int:
    """Beat-scheduled daily: drops execution history older than the retention period."""
    return dispatch_per_company(purge_company, run_task(_list_active_company_ids()))
