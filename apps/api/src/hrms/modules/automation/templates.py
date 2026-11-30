"""Automation templates: code, versioned like notification types.

A template says how to find the subjects a rule applies to and what to tell them. It never writes:
`find_subjects` runs in a read-only transaction (`engine.py`), so a template cannot change
attendance, leave, payroll or employment data even by mistake. Recipients are resolved on the
server from business data (`employee_user_id`, the reporting manager, the holders of a
permission), never from stored user-id lists. Message copy lives here, so an administrator who
edits a rule's parameters cannot inject text or markup into a notification.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date
from typing import Any, ClassVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.modules.notification.types import NotificationType

#: Pattern shared by every template's `local_time` field.
LOCAL_TIME_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d$"

#: Subjects one sweep will act on. Bounds a message storm from a bad rule or a bad query.
MAX_SUBJECTS_PER_SWEEP = 2000
#: Most subjects a dry run returns.
DRY_RUN_LIMIT = 50


class TemplateParams(BaseModel):
    """Parameters every template has. A template subclass adds its own, with `extra="forbid"` so
    an unknown key is a validation error rather than silently stored."""

    model_config = ConfigDict(extra="forbid")

    #: Company-local time of day after which the rule runs, `HH:MM`. The scheduler ticks every 15
    #: minutes, so the run starts at most one tick late.
    local_time: str = Field(default="09:00", pattern=LOCAL_TIME_PATTERN)


@dataclass(frozen=True)
class Subject:
    """One thing the rule acts on, for one period."""

    subject_type: str
    subject_id: UUID
    #: Idempotency period, e.g. the business date. The same subject + period is acted on once.
    period: str
    #: Login ids to notify, already resolved server-side.
    recipient_user_ids: tuple[UUID, ...]
    #: Small, non-sensitive values the message needs. Never stored.
    facts: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Message:
    title: str
    body: str
    action_url: str | None = None
    action_label: str | None = None
    entity_type: str | None = None
    entity_id: UUID | None = None
    metadata: dict[str, Any] | None = None


class AutomationTemplate(ABC):
    code: ClassVar[str]
    version: ClassVar[int] = 1
    title: ClassVar[str]
    description: ClassVar[str]
    #: Grouping label for the library screen.
    category: ClassVar[str] = "General"
    notification_type: ClassVar[NotificationType]
    params_model: ClassVar[type[TemplateParams]] = TemplateParams

    @abstractmethod
    async def find_subjects(
        self, session: AsyncSession, company_id: UUID, params: TemplateParams, business_date: date
    ) -> list[Subject]:
        """The subjects that qualify today. Read only; reuses the owning module's own reads."""

    @abstractmethod
    def build_message(self, subject: Subject, params: TemplateParams) -> Message:
        """The notification for one subject. Pure: no I/O."""


TEMPLATES: dict[str, AutomationTemplate] = {}


def register_template(template: AutomationTemplate) -> AutomationTemplate:
    if template.code in TEMPLATES and type(TEMPLATES[template.code]) is not type(template):
        raise ValueError(f"template code {template.code!r} is already registered")
    TEMPLATES[template.code] = template
    return template


def get_template(code: str) -> AutomationTemplate | None:
    return TEMPLATES.get(code)
