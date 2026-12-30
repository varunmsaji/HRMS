"""Platform console: "Issues & health" (`/v1/platform/issues`, `/v1/platform/health`). Super admin
only, because issues come from the same log files as `/platform/logs`; opening the list is logged
the same way.

Health covers what the API can see from inside its own container. It cannot see other containers,
nginx, the biometric receiver or backups, and it is down when the server is: the host monitor
(`infra/monitoring/hrms_monitor.sh`) and an outside uptime check cover those."""

import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID

import anyio
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.config.settings import get_settings
from hrms.core.db.models.identity import Company
from hrms.core.db.session import get_session
from hrms.core.observability import scrape
from hrms.core.observability.issues import collect_issues
from hrms.core.observability.logging import resolve_log_dir
from hrms.core.observability.security_events import security_event
from hrms.core.tenancy.context import current_request_id
from hrms.modules.health.service import HealthService
from hrms.modules.identity.schemas import build_meta
from hrms.modules.platform.models import EmailLog, EmailOutbox
from hrms.modules.platform.security import PlatformPrincipal, require_super_admin
from hrms.shared.pagination import DataEnvelope

router = APIRouter(prefix="/platform", tags=["platform"])
Principal = Annotated[PlatformPrincipal, Depends(require_super_admin)]
Session = Annotated[AsyncSession, Depends(get_session, scope="function")]

DISK_WARNING_PERCENT = 85
#: An e-mail is normally sent within a minute; the sweep that retries runs every minute.
EMAIL_LATE_AFTER = timedelta(minutes=15)
RESTART_NOTICE = timedelta(hours=24)


class IssueCompany(BaseModel):
    id: UUID | str
    name: str | None  # None: the company no longer exists
    count: int


class IssueOut(BaseModel):
    id: str
    kind: Literal["server", "job", "app", "email", "slow"]
    severity: Literal["error", "warning"]
    service: str
    event: str
    error: str | None
    where: str | None
    count: int
    first_seen: datetime | None
    last_seen: datetime | None
    reference: str | None
    request_id: str | None
    companies: list[IssueCompany]
    #: Records that do not say which company they belong to.
    count_without_company: int
    users: int


class IssuesOut(BaseModel):
    enabled: bool  # False: this server writes no log files, so the list means nothing
    since: datetime
    issues: list[IssueOut]
    truncated: bool


class HealthCheckOut(BaseModel):
    key: str
    status: Literal["ok", "warning", "problem", "unknown"]
    value: float | None = None
    limit: float | None = None
    at: datetime | None = None


class HealthOut(BaseModel):
    checked_at: datetime
    checks: list[HealthCheckOut]


def _meta() -> object:
    return build_meta(current_request_id() or "unknown")


@router.get("/issues")
async def list_issues(
    principal: Principal,
    session: Session,
    days: Annotated[int, Query(ge=1, le=30)] = 7,
    company_id: UUID | None = None,
) -> DataEnvelope[IssuesOut]:
    settings = get_settings()
    directory = resolve_log_dir(settings.log_dir)
    since = datetime.now(UTC) - timedelta(days=days)
    enabled = settings.log_to_files and directory.is_dir()
    issues = []
    truncated = False
    if enabled:
        report = await anyio.to_thread.run_sync(
            lambda: collect_issues(
                directory, since=since, company_id=str(company_id) if company_id else None
            )
        )
        issues, truncated = report.issues, report.truncated
    security_event(
        "platform.issues_viewed", platform_admin=principal.username, filtered=company_id is not None
    )
    names = await _company_names(session, {c for issue in issues for c in issue.companies})
    data = IssuesOut(
        enabled=enabled,
        since=since,
        truncated=truncated,
        issues=[
            IssueOut(
                id=i.id,
                kind=i.kind,  # type: ignore[arg-type]
                severity=i.severity,  # type: ignore[arg-type]
                service=i.service,
                event=i.event,
                error=i.error,
                where=i.where,
                count=i.count,
                first_seen=_time(i.first_seen),
                last_seen=_time(i.last_seen),
                reference=i.reference,
                request_id=i.request_id,
                companies=[
                    IssueCompany(id=c, name=names.get(c), count=n)
                    for c, n in sorted(i.companies.items(), key=lambda item: -item[1])
                ],
                count_without_company=i.count - sum(i.companies.values()),
                users=len(i.users),
            )
            for i in issues
        ],
    )
    return DataEnvelope(data=data, meta=_meta())  # type: ignore[arg-type]


