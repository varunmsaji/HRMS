"""Request and response shapes for the Automation Centre API. Phase 1 has one channel (in-app), so
there is deliberately no channel or action field anywhere in these shapes."""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RuleRead(BaseModel):
    id: UUID
    template_code: str
    template_version: int
    enabled: bool
    params: dict[str, Any]
    #: Optimistic-concurrency token: send it back as `If-Match` on the next change.
    version: int
    updated_at: datetime


class LastRunRead(BaseModel):
    status: str
    business_date: date
    finished_at: datetime | None = None
    #: Counts only (`subjects`, `succeeded`, `failed`, ...), never people.
    summary: dict[str, Any] = Field(default_factory=dict)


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
    total: int
    truncated: bool
    items: list[DryRunItemRead]
    #: True when the caller may see how many people the rule would reach but not who they are
    #: (a branch-limited HR administrator). `items` is then empty.
    details_withheld: bool = False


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
    #: True when who the run acted on is hidden from this caller (`subject_id`/`subject_name`).
    details_withheld: bool = False


class StatsRead(BaseModel):
    days: int
    #: Per-person outcomes over the period, by status.
    by_status: dict[str, int]
    #: Rules whose latest run failed or only partly finished.
    rules_needing_attention: list[str]
