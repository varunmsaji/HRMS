"""Server-side geofence enforcement for self-service punches, and its admin surface.

`GeofenceService.enforce` is the only place a punch location is judged. It resolves the policy and
the applicable workplaces from trusted server data (the authenticated employee's assignment,
administrator-created authorisations, the published policy version) and never reads a company,
employee, workplace or threshold from the client. See `geofence.py` for the decision rules and the
limits of what a device-reported position proves."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import ColumnElement, and_, func, or_, select, true
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.audit.service import AuditService
from hrms.core.db.session import session_scope
from hrms.core.errors.base import NotFoundError, ValidationError
from hrms.core.observability.security_events import security_event
from hrms.core.rbac.types import DataScope
from hrms.modules.attendance.exceptions import (
    GeofenceRejectedError,
    WorkplaceAuthorizationExistsError,
)
from hrms.modules.attendance.geofence import (
    INSIDE,
    GeofenceDecision,
    GeofencePolicy,
    ReportedLocation,
    Workplace,
    decide,
    round_coordinate,
)
from hrms.modules.attendance.geofence_repository import GeofenceRepository, in_force_on
from hrms.modules.attendance.geofence_schemas import (
    EmployeeWithoutWorkplaceRead,
    EmployeeWorkplaceRead,
    EmployeeWorkplacesRead,
    GeofenceWorkplaceRead,
    WorkplaceAuthorizationBulkResult,
    WorkplaceAuthorizationUpdate,
    workplace_status,
)
from hrms.modules.attendance.models import EmployeeWorkplaceAuthorization, GeofenceAttempt
from hrms.modules.attendance.repository import AttendancePolicyRepository
from hrms.modules.attendance.resolution import PolicyResolutionService
from hrms.modules.attendance.schemas import GeofenceDecisionRead, PunchLocation
from hrms.shared.business_time import business_today
from hrms.shared.timezone import resolve_zoneinfo

_DISABLED = GeofencePolicy(mode="DISABLED", max_accuracy_m=100, max_age_seconds=60)

#: Sources that are self-service punches and therefore geofenced. `ADMIN` (HR on behalf) and
#: `REGULARIZATION` are corrections by an authorised person and are never location-checked.
GEOFENCED_SOURCES = frozenset({"WEB", "FACE"})

#: Employees who are expected to punch.
_LIVE_STATUSES = ("ACTIVE", "PROBATION", "ON_NOTICE")


def usable_branch() -> ColumnElement[bool]:
    """A branch people can punch at: active, with coordinates and a radius. The one definition
    used by enforcement, the employee's own list and the missing-workplace list."""
    from hrms.modules.organisation.models import Branch

    return and_(
        Branch.is_active.is_(True),
        Branch.deleted_at.is_(None),
        Branch.latitude.is_not(None),
        Branch.longitude.is_not(None),
        Branch.geofence_radius_m.is_not(None),
    )


class GeofenceEvaluation:
    """Result of `enforce`: the policy in force, the decision, and the workplace name (for the
    response only — never persisted as text)."""

    __slots__ = ("decision", "policy", "workplace_name")

    def __init__(
        self, policy: GeofencePolicy, decision: GeofenceDecision, workplace_name: str | None
    ) -> None:
        self.policy = policy
        self.decision = decision
        self.workplace_name = workplace_name

    @property
    def active(self) -> bool:
        return self.policy.mode != "DISABLED"

    @property
    def punched_at(self) -> tuple[UUID, str] | None:
        """The workplace (id, name) the punch was made at. Only an INSIDE decision has one: for
        every other outcome `decision.branch_id` is merely the nearest workplace."""
        if self.decision.outcome != INSIDE:
            return None
        if self.decision.branch_id is None or self.workplace_name is None:
            return None
        return self.decision.branch_id, self.workplace_name

    def to_read(self) -> GeofenceDecisionRead | None:
        if not self.active:
            return None
        d = self.decision
        return GeofenceDecisionRead(
            mode=self.policy.mode,
            outcome=d.outcome,
            accepted=d.allowed,
            workplace_name=self.workplace_name,
            distance_m=d.distance_m,
            radius_m=d.radius_m,
            accuracy_m=d.accuracy_m,
        )


