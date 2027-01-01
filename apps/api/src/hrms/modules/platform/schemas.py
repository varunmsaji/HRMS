from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from hrms.core.auth.passwords import PASSWORD_MAX_LENGTH

CompanyStatus = Literal[
    "PENDING_APPROVAL", "TRIAL", "ACTIVE", "SUSPENDED", "REJECTED", "TERMINATED"
]

#: A mandatory, human-readable reason (stored in the audit trail and emailed to the company).
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]

PlatformRole = Literal["ADMIN", "SUPER_ADMIN"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PlatformLoginRequest(_Strict):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)

    @field_validator("username")
    @classmethod
    def _normalise(cls, value: str) -> str:
        return value.strip().lower()


class PlatformTokenData(BaseModel):
    access_token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_at: datetime
    username: str
    role: PlatformRole


class PlatformMe(BaseModel):
    username: str
    role: PlatformRole


class ReasonRequest(_Strict):
    reason: Reason


class OptionalReasonRequest(_Strict):
    reason: Reason | None = None


class TerminateRequest(_Strict):
    reason: Reason
    confirm_name: str = Field(min_length=1, max_length=200)


class SubscriptionPatch(_Strict):
    plan_code: str | None = Field(default=None, min_length=1, max_length=40)
    extend_trial_days: int | None = Field(default=None, ge=1, le=365)
    #: Explicit `null` clears the override; omit the key to leave it unchanged.
    seat_limit_override: int | None = Field(default=None, ge=1, le=1_000_000)
    reason: Reason | None = None


class CompanyListItem(BaseModel):
    id: UUID
    name: str
    status: CompanyStatus
    industry_code: str | None
    company_size: str | None
    created_at: datetime
    trial_ends_at: datetime | None
    admin_email: str | None
    admin_name: str | None


class SubscriptionInfo(BaseModel):
    plan_code: str
    plan_name: str
    status: str
    trial_ends_at: datetime | None
    seat_limit_override: int | None


class UsageInfo(BaseModel):
    employees: int
    active_users: int


class CompanyDetail(CompanyListItem):
    country_code: str
    timezone: str
    status_reason: str | None
    status_changed_at: datetime | None
    approved_at: datetime | None
    retention_until: datetime | None
    admin_locked: bool
    subscription: SubscriptionInfo | None
    usage: UsageInfo


class DayCount(BaseModel):
    day: date
    count: int


class DashboardData(BaseModel):
    counts_by_status: dict[str, int]
    total_companies: int
    pending_count: int
    oldest_pending_since: datetime | None
    #: Trials still running that end within 7 days.
    trials_expiring_within_7_days: int
    #: Trials past their end date. Nothing is restricted: a platform admin decides what to do.
    trials_ended_count: int
    #: Emails from the last 7 days whose newest attempt failed and that nothing is retrying. Only a
    #: super admin can open the email log, so it is null for a plain admin.
    failed_emails_count: int | None = None
    registrations_last_30_days: list[DayCount]
    registrations_total_30_days: int
    locked_company_admins: int
    active_platform_admins: int
    pending: list["CompanyListItem"]
    trials_expiring: list["CompanyListItem"]
    trials_ended: list["CompanyListItem"]
    retention_due: list["CompanyListItem"]
    recent_activity: list["PlatformAuditEntry"]


class AuditTextChange(BaseModel):
    before: str | None
    after: str | None


class AuditNumberChange(BaseModel):
    """Null is the plan's own limit (no override)."""

    before: int | None
    after: int | None


class AuditDateChange(BaseModel):
    #: Null when there was none, and on entries from before the old date was recorded.
    before: datetime | None
    after: datetime


class AuditDetails(BaseModel):
    """What an action changed. A null field was not part of it."""

    plan: AuditTextChange | None = None
    seat_limit: AuditNumberChange | None = None
    trial_ends_at: AuditDateChange | None = None
    #: The three below are sent to a super admin only.
    admin_username: str | None = None
    admin_role: str | None = None
    email_kind: str | None = None


class PlatformAuditEntry(BaseModel):
    id: UUID
    created_at: datetime
    actor_username: str | None
    action: str
    company_id: UUID | None
    company_name: str | None = None
    reason: str | None
    before_status: str | None
    after_status: str | None
    details: AuditDetails | None = None
    request_id: str | None


class PlanItem(BaseModel):
    code: str
    name: str
    description: str | None


class PlatformAdminItem(BaseModel):
    id: UUID
    username: str
    role: PlatformRole
    status: Literal["ACTIVE", "DISABLED"]
    locked: bool
    last_login_at: datetime | None
    created_at: datetime
    is_you: bool = False


class PlatformAdminCreate(_Strict):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    password: str = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)
    role: PlatformRole = "ADMIN"

    @field_validator("username")
    @classmethod
    def _lower(cls, value: str) -> str:
        return value.strip().lower()


class PlatformAdminPasswordReset(_Strict):
    password: str = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)
