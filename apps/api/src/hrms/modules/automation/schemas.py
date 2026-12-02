"""Request and response shapes for the Automation Centre API. Phase 1 has one channel (in-app), so
there is deliberately no channel or action field anywhere in these shapes."""

from datetime import date, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class Visibility(StrEnum):
    """How much of the runs a caller may see (`router.visibility_of`).

    `FULL`: history, previews, counts and people (the company administrator). `STATUS`: only each
    rule's last-run status (a company-wide HR administrator). `NONE`: rule settings only (a
    branch-limited HR administrator or a branch manager)."""

    FULL = "full"
    STATUS = "status"
    NONE = "none"


class RuleRead(BaseModel):
    id: UUID
    template_code: str
    template_version: int
    enabled: bool
    params: dict[str, Any]
    #: Optimistic-concurrency token: send it back as `If-Match` on the next change.
    version: int
    updated_at: datetime
    #: True when the rule was saved under another template version than this build supports. The
    #: scheduler switched it off and will not run it until an administrator reviews the settings
    #: and turns it on again, which re-validates them and re-stamps the version.
    outdated: bool = False


class LastRunRead(BaseModel):
    status: str
    business_date: date
    finished_at: datetime | None = None
    #: Counts only (`subjects`, `succeeded`, `failed`, ...), never people. Empty unless the caller
    #: has `Visibility.FULL`.
    summary: dict[str, Any] = Field(default_factory=dict)
    #: Why the run did nothing, when it did not run (for example `no_valid_company_timezone`).
    skip_reason: str | None = None
    #: True when `business_date` is not the company's business date but the UTC day on which a
    #: missing or invalid company time zone was noticed. Show it as "noticed on ... (UTC)".
    date_is_utc_detection: bool = False


class TemplateRead(BaseModel):
    code: str
    version: int
    title: str
    description: str
    category: str
    notification_type: str
    #: JSON Schema of the parameters, for the form.
    param_schema: dict[str, Any]
    defaults: dict[str, Any]
    #: The company's time zone: what `local_time` is measured in.
    company_timezone: str
    #: False when the stored time zone is blank or unknown (shown as stored); rules cannot run.
    company_timezone_valid: bool = True
    rule: RuleRead | None = None
    last_run: LastRunRead | None = None


class RuleSave(BaseModel):
    """Saves a rule's parameters. A new rule starts disabled; turning it on is a separate step."""

    model_config = ConfigDict(extra="forbid")

    params: dict[str, Any] = Field(default_factory=dict)


class DryRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: Parameters to try. Defaults to the saved rule's, or the template defaults.
    params: dict[str, Any] | None = None


class DryRunItemRead(BaseModel):
    subject_type: str
    subject_id: UUID
    period: str
    recipient_count: int
    title: str
    body: str


class DryRunRead(BaseModel):
    """What the rule would do today. Nothing was sent or saved."""

    business_date: date
    #: People found. **At least** this many when `total_exact` is false.
    total: int
    #: `items` is only the first few of `total`.
    truncated: bool
    items: list[DryRunItemRead]
    #: `false` when the preview stopped before reading everyone (it is bounded to stay fast); the
    #: real daily check has no such limit. Never show `total` as a final figure then.
    total_exact: bool = True
    #: Why it stopped: `pages`, `time` or `timeout`.
    stopped_because: str | None = None
    pages_scanned: int = 0


class ExecutionTotals(BaseModel):
    """A daily check's figures across *all* of its runs that day, counted from the per-person rows
    themselves (never from the last run's own figures). `finished` is `succeeded + skipped + dead`;
    people still failing or waiting are `failed` and `pending`. People a run never reached have no
    row yet, so "how many remain" is only known once a run has read the last page."""

    succeeded: int = 0
    skipped: int = 0
    dead: int = 0
    failed: int = 0
    pending: int = 0
    finished: int = 0


class ExecutionRead(BaseModel):
    id: UUID
    template_code: str
    #: `RULE` for a rule's daily run, otherwise what the rule acted on.
    subject_type: str
    subject_id: UUID | None = None
    subject_name: str | None = None
    business_date: date
    status: str
    attempt: int
    skip_reason: str | None = None
    failure_code: str | None = None
    trace: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime
    #: As on `LastRunRead`: `business_date` is the UTC day a bad company time zone was noticed.
    date_is_utc_detection: bool = False
    #: Only on a daily check (`subject_type = RULE`): its people so far, over every run that day.
    totals: ExecutionTotals | None = None


class StatsRead(BaseModel):
    days: int
    #: Per-person outcomes over the period, by status. Empty unless `visibility` is `full`.
    by_status: dict[str, int]
    #: Rules whose latest run failed, only partly finished, or could not run (for example the
    #: company's time zone is not usable). Template codes only; never counts or people.
    rules_needing_attention: list[str]
    #: What this caller may see of runs. The screen hides what the API would refuse: History and
    #: Preview unless `full`, and every run status when `none`.
    visibility: Visibility = Visibility.FULL