class GeofenceService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = GeofenceRepository()
        self._audit = AuditService()

    # -- trusted inputs ----------------------------------------------------------------------

    async def resolve_policy(
        self, company_id: UUID, employee_id: UUID, today: datetime
    ) -> GeofencePolicy:
        """The geofence settings of the employee's resolved attendance policy version. No policy
        (incomplete configuration) means DISABLED — punching behaves exactly as before. The
        lookup date is the UTC calendar date of the punch, the same documented approximation the
        rest of the punch path uses before shift resolution (WD-30)."""
        resolution = await PolicyResolutionService(self._session).resolve(
            company_id, "ATTENDANCE_POLICY", employee_id=employee_id, target_date=today.date()
        )
        if (
            resolution.config_incomplete
            or resolution.resolved_policy_id is None
            or resolution.resolved_version_id is None
        ):
            return _DISABLED
        version = await AttendancePolicyRepository().get_version(
            self._session,
            company_id=company_id,
            policy_id=resolution.resolved_policy_id,
            version_id=resolution.resolved_version_id,
        )
        if version is None:
            return _DISABLED
        return GeofencePolicy(
            mode=version.geofence_mode,
            max_accuracy_m=version.geofence_max_accuracy_m,
            max_age_seconds=version.geofence_max_age_seconds,
        )

    async def visible_employee_ids(
        self, company_id: UUID, scope: DataScope, caller_employee_id: UUID | None
    ) -> frozenset[UUID] | None:
        """The employees whose workplaces the caller may see and change; None = the whole company.
        Any approved workplace of the company may be given to them: people are what is scoped."""
        from hrms.modules.attendance.service import _resolve_visible_employee_ids

        return await _resolve_visible_employee_ids(
            self._session, company_id, scope, caller_employee_id
        )

    async def company_timezone(self, company_id: UUID) -> str:
        from hrms.modules.organisation.service import OrganisationService

        return (await OrganisationService(self._session).get_company_profile(company_id)).timezone

    async def company_today(self, company_id: UUID) -> date:
        return business_today(await self.company_timezone(company_id))

    async def resolve_workplaces(
        self, company_id: UUID, employee_id: UUID, now: datetime, *, direction: str
    ) -> list[Workplace]:
        """Active, same-company branches with a complete geofence that apply to this employee:
        the branch on their assignment plus administrator-granted extras. Never client-chosen.

        Dates are the company's own. A punch OUT may also use a workplace that applied yesterday,
        so someone whose access ended with a night shift can still sign out after midnight."""
        from hrms.modules.employee.service import EmployeeAssignmentService
        from hrms.modules.organisation.models import Branch

        zone = resolve_zoneinfo(await self.company_timezone(company_id))
        today = now.astimezone(zone).date()
        days = [today] if direction == "IN" else [today, today - timedelta(days=1)]
        branch_ids: set[UUID] = set(
            await self._repo.authorized_branch_ids(
                self._session, company_id=company_id, employee_id=employee_id, days=days
            )
        )
        for day in days:
            assignment = await EmployeeAssignmentService(self._session).get_assignment_as_of(
                company_id, employee_id, day
            )
            if assignment is not None and assignment.branch_id is not None:
                branch_ids.add(assignment.branch_id)
        if not branch_ids:
            return []
        rows = (
            await self._session.execute(
                select(Branch).where(
                    Branch.company_id == company_id,
                    Branch.id.in_(branch_ids),
                    usable_branch(),
                )
            )
        ).scalars()
        workplaces: list[Workplace] = []
        for b in rows:
            # The query above already excludes rows with missing coordinates/radius; the checks
            # make that invariant explicit for the type checker and for any future query change.
            if b.latitude is None or b.longitude is None or b.geofence_radius_m is None:
                continue
            workplaces.append(
                Workplace(
                    branch_id=b.id,
                    name=b.name,
                    latitude=float(b.latitude),
                    longitude=float(b.longitude),
                    radius_m=float(b.geofence_radius_m),
                )
            )
        return workplaces

    # -- decision ----------------------------------------------------------------------------

    async def evaluate(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        direction: str,
        location: PunchLocation | None,
        location_error: str | None,
        now: datetime | None = None,
    ) -> GeofenceEvaluation:
        now = now or datetime.now(UTC)
        policy = await self.resolve_policy(company_id, employee_id, now)
        if policy.mode == "DISABLED":
            return GeofenceEvaluation(
                policy,
                decide(policy=policy, location=None, client_error=None, workplaces=[], now=now),
                None,
            )
        workplaces = await self.resolve_workplaces(
            company_id, employee_id, now, direction=direction
        )
        reported = (
            ReportedLocation(
                latitude=location.latitude,
                longitude=location.longitude,
                accuracy_m=location.accuracy_m,
                captured_at=location.captured_at,
            )
            if location is not None
            else None
        )
        decision = decide(
            policy=policy,
            location=reported,
            client_error=location_error,
            workplaces=workplaces,
            now=now,
        )
        names = {w.branch_id: w.name for w in workplaces}
        name = names.get(decision.branch_id) if decision.branch_id is not None else None
        return GeofenceEvaluation(policy, decision, name)

    def _attempt_data(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        direction: str,
        source: str,
        evaluation: GeofenceEvaluation,
        location: PunchLocation | None,
        location_error: str | None,
        punch_id: UUID | None,
        now: datetime,
    ) -> dict[str, Any]:
        d = evaluation.decision
        return {
            "id": uuid4(),
            "company_id": company_id,
            "employee_id": employee_id,
            "punch_id": punch_id,
            "direction": direction,
            "source": source,
            "mode": evaluation.policy.mode,
            "outcome": d.outcome,
            "accepted": d.allowed,
            "branch_id": d.branch_id,
            "distance_m": d.distance_m,
            "radius_m": d.radius_m,
            "accuracy_m": d.accuracy_m,
            # Rounded to ~11 m; kept only so HR can review a dispute (see GeofenceAttempt).
            "latitude": round_coordinate(location.latitude) if location else None,
            "longitude": round_coordinate(location.longitude) if location else None,
            "captured_at": location.captured_at if location else None,
            "client_error": location_error,
            "created_at": now,
        }

    async def enforce(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        direction: str,
        source: str,
        location: PunchLocation | None,
        location_error: str | None,
        actor_user_id: UUID | None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> GeofenceEvaluation:
        """Judge the punch location. Returns the evaluation when the punch may proceed; raises
        `GeofenceRejectedError` otherwise, after recording the rejected attempt and an audit event
        in their own transaction (the request transaction rolls back with the error). A rejected
        attempt never creates a punch."""
        now = datetime.now(UTC)
        evaluation = await self.evaluate(
            company_id,
            employee_id,
            direction=direction,
            location=location,
            location_error=location_error,
            now=now,
        )
        if evaluation.decision.allowed:
            return evaluation

        d = evaluation.decision
        attempt = self._attempt_data(
            company_id,
            employee_id,
            direction=direction,
            source=source,
            evaluation=evaluation,
            location=location,
            location_error=location_error,
            punch_id=None,
            now=now,
        )
        async with session_scope(company_id=str(company_id)) as audit_session:
            await self._repo.insert_attempt(audit_session, data=attempt)
            await self._audit.record(
                audit_session,
                company_id=company_id,
                actor_user_id=actor_user_id,
                action="PUNCH_REJECTED_GEOFENCE",
                entity_type="employee",
                entity_id=employee_id,
                after={
                    "reason": d.outcome,
                    "direction": direction,
                    "source": source,
                    "distance_m": d.distance_m,
                    "radius_m": d.radius_m,
                    "accuracy_m": d.accuracy_m,
                    "attempt_id": str(attempt["id"]),
                },
                ip=ip_address,
                user_agent=user_agent,
            )
        security_event(
            "punch.rejected",
            level="warning",
            reason=d.outcome,
            company_id=str(company_id),
            employee_id=str(employee_id),
        )
        raise GeofenceRejectedError(
            d.outcome,
            distance_m=d.distance_m,
            radius_m=d.radius_m,
            accuracy_m=d.accuracy_m,
            workplace_name=evaluation.workplace_name,
        )

    async def record_accepted(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        direction: str,
        source: str,
        evaluation: GeofenceEvaluation,
        location: PunchLocation | None,
        location_error: str | None,
        punch_id: UUID,
    ) -> None:
        """Persist the evaluation next to the punch it allowed (same transaction). A no-op when
        the policy is DISABLED. Under OPTIONAL this also records non-INSIDE outcomes that did not
        block, so HR can see what REQUIRED would have done before turning it on."""
        if not evaluation.active:
            return
        await self._repo.insert_attempt(
            self._session,
            data=self._attempt_data(
                company_id,
                employee_id,
                direction=direction,
                source=source,
                evaluation=evaluation,
                location=location,
                location_error=location_error,
                punch_id=punch_id,
                now=datetime.now(UTC),
            ),
        )

    # -- admin: extra workplace authorisations ------------------------------------------------

    async def add_authorization(
        self,
        company_id: UUID,
        *,
        visible: frozenset[UUID] | None,
        employee_id: UUID,
        branch_id: UUID,
        today: date,
        effective_from: date | None = None,
        effective_to: date | None = None,
        actor_user_id: UUID | None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeWorkplaceAuthorization:
        self._require_not_over(effective_to, today)
        await self._require_employees(company_id, {employee_id}, visible)
        await self._require_usable_branches(company_id, {branch_id})
        try:
            async with self._session.begin_nested():
                row = await self._repo.insert_authorization(
                    self._session,
                    data={
                        "id": uuid4(),
                        "company_id": company_id,
                        "employee_id": employee_id,
                        "branch_id": branch_id,
                        "effective_from": effective_from,
                        "effective_to": effective_to,
                        "created_by_user_id": actor_user_id,
                    },
                )
        except IntegrityError as exc:
            raise WorkplaceAuthorizationExistsError() from exc
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="WORKPLACE_AUTHORIZATION_ADDED",
            entity_type="employee",
            entity_id=employee_id,
            after=self._grant_audit(row),
            ip=ip_address,
            user_agent=user_agent,
        )
        return row

    @staticmethod
    def _grant_audit(row: EmployeeWorkplaceAuthorization) -> dict[str, Any]:
        return {
            "branch_id": str(row.branch_id),
            "authorization_id": str(row.id),
            "effective_from": row.effective_from.isoformat() if row.effective_from else None,
            "effective_to": row.effective_to.isoformat() if row.effective_to else None,
        }

    @staticmethod
    def _require_not_over(effective_to: date | None, today: date) -> None:
        if effective_to is not None and effective_to < today:
            raise ValidationError("The end date must be today or later")

    async def _require_employees(
        self, company_id: UUID, employee_ids: set[UUID], visible: frozenset[UUID] | None
    ) -> None:
        """Unknown, another company's and out-of-scope employees all give the same 404."""
        from hrms.modules.employee.models import Employee

        if visible is not None and not employee_ids <= visible:
            raise NotFoundError("Employee not found")

        found = await self._session.execute(
            select(Employee.id).where(
                Employee.company_id == company_id, Employee.id.in_(employee_ids)
            )
        )
        if set(found.scalars()) != employee_ids:
            raise NotFoundError("Employee not found")

    async def _require_usable_branches(self, company_id: UUID, branch_ids: set[UUID]) -> None:
        from hrms.modules.organisation.models import Branch

        found = (
            await self._session.execute(
                select(Branch.id, usable_branch().label("usable")).where(
                    Branch.company_id == company_id,
                    Branch.id.in_(branch_ids),
                    Branch.deleted_at.is_(None),
                )
            )
        ).all()
        if {row.id for row in found} != branch_ids:
            raise NotFoundError("Workplace not found")
        if not all(row.usable for row in found):
            raise ValidationError(
                "The workplace must be active and have coordinates and a radius configured"
            )

    async def update_authorization(
        self,
        company_id: UUID,
        authorization_id: UUID,
        patch: WorkplaceAuthorizationUpdate,
        *,
        visible: frozenset[UUID] | None,
        today: date,
        actor_user_id: UUID | None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeWorkplaceAuthorization:
        """Change the dates. An end date in the past is allowed. Yesterday still permits a punch OUT
        today (see `resolve_workplaces`); removing the authorisation stops both at once."""
        row = await self._repo.get_authorization(
            self._session, company_id=company_id, authorization_id=authorization_id
        )
        if row is None or (visible is not None and row.employee_id not in visible):
            raise NotFoundError("Authorization not found")
        sent = patch.model_fields_set
        start = patch.effective_from if "effective_from" in sent else row.effective_from
        end = patch.effective_to if "effective_to" in sent else row.effective_to
        if start is not None and end is not None and end < start:
            raise ValidationError("The end date must be on or after the start date")
        if (start, end) == (row.effective_from, row.effective_to):
            return row
        if end is None or end >= today:
            await self._require_usable_branches(company_id, {row.branch_id})
        before = self._grant_audit(row)
        await self._repo.set_authorization_dates(
            self._session, row=row, effective_from=start, effective_to=end
        )
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="WORKPLACE_AUTHORIZATION_UPDATED",
            entity_type="employee",
            entity_id=row.employee_id,
            before=before,
            after=self._grant_audit(row),
            ip=ip_address,
            user_agent=user_agent,
        )
        return row

    async def bulk_add_authorizations(
        self,
        company_id: UUID,
        *,
        visible: frozenset[UUID] | None,
        employee_ids: set[UUID],
        branch_ids: set[UUID],
        effective_from: date | None,
        effective_to: date | None,
        today: date,
        actor_user_id: UUID | None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> WorkplaceAuthorizationBulkResult:
        """Give every employee every workplace, all or nothing. Access someone already has, now
        or from a later date, is never changed: a bulk action must not shorten it."""
        self._require_not_over(effective_to, today)
        await self._require_employees(company_id, employee_ids, visible)
        await self._require_usable_branches(company_id, branch_ids)
        # Sorted so two overlapping bulk requests take row locks in the same order.
        pairs = [(e, b) for e in sorted(employee_ids) for b in sorted(branch_ids)]
        created, renewed = await self._repo.bulk_grant(
            self._session,
            company_id=company_id,
            rows=[
                {
                    "id": uuid4(),
                    "company_id": company_id,
                    "employee_id": employee_id,
                    "branch_id": branch_id,
                    "effective_from": effective_from,
                    "effective_to": effective_to,
                    "created_by_user_id": actor_user_id,
                }
                for employee_id, branch_id in pairs
            ],
            effective_from=effective_from,
            effective_to=effective_to,
            today=today,
        )
        for employee_id in sorted({e for e, _ in created | renewed}):
            await self._audit.record(
                self._session,
                company_id=company_id,
                actor_user_id=actor_user_id,
                action="WORKPLACE_AUTHORIZATION_BULK_ADDED",
                entity_type="employee",
                entity_id=employee_id,
                after={
                    "created_branch_ids": sorted(str(b) for e, b in created if e == employee_id),
                    "renewed_branch_ids": sorted(str(b) for e, b in renewed if e == employee_id),
                    "effective_from": effective_from.isoformat() if effective_from else None,
                    "effective_to": effective_to.isoformat() if effective_to else None,
                },
                ip=ip_address,
                user_agent=user_agent,
            )
        return WorkplaceAuthorizationBulkResult(
            created=len(created),
            renewed=len(renewed),
            unchanged=len(pairs) - len(created) - len(renewed),
        )

    async def remove_authorization(
        self,
        company_id: UUID,
        authorization_id: UUID,
        *,
        visible: frozenset[UUID] | None,
        actor_user_id: UUID | None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        row = await self._repo.get_authorization(
            self._session, company_id=company_id, authorization_id=authorization_id
        )
        if row is None or (visible is not None and row.employee_id not in visible):
            raise NotFoundError("Authorization not found")
        await self._repo.delete_authorization(
            self._session, company_id=company_id, authorization_id=authorization_id
        )
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="WORKPLACE_AUTHORIZATION_REMOVED",
            entity_type="employee",
            entity_id=row.employee_id,
            before=self._grant_audit(row),
            ip=ip_address,
            user_agent=user_agent,
        )

    async def purge_expired_attempts(self, company_id: UUID, retention_days: int) -> int:
        """Delete attempt rows older than the retention window; returns the number removed."""
        if retention_days < 1:
            raise ValidationError("retention_days must be at least 1")
        cutoff = datetime.now(UTC) - timedelta(days=retention_days)
        return await self._repo.purge_attempts_before(
            self._session, company_id=company_id, cutoff=cutoff
        )

    async def workplace_names(self, company_id: UUID, branch_ids: set[UUID]) -> dict[UUID, str]:
        """Current names of the given branches, for the attempt review list."""
        from hrms.modules.organisation.models import Branch

        if not branch_ids:
            return {}
        rows = await self._session.execute(
            select(Branch.id, Branch.name).where(
                Branch.company_id == company_id, Branch.id.in_(branch_ids)
            )
        )
        return {row.id: row.name for row in rows}

    # -- admin: reads -----------------------------------------------------------------------

    async def list_workplaces(
        self, company_id: UUID, *, visible: frozenset[UUID] | None
    ) -> list[GeofenceWorkplaceRead]:
        """Every workplace of the company; counts cover only the employees the caller may see."""
        from hrms.modules.employee.models import EmployeeAssignment
        from hrms.modules.organisation.models import Branch

        # SH-17: the company's today decides which assignments are current, not the UTC date.
        today = await self.company_today(company_id)
        branches = (
            (
                await self._session.execute(
                    select(Branch)
                    .where(Branch.company_id == company_id, Branch.deleted_at.is_(None))
                    .order_by(Branch.name, Branch.id)
                )
            )
            .scalars()
            .all()
        )
        assigned: dict[UUID, int] = {
            branch_id: count
            for branch_id, count in (
                await self._session.execute(
                    select(EmployeeAssignment.branch_id, func.count())
                    .where(
                        EmployeeAssignment.company_id == company_id,
                        EmployeeAssignment.deleted_at.is_(None),
                        EmployeeAssignment.branch_id.is_not(None),
                        EmployeeAssignment.effective_from <= today,
                        (EmployeeAssignment.effective_to.is_(None))
                        | (EmployeeAssignment.effective_to >= today),
                        true() if visible is None else EmployeeAssignment.employee_id.in_(visible),
                    )
                    .group_by(EmployeeAssignment.branch_id)
                )
            ).all()
            if branch_id is not None
        }
        authorized = await self._repo.authorization_counts_by_branch(
            self._session,
            company_id=company_id,
            today=today,
            include_upcoming=False,
            visible_employee_ids=visible,
        )
        return [
            GeofenceWorkplaceRead(
                branch_id=b.id,
                name=b.name,
                code=b.code,
                is_active=b.is_active,
                latitude=float(b.latitude) if b.latitude is not None else None,
                longitude=float(b.longitude) if b.longitude is not None else None,
                radius_m=b.geofence_radius_m,
                configured=(
                    b.latitude is not None
                    and b.longitude is not None
                    and b.geofence_radius_m is not None
                ),
                assigned_employee_count=assigned.get(b.id, 0),
                authorized_employee_count=authorized.get(b.id, 0),
            )
            for b in branches
        ]

    async def employee_workplaces(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        include_expired: bool,
        visible: frozenset[UUID] | None,
    ) -> EmployeeWorkplacesRead:
        """Where this employee may punch: the branch on their assignment, then the extras."""
        from hrms.modules.employee.service import EmployeeAssignmentService
        from hrms.modules.organisation.models import Branch

        await self._require_employees(company_id, {employee_id}, visible)
        today = await self.company_today(company_id)
        policy = await self.resolve_policy(company_id, employee_id, datetime.now(UTC))
        assignment = await EmployeeAssignmentService(self._session).get_assignment_as_of(
            company_id, employee_id, today
        )
        home_id = assignment.branch_id if assignment is not None else None
        grants, _ = await self._repo.list_authorizations(
            self._session, company_id=company_id, employee_id=employee_id, limit=1000
        )
        by_branch = {g.branch_id: g for g in grants}
        rows = (
            await self._session.execute(
                select(Branch, usable_branch().label("usable"))
                .where(
                    Branch.company_id == company_id,
                    Branch.id.in_({*by_branch, *([home_id] if home_id else [])}),
                    Branch.deleted_at.is_(None),
                )
                .order_by(Branch.name, Branch.id)
            )
        ).all()
        workplaces: list[EmployeeWorkplaceRead] = []
        for branch, usable in rows:
            grant = by_branch.get(branch.id)
            is_home = branch.id == home_id
            # The assigned branch is allowed whatever the dates on a leftover authorisation say.
            start = grant.effective_from if grant is not None and not is_home else None
            end = grant.effective_to if grant is not None and not is_home else None
            state = workplace_status(start, end, today)
            if state == "EXPIRED" and not include_expired:
                continue
            workplaces.append(
                EmployeeWorkplaceRead(
                    branch_id=branch.id,
                    name=branch.name,
                    city=branch.city,
                    address_line1=branch.address_line1,
                    is_assigned_branch=is_home,
                    authorization_id=grant.id if grant is not None else None,
                    effective_from=start,
                    effective_to=end,
                    status=state,
                    usable=usable,
                )
            )
        order = {"ACTIVE": 0, "UPCOMING": 1, "EXPIRED": 2}
        workplaces.sort(key=lambda w: (not w.is_assigned_branch, order[w.status]))
        return EmployeeWorkplacesRead(mode=policy.mode, workplaces=workplaces)

    async def employees_without_workplace(
        self, company_id: UUID, *, visible: frozenset[UUID] | None, limit: int, offset: int
    ) -> tuple[list[EmployeeWithoutWorkplaceRead], int]:
        """Working employees with no workplace they could punch at today. `mode` tells whether it
        matters: only under REQUIRED is their punch refused."""
        from hrms.modules.employee.models import Employee, EmployeeAssignment
        from hrms.modules.organisation.models import Branch

        today = await self.company_today(company_id)
        assigned = (
            select(EmployeeAssignment.id)
            .join(
                Branch,
                and_(
                    Branch.id == EmployeeAssignment.branch_id,
                    Branch.company_id == EmployeeAssignment.company_id,
                ),
            )
            .where(
                EmployeeAssignment.company_id == company_id,
                EmployeeAssignment.employee_id == Employee.id,
                EmployeeAssignment.deleted_at.is_(None),
                EmployeeAssignment.effective_from <= today,
                or_(
                    EmployeeAssignment.effective_to.is_(None),
                    EmployeeAssignment.effective_to >= today,
                ),
            )
        )
        granted = (
            select(EmployeeWorkplaceAuthorization.id)
            .join(
                Branch,
                and_(
                    Branch.id == EmployeeWorkplaceAuthorization.branch_id,
                    Branch.company_id == EmployeeWorkplaceAuthorization.company_id,
                ),
            )
            .where(
                EmployeeWorkplaceAuthorization.company_id == company_id,
                EmployeeWorkplaceAuthorization.employee_id == Employee.id,
                in_force_on(today),
            )
        )
        missing = select(
            Employee.id,
            Employee.employee_code,
            Employee.first_name,
            Employee.last_name,
            or_(assigned.exists(), granted.exists()).label("has_any"),
        ).where(
            Employee.company_id == company_id,
            Employee.deleted_at.is_(None),
            Employee.status.in_(_LIVE_STATUSES),
            true() if visible is None else Employee.id.in_(visible),
            ~assigned.where(usable_branch()).exists(),
            ~granted.where(usable_branch()).exists(),
        )
        total = (
            await self._session.execute(select(func.count()).select_from(missing.subquery()))
        ).scalar_one()
        rows = (
            await self._session.execute(
                missing.order_by(Employee.first_name, Employee.employee_code, Employee.id)
                .limit(limit)
                .offset(offset)
            )
        ).all()
        now = datetime.now(UTC)
        return [
            EmployeeWithoutWorkplaceRead(
                employee_id=row.id,
                employee_code=row.employee_code,
                name=" ".join(part for part in (row.first_name, row.last_name) if part),
                reason="WORKPLACE_NOT_USABLE" if row.has_any else "NO_WORKPLACE",
                mode=(await self.resolve_policy(company_id, row.id, now)).mode,
            )
            for row in rows
        ], total

    async def list_authorizations(
        self,
        *,
        company_id: UUID,
        visible: frozenset[UUID] | None,
        employee_id: UUID | None = None,
        branch_id: UUID | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> tuple[list[EmployeeWorkplaceAuthorization], int]:
        return await self._repo.list_authorizations(
            self._session,
            company_id=company_id,
            visible_employee_ids=visible,
            employee_id=employee_id,
            branch_id=branch_id,
            limit=limit,
            offset=offset,
        )

    async def list_attempts(
        self,
        *,
        company_id: UUID,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
        employee_id: UUID | None = None,
        accepted: bool | None = None,
        outcome: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[GeofenceAttempt], int]:
        """Recorded attempts, restricted to the employees the caller's data scope can see (a
        grant narrower than COMPANY must not expose other people's location history)."""
        from hrms.modules.attendance.service import _resolve_visible_employee_ids

        visible = await _resolve_visible_employee_ids(
            self._session, company_id, scope, caller_employee_id
        )
        return await self._repo.list_attempts(
            self._session,
            company_id=company_id,
            visible_employee_ids=visible,
            employee_id=employee_id,
            accepted=accepted,
            outcome=outcome,
            since=since,
            until=until,
            limit=limit,
            offset=offset,
        )