def _time(stamp: str) -> datetime | None:
    try:
        return datetime.fromisoformat(stamp)
    except ValueError:
        return None


async def _company_names(session: AsyncSession, ids: set[str]) -> dict[str, str]:
    valid = []
    for value in ids:
        try:
            valid.append(UUID(value))
        except ValueError:
            continue
    if not valid:
        return {}
    rows = await session.execute(select(Company.id, Company.name).where(Company.id.in_(valid)))
    return {str(row.id): row.name for row in rows}


@router.get("/health")
async def platform_health(_p: Principal, session: Session) -> DataEnvelope[HealthOut]:
    now = datetime.now(UTC)
    ready = await HealthService().check_ready()
    checks = [
        HealthCheckOut(key="database", status="ok" if ready.database == "ok" else "problem"),
        HealthCheckOut(key="redis", status="ok" if ready.redis == "ok" else "problem"),
    ]
    checks += _job_checks(await anyio.to_thread.run_sync(scrape.probe_jobs))
    checks += await _email_checks(session, now)
    checks += _host_checks(now)
    return DataEnvelope(data=HealthOut(checked_at=now, checks=checks), meta=_meta())  # type: ignore[arg-type]


def _job_checks(report: dict[str, Any] | None) -> list[HealthCheckOut]:
    if report is None:
        return [HealthCheckOut(key="background_jobs", status="unknown")]
    return [
        HealthCheckOut(
            key=c["name"],
            status="ok" if c["ok"] else "problem",
            value=c["value"],
            limit=c["threshold"],
        )
        for c in report["checks"]
    ]


async def _email_checks(session: AsyncSession, now: datetime) -> list[HealthCheckOut]:
    late = select(func.count()).where(
        EmailOutbox.status == "PENDING", EmailOutbox.created_at < now - EMAIL_LATE_AFTER
    )
    failed = select(func.count()).where(
        EmailLog.status == "FAILED", EmailLog.created_at >= now - timedelta(hours=24)
    )
    try:
        late_count = int((await session.execute(late)).scalar_one())
        failed_count = int((await session.execute(failed)).scalar_one())
    except (SQLAlchemyError, TimeoutError, OSError):  # the database check already says it is down
        return [HealthCheckOut(key="emails", status="unknown")]
    return [
        HealthCheckOut(
            key="emails_late", status="problem" if late_count else "ok", value=late_count, limit=0
        ),
        HealthCheckOut(
            key="emails_failed_24h",
            status="warning" if failed_count else "ok",
            value=failed_count,
            limit=0,
        ),
    ]


def _host_checks(now: datetime) -> list[HealthCheckOut]:
    checks = []
    directory = resolve_log_dir(get_settings().log_dir)
    try:
        usage = shutil.disk_usage(directory if directory.exists() else Path("/"))
        used = round(100 * (usage.total - usage.free) / usage.total, 1)
        checks.append(
            HealthCheckOut(
                key="disk_used_percent",
                status="problem" if used > DISK_WARNING_PERCENT else "ok",
                value=used,
                limit=DISK_WARNING_PERCENT,
            )
        )
    except (OSError, ZeroDivisionError):
        checks.append(HealthCheckOut(key="disk_used_percent", status="unknown"))
    started = _server_started_at()
    if started is not None:
        recent = now - started < RESTART_NOTICE
        checks.append(
            HealthCheckOut(key="server_started", status="warning" if recent else "ok", at=started)
        )
    return checks


def _server_started_at() -> datetime | None:
    """When the machine (not this container) booted. Linux only."""
    try:
        for line in Path("/proc/stat").read_text().splitlines():
            if line.startswith("btime "):
                return datetime.fromtimestamp(int(line.split()[1]), UTC)
    except (OSError, ValueError, IndexError):
        return None
    return None
