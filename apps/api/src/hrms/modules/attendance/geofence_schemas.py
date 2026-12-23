"""Request/response models for the geofence administration surface."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

WorkplaceStatus = Literal["ACTIVE", "UPCOMING", "EXPIRED"]


def workplace_status(
    effective_from: date | None, effective_to: date | None, today: date
) -> WorkplaceStatus:
    """`today` is the company-local date, the same one a punch is judged by."""
    if effective_to is not None and effective_to < today:
        return "EXPIRED"
    if effective_from is not None and effective_from > today:
        return "UPCOMING"
    return "ACTIVE"


class GeofenceWorkplaceRead(BaseModel):
    """A branch viewed as a workplace geofence. Coordinates are edited through the branch screen
    (`PATCH /branches/{id}`); this is the attendance-side view with usage counts."""

    branch_id: UUID
    name: str
    code: str | None
    is_active: bool
    latitude: float | None
    longitude: float | None
    radius_m: int | None
    #: True when the branch has coordinates and a radius, i.e. can act as a geofence.
    configured: bool
    assigned_employee_count: int
    authorized_employee_count: int


class GeofencePolicyMeRead(BaseModel):
    """The caller's own location requirement, so the app knows whether to capture a fix before a
    punch. Informational: the server re-evaluates every punch and a client cannot loosen it."""

    mode: str
    max_accuracy_m: int
    max_age_seconds: int


class WorkplaceDates(BaseModel):
    """Inclusive company-local dates; null = open-ended on that side."""

    model_config = ConfigDict(extra="forbid")

    effective_from: date | None = None
    effective_to: date | None = None

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if (
            self.effective_from is not None
            and self.effective_to is not None
            and self.effective_to < self.effective_from
        ):
            raise ValueError("effective_to must be on or after effective_from")
        return self


class WorkplaceAuthorizationCreate(WorkplaceDates):
    employee_id: UUID
    branch_id: UUID


class WorkplaceAuthorizationUpdate(WorkplaceDates):
    """A field left out keeps its value; an explicit null clears it."""


class WorkplaceAuthorizationBulkCreate(WorkplaceDates):
    """Every employee gets every workplace."""

    employee_ids: list[UUID] = Field(min_length=1, max_length=200)
    branch_ids: list[UUID] = Field(min_length=1, max_length=20)


class WorkplaceAuthorizationBulkResult(BaseModel):
    created: int
    #: Expired authorisations that were given the new dates.
    renewed: int
    #: Already current or upcoming: left exactly as they were, dates included.
    unchanged: int


class WorkplaceAuthorizationRead(BaseModel):
    id: UUID
    employee_id: UUID
    branch_id: UUID
    effective_from: date | None = None
    effective_to: date | None = None
    status: WorkplaceStatus = "ACTIVE"
    created_by_user_id: UUID | None
    created_at: str


class EmployeeWorkplaceRead(BaseModel):
    """One workplace an employee may punch at. No coordinates: the employee can read this too."""

    branch_id: UUID
    name: str
    city: str | None
    address_line1: str | None
    #: The branch on the employee's assignment (always allowed, not an authorisation).
    is_assigned_branch: bool
    #: Set for an extra workplace; null when it is only the assigned branch.
    authorization_id: UUID | None
    effective_from: date | None
    effective_to: date | None
    status: WorkplaceStatus
    #: False when the branch is inactive or has no coordinates/radius: nobody can punch there.
    usable: bool


class EmployeeWorkplacesRead(BaseModel):
    #: The location check in the employee's attendance policy: DISABLED, OPTIONAL or REQUIRED.
    mode: str
    workplaces: list[EmployeeWorkplaceRead]


class EmployeeWithoutWorkplaceRead(BaseModel):
    employee_id: UUID
    employee_code: str
    name: str
    #: NO_WORKPLACE: nothing in force today (one may start later).
    #: WORKPLACE_NOT_USABLE: only inactive or unconfigured ones.
    reason: Literal["NO_WORKPLACE", "WORKPLACE_NOT_USABLE"]
    mode: str


class GeofenceAttemptRead(BaseModel):
    id: UUID
    employee_id: UUID
    punch_id: UUID | None
    direction: str
    source: str
    mode: str
    outcome: str
    accepted: bool
    branch_id: UUID | None
    #: Name of `branch_id`, the workplace nearest to the reported position.
    workplace_name: str | None = None
    distance_m: Decimal | None
    radius_m: Decimal | None
    accuracy_m: Decimal | None
    #: Rounded to 4 decimal places (~11 m) at write time; null when no fix was reported.
    latitude: Decimal | None
    longitude: Decimal | None
    captured_at: str | None
    client_error: str | None
    created_at: str


def _ts(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def attempt_to_read(row: Any, workplace_name: str | None = None) -> GeofenceAttemptRead:
    return GeofenceAttemptRead(
        id=row.id,
        employee_id=row.employee_id,
        punch_id=row.punch_id,
        direction=row.direction,
        source=row.source,
        mode=row.mode,
        outcome=row.outcome,
        accepted=row.accepted,
        branch_id=row.branch_id,
        workplace_name=workplace_name,
        distance_m=row.distance_m,
        radius_m=row.radius_m,
        accuracy_m=row.accuracy_m,
        latitude=row.latitude,
        longitude=row.longitude,
        captured_at=_ts(row.captured_at),
        client_error=row.client_error,
        created_at=_ts(row.created_at) or "",
    )


def authorization_to_read(row: Any, today: date) -> WorkplaceAuthorizationRead:
    return WorkplaceAuthorizationRead(
        id=row.id,
        employee_id=row.employee_id,
        branch_id=row.branch_id,
        effective_from=row.effective_from,
        effective_to=row.effective_to,
        status=workplace_status(row.effective_from, row.effective_to, today),
        created_by_user_id=row.created_by_user_id,
        created_at=_ts(row.created_at) or "",
    )
