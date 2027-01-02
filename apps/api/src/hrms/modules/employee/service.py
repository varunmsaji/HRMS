"""Business logic for the employee module — E-01 (identity foundation), E-03 (employment
lifecycle), E-04 (employee assignment), E-06 (employee compensation), E-07 (employee
statutory), and E-08 (employee banking)."""

import hashlib
import hmac
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.audit.service import AuditService
from hrms.core.config.settings import Settings, get_settings
from hrms.core.crypto.service import PiiCryptoService
from hrms.core.db.locks import lock_employee_leave_dates, lock_reporting_hierarchy
from hrms.core.db.repositories.identity import IdentityRepository
from hrms.core.errors.base import ConflictError, NotFoundError, PermissionDeniedError
from hrms.core.observability.operations import logged_operation
from hrms.core.rbac.types import DataScope, DataScopeLevel
from hrms.core.storage import DocumentStorageService
from hrms.modules.employee.coverage import EmploymentCoverage, evaluate_employment_coverage
from hrms.modules.employee.document_validation import (
    content_disposition_attachment,
    safe_employee_document_object_key,
    sanitize_display_filename,
    sniff_document_content_type,
)
from hrms.modules.employee.exceptions import (
    AssignmentDatesOverlapError,
    AssignmentFieldsRequiredError,
    AssignmentShiftNotScheduledError,
    AssignmentVersionRequiredError,
    BankDatesOverlapError,
    BankVersionRequiredError,
    CompensationCurrencyMismatchError,
    CompensationDatesOverlapError,
    CompensationVersionRequiredError,
    DuplicateEmployeeCodeError,
    EmployeeCodeNotSequentialError,
    EmployeeDocumentTooLargeError,
    EmployeeNotOnProbationError,
    EmployeeSeatLimitExceededError,
    EmploymentChangeConflictsWithLeaveError,
    EmploymentDatesOverlapError,
    EmploymentNotActiveError,
    InactiveMasterDataReferenceError,
    InvalidBranchReferenceError,
    InvalidDepartmentReferenceError,
    InvalidDesignationReferenceError,
    InvalidEffectiveFromError,
    InvalidEmployeeDocumentTypeError,
    InvalidGradeReferenceError,
    InvalidLastWorkingDayError,
    InvalidLegalEntityReferenceError,
    InvalidReportingManagerError,
    InvalidShiftReferenceError,
    ManagerChangeRequiresConfirmationError,
    NoActiveEmploymentError,
    NomineePercentageExceededError,
    ShiftIdRequiredError,
    StaleResourceError,
    StatutoryDatesOverlapError,
    StatutoryVersionRequiredError,
    TaxRegimeSwitchNotAllowedError,
    UnsupportedEmployeeDocumentContentError,
)
from hrms.modules.employee.id_sequence import EmployeeIdSequence, sequence_continuing_from
from hrms.modules.employee.own_record import refuse_own_record_change
from hrms.modules.employee.repository import (
    REPORTEE_TREE_MAX_DEPTH,
    EmployeeAssignmentRepository,
    EmployeeBankRepository,
    EmployeeCompensationRepository,
    EmployeeDependentRepository,
    EmployeeDocumentRepository,
    EmployeeEducationRepository,
    EmployeeExperienceRepository,
    EmployeeRepository,
    EmployeeStatutoryRepository,
    EmploymentRepository,
)
from hrms.modules.employee.schemas import (
    EMPLOYEE_DOCUMENT_MAX_SIZE_BYTES,
    EMPLOYEE_DOCUMENT_TYPES,
    AssignmentCreate,
    AssignmentRead,
    BankCreate,
    BankRead,
    CompensationCreate,
    CompensationRead,
    DirectReportRead,
    EmployeeConfirmInput,
    EmployeeCreate,
    EmployeeDependentCreate,
    EmployeeDependentRead,
    EmployeeDocumentRead,
    EmployeeDocumentWithUrlRead,
    EmployeeEducationCreate,
    EmployeeEducationRead,
    EmployeeExperienceCreate,
    EmployeeExperienceRead,
    EmployeeIdCheckRead,
    EmployeeIdentityRead,
    EmployeeIdentityUpdate,
    EmployeeIdSequenceRead,
    EmployeeIdSequenceUpdate,
    EmployeeRead,
    EmployeeUpdate,
    EmploymentCreate,
    EmploymentRead,
    EmploymentTerminate,
    EmploymentUpdate,
    ManagerChangeImpactRead,
    PendingRequestCounts,
    StatutoryCreate,
    StatutoryRead,
    assignment_to_audit_dict,
    assignment_to_read,
    bank_to_audit_dict,
    bank_to_read,
    build_employee_update_values,
    build_employment_update_values,
    compensation_to_audit_dict,
    compensation_to_read,
    employee_dependent_to_audit_dict,
    employee_dependent_to_read,
    employee_document_to_audit_dict,
    employee_document_to_read,
    employee_document_to_read_with_url,
    employee_education_to_audit_dict,
    employee_education_to_read,
    employee_experience_to_audit_dict,
    employee_experience_to_read,
    employee_identity_to_audit_dict,
    employee_identity_to_read,
    employee_to_audit_dict,
    employee_to_read,
    employment_to_audit_dict,
    employment_to_read,
    statutory_to_audit_dict,
    statutory_to_read,
)
from hrms.shared.business_time import business_today
from hrms.shared.pagination import PageParams

if TYPE_CHECKING:
    from hrms.modules.employee.models import Employee, EmployeeBank, EmployeeDependent


def counts_total(counts: PendingRequestCounts) -> int:
    return counts.leave + counts.attendance_regularization + counts.overtime


def _impact_payload(counts: PendingRequestCounts) -> dict[str, Any]:
    return {
        "has_pending_requests": True,
        "total_pending_requests": counts_total(counts),
        "requests": counts.model_dump(),
    }


def _chained_version(expected_version: int | None) -> int:
    """Version for a new row in an effective-dated chain (assignment / compensation / statutory /
    bank). The row being closed is bumped to `expected_version + 1`, so the new row continues at
    `+ 2` rather than restarting at 1: a restart would let a stale `If-Match: 1` — already consumed
    by an earlier revision — match the *next* row, silently stacking one user's change on top of
    another's they never saw (ABA). `None` means there was no prior row: the chain starts at 1."""
    return 1 if expected_version is None else expected_version + 2


def _requested_sequence(body: EmployeeIdSequenceUpdate) -> EmployeeIdSequence:
    return EmployeeIdSequence(
        prefix=body.prefix,
        current_number=int(body.next_number) - 1,
        padding=len(body.next_number),
    )


class EmployeeService:
    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._repo = EmployeeRepository()
        self._assignment_repo = EmployeeAssignmentRepository()
        self._employment_repo = EmploymentRepository()
        self._audit = AuditService()
        self._crypto = PiiCryptoService(self._settings)

    async def resolve_visible_employee_ids(
        self,
        company_id: UUID,
        scope: DataScope,
        caller_employee_id: UUID | None,
        *,
        include_former: bool = False,
    ) -> frozenset[UUID] | None:
        """Turns a `core.rbac` `DataScope` (scope *levels* only — `core/rbac` cannot know about
        `employee_assignment`, `hrms.core` may not import `hrms.modules`,
        `apps/api/.importlinter`) into a concrete set of visible employee IDs. `None` means
        `COMPANY` scope — no filter, identical to this module's pre-data-scope behavior; a
        (possibly empty) `frozenset` means the caller may only see those specific employees.

        Public and reusable — this is the exact seam a future Attendance/Leave/Payroll module
        would call via `employee.service.EmployeeService` (Module Standard's cross-module
        `other_module.service` rule) to resolve "which employee IDs can this caller see," reusing
        this reporting-hierarchy logic rather than re-deriving it
        (`docs/modules/employee/25_EMPLOYEE_RBAC_DATA_SCOPE_IMPLEMENTATION_PLAN.md` §7).

        Union semantics for multiple granted levels (`RBAC_DATA_SCOPE_DECISIONS.md` Decision A /
        `25_...IMPLEMENTATION_PLAN.md` §12): `SELF` and `REPORTEES` are not nested (a manager's
        own ID is never a member of their own `REPORTEES` set), so a caller holding both grants
        (e.g. via two roles) must see the union, not just the "widest-sounding" level alone.
        `COMPANY` always short-circuits to "no filter," regardless of what else is granted, and
        regardless of `caller_employee_id`. `BRANCH` is independent of the REPORTEES/REPORTEE_TREE
        axis (a caller can hold both, e.g. REPORTEE_TREE for cross-branch reports plus BRANCH for
        the rest of their own branch) so it is resolved in its own, separately-unioned branch.

        Branch and reporting line are read as of the company's own current date
        (`EmployeeAssignmentRepository.placement_condition`): a transfer moves access on its
        effective date, and someone serving notice stays visible until their last day.

        `include_former` also returns people who have left a branch the caller is assigned to.
        Pass it only for reads and for deciding requests made before they left: everything else
        uses the default, which is what keeps a former employee's record read-only.
        """
        if DataScopeLevel.COMPANY in scope.levels:
            return None

        visible: set[UUID] = set()
        if scope.levels == {DataScopeLevel.SELF}:
            return frozenset({caller_employee_id}) if caller_employee_id else frozenset()
        today = await self._company_today(company_id)

        if DataScopeLevel.ASSIGNED_BRANCHES in scope.levels:
            # The admin-assigned branch list (`user_branch_access`), not the caller's own job
            # branch, and independent of `caller_employee_id`: an HR with no employee row still
            # sees these branches. A deactivated or deleted branch drops out; an empty list adds
            # nobody (fails closed, never the whole company).
            visible |= await self._assignment_repo.get_employee_ids_in_branches(
                self._session,
                company_id=company_id,
                branch_ids=await self._live_branch_ids(company_id, scope.branch_ids),
                as_of=today,
                include_former=include_former,
            )

        if DataScopeLevel.SELF in scope.levels and caller_employee_id is not None:
            visible.add(caller_employee_id)

        if caller_employee_id is not None:
            if DataScopeLevel.REPORTEE_TREE in scope.levels:
                # Superset of REPORTEES for the same root — no need to also run REPORTEES.
                visible |= await self._assignment_repo.get_reportee_tree_ids(
                    self._session,
                    company_id=company_id,
                    manager_employee_id=caller_employee_id,
                    as_of=today,
                )
            elif DataScopeLevel.REPORTEES in scope.levels:
                visible |= await self._assignment_repo.get_direct_report_ids(
                    self._session,
                    company_id=company_id,
                    manager_employee_id=caller_employee_id,
                    as_of=today,
                )

            if DataScopeLevel.BRANCH in scope.levels:
                caller_assignment = await self._assignment_repo.get_placement(
                    self._session,
                    company_id=company_id,
                    employee_id=caller_employee_id,
                    as_of=today,
                )
                # No current assignment, or one with no `branch_id` set, yields no BRANCH grant —
                # fails closed (no colleagues resolved), never an error and never COMPANY.
                if caller_assignment is not None and caller_assignment.branch_id is not None:
                    visible |= await self._assignment_repo.get_branch_colleague_ids(
                        self._session,
                        company_id=company_id,
                        branch_id=caller_assignment.branch_id,
                        as_of=today,
                    )

        # `caller_employee_id is None` with only SELF/REPORTEES/REPORTEE_TREE/BRANCH granted (no
        # Employee record for this user — Decisions doc, Decision B edge case): every branch
        # above is skipped, `visible` stays empty — fails closed, never falls back to COMPANY.
        return frozenset(visible)

    async def _live_branch_ids(
        self, company_id: UUID, branch_ids: frozenset[UUID]
    ) -> frozenset[UUID]:
        if not branch_ids:
            return frozenset()
        from hrms.modules.organisation.service import OrganisationService

        return await OrganisationService(self._session, self._settings).filter_active_branch_ids(
            company_id, branch_ids
        )

    async def is_employee_in_assigned_branches(
        self, company_id: UUID, employee_id: UUID, scope: DataScope
    ) -> bool:
        """Whether the employee's branch today is one of the caller's assigned, live branches.
        Someone who has left counts under their last branch, so requests they made before leaving
        can still be settled.
        HR-stage approvals use this for a caller whose `COMPANY` grant was narrowed to assigned
        branches (`DataScope.company_grant_restricted`); an employee with no current branch is
        in none."""
        if not scope.branch_ids:
            return False
        assignment = await self._assignment_repo.get_placement(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            as_of=await self._company_today(company_id),
            include_former=True,
        )
        if assignment is None or assignment.branch_id not in scope.branch_ids:
            return False
        return assignment.branch_id in await self._live_branch_ids(
            company_id, frozenset({assignment.branch_id})
        )

    async def employee_ids_in_assigned_branches(
        self, company_id: UUID, employee_ids: Iterable[UUID], scope: DataScope
    ) -> set[UUID]:
        """Bulk form of `is_employee_in_assigned_branches`, using the same number of queries
        however many employees there are."""
        if not scope.branch_ids:
            return set()
        current = await self._assignment_repo.placement_branch_ids(
            self._session,
            company_id=company_id,
            employee_ids=employee_ids,
            as_of=await self._company_today(company_id),
            include_former=True,
        )
        wanted = frozenset(b for b in current.values() if b is not None and b in scope.branch_ids)
        live = await self._live_branch_ids(company_id, wanted)
        return {e for e, b in current.items() if b is not None and b in live}

    async def former_employee_ids(self, company_id: UUID, employee_ids: set[UUID]) -> set[UUID]:
        """Of `employee_ids`, those who no longer work here: deactivated, or every employment has
        ended and none covers today. Someone serving notice still works here."""
        if not employee_ids:
            return set()
        return await self._employment_repo.list_former_employee_ids(
            self._session,
            company_id=company_id,
            employee_ids=employee_ids,
            as_of=await self._company_today(company_id),
        )

    async def reporting_manager_today(self, company_id: UUID, employee_id: UUID) -> UUID | None:
        placement = await self._assignment_repo.get_placement(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            as_of=await self._company_today(company_id),
            include_former=True,
        )
        return placement.reporting_manager_id if placement is not None else None

    async def resolve_employee_id_for_user(self, company_id: UUID, user_id: UUID) -> UUID | None:
        """Resolves the `employee_id` claim that login/refresh embeds in the JWT
        (`hrms.modules.identity.service.IdentityService.issue_tokens_for` — cross-module
        seam, same lazy-import convention as `attendance.service._resolve_visible_employee_ids`).
        Returns `None` for users with no linked `Employee` row in this company (company admins
        without an employee record are a valid, expected case, not an error)."""
        employee = await self._repo.get_employee_by_user_id(
            self._session, company_id=company_id, user_id=user_id
        )
        return employee.id if employee is not None else None

    async def get_user_id_for_employee(self, company_id: UUID, employee_id: UUID) -> UUID | None:
        """The login `User` linked to an employee, or `None` when the employee has no account
        (the inverse of `resolve_employee_id_for_user`). Internal, unscoped cross-module fact:
        Leave uses it to check that a proposed approver can actually act on an application."""
        employee = await self._repo.get_employee(
            self._session, company_id=company_id, employee_id=employee_id
        )
        return employee.user_id if employee is not None else None

    async def get_uan_number(self, company_id: UUID, employee_id: UUID) -> str | None:
        """Payroll 5.3 — the UAN a PF-applicable employee is reported under. Internal, unscoped
        cross-module fact (UAN is stored in plain text, like `EmployeeIdentityRead.uan_number`)."""
        employee = await self._repo.get_employee(
            self._session, company_id=company_id, employee_id=employee_id
        )
        return employee.uan_number if employee is not None else None

    async def has_pan(self, company_id: UUID, employee_id: UUID) -> bool:
        """Payroll 5.6 — whether a PAN is on file, for the TDS engine's Section 206AA check.
        Never decrypts; the ciphertext's mere presence is all that's needed."""
        employee = await self._repo.get_employee(
            self._session, company_id=company_id, employee_id=employee_id
        )
        return bool(employee is not None and employee.pan_number_enc)

    async def get_masked_pan(self, company_id: UUID, employee_id: UUID) -> str | None:
        """Payroll 5.4 — the PAN as printed on a payslip: all but the last four characters
        masked. Decrypts only the PAN (never Aadhaar); the plaintext never leaves this method."""
        employee = await self._repo.get_employee(
            self._session, company_id=company_id, employee_id=employee_id
        )
        if employee is None or not employee.pan_number_enc:
            return None
        pan = await self._crypto.decrypt_column(
            self._session,
            ciphertext=employee.pan_number_enc,
            table="employee",
            column="pan_number_enc",
            record_id=employee.id,
        )
        return ("*" * (len(pan) - 4) + pan[-4:]) if pan else None

    async def find_employee_by_code_or_email(
        self, company_id: UUID, value: str
    ) -> EmployeeRead | None:
        """Public lookup for `modules/employee_import`'s `reporting_manager` column resolution
        — matches by `employee_code` first, `personal_email` (case-insensitive) otherwise. Not
        exposed via a route: internal cross-module use only, same convention as this module's
        other `service.py`-only public methods."""
        employee = await self._repo.get_by_code_or_email(
            self._session, company_id=company_id, value=value
        )
        return employee_to_read(employee) if employee is not None else None

    async def _check_seat_limit(self, company_id: UUID) -> None:
        """`EMPLOYEE_SEATS` enforcement (`docs/modules/employee/
        05_EMPLOYEE_ARCHITECTURE_DECISIONS.md` Part A6) — reads the plan's resolved seat limit
        via `OrganisationService`'s public surface (never `organisation.repository`/`.models`
        directly, mirroring how `OrganisationService` itself composes `IdentityService`).
        Imported lazily to avoid a module-level cross-import at collection time for a call that
        only fires on the create path."""
        from hrms.modules.organisation.service import OrganisationService

        organisation = OrganisationService(self._session, self._settings)
        try:
            summary = await organisation.get_subscription_summary(company_id)
        except NotFoundError:
            # No subscription resolvable for this company — a data-integrity anomaly unrelated
            # to seat counting. Fail open on *unresolvable* data rather than blocking all
            # employee creation; an *actually resolved* limit is still enforced below
            # (01_EMPLOYEE_FOUNDATION_AUDIT.md §2.4).
            return

        if summary.seat_limit is None:
            return

        # Held to the end of this transaction: the next create/reactivate for this company waits
        # here, then counts *after* this one's row is committed.
        await self._repo.lock_company_seats(self._session, company_id=company_id)
        active_count = await self._repo.count_active_employees(self._session, company_id=company_id)
        if active_count >= summary.seat_limit:
            raise EmployeeSeatLimitExceededError(limit=summary.seat_limit)

    @logged_operation("employees.employee.create")
    async def create_employee(
        self,
        company_id: UUID,
        body: EmployeeCreate,
        *,
        actor_user_id: UUID | None,
        employee_code_override: str | None = None,
        chosen_employee_code: str | None = None,
        continue_from_chosen_code: bool = False,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeRead:
        """`employee_code_override` exists only for internal callers (bulk import,
        `modules/employee_import/service.py`) migrating a client's existing employee IDs — it is
        deliberately not a field on `EmployeeCreate` itself. `chosen_employee_code` is an ID typed
        while adding one person; `continue_from_chosen_code` also numbers later employees on from
        it. With neither, the `number_series` allocator assigns the next free code."""
        await self._check_seat_limit(company_id)

        if employee_code_override is not None:
            employee_code = employee_code_override
        elif chosen_employee_code is not None:
            employee_code = chosen_employee_code
            await self._claim_chosen_code(
                company_id,
                employee_code,
                continue_from_it=continue_from_chosen_code,
                actor_user_id=actor_user_id,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        else:
            employee_code = await self._repo.allocate_employee_code(
                self._session, company_id=company_id
            )

        now = datetime.now(UTC)
        employee_id = uuid4()
        try:
            employee = await self._repo.insert_employee(
                self._session,
                data={
                    "id": employee_id,
                    "company_id": company_id,
                    "employee_code": employee_code,
                    "first_name": body.first_name,
                    "middle_name": body.middle_name,
                    "last_name": body.last_name,
                    "date_of_birth": body.date_of_birth,
                    "gender": body.gender,
                    "blood_group": body.blood_group,
                    "marital_status": body.marital_status,
                    "nationality": body.nationality,
                    "father_or_husband_name": body.father_or_husband_name,
                    "personal_email": body.personal_email,
                    "personal_mobile": body.personal_mobile,
                    "present_address_line1": body.present_address_line1,
                    "present_address_line2": body.present_address_line2,
                    "present_city": body.present_city,
                    "present_state_code": body.present_state_code,
                    "present_pincode": body.present_pincode,
                    "present_country_code": body.present_country_code,
                    "permanent_address_line1": body.permanent_address_line1,
                    "permanent_address_line2": body.permanent_address_line2,
                    "permanent_city": body.permanent_city,
                    "permanent_state_code": body.permanent_state_code,
                    "permanent_pincode": body.permanent_pincode,
                    "permanent_country_code": body.permanent_country_code,
                    "permanent_same_as_present": body.permanent_same_as_present,
                    "emergency_contact_name": body.emergency_contact_name,
                    "emergency_contact_relationship": body.emergency_contact_relationship,
                    "emergency_contact_phone": body.emergency_contact_phone,
                    "photo_url": body.photo_url,
                    "custom_fields": body.custom_fields,
                    "status": "PRE_JOINING",
                    "is_active": True,
                    "created_at": now,
                    "updated_at": now,
                },
            )
        except IntegrityError as exc:
            # Normally only `employee_code_override`: the other two paths check first.
            raise DuplicateEmployeeCodeError(employee_code=employee_code) from exc

        read = employee_to_read(employee)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_CREATED",
            entity_type="employee",
            entity_id=employee_id,
            after=employee_to_audit_dict(read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return read

    async def _claim_chosen_code(
        self,
        company_id: UUID,
        employee_code: str,
        *,
        continue_from_it: bool,
        actor_user_id: UUID | None,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        series_id, current = await self._repo.lock_employee_id_sequence(
            self._session, company_id=company_id
        )
        if await self._repo.employee_code_in_use(
            self._session, company_id=company_id, employee_code=employee_code
        ):
            raise DuplicateEmployeeCodeError(employee_code=employee_code)
        if not continue_from_it:
            return
        sequence = sequence_continuing_from(employee_code, current)
        if sequence is None:
            raise EmployeeCodeNotSequentialError(employee_code=employee_code)
        await self._save_id_sequence(
            company_id,
            series_id,
            before=current,
            after=sequence,
            actor_user_id=actor_user_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def _save_id_sequence(
        self,
        company_id: UUID,
        series_id: UUID,
        *,
        before: EmployeeIdSequence,
        after: EmployeeIdSequence,
        actor_user_id: UUID | None,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        if after == before:
            return
        await self._repo.save_employee_id_sequence(
            self._session, series_id=series_id, sequence=after, now=datetime.now(UTC)
        )
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_ID_SEQUENCE_CHANGED",
            entity_type="number_series",
            entity_id=series_id,
            before={"next_employee_id": before.code(before.current_number + 1)},
            after={"next_employee_id": after.code(after.current_number + 1)},
            ip=ip_address,
            user_agent=user_agent,
        )

    async def _describe_id_sequence(
        self, company_id: UUID, sequence: EmployeeIdSequence
    ) -> EmployeeIdSequenceRead:
        numbers = await self._repo.free_employee_id_numbers(
            self._session, company_id=company_id, sequence=sequence, count=3
        )
        return EmployeeIdSequenceRead(
            prefix=sequence.prefix,
            next_number=sequence.digits(numbers[0]),
            next_codes=[sequence.code(number) for number in numbers],
        )

    async def get_id_sequence(self, company_id: UUID) -> EmployeeIdSequenceRead:
        sequence = await self._repo.get_employee_id_sequence(self._session, company_id=company_id)
        return await self._describe_id_sequence(company_id, sequence)

    async def preview_id_sequence(
        self, company_id: UUID, body: EmployeeIdSequenceUpdate
    ) -> EmployeeIdSequenceRead:
        return await self._describe_id_sequence(company_id, _requested_sequence(body))

    @logged_operation("employees.id_sequence.update")
    async def update_id_sequence(
        self,
        company_id: UUID,
        body: EmployeeIdSequenceUpdate,
        *,
        actor_user_id: UUID | None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeIdSequenceRead:
        """Numbers employees added from now on. Nobody's existing ID changes."""
        series_id, current = await self._repo.lock_employee_id_sequence(
            self._session, company_id=company_id
        )
        sequence = _requested_sequence(body)
        await self._save_id_sequence(
            company_id,
            series_id,
            before=current,
            after=sequence,
            actor_user_id=actor_user_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return await self._describe_id_sequence(company_id, sequence)

    async def check_employee_id(self, company_id: UUID, employee_code: str) -> EmployeeIdCheckRead:
        """What giving a new employee this ID would mean for the people added after them."""

        async def next_code(sequence: EmployeeIdSequence) -> str:
            # Two, because the first can be `employee_code` itself.
            numbers = await self._repo.free_employee_id_numbers(
                self._session, company_id=company_id, sequence=sequence, count=2
            )
            codes = [sequence.code(number) for number in numbers]
            return next(code for code in codes if code.upper() != employee_code.upper())

        current = await self._repo.get_employee_id_sequence(self._session, company_id=company_id)
        continued = sequence_continuing_from(employee_code, current)
        return EmployeeIdCheckRead(
            employee_code=employee_code,
            in_use=await self._repo.employee_code_in_use(
                self._session, company_id=company_id, employee_code=employee_code
            ),
            next_code=await next_code(current),
            next_code_if_continued=await next_code(continued) if continued else None,
        )

    async def list_employees(
        self,
        company_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        page: PageParams | None = None,
        search: str | None = None,
    ) -> tuple[list[EmployeeRead], int]:
        """`search` narrows the result (inside the caller's data scope) by name/code/email/mobile
        — applied in SQL, before pagination, so it spans every page.

        `scope=None` (every caller except `GET /employees`) preserves this module's
        pre-data-scope behavior exactly — company-wide, no filter. `GET /employees` passes its
        resolved `DataScope` (`router.py`), narrowing the result per
        `resolve_visible_employee_ids`.

        `page=None` returns every visible row, unpaginated, and a `total` equal to `len(...)` of
        that same list — the exact shape every pre-API-01 caller of this method still gets.
        `GET /employees` (API-01) always passes `page`, so authorization narrows the visible-ID
        set *before* the SQL-level `LIMIT`/`OFFSET` ever runs — a caller can only page through
        rows already inside their own `DataScope`, never around it."""
        visible_ids = (
            await self.resolve_visible_employee_ids(
                company_id, scope, caller_employee_id, include_former=True
            )
            if scope is not None
            else None
        )
        if page is None:
            employees = await self._repo.list_employees(
                self._session,
                company_id=company_id,
                visible_employee_ids=visible_ids,
                search=search,
            )
            employments = await self._employment_repo.list_latest_employments(
                self._session,
                company_id=company_id,
                employee_ids=[employee.id for employee in employees],
            )
            reads = [
                employee_to_read(employee, employments.get(employee.id)) for employee in employees
            ]
            return reads, len(reads)

        # Sequential, not `asyncio.gather` — a single `AsyncSession` cannot run two statements
        # concurrently.
        employees = await self._repo.list_employees(
            self._session,
            company_id=company_id,
            visible_employee_ids=visible_ids,
            limit=page.limit,
            offset=page.offset,
            search=search,
        )
        total = await self._repo.count_employees(
            self._session, company_id=company_id, visible_employee_ids=visible_ids, search=search
        )
        # F-1 remediation: one extra bulk query (never N+1) so `GET /employees`'s page of rows
        # carries each employee's current employment boundaries — see `EmployeeRead.
        # employment_joining_date`/`employment_last_working_day` and `list_latest_employments`.
        employments = await self._employment_repo.list_latest_employments(
            self._session,
            company_id=company_id,
            employee_ids=[employee.id for employee in employees],
        )
        return [
            employee_to_read(employee, employments.get(employee.id)) for employee in employees
        ], total

    async def get_employee(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> EmployeeRead:
        """`scope=None` preserves pre-data-scope behavior exactly (every internal caller of this
        service method except `GET /employees/{id}` itself). An out-of-scope target raises the
        same `NotFoundError` → `404` a nonexistent or cross-tenant ID already raises — no new
        branching, matching the existing cross-tenant convention
        (`docs/modules/employee/25_EMPLOYEE_RBAC_DATA_SCOPE_IMPLEMENTATION_PLAN.md` §15)."""
        visible_ids = (
            await self.resolve_visible_employee_ids(
                company_id, scope, caller_employee_id, include_former=True
            )
            if scope is not None
            else None
        )
        employee = await self._repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")
        return employee_to_read(employee)

    async def ensure_employee_visible(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> None:
        """Existence-and-visibility check for cross-module callers that act *on* an employee id
        taken from a request (B12 / DEF-B11-01, OBS-HRA-01). The employee must belong to
        `company_id` and, when `scope` is given, be visible under it. Anything else raises the one
        `NotFoundError` (-> 404) - a nonexistent id, another tenant's id and an out-of-scope id
        are indistinguishable. `scope=None` is the unscoped internal mode (company ownership
        only). Does not build an `EmployeeRead`, so it is cheap enough for per-date loops."""
        visible_ids = (
            await self.resolve_visible_employee_ids(company_id, scope, caller_employee_id)
            if scope is not None
            else None
        )
        employee = await self._repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")

    @logged_operation("employees.employee.update")
    async def update_employee(
        self,
        company_id: UUID,
        employee_id: UUID,
        patch: EmployeeUpdate,
        *,
        expected_version: int,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeRead:
        """`scope=None` preserves pre-data-scope behavior exactly (every internal caller of
        this service except `PATCH`/`DELETE /employees/{id}` themselves) — company-wide, no
        filter. An out-of-scope target raises the same `NotFoundError` -> `404` a nonexistent or
        cross-tenant ID already raises, matching every read-path route's convention
        (`docs/modules/employee/39_EMPLOYEE_ACCESS_CONTROL_IMPLEMENTATION_PLAN.md` Phase 2)."""
        visible_ids = (
            await self.resolve_visible_employee_ids(company_id, scope, caller_employee_id)
            if scope is not None
            else None
        )
        employee = await self._repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")

        before_read = employee_to_read(employee)
        # Captured before `update_employee` runs below: the `UPDATE ... RETURNING` synchronizes
        # the session's identity map, mutating this same already-loaded `employee` instance in
        # place (same gotcha documented on `OrganisationService.update_grade`) — reading
        # `.is_active` off it afterwards would silently observe the *new* value.
        was_active_before = employee.is_active

        values = build_employee_update_values(patch)
        if not values:
            return before_read

        deactivating = patch.is_active is False and was_active_before is True
        reactivating = patch.is_active is True and was_active_before is False
        if deactivating or reactivating:
            # Whatever was scheduled is now moot: it has happened, or the person is back.
            values["scheduled_deactivation_date"] = None
        if reactivating:
            # A reactivated employee occupies a seat again — same limit as a brand-new one.
            await self._check_seat_limit(company_id)

        new_code = patch.employee_code
        changing_code = new_code is not None and new_code != before_read.employee_code
        if (
            new_code is not None
            and changing_code
            and await self._repo.employee_code_in_use(
                self._session,
                company_id=company_id,
                employee_code=new_code,
                exclude_employee_id=employee_id,
            )
        ):
            raise DuplicateEmployeeCodeError(employee_code=new_code)

        now = datetime.now(UTC)
        try:
            updated = await self._repo.update_employee(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                values=values,
                expected_version=expected_version,
                now=now,
            )
        except IntegrityError as exc:
            # Another request took the code between the check above and this write.
            if new_code is not None and changing_code:
                raise DuplicateEmployeeCodeError(employee_code=new_code) from exc
            raise
        if updated is None:
            current = await self._repo.get_employee(
                self._session, company_id=company_id, employee_id=employee_id
            )
            if current is None:
                raise NotFoundError("Resource not found")
            current_read = employee_to_read(current)
            raise StaleResourceError(
                "This employee has been modified by another request",
                current=employee_to_audit_dict(current_read),
            )

        if updated.user_id is not None and (deactivating or reactivating):
            # DELETE /employees/{id} is the documented "immediate access cutoff": the linked login
            # must stop working now, not merely be flagged on the employee row.
            identity_repo = IdentityRepository()
            await identity_repo.set_membership_status(
                self._session,
                user_id=updated.user_id,
                company_id=company_id,
                status="INACTIVE" if deactivating else "ACTIVE",
            )
            if deactivating:
                await identity_repo.revoke_company_sessions_for_user(
                    self._session,
                    user_id=updated.user_id,
                    company_id=company_id,
                    reason="EMPLOYEE_DEACTIVATED",
                )

        after_read = employee_to_read(updated)
        action = (
            "EMPLOYEE_DEACTIVATED"
            if deactivating
            else "EMPLOYEE_REACTIVATED"
            if reactivating
            else "EMPLOYEE_UPDATED"
        )
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type="employee",
            entity_id=employee_id,
            before=employee_to_audit_dict(before_read),
            after=employee_to_audit_dict(after_read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return after_read

    async def get_identity(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> EmployeeIdentityRead:
        """E-02 — `GET /employees/{id}/identity`. Decrypts `pan_number_enc`/`aadhaar_number_enc`
        only after the caller's own permission check has already run (the router's
        `require_permission(EMPLOYEE_VIEW_SENSITIVE)` dependency, resolved before this method is
        ever called) — mirrors `EmployeeBankService._decrypt_bank`'s exact contract."""
        visible_ids = (
            await self.resolve_visible_employee_ids(
                company_id, scope, caller_employee_id, include_former=True
            )
            if scope is not None
            else None
        )
        employee = await self._repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")

        pan_number = await self._crypto.decrypt_column(
            self._session,
            ciphertext=employee.pan_number_enc,
            table="employee",
            column="pan_number_enc",
            record_id=employee.id,
        )
        aadhaar_number = await self._crypto.decrypt_column(
            self._session,
            ciphertext=employee.aadhaar_number_enc,
            table="employee",
            column="aadhaar_number_enc",
            record_id=employee.id,
        )
        return employee_identity_to_read(
            employee, pan_number=pan_number, aadhaar_number=aadhaar_number
        )

    async def update_identity(
        self,
        company_id: UUID,
        employee_id: UUID,
        patch: EmployeeIdentityUpdate,
        *,
        expected_version: int,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeIdentityRead:
        """E-02 — `PATCH /employees/{id}/identity`. Unlike Bank/Statutory/Compensation, this is
        a plain update-in-place on `Employee` itself (like `update_employee`), not an
        insert-a-new-row history write — PAN/Aadhaar/UAN are single current-value facts, not
        effective-dated history. Only fields explicitly present in the request are applied,
        mirroring `build_employee_update_values`; an omitted field leaves the existing
        (possibly-encrypted) column untouched rather than clobbering it with `None`."""
        visible_ids = (
            await self.resolve_visible_employee_ids(company_id, scope, caller_employee_id)
            if scope is not None
            else None
        )
        employee = await self._repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")

        before_pan = await self._crypto.decrypt_column(
            self._session,
            ciphertext=employee.pan_number_enc,
            table="employee",
            column="pan_number_enc",
            record_id=employee.id,
        )
        before_aadhaar = await self._crypto.decrypt_column(
            self._session,
            ciphertext=employee.aadhaar_number_enc,
            table="employee",
            column="aadhaar_number_enc",
            record_id=employee.id,
        )
        before_read = employee_identity_to_read(
            employee, pan_number=before_pan, aadhaar_number=before_aadhaar
        )

        fields_set = patch.model_fields_set
        values: dict[str, object] = {}
        if "pan_number" in fields_set:
            values["pan_number_enc"] = await self._crypto.encrypt_column(
                self._session,
                plaintext=patch.pan_number,
                table="employee",
                column="pan_number_enc",
                record_id=employee.id,
            )
        if "aadhaar_number" in fields_set:
            values["aadhaar_number_enc"] = await self._crypto.encrypt_column(
                self._session,
                plaintext=patch.aadhaar_number,
                table="employee",
                column="aadhaar_number_enc",
                record_id=employee.id,
            )
        if "uan_number" in fields_set:
            values["uan_number"] = patch.uan_number
        if "father_or_husband_name" in fields_set:
            values["father_or_husband_name"] = patch.father_or_husband_name

        if not values:
            return before_read

        now = datetime.now(UTC)
        updated = await self._repo.update_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            values=values,
            expected_version=expected_version,
            now=now,
        )
        if updated is None:
            current = await self._repo.get_employee(
                self._session, company_id=company_id, employee_id=employee_id
            )
            if current is None:
                raise NotFoundError("Resource not found")
            current_pan = await self._crypto.decrypt_column(
                self._session,
                ciphertext=current.pan_number_enc,
                table="employee",
                column="pan_number_enc",
                record_id=current.id,
            )
            current_aadhaar = await self._crypto.decrypt_column(
                self._session,
                ciphertext=current.aadhaar_number_enc,
                table="employee",
                column="aadhaar_number_enc",
                record_id=current.id,
            )
            raise StaleResourceError(
                "This employee has been modified by another request",
                current=employee_identity_to_audit_dict(
                    employee_identity_to_read(
                        current, pan_number=current_pan, aadhaar_number=current_aadhaar
                    )
                ),
            )

        after_pan = patch.pan_number if "pan_number" in fields_set else before_pan
        after_aadhaar = patch.aadhaar_number if "aadhaar_number" in fields_set else before_aadhaar
        after_read = employee_identity_to_read(
            updated, pan_number=after_pan, aadhaar_number=after_aadhaar
        )
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_IDENTITY_UPDATED",
            entity_type="employee",
            entity_id=employee_id,
            before=employee_identity_to_audit_dict(before_read),
            after=employee_identity_to_audit_dict(after_read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return after_read

    async def deactivate_employee(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        expected_version: int,
        actor_user_id: UUID | None,
        effective_date: date | None = None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeRead:
        """Semantic wrapper around `update_employee` for `DELETE /employees/{id}` — never a
        hard delete. This is an account-level lock (e.g. suspected fraud, immediate access
        cutoff), deliberately distinct from `status → EXITED` (the FR-EMP-014 lifecycle
        transition the Exit module will drive) — `03_EMPLOYEE_API_PLAN.md` §2.1 flags this
        distinction as unconfirmed by product; this slice only implements the soft-deactivate
        CRUD parity every other organisation-module entity has, not the exit lifecycle.

        `effective_date` is the company-local date to deactivate *from*. Missing, today or in the
        past deactivates now (a past date cannot undo days already worked, so it is not
        retroactive). A future date only records the schedule — the employee stays active and
        keeps their login until `enforce_scheduled_deactivations` reaches that date."""
        if effective_date is not None and effective_date > await self._company_today(company_id):
            return await self._set_scheduled_deactivation(
                company_id,
                employee_id,
                effective_date,
                expected_version=expected_version,
                actor_user_id=actor_user_id,
                scope=scope,
                caller_employee_id=caller_employee_id,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        return await self.update_employee(
            company_id,
            employee_id,
            EmployeeUpdate(is_active=False),
            expected_version=expected_version,
            actor_user_id=actor_user_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def cancel_scheduled_deactivation(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        expected_version: int,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeRead:
        """Clears a pending scheduled deactivation; the employee simply carries on."""
        return await self._set_scheduled_deactivation(
            company_id,
            employee_id,
            None,
            expected_version=expected_version,
            actor_user_id=actor_user_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def _set_scheduled_deactivation(
        self,
        company_id: UUID,
        employee_id: UUID,
        effective_date: date | None,
        *,
        expected_version: int,
        actor_user_id: UUID | None,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
        ip_address: str | None,
        user_agent: str | None,
    ) -> EmployeeRead:
        """Sets (`effective_date`) or clears (`None`) the schedule. Never touches `is_active`,
        the login or sessions — that only happens when the date arrives."""
        visible_ids = (
            await self.resolve_visible_employee_ids(company_id, scope, caller_employee_id)
            if scope is not None
            else None
        )
        employee = await self._repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")
        if not employee.is_active:
            raise ConflictError("This employee is already deactivated")
        before_read = employee_to_read(employee)
        if effective_date is None and before_read.scheduled_deactivation_date is None:
            raise ConflictError("No deactivation is scheduled for this employee")

        updated = await self._repo.update_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            values={"scheduled_deactivation_date": effective_date},
            expected_version=expected_version,
            now=datetime.now(UTC),
        )
        if updated is None:
            current = await self._repo.get_employee(
                self._session, company_id=company_id, employee_id=employee_id
            )
            if current is None:
                raise NotFoundError("Resource not found")
            raise StaleResourceError(
                "This employee has been modified by another request",
                current=employee_to_audit_dict(employee_to_read(current)),
            )
        after_read = employee_to_read(updated)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action=(
                "EMPLOYEE_DEACTIVATION_SCHEDULED"
                if effective_date is not None
                else "EMPLOYEE_DEACTIVATION_CANCELLED"
            ),
            entity_type="employee",
            entity_id=employee_id,
            before=employee_to_audit_dict(before_read),
            after=employee_to_audit_dict(after_read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return after_read

    async def enforce_scheduled_deactivations(
        self, company_id: UUID, *, as_of: date | None = None
    ) -> int:
        """Beat-driven: deactivates every active employee whose scheduled date has arrived
        (`<= as_of`, default the company-local business date), through the same path as a manual
        deactivation — so the login is made INACTIVE, sessions are revoked and the audit event is
        written. Idempotent: deactivating clears the schedule, so a finished one is not selected
        again. An employee changed concurrently is skipped and retried on the next run."""
        effective = as_of if as_of is not None else await self._company_today(company_id)
        due = await self._repo.list_due_scheduled_deactivations(
            self._session, company_id=company_id, as_of=effective
        )
        done = 0
        for employee_id, version in due:
            try:
                await self.update_employee(
                    company_id,
                    employee_id,
                    EmployeeUpdate(is_active=False),
                    expected_version=version,
                    actor_user_id=None,
                )
            except StaleResourceError:
                continue
            done += 1
        return done

    async def _company_today(self, company_id: UUID) -> date:
        from hrms.modules.organisation.service import OrganisationService

        profile = await OrganisationService(self._session, self._settings).get_company_profile(
            company_id
        )
        return business_today(profile.timezone)

    async def confirm_employee(
        self,
        company_id: UUID,
        employee_id: UUID,
        body: EmployeeConfirmInput,
        *,
        expected_version: int,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeRead:
        """`POST /employees/{id}/confirm` — one-way `PROBATION` -> `ACTIVE`. Minimal
        confirmation slice: no reminders, no manager-recommendation routing, no auto-extend/
        auto-confirm rules, no letter generation (full FR-EMP-010 scope, deliberately not built
        here). Mirrors `EmploymentService.terminate_employment`'s shape — a dedicated
        precondition-guarded action, not a generic-`PATCH`-reachable field, since `status` isn't
        settable via `EmployeeUpdate` at all."""
        visible_ids = (
            await self.resolve_visible_employee_ids(company_id, scope, caller_employee_id)
            if scope is not None
            else None
        )
        # B13: orders confirmation against `EmploymentService.terminate_employment`, which takes
        # this same per-employee lock before it reads or writes. Without it, a confirm could read
        # the employments while a termination was still uncommitted, pass the check below, and
        # commit `ACTIVE` over a just-ended employment. The lock is a Postgres advisory lock, so
        # it holds across API/worker processes; the reads below then see the committed outcome of
        # whichever transition went first. It is the first lock taken (see `core/db/locks.py`).
        await lock_employee_leave_dates(self._session, company_id, employee_id)
        employee = await self._repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")
        if employee.status != "PROBATION":
            raise EmployeeNotOnProbationError()
        # B12 (DEF-B11-06): `Employee.status` is not moved by terminating an employment (the exit
        # lifecycle is the future Exit module, CL-20), so a leaver is still `PROBATION` here. The
        # employment record is the authority on whether the person is still employed: confirming
        # someone whose every employment has ended is refused. An employee with no employment row
        # at all cannot be on probation (PROBATION is entered by creating one), so the guard only
        # engages once employment history exists; a rehire (a new ACTIVE employment) is allowed.
        employments = await self._employment_repo.list_employments(
            self._session, company_id=company_id, employee_id=employee_id
        )
        if employments and not any(e.status == "ACTIVE" for e in employments):
            raise EmploymentNotActiveError("This employee's employment has ended")

        before_read = employee_to_read(employee)
        now = datetime.now(UTC)
        updated = await self._repo.update_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            values={"status": "ACTIVE"},
            expected_version=expected_version,
            now=now,
        )
        if updated is None:
            current = await self._repo.get_employee(
                self._session, company_id=company_id, employee_id=employee_id
            )
            if current is None:
                raise NotFoundError("Resource not found")
            current_read = employee_to_read(current)
            raise StaleResourceError(
                "This employee has been modified by another request",
                current=employee_to_audit_dict(current_read),
            )

        after_read = employee_to_read(updated)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_CONFIRMED",
            entity_type="employee",
            entity_id=employee_id,
            before=employee_to_audit_dict(before_read),
            after=employee_to_audit_dict(after_read),
            ip=ip_address,
            user_agent=user_agent,
        )
        await self._record_probation_end(
            company_id,
            [e for e in employments if e.status == "ACTIVE"],
            now=now,
            actor_user_id=actor_user_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return after_read

    async def _record_probation_end(
        self,
        company_id: UUID,
        employments: list[Any],
        *,
        now: datetime,
        actor_user_id: UUID | None,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        """R-11 (D-13) — monthly leave accrual leaves out probation days up to
        `probation_end_date`, so confirmation records it: the day before confirmation, unless HR
        already set an earlier date. Confirming on the joining date leaves no probation day."""
        from hrms.modules.organisation.service import OrganisationService

        profile = await OrganisationService(self._session, self._settings).get_company_profile(
            company_id
        )
        last_probation_day = business_today(profile.timezone) - timedelta(days=1)
        for employment in employments:
            current = employment.probation_end_date
            if current is not None and current <= last_probation_day:
                continue
            new_end = last_probation_day if last_probation_day >= employment.joining_date else None
            if new_end == current:
                continue
            before = employment_to_read(employment)
            updated = await self._employment_repo.update_employment(
                self._session,
                company_id=company_id,
                employee_id=employment.employee_id,
                employment_id=employment.id,
                values={"probation_end_date": new_end},
                expected_version=employment.version,
                now=now,
            )
            if updated is None:
                raise StaleResourceError(
                    "This employment has been modified by another request",
                    current=employment_to_audit_dict(before),
                )
            await self._audit.record(
                self._session,
                company_id=company_id,
                actor_user_id=actor_user_id,
                action="EMPLOYMENT_UPDATED",
                entity_type="employment",
                entity_id=employment.id,
                before=employment_to_audit_dict(before),
                after=employment_to_audit_dict(employment_to_read(updated)),
                ip=ip_address,
                user_agent=user_agent,
            )


class EmploymentService:
    """E-03 — employment lifecycle. Create (first hire or rehire), read/list (incl. as-of-date),
    update (the one correctable field, `legal_entity_id`), and terminate (one-way `ACTIVE` →
    `TERMINATED`)."""

    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._repo = EmploymentRepository()
        self._employee_repo = EmployeeRepository()
        self._assignment_repo = EmployeeAssignmentRepository()
        self._compensation_repo = EmployeeCompensationRepository()
        self._statutory_repo = EmployeeStatutoryRepository()
        self._employee_service = EmployeeService(session, self._settings)
        self._audit = AuditService()

    async def _assert_employee_visible(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
        include_former: bool = False,
    ) -> None:
        """`scope=None` preserves this method's pre-data-scope "exists" behavior exactly (every
        internal caller of this service except the routes that now resolve a real `DataScope`).
        An out-of-scope target raises the same `NotFoundError` -> `404` a nonexistent or
        cross-tenant ID already raises — no new branching, mirroring
        `EmployeeCompensationService._assert_employee_visible`'s exact pattern
        (`docs/modules/employee/39_EMPLOYEE_ACCESS_CONTROL_IMPLEMENTATION_PLAN.md` Phase 1/2)."""
        visible_ids = (
            await self._employee_service.resolve_visible_employee_ids(
                company_id, scope, caller_employee_id, include_former=include_former
            )
            if scope is not None
            else None
        )
        employee = await self._employee_repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")

    async def _assert_legal_entity_ownership(self, company_id: UUID, legal_entity_id: UUID) -> None:
        """An `Employment` may only reference a Legal Entity that exists and belongs to the
        same tenant — mirrors `OrganisationService._assert_legal_entity_ownership` exactly
        (same rationale: the FK constraint alone would surface an opaque 500, not the
        documented 422 envelope). Imported lazily, same cross-module-import convention as
        `EmployeeService._check_seat_limit` — `organisation.service` is the only surface this
        module may import from (Module Standard §2), never `.repository`/`.models`."""
        from hrms.modules.organisation.service import OrganisationService

        organisation = OrganisationService(self._session, self._settings)
        try:
            await organisation.get_legal_entity(company_id, legal_entity_id)
        except NotFoundError as exc:
            raise InvalidLegalEntityReferenceError() from exc

    async def list_spans_overlapping(
        self, company_id: UUID, *, date_from: date, date_to: date
    ) -> list[tuple[UUID, date, date | None]]:
        """`(employee_id, joining_date, last_working_day)` for every employment spell
        overlapping `[date_from, date_to]`, company-wide (no `DataScope` — this is an internal
        cross-module fact query, not an API-facing list). Consumed by
        `AttendancePeriodService`'s finalization validation (W8) to determine which employees
        are in scope for a period and how many calendar days each was actually employed within
        it; never exposes the `Employment` ORM row itself across the module boundary (Module
        Standard §2)."""
        rows = await self._repo.list_spans_overlapping(
            self._session, company_id=company_id, date_from=date_from, date_to=date_to
        )
        return [(row.employee_id, row.joining_date, row.last_working_day) for row in rows]

    async def list_probation_spells(
        self, company_id: UUID, employee_id: UUID
    ) -> list[tuple[date, date | None, date | None]]:
        """`(joining_date, last_working_day, probation_end_date)` for each of one employee's
        employment spells. R-11: Leave's monthly accrual leaves out the probation days. Same
        internal, unscoped posture as `list_spans_overlapping`."""
        rows = await self._repo.list_employments(
            self._session, company_id=company_id, employee_id=employee_id
        )
        return [(row.joining_date, row.last_working_day, row.probation_end_date) for row in rows]

    async def list_legal_entity_spans(
        self,
        company_id: UUID,
        *,
        date_from: date | None = None,
        date_to: date | None = None,
        employee_id: UUID | None = None,
    ) -> list[tuple[UUID, UUID, date, date | None]]:
        """`(employee_id, legal_entity_id, joining_date, last_working_day)` for every employment
        spell — overlapping `[date_from, date_to]` when both are given, otherwise all of them —
        optionally for one employee. The fact query behind Attendance's legal-entity period
        grain (`PAYROLL_BUSINESS_DECISIONS.md` decision 14): which entity's period owns an
        employee-date. Same internal, unscoped posture as `list_spans_overlapping`."""
        rows = await self._repo.list_spans_overlapping(
            self._session,
            company_id=company_id,
            date_from=date_from,
            date_to=date_to,
            employee_id=employee_id,
        )
        return [
            (row.employee_id, row.legal_entity_id, row.joining_date, row.last_working_day)
            for row in rows
        ]

    async def create_employment(
        self,
        company_id: UUID,
        employee_id: UUID,
        body: EmploymentCreate,
        *,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmploymentRead:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        await self._assert_legal_entity_ownership(company_id, body.legal_entity_id)

        previous = await self._repo.get_latest_employment(
            self._session, company_id=company_id, employee_id=employee_id
        )
        previous_employment_id = previous.id if previous is not None else None

        now = datetime.now(UTC)
        employment_id = uuid4()
        try:
            employment = await self._repo.insert_employment(
                self._session,
                data={
                    "id": employment_id,
                    "company_id": company_id,
                    "employee_id": employee_id,
                    "legal_entity_id": body.legal_entity_id,
                    "joining_date": body.joining_date,
                    "probation_end_date": body.probation_end_date,
                    "pay_basis": body.pay_basis,
                    "status": "ACTIVE",
                    "previous_employment_id": previous_employment_id,
                    "version": 1,
                    "created_at": now,
                    "updated_at": now,
                },
            )
        except IntegrityError as exc:
            # `employment_no_overlap` GiST exclusion constraint — the race-condition backstop
            # for "employee already has an active employment" / a genuine date overlap with a
            # historical spell (`InvalidLastWorkingDayError`'s pre-check below covers the
            # common non-race case; this covers concurrent creates).
            raise EmploymentDatesOverlapError() from exc

        read = employment_to_read(employment)
        action = (
            "EMPLOYMENT_REHIRED" if previous_employment_id is not None else "EMPLOYMENT_STARTED"
        )
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type="employment",
            entity_id=employment_id,
            after=employment_to_audit_dict(read),
            ip=ip_address,
            user_agent=user_agent,
        )

        # AR-09 - a joining date in the past turns already-calculated NOT_JOINED / EXITED days
        # into employed days, so they are queued (Invariant C). A future joining date queues
        # nothing.
        from hrms.modules.attendance.recalc import request_recalc

        await request_recalc(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            date_from=body.joining_date,
            reason="EMPLOYMENT_CREATED",
            source_entity_type="employment",
            source_entity_id=read.id,
            requested_by=actor_user_id,
        )

        # Rehire — a termination ended the login's company membership (and nothing else about the
        # account), so a new ACTIVE employment of a still-active employee reopens exactly that
        # membership. Role assignments are untouched by termination, so they come back as they were;
        # a deliberately deactivated employee (`is_active` False) stays locked out until HR
        # reactivates them through the normal employee workflow.
        if previous_employment_id is not None:
            linked = await self._employee_repo.get_employee(
                self._session, company_id=company_id, employee_id=employee_id
            )
            if linked is not None and linked.user_id is not None and linked.is_active:
                restored = await IdentityRepository().restore_company_access(
                    self._session, user_id=linked.user_id, company_id=company_id
                )
                if restored:
                    await self._audit.record(
                        self._session,
                        company_id=company_id,
                        actor_user_id=actor_user_id,
                        action="EMPLOYEE_ACCESS_RESTORED",
                        entity_type="employee",
                        entity_id=employee_id,
                        before={"membership_status": "INACTIVE"},
                        after={"membership_status": "ACTIVE", "reason": "EMPLOYEE_REHIRED"},
                        ip=ip_address,
                        user_agent=user_agent,
                    )

        # Employee confirmation (minimal slice) — "pre-joining" ends once they actually join.
        # Guarded to only fire from `PRE_JOINING` so a rejoin/transfer never resets an
        # already-`ACTIVE` employee back into probation. Best-effort: a concurrent-update race
        # on the employee row here just skips the transition rather than failing employment
        # creation over it — this is a side effect of joining, not the primary action.
        employee = await self._employee_repo.get_employee(
            self._session, company_id=company_id, employee_id=employee_id
        )
        if employee is not None and employee.status == "PRE_JOINING":
            employee_before = employee_to_read(employee)
            confirmed_employee = await self._employee_repo.update_employee(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                values={"status": "PROBATION"},
                expected_version=employee.version,
                now=now,
            )
            if confirmed_employee is not None:
                employee_after = employee_to_read(confirmed_employee)
                await self._audit.record(
                    self._session,
                    company_id=company_id,
                    actor_user_id=actor_user_id,
                    action="EMPLOYEE_PROBATION_STARTED",
                    entity_type="employee",
                    entity_id=employee_id,
                    before=employee_to_audit_dict(employee_before),
                    after=employee_to_audit_dict(employee_after),
                    ip=ip_address,
                    user_agent=user_agent,
                )

        return read

    async def list_employments(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        as_of: date | None = None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> list[EmploymentRead]:
        """`scope=None` preserves this service's pre-data-scope behavior exactly (every internal
        caller except `GET .../employments` itself). `GET .../employments` passes its resolved
        `DataScope` (`router.py`), narrowing visibility to `SELF`/`REPORTEES`/`REPORTEE_TREE`/
        `COMPANY` per `_assert_employee_visible`, resolved *before* the `as_of` branch so
        `as_of` cannot bypass scope."""
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        if as_of is not None:
            employment = await self._repo.get_employment_as_of(
                self._session, company_id=company_id, employee_id=employee_id, as_of=as_of
            )
            return [employment_to_read(employment)] if employment is not None else []
        employments = await self._repo.list_employments(
            self._session, company_id=company_id, employee_id=employee_id
        )
        return [employment_to_read(employment) for employment in employments]

    async def get_employment(
        self,
        company_id: UUID,
        employee_id: UUID,
        employment_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> EmploymentRead:
        """`scope=None` preserves pre-data-scope behavior exactly, mirroring
        `list_employments`."""
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        employment = await self._repo.get_employment(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            employment_id=employment_id,
        )
        if employment is None:
            raise NotFoundError("Resource not found")
        return employment_to_read(employment)

    async def update_employment(
        self,
        company_id: UUID,
        employee_id: UUID,
        employment_id: UUID,
        patch: EmploymentUpdate,
        *,
        expected_version: int,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmploymentRead:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        employment = await self._repo.get_employment(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            employment_id=employment_id,
        )
        if employment is None:
            raise NotFoundError("Resource not found")
        if employment.status != "ACTIVE":
            raise EmploymentNotActiveError(
                "This employment has been terminated and can no longer be modified"
            )

        before_read = employment_to_read(employment)
        values = build_employment_update_values(patch)
        if not values:
            return before_read

        if "legal_entity_id" in values:
            await self._assert_legal_entity_ownership(company_id, values["legal_entity_id"])

        now = datetime.now(UTC)
        updated = await self._repo.update_employment(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            employment_id=employment_id,
            values=values,
            expected_version=expected_version,
            now=now,
        )
        if updated is None:
            current = await self._repo.get_employment(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                employment_id=employment_id,
            )
            if current is None:
                raise NotFoundError("Resource not found")
            current_read = employment_to_read(current)
            raise StaleResourceError(
                "This employment has been modified by another request",
                current=employment_to_audit_dict(current_read),
            )

        after_read = employment_to_read(updated)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYMENT_UPDATED",
            entity_type="employment",
            entity_id=employment_id,
            before=employment_to_audit_dict(before_read),
            after=employment_to_audit_dict(after_read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return after_read

    @logged_operation("employees.employment.terminate")
    async def terminate_employment(
        self,
        company_id: UUID,
        employee_id: UUID,
        employment_id: UUID,
        body: EmploymentTerminate,
        *,
        expected_version: int,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmploymentRead:
        """Transitions the current episode `ACTIVE` → `TERMINATED`, one-way — there is no
        action anywhere in this module that reopens a terminated employment. A later rejoin is
        always a new `create_employment` call, never a reversal of this one
        (`docs/modules/employee/05_EMPLOYEE_ARCHITECTURE_DECISIONS.md` Part B2).

        Also closes the employee's currently-open `employee_assignment`/`employee_compensation`
        row (if any) at `effective_to = last_working_day`, reusing
        `EmployeeAssignmentRepository.close_assignment`/`EmployeeCompensationRepository.
        close_compensation` verbatim — the same "close current" mutation `create_assignment`/
        `create_compensation` already use, just triggered here instead
        (`docs/modules/employee/22_TERMINATION_ASSIGNMENT_COMPENSATION_PLAN.md` §7/§21). If the
        open row's `effective_from` is after `last_working_day`, it is left open: closing it
        would produce an invalid `effective_to < effective_from` range, and no source document
        resolves what should happen instead (plan §8/§19 OD-1, deliberately left unresolved
        here rather than inventing a rule)."""
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        # LM-15 - take the employee's leave-dates lock before reading anything, so an approval or
        # submission in flight finishes (and its leave is visible below) first, and a later one
        # waits and then validates against the new last working day.
        await lock_employee_leave_dates(self._session, company_id, employee_id)
        employment = await self._repo.get_employment(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            employment_id=employment_id,
        )
        if employment is None:
            raise NotFoundError("Resource not found")
        if employment.status != "ACTIVE":
            raise EmploymentNotActiveError("This employment is already terminated")
        if body.last_working_day < employment.joining_date:
            raise InvalidLastWorkingDayError()
        await self._assert_no_leave_after(company_id, employee_id, body.last_working_day)

        before_read = employment_to_read(employment)
        now = datetime.now(UTC)

        current_assignment = await self._assignment_repo.get_current_assignment(
            self._session, company_id=company_id, employee_id=employee_id
        )
        if (
            current_assignment is not None
            and current_assignment.effective_from <= body.last_working_day
        ):
            assignment_before = assignment_to_read(current_assignment)
            closed_assignment = await self._assignment_repo.close_assignment(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                assignment_id=current_assignment.id,
                effective_to=body.last_working_day,
                expected_version=current_assignment.version,
                now=now,
            )
            if closed_assignment is None:
                refreshed_assignment = await self._assignment_repo.get_assignment(
                    self._session,
                    company_id=company_id,
                    employee_id=employee_id,
                    assignment_id=current_assignment.id,
                )
                if refreshed_assignment is None:
                    raise NotFoundError("Resource not found")
                raise StaleResourceError(
                    "This employee's current assignment has been modified by another request",
                    current=assignment_to_audit_dict(assignment_to_read(refreshed_assignment)),
                )
            await self._audit.record(
                self._session,
                company_id=company_id,
                actor_user_id=actor_user_id,
                action="ASSIGNMENT_CHANGED",
                entity_type="employee_assignment",
                entity_id=current_assignment.id,
                before=assignment_to_audit_dict(assignment_before),
                after=assignment_to_audit_dict(assignment_to_read(closed_assignment)),
                ip=ip_address,
                user_agent=user_agent,
            )

        current_compensation = await self._compensation_repo.get_current_compensation(
            self._session, company_id=company_id, employee_id=employee_id
        )
        if (
            current_compensation is not None
            and current_compensation.effective_from <= body.last_working_day
        ):
            compensation_before = compensation_to_read(current_compensation)
            closed_compensation = await self._compensation_repo.close_compensation(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                compensation_id=current_compensation.id,
                effective_to=body.last_working_day,
                expected_version=current_compensation.version,
                now=now,
            )
            if closed_compensation is None:
                refreshed_compensation = await self._compensation_repo.get_compensation(
                    self._session,
                    company_id=company_id,
                    employee_id=employee_id,
                    compensation_id=current_compensation.id,
                )
                if refreshed_compensation is None:
                    raise NotFoundError("Resource not found")
                raise StaleResourceError(
                    "This employee's current compensation has been modified by another request",
                    current=compensation_to_audit_dict(
                        compensation_to_read(refreshed_compensation)
                    ),
                )
            await self._audit.record(
                self._session,
                company_id=company_id,
                actor_user_id=actor_user_id,
                action="COMPENSATION_REVISED",
                entity_type="employee_compensation",
                entity_id=current_compensation.id,
                before=compensation_to_audit_dict(compensation_before),
                after=compensation_to_audit_dict(compensation_to_read(closed_compensation)),
                ip=ip_address,
                user_agent=user_agent,
            )

        # Statutory rows survive exit rather than being deleted/merged, but the currently-open
        # row is closed at the termination date — the same "last row closed" contract Assignment/
        # Compensation already have (`docs/modules/employee/
        # 29_EMPLOYEE_STATUTORY_IMPLEMENTATION_PLAN.md` §9), reusing `EmployeeStatutoryRepository.
        # close_statutory` verbatim.
        current_statutory = await self._statutory_repo.get_current_statutory(
            self._session, company_id=company_id, employee_id=employee_id
        )
        if (
            current_statutory is not None
            and current_statutory.effective_from <= body.last_working_day
        ):
            statutory_before = statutory_to_read(current_statutory)
            closed_statutory = await self._statutory_repo.close_statutory(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                statutory_id=current_statutory.id,
                effective_to=body.last_working_day,
                expected_version=current_statutory.version,
                now=now,
            )
            if closed_statutory is None:
                refreshed_statutory = await self._statutory_repo.get_statutory(
                    self._session,
                    company_id=company_id,
                    employee_id=employee_id,
                    statutory_id=current_statutory.id,
                )
                if refreshed_statutory is None:
                    raise NotFoundError("Resource not found")
                raise StaleResourceError(
                    "This employee's current statutory record has been modified by another request",
                    current=statutory_to_audit_dict(statutory_to_read(refreshed_statutory)),
                )
            await self._audit.record(
                self._session,
                company_id=company_id,
                actor_user_id=actor_user_id,
                action="STATUTORY_REVISED",
                entity_type="employee_statutory",
                entity_id=current_statutory.id,
                before=statutory_to_audit_dict(statutory_before),
                after=statutory_to_audit_dict(statutory_to_read(closed_statutory)),
                ip=ip_address,
                user_agent=user_agent,
            )

        updated = await self._repo.update_employment(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            employment_id=employment_id,
            values={"status": "TERMINATED", "last_working_day": body.last_working_day},
            expected_version=expected_version,
            now=now,
        )
        if updated is None:
            current = await self._repo.get_employment(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                employment_id=employment_id,
            )
            if current is None:
                raise NotFoundError("Resource not found")
            current_read = employment_to_read(current)
            raise StaleResourceError(
                "This employment has been modified by another request",
                current=employment_to_audit_dict(current_read),
            )

        # AR-09 - days already calculated after the last working day are now outside the
        # employment (EXITED: neither paid nor loss of pay), so they are queued (Invariant C).
        from hrms.modules.attendance.recalc import request_recalc

        await request_recalc(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            date_from=body.last_working_day + timedelta(days=1),
            reason="EMPLOYMENT_TERMINATED",
            source_entity_type="employment",
            source_entity_id=employment_id,
            requested_by=actor_user_id,
        )

        after_read = employment_to_read(updated)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYMENT_TERMINATED",
            entity_type="employment",
            entity_id=employment_id,
            before=employment_to_audit_dict(before_read),
            after=employment_to_audit_dict(after_read),
            ip=ip_address,
            user_agent=user_agent,
        )

        # Decision 5 — termination ends login access, kept separate from the HR records above
        # (nothing is deleted or deactivated). The employee keeps access throughout their last
        # working day (company-local); access ends from the day after. A last working day already
        # strictly in the past cuts access now; today or a future one is left to
        # `enforce_elapsed_terminations`.
        if body.last_working_day < await self._company_today(company_id):
            employee = await self._employee_repo.get_employee(
                self._session, company_id=company_id, employee_id=employee_id
            )
            if employee is not None and employee.user_id is not None:
                await self._end_access(
                    company_id,
                    employee_id,
                    employee.user_id,
                    last_working_day=body.last_working_day,
                    actor_user_id=actor_user_id,
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
            # Their team's open corrections and overtime move on with the same commit.
            from hrms.modules.attendance.departed_approvers import reroute_departed_approvers

            await reroute_departed_approvers(self._session, company_id)
        return after_read

    async def _assert_no_leave_after(
        self, company_id: UUID, employee_id: UUID, last_working_day: date
    ) -> None:
        """Submitted or approved leave with a date after the proposed last working day would be
        stranded outside employment: refuse the change (409), never auto-cancel."""
        from hrms.modules.leave.service import LeaveApplicationService

        conflicts = await LeaveApplicationService(self._session).list_active_leave_after(
            company_id, employee_id, last_working_day
        )
        if conflicts:
            raise EmploymentChangeConflictsWithLeaveError(conflicts=conflicts)

    async def _company_today(self, company_id: UUID) -> date:
        from hrms.modules.organisation.service import OrganisationService

        profile = await OrganisationService(self._session, self._settings).get_company_profile(
            company_id
        )
        return business_today(profile.timezone)

    async def _end_access(
        self,
        company_id: UUID,
        employee_id: UUID,
        user_id: UUID,
        *,
        last_working_day: date | None,
        actor_user_id: UUID | None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> bool:
        """Revokes the login (membership + this company's sessions/refresh tokens) and records
        one audit event — only when something actually changed, so repeats leave no trail."""
        changed = await IdentityRepository().end_company_access(
            self._session,
            user_id=user_id,
            company_id=company_id,
            reason="EMPLOYMENT_TERMINATED",
        )
        if changed:
            await self._audit.record(
                self._session,
                company_id=company_id,
                actor_user_id=actor_user_id,
                action="EMPLOYEE_ACCESS_REVOKED",
                entity_type="employee",
                entity_id=employee_id,
                before={"membership_status": "ACTIVE"},
                after={
                    "membership_status": "INACTIVE",
                    "reason": "EMPLOYMENT_TERMINATED",
                    "last_working_day": last_working_day.isoformat() if last_working_day else None,
                },
                ip=ip_address,
                user_agent=user_agent,
            )
        return changed

    async def enforce_elapsed_terminations(
        self, company_id: UUID, *, as_of: date | None = None
    ) -> int:
        """Safety net for future-dated terminations: revokes login access for every employee
        whose last working day is strictly before `as_of` (default: the company-local business
        date). Idempotent — accounts already revoked are not selected. Returns the number of
        accounts revoked on this run."""
        effective = as_of if as_of is not None else await self._company_today(company_id)
        pairs = await self._repo.list_elapsed_termination_logins(
            self._session, company_id=company_id, as_of=effective
        )
        revoked = 0
        for employee_id, user_id in pairs:
            employment = await self._repo.get_latest_terminated_employment(
                self._session, company_id=company_id, employee_id=employee_id
            )
            if await self._end_access(
                company_id,
                employee_id,
                user_id,
                last_working_day=employment.last_working_day if employment else None,
                actor_user_id=None,
            ):
                revoked += 1
        return revoked

    async def get_employment_as_of(
        self, company_id: UUID, employee_id: UUID, as_of: date
    ) -> EmploymentRead | None:
        """The shared cross-module contract (`docs/modules/employee/
        05_EMPLOYEE_ARCHITECTURE_DECISIONS.md` Part B7/E) other modules will call once
        Attendance/Leave/Payroll exist — mirrors `EmployeeAssignmentService.get_assignment_as_of`
        exactly (same "does not assert employee existence" posture). `None` means no employment
        episode covers `as_of` (the population gate fails, architecture §19.1 step 1); a caller
        needing to distinguish `NOT_JOINED` from `EXITED` should also call
        `get_latest_employment_on_or_before`."""
        employment = await self._repo.get_employment_as_of(
            self._session, company_id=company_id, employee_id=employee_id, as_of=as_of
        )
        return employment_to_read(employment) if employment is not None else None

    async def check_employment_coverage(
        self,
        company_id: UUID,
        employee_id: UUID,
        start_date: date,
        end_date: date | None = None,
    ) -> EmploymentCoverage:
        """THE canonical "is this date range inside one employment spell?" check (see
        `employee/coverage.py`). Every Leave, Attendance-projection and termination caller goes
        through here. Callers that must not race an employment change take the employee's
        `leave-dates` lock (`core/db/locks.py`) first."""
        employments = await self._repo.list_employments(
            self._session, company_id=company_id, employee_id=employee_id
        )
        return evaluate_employment_coverage(
            [(e.id, e.joining_date, e.last_working_day) for e in employments],
            start_date,
            end_date,
        )

    async def get_latest_employment_on_or_before(
        self, company_id: UUID, employee_id: UUID, as_of: date
    ) -> EmploymentRead | None:
        """Most recent employment episode (possibly `TERMINATED`) with `joining_date <= as_of`.
        Paired with `get_employment_as_of` to distinguish the population gate's two failure
        modes (architecture §19.1 step 1, WD-21): no matching episode at all means
        `NOT_JOINED`; a matching episode whose `last_working_day` already passed means
        `EXITED`."""
        employments = await self._repo.list_employments(
            self._session, company_id=company_id, employee_id=employee_id
        )
        candidates = [e for e in employments if e.joining_date <= as_of]
        if not candidates:
            return None
        latest = max(candidates, key=lambda e: e.joining_date)
        return employment_to_read(latest)


class EmployeeAssignmentService:
    """E-04 — employee assignment (org placement + reporting line). One write operation,
    `create_assignment`, covering initial placement/transfer/promotion/manager-change alike
    (`docs/modules/employee/09_EMPLOYEE_ASSIGNMENT_IMPLEMENTATION_PLAN.md` §9) — each is an
    insert of a new effective-dated row, never a column update (ADR-0003). No
    `update_assignment`/`delete_assignment` exists; there is no other mutation path."""

    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._repo = EmployeeAssignmentRepository()
        self._employee_repo = EmployeeRepository()
        self._employment_repo = EmploymentRepository()
        self._employee_service = EmployeeService(session, self._settings)
        self._audit = AuditService()

    async def _assert_employee_visible(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
        include_former: bool = False,
    ) -> None:
        """`scope=None` preserves this method's pre-data-scope "exists" behavior exactly (every
        internal caller of this service except the routes that now resolve a real `DataScope`).
        An out-of-scope target raises the same `NotFoundError` -> `404` a nonexistent or
        cross-tenant ID already raises — no new branching, mirroring
        `EmployeeCompensationService._assert_employee_visible`'s exact pattern
        (`docs/modules/employee/39_EMPLOYEE_ACCESS_CONTROL_IMPLEMENTATION_PLAN.md` Phase 1B/2)."""
        visible_ids = (
            await self._employee_service.resolve_visible_employee_ids(
                company_id, scope, caller_employee_id, include_former=include_former
            )
            if scope is not None
            else None
        )
        employee = await self._employee_repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")

    async def _assert_branch_ownership(self, company_id: UUID, branch_id: UUID) -> None:
        """Cross-module reference check, mirroring
        `EmploymentService._assert_legal_entity_ownership` exactly — imported lazily,
        `organisation.service` is the only surface this module may import from (Module
        Standard §2), never `.repository`/`.models`."""
        from hrms.modules.organisation.service import OrganisationService

        organisation = OrganisationService(self._session, self._settings)
        try:
            found = await organisation.get_branch(company_id, branch_id)
        except NotFoundError as exc:
            raise InvalidBranchReferenceError() from exc
        if not found.is_active:
            raise InactiveMasterDataReferenceError(field="branch_id", kind="branch")

    async def _assert_department_ownership(self, company_id: UUID, department_id: UUID) -> None:
        from hrms.modules.organisation.service import OrganisationService

        organisation = OrganisationService(self._session, self._settings)
        try:
            found = await organisation.get_department(company_id, department_id)
        except NotFoundError as exc:
            raise InvalidDepartmentReferenceError() from exc
        if not found.is_active:
            raise InactiveMasterDataReferenceError(field="department_id", kind="department")

    async def _assert_designation_ownership(self, company_id: UUID, designation_id: UUID) -> None:
        from hrms.modules.organisation.service import OrganisationService

        organisation = OrganisationService(self._session, self._settings)
        try:
            found = await organisation.get_designation(company_id, designation_id)
        except NotFoundError as exc:
            raise InvalidDesignationReferenceError() from exc
        if not found.is_active:
            raise InactiveMasterDataReferenceError(field="designation_id", kind="designation")

    async def _assert_grade_ownership(self, company_id: UUID, grade_id: UUID) -> None:
        from hrms.modules.organisation.service import OrganisationService

        organisation = OrganisationService(self._session, self._settings)
        try:
            found = await organisation.get_grade(company_id, grade_id)
        except NotFoundError as exc:
            raise InvalidGradeReferenceError() from exc
        if not found.is_active:
            raise InactiveMasterDataReferenceError(field="grade_id", kind="grade")

    async def _assert_shift_ownership(self, company_id: UUID, shift_id: UUID) -> None:
        """Cross-module reference check, mirroring `_assert_grade_ownership` exactly — same
        lazy-import convention (`organisation.service` is the only surface this module may
        import from, Module Standard §2). Reuses `get_shift` verbatim: existence + tenant-scope
        only, existence + tenant-scope + active-only (Decision 1: new assignments never reference an
        inactive record; superseding the earlier §7.4 open question)."""
        from hrms.modules.organisation.service import OrganisationService

        organisation = OrganisationService(self._session, self._settings)
        try:
            found = await organisation.get_shift(company_id, shift_id)
        except NotFoundError as exc:
            raise InvalidShiftReferenceError() from exc
        if not found.is_active:
            raise InactiveMasterDataReferenceError(field="shift_id", kind="shift")

    async def _assert_manager_reference(
        self,
        company_id: UUID,
        employee_id: UUID,
        manager_id: UUID,
        *,
        field: str,
        eligible_as_of: date | None = None,
    ) -> None:
        """Covers both `reporting_manager_id` and `dotted_line_manager_id` — must resolve to
        an existing, same-tenant, non-deleted `Employee`, and must not equal the assignment's
        own `employee_id`. For `reporting_manager_id` it also rejects a link that would close a
        reporting loop (`_assert_no_reporting_cycle`).

        `eligible_as_of` is passed only when this write is *choosing* the manager (a new or
        changed `reporting_manager_id`), never when the value is just carried forward from the
        current row: a manager who has since left must not block an unrelated transfer of their
        report. When given, the manager must also be eligible on that date
        (`_assert_manager_eligible`)."""
        if manager_id == employee_id:
            raise InvalidReportingManagerError(
                field=field, message=f"{field} cannot reference the employee themselves"
            )
        manager = await self._employee_repo.get_employee(
            self._session, company_id=company_id, employee_id=manager_id
        )
        if manager is None:
            raise InvalidReportingManagerError(
                field=field, message=f"{field} does not reference a valid employee"
            )
        if eligible_as_of is not None:
            await self._assert_manager_eligible(
                company_id, manager, field=field, as_of=eligible_as_of
            )
        if field == "reporting_manager_id":
            await self._assert_no_reporting_cycle(company_id, employee_id, manager_id)

    async def _assert_manager_eligible(
        self, company_id: UUID, manager: "Employee", *, field: str, as_of: date
    ) -> None:
        """A chosen reporting manager must be a working member of the company on `as_of`.

        The employment lifecycle, not `Employee.status`, is the source of truth for "currently
        employed": termination (`terminate_employment`) sets the employment episode to
        `TERMINATED` with a `last_working_day` — which may still be in the future during a notice
        period — and leaves `Employee.status` untouched. So eligibility is: not deliberately
        deactivated (`Employee.is_active`), and an employment episode covering `as_of` whose status
        is still `ACTIVE`. A person already terminated (even one still inside their notice period)
        cannot be named as someone's manager. No manager role or permission is required: being
        named as a reporting manager is what makes someone one."""
        if not manager.is_active:
            raise InvalidReportingManagerError(
                field=field, message=f"{field} references a deactivated employee"
            )
        employment = await self._employment_repo.get_employment_as_of(
            self._session, company_id=company_id, employee_id=manager.id, as_of=as_of
        )
        if employment is None:
            raise InvalidReportingManagerError(
                field=field,
                message=f"{field} references an employee with no employment covering {as_of}",
            )
        if employment.status != "ACTIVE":
            raise InvalidReportingManagerError(
                field=field, message=f"{field} references an employee whose employment has ended"
            )

    async def _assert_no_reporting_cycle(
        self, company_id: UUID, employee_id: UUID, manager_id: UUID
    ) -> None:
        """Walks *up* from the proposed manager through each person's current
        `reporting_manager_id`; reaching `employee_id` means the new link would close a loop
        (A manages B, B manages A, or any longer ring). `REPORTEES`/`REPORTEE_TREE` data scope is
        derived from this hierarchy, so a loop would hand each member of the ring the others'
        data. Bounded so a pre-existing malformed chain cannot spin forever."""
        seen = {employee_id}
        current = manager_id
        for _ in range(REPORTEE_TREE_MAX_DEPTH):
            if current in seen:
                break  # an already-existing loop above the manager; not this write's doing
            seen.add(current)
            assignment = await self._repo.get_current_assignment(
                self._session, company_id=company_id, employee_id=current
            )
            if assignment is None or assignment.reporting_manager_id is None:
                return
            if assignment.reporting_manager_id == employee_id:
                raise InvalidReportingManagerError(
                    field="reporting_manager_id",
                    message="reporting_manager_id would create a reporting loop",
                )
            current = assignment.reporting_manager_id

    async def _assert_branch_assignable(
        self, company_id: UUID, scope: DataScope | None, branch_id: UUID
    ) -> None:
        """A caller limited to their assigned branches may only place or move an employee into one
        of those branches, and only while it is still live. Anyone with company-wide reach (and
        callers that pass no scope: internal ones) is unaffected."""
        if scope is None or not scope.is_branch_restricted:
            return
        from hrms.modules.organisation.service import OrganisationService

        live = await OrganisationService(self._session, self._settings).filter_active_branch_ids(
            company_id, scope.branch_ids
        )
        if branch_id not in live:
            raise PermissionDeniedError(
                "You can only place employees in the branches assigned to you",
                code="BRANCH_NOT_ASSIGNED",
            )

    async def create_assignment(
        self,
        company_id: UUID,
        employee_id: UUID,
        body: AssignmentCreate,
        *,
        expected_version: int | None,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AssignmentRead:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        await refuse_own_record_change(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            actor_user_id=actor_user_id,
        )
        # Only a branch the caller explicitly sent is checked: one carried forward from the old
        # assignment is not their choice, and an unrelated edit must not start failing.
        if body.branch_id is not None:
            await self._assert_branch_assignable(company_id, scope, body.branch_id)

        covering_employment = await self._employment_repo.get_employment_as_of(
            self._session, company_id=company_id, employee_id=employee_id, as_of=body.effective_from
        )
        if covering_employment is None:
            raise NoActiveEmploymentError()

        if (
            body.reporting_manager_id is not None
            and caller_employee_id is not None
            and body.reporting_manager_id == caller_employee_id
        ):
            # Self-elevation guard (`docs/modules/employee/27_REPORTING_MANAGER_SECURITY_AUDIT.md`):
            # `reporting_manager_id` is the sole input to `REPORTEES`/`REPORTEE_TREE` data-scope
            # resolution, so naming the acting user as the new manager is a scope-widening write,
            # not an ordinary field change. Rejected unconditionally, regardless of which
            # permission authorized this write, since no permission in the current catalogue is
            # scoped to "may expand my own data scope."
            raise InvalidReportingManagerError(
                field="reporting_manager_id",
                message="reporting_manager_id cannot be set to the acting user's own employee_id",
            )

        if body.change_type == "SHIFT_CHANGE" and body.shift_id is None and not body.clear_shift:
            raise ShiftIdRequiredError()

        # SH-13 - an assignment decides the employee's shift, branch timezone and scoped policies
        # from its start date, so a start inside a closed period would rewrite finalized
        # attendance (the same rule roster writes and shift publishes follow).
        from hrms.modules.attendance.service import AttendanceService

        await AttendanceService(self._session).assert_date_open(
            company_id, body.effective_from, employee_id=employee_id
        )

        if body.reporting_manager_id is not None:
            # Taken before anything the loop walk or the optimistic version check reads: a
            # concurrent writer linking the opposite way waits here, then walks this write's
            # committed link instead of the stale hierarchy it would otherwise have read (READ
            # COMMITTED). Only a write that names a manager can close a loop — clearing one or
            # carrying one forward cannot — so every other assignment write skips the lock.
            await lock_reporting_hierarchy(self._session, company_id)

        current = await self._repo.get_current_assignment(
            self._session, company_id=company_id, employee_id=employee_id
        )
        # SH-13 - the row split by a change dated before a future-dated current row; the new row
        # then fills the gap up to that future row. `base` is the row the new one continues from.
        split: Any | None = None
        base = current

        if current is None:
            missing = [
                field
                for field in ("branch_id", "department_id", "designation_id")
                if getattr(body, field) is None
            ]
            if missing:
                raise AssignmentFieldsRequiredError(missing)
            branch_id = body.branch_id
            department_id = body.department_id
            designation_id = body.designation_id
            grade_id = body.grade_id
            reporting_manager_id = body.reporting_manager_id
            dotted_line_manager_id = body.dotted_line_manager_id
            cost_centre_id = body.cost_centre_id
            shift_id = body.shift_id
            work_location_type: str | None = body.work_location_type
        else:
            # A stale If-Match must win over the date check: when two writers race, the loser
            # re-reads the winner's already-committed row, and the honest answer is 409
            # STALE_RESOURCE (reload and retry), not a 422 about a date it could not have known.
            if expected_version is not None and expected_version != current.version:
                raise StaleResourceError(
                    "This employee's current assignment has been modified by another request",
                    current=assignment_to_audit_dict(assignment_to_read(current)),
                )
            if body.effective_from <= current.effective_from:
                split = await self._row_to_split_before_future_row(
                    company_id, employee_id, body.effective_from, current
                )
                base = split
            if expected_version is None:
                raise AssignmentVersionRequiredError()
            src = split if split is not None else current
            branch_id = body.branch_id if body.branch_id is not None else src.branch_id
            department_id = (
                body.department_id if body.department_id is not None else src.department_id
            )
            designation_id = (
                body.designation_id if body.designation_id is not None else src.designation_id
            )
            grade_id = body.grade_id if body.grade_id is not None else src.grade_id
            if body.clear_reporting_manager:
                reporting_manager_id = None
            elif body.reporting_manager_id is not None:
                reporting_manager_id = body.reporting_manager_id
            else:
                reporting_manager_id = src.reporting_manager_id
            dotted_line_manager_id = (
                body.dotted_line_manager_id
                if body.dotted_line_manager_id is not None
                else src.dotted_line_manager_id
            )
            cost_centre_id = (
                body.cost_centre_id if body.cost_centre_id is not None else src.cost_centre_id
            )
            if body.clear_shift:
                shift_id = None
            else:
                shift_id = body.shift_id if body.shift_id is not None else src.shift_id
            work_location_type = (
                body.work_location_type
                if body.work_location_type is not None
                else src.work_location_type
            )

        if branch_id is not None:
            await self._assert_branch_ownership(company_id, branch_id)
        if department_id is not None:
            await self._assert_department_ownership(company_id, department_id)
        if designation_id is not None:
            await self._assert_designation_ownership(company_id, designation_id)
        if grade_id is not None:
            await self._assert_grade_ownership(company_id, grade_id)
        if shift_id is not None:
            await self._assert_shift_ownership(company_id, shift_id)
        if body.shift_id is not None:
            # SH-13 - a shift chosen here must be scheduled on the start date; otherwise every day
            # from then on calculates as a configuration error.
            from hrms.modules.organisation.exceptions import ShiftVersionNotFoundForDateError
            from hrms.modules.organisation.service import OrganisationService

            try:
                await OrganisationService(self._session).resolve_shift_version_as_of(
                    company_id, body.shift_id, body.effective_from
                )
            except ShiftVersionNotFoundForDateError as exc:
                raise AssignmentShiftNotScheduledError() from exc
        if reporting_manager_id is not None:
            manager_chosen = base is None or reporting_manager_id != base.reporting_manager_id
            await self._assert_manager_reference(
                company_id,
                employee_id,
                reporting_manager_id,
                field="reporting_manager_id",
                eligible_as_of=body.effective_from if manager_chosen else None,
            )
        if dotted_line_manager_id is not None:
            await self._assert_manager_reference(
                company_id, employee_id, dotted_line_manager_id, field="dotted_line_manager_id"
            )

        pending_impact_acknowledged: dict[str, int] | None = None
        if base is not None and reporting_manager_id != base.reporting_manager_id:
            # Evaluated here, inside the write's own transaction, so the figures can never be
            # older than the write itself: the caller must have acknowledged *this* set of
            # pending requests (`pending_impact_token`), not whatever a preview showed earlier.
            counts, impact_token = await self._pending_manager_change_impact(
                company_id, employee_id, new_manager_id=reporting_manager_id
            )
            if counts_total(counts) > 0:
                acknowledged = (
                    body.confirm_pending_request_impact
                    and body.pending_impact_token is not None
                    and hmac.compare_digest(body.pending_impact_token, impact_token)
                )
                if not acknowledged:
                    raise ManagerChangeRequiresConfirmationError(
                        impact=_impact_payload(counts), impact_token=impact_token
                    )
                pending_impact_acknowledged = counts.model_dump()

        now = datetime.now(UTC)
        before_read = assignment_to_read(base) if base is not None else None
        # Read before closing: `close_assignment` refreshes the same row object in the session.
        split_end = split.effective_to if split is not None else None
        split_version = split.version if split is not None else None

        if base is not None:
            assert expected_version is not None  # narrowed above
            # The open row's If-Match was checked above; a split row is guarded by its own
            # version, read in this transaction, so two writers filling the same gap cannot both
            # succeed.
            closed = await self._repo.close_assignment(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                assignment_id=base.id,
                effective_to=body.effective_from - timedelta(days=1),
                expected_version=split_version if split_version is not None else expected_version,
                now=now,
            )
            if closed is None:
                refreshed = await self._repo.get_assignment(
                    self._session,
                    company_id=company_id,
                    employee_id=employee_id,
                    assignment_id=base.id,
                )
                if refreshed is None:
                    raise NotFoundError("Resource not found")
                raise StaleResourceError(
                    "This employee's current assignment has been modified by another request",
                    current=assignment_to_audit_dict(assignment_to_read(refreshed)),
                )

        assignment_id = uuid4()
        try:
            assignment = await self._repo.insert_assignment(
                self._session,
                data={
                    "id": assignment_id,
                    "company_id": company_id,
                    "employee_id": employee_id,
                    "branch_id": branch_id,
                    "department_id": department_id,
                    "designation_id": designation_id,
                    "grade_id": grade_id,
                    "reporting_manager_id": reporting_manager_id,
                    "dotted_line_manager_id": dotted_line_manager_id,
                    "cost_centre_id": cost_centre_id,
                    "shift_id": shift_id,
                    "work_location_type": work_location_type,
                    "change_type": body.change_type,
                    "change_reason": body.change_reason,
                    "effective_from": body.effective_from,
                    "effective_to": split_end,
                    "version": _chained_version(
                        split_version
                        if split_version is not None
                        else expected_version
                        if current is not None
                        else None
                    ),
                    "created_at": now,
                    "updated_at": now,
                },
            )
        except IntegrityError as exc:
            # `employee_assignment_no_overlap` GiST exclusion constraint — the race-condition
            # backstop, mirroring `EmploymentService.create_employment`'s exact pattern.
            raise AssignmentDatesOverlapError() from exc

        after_read = assignment_to_read(assignment)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="ASSIGNMENT_CHANGED",
            entity_type="employee_assignment",
            entity_id=assignment_id,
            before=assignment_to_audit_dict(before_read) if before_read is not None else None,
            after={
                **assignment_to_audit_dict(after_read),
                **(
                    {"pending_request_impact_acknowledged": pending_impact_acknowledged}
                    if pending_impact_acknowledged is not None
                    else {}
                ),
            },
            ip=ip_address,
            user_agent=user_agent,
        )
        # Invariant C - the new assignment can change the employee's shift, branch timezone and
        # SHIFT/BRANCH/DEPARTMENT-scoped policy from its start date.
        from hrms.modules.attendance.recalc import request_recalc

        await request_recalc(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            date_from=body.effective_from,
            date_to=split_end,
            reason="ASSIGNMENT_CREATED",
            source_entity_type="employee_assignment",
            source_entity_id=assignment_id,
            requested_by=actor_user_id,
        )
        return after_read

    async def _row_to_split_before_future_row(
        self, company_id: UUID, employee_id: UUID, effective_from: date, current: Any
    ) -> Any:
        """SH-13 - a change dated on or before the open row's start is allowed only when that open
        row is still in the future (a transfer already scheduled for next month must not block a
        shift change today). The row covering `effective_from` is split there; the future row is
        left as it is. Anything else - rewriting history between two past rows, or a date on the
        open row's own start - is refused as before."""
        from hrms.modules.organisation.service import OrganisationService

        company = await OrganisationService(self._session).get_company_profile(company_id)
        if current.effective_from <= business_today(company.timezone):
            raise InvalidEffectiveFromError()
        covering = await self._repo.get_assignment_as_of(
            self._session, company_id=company_id, employee_id=employee_id, as_of=effective_from
        )
        if (
            covering is None
            or covering.id == current.id
            or covering.effective_from >= effective_from
            or covering.effective_to is None
        ):
            raise InvalidEffectiveFromError(
                "effective_from must fall inside an earlier assignment, strictly after its start"
            )
        return covering

    async def _pending_manager_change_impact(
        self, company_id: UUID, employee_id: UUID, *, new_manager_id: UUID | None
    ) -> tuple[PendingRequestCounts, str]:
        """Counts of the employee's requests that are waiting on a manager's decision and will stay
        with an approver other than `new_manager_id`, plus a token that identifies exactly which
        requests those are. Leave and Attendance own those tables; they answer with plain ids
        through their public seams (same lazy cross-module import convention as the termination
        guard), so nothing here reads another module's data."""
        from hrms.modules.attendance.pending_approvals import (
            list_pending_manager_stage_ids as attendance_pending_ids,
        )
        from hrms.modules.leave.service import LeaveApplicationService

        leave_ids = await LeaveApplicationService(self._session).list_pending_manager_stage_ids(
            company_id, employee_id, excluding_manager_id=new_manager_id
        )
        attendance_ids = await attendance_pending_ids(
            self._session, company_id, employee_id, excluding_manager_id=new_manager_id
        )
        counts = PendingRequestCounts(
            leave=len(leave_ids),
            attendance_regularization=len(attendance_ids["regularization"]),
            overtime=len(attendance_ids["overtime"]),
        )
        digest = hashlib.sha256()
        for part in (
            str(company_id),
            str(employee_id),
            str(new_manager_id),
            *(f"leave:{i}" for i in leave_ids),
            *(f"reg:{i}" for i in attendance_ids["regularization"]),
            *(f"ot:{i}" for i in attendance_ids["overtime"]),
        ):
            digest.update(part.encode())
            digest.update(b"\x00")
        return counts, digest.hexdigest()

    async def get_manager_change_impact(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        proposed_manager_id: UUID | None,
        effective_from: date | None,
        scope: DataScope,
        caller_employee_id: UUID | None,
    ) -> ManagerChangeImpactRead:
        """Read-only preview of what changing (or, with `proposed_manager_id=None`, removing) the
        employee's reporting manager would do to their pending requests. Same visibility rule as
        the write: an employee the caller cannot see is the same 404 as one that does not exist,
        so counts cannot be probed across tenants or outside the caller's scope."""
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        current = await self._repo.get_current_assignment(
            self._session, company_id=company_id, employee_id=employee_id
        )
        current_manager_id = current.reporting_manager_id if current is not None else None
        changes_manager = proposed_manager_id != current_manager_id
        counts, token = await self._pending_manager_change_impact(
            company_id, employee_id, new_manager_id=proposed_manager_id
        )
        if not changes_manager:
            counts = PendingRequestCounts(leave=0, attendance_regularization=0, overtime=0)
        total = counts_total(counts)
        return ManagerChangeImpactRead(
            employee_id=employee_id,
            current_reporting_manager_id=current_manager_id,
            proposed_reporting_manager_id=proposed_manager_id,
            changes_manager=changes_manager,
            new_manager_applies_to_requests_dated_from=effective_from,
            has_pending_requests=total > 0,
            total_pending_requests=total,
            requests=counts,
            requires_confirmation=total > 0,
            impact_token=token,
        )

    async def list_direct_reports(
        self,
        company_id: UUID,
        manager_id: UUID,
        *,
        scope: DataScope,
        caller_employee_id: UUID | None,
        page: PageParams,
        include_inactive: bool = False,
    ) -> tuple[list[DirectReportRead], int]:
        """The employees whose current assignment names `manager_id`, one page at a time.

        `scope` is required (unlike the older methods here, there is no unscoped legacy caller to
        keep working), so the endpoint cannot be reached without a resolved `DataScope`.

        Two independent narrowing steps, both applied in SQL before `LIMIT`/`OFFSET` so a page can
        never be used to walk around authorization:

        1. The *manager* must be someone the caller may see, or the caller themself ("my team" —
           `REPORTEES` never implies `SELF`, so a plain manager would otherwise be unable to ask
           about their own reports). Otherwise the answer is the same `404` a nonexistent or
           cross-tenant id gets, so the endpoint cannot be used to probe who exists or who
           manages whom.
        2. The *rows* are intersected with the caller's visible set. A `REPORTEES` caller asking
           about one of their own reports therefore gets an empty page (they cannot see that
           person's reports), and `total` counts only visible rows, so counts leak nothing either.

        A manager who has left (or been deactivated) can still be queried — that is how HR finds
        the reports still pointing at them. Deactivated *reports* are hidden unless
        `include_inactive` is set; reports whose employment ended have already had their
        assignment closed by termination and so no longer appear.
        """
        # Former employees are included for the manager lookup only: the rows are always people who
        # report to them today.
        visible_ids = await self._employee_service.resolve_visible_employee_ids(
            company_id, scope, caller_employee_id, include_former=True
        )
        manager_lookup_ids = (
            None
            if visible_ids is None
            else (
                visible_ids | {caller_employee_id}
                if caller_employee_id is not None
                else visible_ids
            )
        )
        manager = await self._employee_repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=manager_id,
            visible_employee_ids=manager_lookup_ids,
        )
        if manager is None:
            raise NotFoundError("Resource not found")

        today = await self._employee_service._company_today(company_id)  # noqa: SLF001
        rows = await self._repo.list_direct_reports(
            self._session,
            company_id=company_id,
            manager_employee_id=manager_id,
            as_of=today,
            visible_employee_ids=visible_ids,
            include_inactive=include_inactive,
            limit=page.limit,
            offset=page.offset,
        )
        # Sequential: a single `AsyncSession` cannot run two statements concurrently.
        total = await self._repo.count_direct_reports(
            self._session,
            company_id=company_id,
            manager_employee_id=manager_id,
            as_of=today,
            visible_employee_ids=visible_ids,
            include_inactive=include_inactive,
        )
        employments = await self._employment_repo.list_latest_employments(
            self._session,
            company_id=company_id,
            employee_ids=[employee.id for employee, _assignment in rows],
        )
        reads = []
        for employee, assignment in rows:
            employment = employments.get(employee.id)
            reads.append(
                DirectReportRead(
                    employee_id=employee.id,
                    employee_code=employee.employee_code,
                    first_name=employee.first_name,
                    middle_name=employee.middle_name,
                    last_name=employee.last_name,
                    display_name=employee.display_name,
                    status=employee.status,
                    is_active=employee.is_active,
                    branch_id=assignment.branch_id,
                    department_id=assignment.department_id,
                    designation_id=assignment.designation_id,
                    reporting_since=assignment.effective_from,
                    employment_joining_date=employment.joining_date if employment else None,
                    employment_last_working_day=(
                        employment.last_working_day if employment else None
                    ),
                )
            )
        return reads, total

    async def list_assignments(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        as_of: date | None = None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> list[AssignmentRead]:
        """`scope=None` preserves this service's pre-data-scope behavior exactly (every internal
        caller except `GET .../assignments` itself). `GET .../assignments` passes its resolved
        `DataScope` (`router.py`), narrowing visibility to `SELF`/`REPORTEES`/`REPORTEE_TREE`/
        `COMPANY` per `_assert_employee_visible`, resolved *before* the `as_of` branch so
        `as_of` cannot bypass scope."""
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        if as_of is not None:
            assignment = await self._repo.get_assignment_as_of(
                self._session, company_id=company_id, employee_id=employee_id, as_of=as_of
            )
            return [assignment_to_read(assignment)] if assignment is not None else []
        assignments = await self._repo.list_assignments(
            self._session, company_id=company_id, employee_id=employee_id
        )
        return [assignment_to_read(assignment) for assignment in assignments]

    async def get_assignment(
        self,
        company_id: UUID,
        employee_id: UUID,
        assignment_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> AssignmentRead:
        """`scope=None` preserves pre-data-scope behavior exactly, mirroring
        `list_assignments`."""
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        assignment = await self._repo.get_assignment(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            assignment_id=assignment_id,
        )
        if assignment is None:
            raise NotFoundError("Resource not found")
        return assignment_to_read(assignment)

    async def get_assignment_as_of(
        self, company_id: UUID, employee_id: UUID, as_of: date
    ) -> AssignmentRead | None:
        """The shared cross-module contract (`docs/modules/employee/
        05_EMPLOYEE_ARCHITECTURE_DECISIONS.md` Part B7/E) other modules will call once
        Attendance/Leave/Payroll exist. Does not assert employee existence — callers resolving
        an as-of-date placement for a bulk operation should not pay for that check per call;
        a nonexistent `employee_id` simply yields no covering row, same as an existing employee
        with no assignment history."""
        assignment = await self._repo.get_assignment_as_of(
            self._session, company_id=company_id, employee_id=employee_id, as_of=as_of
        )
        return assignment_to_read(assignment) if assignment is not None else None

    async def list_distinct_employee_ids_for_branch(
        self, company_id: UUID, branch_id: UUID
    ) -> list[UUID]:
        """`ED-12` (execution gate §12.4) — another shared cross-module contract, alongside
        `get_assignment_as_of` above: `organisation.service`'s branch-scope timezone-change guard
        calls this to resolve every employee who has ever been assigned to a branch, not just its
        current roster, before checking whether any of them has computed attendance."""
        return await self._repo.list_distinct_employee_ids_for_branch(
            self._session, company_id=company_id, branch_id=branch_id
        )

    async def count_active_employees_for_master(
        self, company_id: UUID, *, column: str, master_id: UUID, as_of: date
    ) -> int:
        """Shared cross-module contract for `organisation.service`'s deactivation guards
        (department/designation/grade/shift): how many active employees still depend on this
        master record through a live assignment."""
        return await self._repo.count_active_employees_for_master(
            self._session, company_id=company_id, column=column, master_id=master_id, as_of=as_of
        )


class EmployeeCompensationService:
    """E-06 — employee compensation (pay history). One write operation, `create_compensation`,
    covering an employee's first CTC and every later revision alike
    (`docs/modules/employee/17_EMPLOYEE_COMPENSATION_IMPLEMENTATION_PLAN.md` §6) — each is an
    insert of a new effective-dated row, never a column update. No `update_compensation`/
    `delete_compensation` exists; there is no other mutation path.

    Deliberately does **not** validate `annual_ctc_minor` against the employee's current
    assignment's grade `min_ctc`/`max_ctc` band — PD-1 (plan §16), no document names this
    enforcement anywhere, and Grade's CTC fields are informational bands only
    (`docs/modules/grade/01_Grade_Module.md:141`). Also deliberately does not offer
    carry-forward semantics for any field (plan §17.2) — every write states the full new CTC
    explicitly."""

    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._repo = EmployeeCompensationRepository()
        self._employee_repo = EmployeeRepository()
        self._employment_repo = EmploymentRepository()
        self._employee_service = EmployeeService(session, self._settings)
        self._audit = AuditService()

    async def _assert_employee_visible(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
        include_former: bool = False,
    ) -> None:
        """`scope=None` preserves this method's pre-data-scope "exists" behavior exactly (every
        internal caller of this service except the two `GET` routes and `create_compensation`,
        all of which now resolve a real `DataScope`). An out-of-scope target raises the same
        `NotFoundError` -> `404` a nonexistent or cross-tenant ID already raises — no new
        branching, mirroring `EmployeeBankService._assert_employee_visible`'s exact pattern."""
        visible_ids = (
            await self._employee_service.resolve_visible_employee_ids(
                company_id, scope, caller_employee_id, include_former=include_former
            )
            if scope is not None
            else None
        )
        employee = await self._employee_repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")

    async def _company_currency(self, company_id: UUID) -> str:
        """The company's single configured currency — compensation is never converted."""
        from hrms.modules.organisation.service import OrganisationService

        profile = await OrganisationService(self._session, self._settings).get_company_profile(
            company_id
        )
        return profile.currency

    async def create_compensation(
        self,
        company_id: UUID,
        employee_id: UUID,
        body: CompensationCreate,
        *,
        expected_version: int | None,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> CompensationRead:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        await refuse_own_record_change(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            actor_user_id=actor_user_id,
        )

        covering_employment = await self._employment_repo.get_employment_as_of(
            self._session, company_id=company_id, employee_id=employee_id, as_of=body.effective_from
        )
        if covering_employment is None:
            raise NoActiveEmploymentError()

        company_currency = await self._company_currency(company_id)
        if body.currency != company_currency:
            raise CompensationCurrencyMismatchError(company_currency=company_currency)

        current = await self._repo.get_current_compensation(
            self._session, company_id=company_id, employee_id=employee_id
        )

        if current is not None:
            # A stale If-Match must win over the date check: when two writers race, the loser
            # re-reads the winner's already-committed row, and the honest answer is 409
            # STALE_RESOURCE (reload and retry), not a 422 about a date it could not have known.
            if expected_version is not None and expected_version != current.version:
                raise StaleResourceError(
                    "This employee's current compensation has been modified by another request",
                    current=compensation_to_audit_dict(compensation_to_read(current)),
                )
            if body.effective_from <= current.effective_from:
                raise InvalidEffectiveFromError()
            if expected_version is None:
                raise CompensationVersionRequiredError()

        now = datetime.now(UTC)
        before_read = compensation_to_read(current) if current is not None else None

        if current is not None:
            assert expected_version is not None  # narrowed above
            closed = await self._repo.close_compensation(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                compensation_id=current.id,
                effective_to=body.effective_from - timedelta(days=1),
                expected_version=expected_version,
                now=now,
            )
            if closed is None:
                refreshed = await self._repo.get_compensation(
                    self._session,
                    company_id=company_id,
                    employee_id=employee_id,
                    compensation_id=current.id,
                )
                if refreshed is None:
                    raise NotFoundError("Resource not found")
                raise StaleResourceError(
                    "This employee's current compensation has been modified by another request",
                    current=compensation_to_audit_dict(compensation_to_read(refreshed)),
                )

        compensation_id = uuid4()
        try:
            compensation = await self._repo.insert_compensation(
                self._session,
                data={
                    "id": compensation_id,
                    "company_id": company_id,
                    "employee_id": employee_id,
                    "annual_ctc_minor": body.annual_ctc_minor,
                    "currency": body.currency,
                    "revision_type": body.revision_type,
                    "revision_reason": body.revision_reason,
                    "effective_from": body.effective_from,
                    "effective_to": None,
                    "version": _chained_version(expected_version if current is not None else None),
                    "created_at": now,
                    "updated_at": now,
                },
            )
        except IntegrityError as exc:
            # `employee_compensation_no_overlap` GiST exclusion constraint — the race-condition
            # backstop, mirroring `EmployeeAssignmentService.create_assignment`'s exact pattern.
            raise CompensationDatesOverlapError() from exc

        after_read = compensation_to_read(compensation)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="COMPENSATION_REVISED",
            entity_type="employee_compensation",
            entity_id=compensation_id,
            before=compensation_to_audit_dict(before_read) if before_read is not None else None,
            after=compensation_to_audit_dict(after_read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return after_read

    async def list_compensations(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        as_of: date | None = None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> list[CompensationRead]:
        """`scope=None` preserves this service's pre-data-scope behavior exactly (every internal
        caller except `GET .../compensation` itself). `GET .../compensation` passes its resolved
        `DataScope` (`router.py`), narrowing visibility to `SELF`/`REPORTEES`/`REPORTEE_TREE`/
        `COMPANY` per `_assert_employee_visible`."""
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        if as_of is not None:
            compensation = await self._repo.get_compensation_as_of(
                self._session, company_id=company_id, employee_id=employee_id, as_of=as_of
            )
            return [compensation_to_read(compensation)] if compensation is not None else []
        compensations = await self._repo.list_compensations(
            self._session, company_id=company_id, employee_id=employee_id
        )
        return [compensation_to_read(compensation) for compensation in compensations]

    async def get_compensation(
        self,
        company_id: UUID,
        employee_id: UUID,
        compensation_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> CompensationRead:
        """`scope=None` preserves pre-data-scope behavior exactly, mirroring
        `list_compensations`."""
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        compensation = await self._repo.get_compensation(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            compensation_id=compensation_id,
        )
        if compensation is None:
            raise NotFoundError("Resource not found")
        return compensation_to_read(compensation)

    async def get_compensation_as_of(
        self, company_id: UUID, employee_id: UUID, as_of: date
    ) -> CompensationRead | None:
        """The shared cross-module contract (`05_EMPLOYEE_ARCHITECTURE_DECISIONS.md` Part B7/F)
        Payroll will call once it exists. Does not assert employee existence, mirroring
        `EmployeeAssignmentService.get_assignment_as_of`'s exact contract."""
        compensation = await self._repo.get_compensation_as_of(
            self._session, company_id=company_id, employee_id=employee_id, as_of=as_of
        )
        return compensation_to_read(compensation) if compensation is not None else None


def _fiscal_year(day: date) -> int:
    """India-centric April-March FY, identified by its starting calendar year — this task's own
    engineering assumption for FR-PAY-006's "once per FY" rule (`docs/modules/employee/
    29_EMPLOYEE_STATUTORY_IMPLEMENTATION_PLAN.md` §26 item 5); no source document defines the FY
    boundary."""
    return day.year if day.month >= 4 else day.year - 1


class EmployeeStatutoryService:
    """E-07 — employee statutory (PF/ESI/PT/LWF/tax-regime profile). One write operation,
    `create_statutory`, covering an employee's first statutory row and every later revision
    alike (`docs/modules/employee/29_EMPLOYEE_STATUTORY_IMPLEMENTATION_PLAN.md` §20) — each is
    an insert of a new effective-dated row, never a column update. No `update_statutory`/
    `delete_statutory` exists; there is no other mutation path.

    Deliberately does **not** validate `is_pf_applicable`/`is_esi_applicable` against their
    corresponding identifier fields (`pf_number`/`esi_ip_number`), nor against the employing
    legal entity's own PF/ESI registration — both remain open, undocumented product questions
    (plan §17, §26 items 6-7), not invented here."""

    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._repo = EmployeeStatutoryRepository()
        self._employee_repo = EmployeeRepository()
        self._employment_repo = EmploymentRepository()
        self._employee_service = EmployeeService(session, self._settings)
        self._audit = AuditService()

    async def _assert_employee_visible(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
        include_former: bool = False,
    ) -> None:
        """`scope=None` preserves this method's pre-data-scope "exists" behavior exactly (every
        internal caller of this service except the two `GET` routes and `create_statutory`, all
        of which now resolve a real `DataScope`). An out-of-scope target raises the same
        `NotFoundError` -> `404` a nonexistent or cross-tenant ID already raises — no new
        branching, mirroring `EmployeeBankService._assert_employee_visible`'s exact pattern."""
        visible_ids = (
            await self._employee_service.resolve_visible_employee_ids(
                company_id, scope, caller_employee_id, include_former=include_former
            )
            if scope is not None
            else None
        )
        employee = await self._employee_repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")

    async def create_statutory(
        self,
        company_id: UUID,
        employee_id: UUID,
        body: StatutoryCreate,
        *,
        expected_version: int | None,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> StatutoryRead:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        await refuse_own_record_change(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            actor_user_id=actor_user_id,
        )

        covering_employment = await self._employment_repo.get_employment_as_of(
            self._session, company_id=company_id, employee_id=employee_id, as_of=body.effective_from
        )
        if covering_employment is None:
            raise NoActiveEmploymentError()

        current = await self._repo.get_current_statutory(
            self._session, company_id=company_id, employee_id=employee_id
        )

        if current is not None:
            # A stale If-Match must win over the date check: when two writers race, the loser
            # re-reads the winner's already-committed row, and the honest answer is 409
            # STALE_RESOURCE (reload and retry), not a 422 about a date it could not have known.
            if expected_version is not None and expected_version != current.version:
                raise StaleResourceError(
                    "This employee's current statutory record has been modified by another request",
                    current=statutory_to_audit_dict(statutory_to_read(current)),
                )
            if body.effective_from <= current.effective_from:
                raise InvalidEffectiveFromError()
            if expected_version is None:
                raise StatutoryVersionRequiredError()
            if body.tax_regime != current.tax_regime and _fiscal_year(
                current.effective_from
            ) == _fiscal_year(body.effective_from):
                raise TaxRegimeSwitchNotAllowedError()

        now = datetime.now(UTC)
        before_read = statutory_to_read(current) if current is not None else None

        if current is not None:
            assert expected_version is not None  # narrowed above
            closed = await self._repo.close_statutory(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                statutory_id=current.id,
                effective_to=body.effective_from - timedelta(days=1),
                expected_version=expected_version,
                now=now,
            )
            if closed is None:
                refreshed = await self._repo.get_statutory(
                    self._session,
                    company_id=company_id,
                    employee_id=employee_id,
                    statutory_id=current.id,
                )
                if refreshed is None:
                    raise NotFoundError("Resource not found")
                raise StaleResourceError(
                    "This employee's current statutory record has been modified by another request",
                    current=statutory_to_audit_dict(statutory_to_read(refreshed)),
                )

        statutory_id = uuid4()
        try:
            statutory = await self._repo.insert_statutory(
                self._session,
                data={
                    "id": statutory_id,
                    "company_id": company_id,
                    "employee_id": employee_id,
                    "effective_from": body.effective_from,
                    "effective_to": None,
                    "is_pf_applicable": body.is_pf_applicable,
                    "pf_number": body.pf_number,
                    "pf_wage_ceiling_opt_out": body.pf_wage_ceiling_opt_out,
                    "vpf_amount": body.vpf_amount,
                    "vpf_percentage": body.vpf_percentage,
                    "is_esi_applicable": body.is_esi_applicable,
                    "esi_ip_number": body.esi_ip_number,
                    "pt_state_code": body.pt_state_code,
                    "is_lwf_applicable": body.is_lwf_applicable,
                    "tax_regime": body.tax_regime,
                    "is_director": body.is_director,
                    "is_international_worker": body.is_international_worker,
                    "revision_reason": body.revision_reason,
                    "version": _chained_version(expected_version if current is not None else None),
                    "created_at": now,
                    "updated_at": now,
                },
            )
        except IntegrityError as exc:
            # `employee_statutory_no_overlap` GiST exclusion constraint — the race-condition
            # backstop, mirroring `EmployeeCompensationService.create_compensation`'s exact
            # pattern.
            raise StatutoryDatesOverlapError() from exc

        after_read = statutory_to_read(statutory)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="STATUTORY_REVISED",
            entity_type="employee_statutory",
            entity_id=statutory_id,
            before=statutory_to_audit_dict(before_read) if before_read is not None else None,
            after=statutory_to_audit_dict(after_read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return after_read

    async def list_statutories(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        as_of: date | None = None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> list[StatutoryRead]:
        """`scope=None` preserves this service's pre-data-scope behavior exactly (every internal
        caller except `GET .../statutory` itself). `GET .../statutory` passes its resolved
        `DataScope` (`router.py`), narrowing visibility to `SELF`/`REPORTEES`/`REPORTEE_TREE`/
        `COMPANY` per `_assert_employee_visible`."""
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        if as_of is not None:
            statutory = await self._repo.get_statutory_as_of(
                self._session, company_id=company_id, employee_id=employee_id, as_of=as_of
            )
            return [statutory_to_read(statutory)] if statutory is not None else []
        statutories = await self._repo.list_statutories(
            self._session, company_id=company_id, employee_id=employee_id
        )
        return [statutory_to_read(statutory) for statutory in statutories]

    async def get_statutory(
        self,
        company_id: UUID,
        employee_id: UUID,
        statutory_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> StatutoryRead:
        """`scope=None` preserves pre-data-scope behavior exactly, mirroring `list_statutories`."""
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        statutory = await self._repo.get_statutory(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            statutory_id=statutory_id,
        )
        if statutory is None:
            raise NotFoundError("Resource not found")
        return statutory_to_read(statutory)

    async def get_statutory_as_of(
        self, company_id: UUID, employee_id: UUID, as_of: date
    ) -> StatutoryRead | None:
        """The cross-module contract (plan §13) Payroll will call, once per pay run, at
        snapshot time — `get_statutory_as_of(employee_id, date)`. Does not assert employee
        existence, mirroring `EmployeeCompensationService.get_compensation_as_of`'s exact
        contract."""
        statutory = await self._repo.get_statutory_as_of(
            self._session, company_id=company_id, employee_id=employee_id, as_of=as_of
        )
        return statutory_to_read(statutory) if statutory is not None else None


class EmployeeBankService:
    """E-08 — employee banking (payout-account facts). One write operation, `create_bank`,
    covering an employee's first bank row and every later revision alike
    (`docs/modules/employee/33_EMPLOYEE_BANKING_IMPLEMENTATION_PLAN.md` §19) — each is an insert
    of a new effective-dated row, never a column update. No `update_bank`/`delete_bank` exists;
    there is no other mutation path.

    Reuses `EmploymentRepository.get_employment_as_of` for the covering-employment check exactly
    as `EmployeeStatutoryService.create_statutory` does (plan §15 PD-2 Option 1) — a write dated
    on-or-before a `TERMINATED` employment's `last_working_day` succeeds (it falls within the
    closed episode's range); a write dated strictly after `last_working_day` still has no
    covering episode and is rejected. This is a known, named limitation for the
    full-and-final-settlement-correction-after-exit scenario (plan §9), not resolved here since
    no source document specifies a rule beyond it.

    Deliberately does **not** close the employee's current bank row when
    `EmploymentService.terminate_employment` runs — unlike Assignment/Compensation/Statutory,
    the current row must remain open through and after exit for F&F settlement payout (plan §7,
    `05_EMPLOYEE_ARCHITECTURE_DECISIONS.md` Part C "Employee Bank"). No change was made to
    `EmploymentService.terminate_employment` for this slice.

    Same as `EmployeeCompensationService`/`EmployeeStatutoryService`, the two `GET` routes and
    `create_bank` all accept a resolved `DataScope` and bind it via `EmployeeService.
    resolve_visible_employee_ids` — `RBAC_DATA_SCOPE_DECISIONS.md` Decision E is **LOCKED** and
    explicitly names `SELF`-scoped self-service as Banking's intended default (plan §8/§15 PD-1
    Option 2); write-path scoping was closed per `docs/modules/employee/
    39_EMPLOYEE_ACCESS_CONTROL_IMPLEMENTATION_PLAN.md` Phase 2."""

    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._repo = EmployeeBankRepository()
        self._employee_repo = EmployeeRepository()
        self._employment_repo = EmploymentRepository()
        self._employee_service = EmployeeService(session, self._settings)
        self._audit = AuditService()
        self._crypto = PiiCryptoService(self._settings)

    async def _decrypt_bank(self, bank: "EmployeeBank") -> BankRead:
        """DATA-01 (plan §2.5) — the one place `EmployeeBank.account_number_enc` ciphertext is
        turned into plaintext, always after the caller's own permission check has already run
        (every method below only reaches this after `_assert_employee_visible`)."""
        plaintext = await self._crypto.decrypt_column(
            self._session,
            ciphertext=bank.account_number_enc,
            table="employee_bank",
            column="account_number_enc",
            record_id=bank.id,
        )
        return bank_to_read(bank, decrypted_account_number=plaintext)

    async def _assert_employee_visible(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
        include_former: bool = False,
    ) -> None:
        """`scope=None` preserves this method's pre-data-scope "exists" behavior exactly (every
        internal caller of this service except the two `GET` routes and `create_bank`, all of
        which now resolve a real `DataScope`). An out-of-scope target raises the same
        `NotFoundError` → `404` a nonexistent or cross-tenant ID already raises — no new
        branching, mirroring `EmployeeService.get_employee`'s own data-scope convention."""
        visible_ids = (
            await self._employee_service.resolve_visible_employee_ids(
                company_id, scope, caller_employee_id, include_former=include_former
            )
            if scope is not None
            else None
        )
        employee = await self._employee_repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")

    async def create_bank(
        self,
        company_id: UUID,
        employee_id: UUID,
        body: BankCreate,
        *,
        expected_version: int | None,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> BankRead:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        await refuse_own_record_change(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            actor_user_id=actor_user_id,
        )

        covering_employment = await self._employment_repo.get_employment_as_of(
            self._session, company_id=company_id, employee_id=employee_id, as_of=body.effective_from
        )
        if covering_employment is None:
            raise NoActiveEmploymentError()

        current = await self._repo.get_current_bank(
            self._session, company_id=company_id, employee_id=employee_id
        )

        if current is not None:
            # A stale If-Match must win over the date check: when two writers race, the loser
            # re-reads the winner's already-committed row, and the honest answer is 409
            # STALE_RESOURCE (reload and retry), not a 422 about a date it could not have known.
            if expected_version is not None and expected_version != current.version:
                raise StaleResourceError(
                    "This employee's current bank record has been modified by another request",
                    current=bank_to_audit_dict(await self._decrypt_bank(current)),
                )
            if body.effective_from <= current.effective_from:
                raise InvalidEffectiveFromError()
            if expected_version is None:
                raise BankVersionRequiredError()

        now = datetime.now(UTC)
        before_read = await self._decrypt_bank(current) if current is not None else None

        if current is not None:
            assert expected_version is not None  # narrowed above
            closed = await self._repo.close_bank(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                bank_id=current.id,
                effective_to=body.effective_from - timedelta(days=1),
                expected_version=expected_version,
                now=now,
            )
            if closed is None:
                refreshed = await self._repo.get_bank(
                    self._session,
                    company_id=company_id,
                    employee_id=employee_id,
                    bank_id=current.id,
                )
                if refreshed is None:
                    raise NotFoundError("Resource not found")
                raise StaleResourceError(
                    "This employee's current bank record has been modified by another request",
                    current=bank_to_audit_dict(await self._decrypt_bank(refreshed)),
                )

        # DATA-01 (plan §2.4/§2.5) — `bank_id` is generated up front (this codebase's own
        # `id=uuid4()`-at-construction convention) specifically so it is available to bind the
        # AAD before the row is ever persisted: encryption happens here, explicitly, in the
        # authorized service method, never inside the ORM/repository layer.
        bank_id = uuid4()
        encrypted_account_number = await self._crypto.encrypt_column(
            self._session,
            plaintext=body.account_number_enc,
            table="employee_bank",
            column="account_number_enc",
            record_id=bank_id,
        )
        try:
            bank = await self._repo.insert_bank(
                self._session,
                data={
                    "id": bank_id,
                    "company_id": company_id,
                    "employee_id": employee_id,
                    "effective_from": body.effective_from,
                    "effective_to": None,
                    "account_holder_name": body.account_holder_name,
                    "account_number_enc": encrypted_account_number,
                    "bank_name": body.bank_name,
                    "ifsc": body.ifsc,
                    "branch_name": body.branch_name,
                    "payment_mode": body.payment_mode,
                    "is_primary": True,
                    "verification_status": "PENDING",
                    "penny_drop_reference": None,
                    "version": _chained_version(expected_version if current is not None else None),
                    "created_at": now,
                    "updated_at": now,
                },
            )
        except IntegrityError as exc:
            # `employee_bank_no_overlap` GiST exclusion constraint — the race-condition
            # backstop, mirroring `EmployeeStatutoryService.create_statutory`'s exact pattern.
            raise BankDatesOverlapError() from exc

        # Reuses the plaintext already in hand (`body.account_number_enc`) rather than issuing an
        # immediate, redundant decrypt of what this same call just encrypted.
        after_read = bank_to_read(bank, decrypted_account_number=body.account_number_enc)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="BANK_REVISED",
            entity_type="employee_bank",
            entity_id=bank_id,
            before=bank_to_audit_dict(before_read) if before_read is not None else None,
            after=bank_to_audit_dict(after_read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return after_read

    async def list_banks(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        as_of: date | None = None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> list[BankRead]:
        """`scope=None` preserves this service's pre-data-scope behavior exactly (every internal
        caller except `GET .../bank` itself). `GET .../bank` passes its resolved `DataScope`
        (`router.py`), narrowing visibility to `SELF`/`REPORTEES`/`REPORTEE_TREE`/`COMPANY` per
        `_assert_employee_visible` — see class docstring."""
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        if as_of is not None:
            bank = await self._repo.get_bank_as_of(
                self._session, company_id=company_id, employee_id=employee_id, as_of=as_of
            )
            return [await self._decrypt_bank(bank)] if bank is not None else []
        banks = await self._repo.list_banks(
            self._session, company_id=company_id, employee_id=employee_id
        )
        return [await self._decrypt_bank(bank) for bank in banks]

    async def get_bank(
        self,
        company_id: UUID,
        employee_id: UUID,
        bank_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> BankRead:
        """`scope=None` preserves pre-data-scope behavior exactly, mirroring `list_banks`."""
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        bank = await self._repo.get_bank(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            bank_id=bank_id,
        )
        if bank is None:
            raise NotFoundError("Resource not found")
        return await self._decrypt_bank(bank)

    async def get_bank_as_of(
        self, company_id: UUID, employee_id: UUID, as_of: date
    ) -> BankRead | None:
        """The cross-module contract (plan §11) Payroll will call at bank-advice-generation
        time — `get_bank_as_of(employee_id, date)`. Does not assert employee existence,
        mirroring `EmployeeStatutoryService.get_statutory_as_of`'s exact contract."""
        bank = await self._repo.get_bank_as_of(
            self._session, company_id=company_id, employee_id=employee_id, as_of=as_of
        )
        return await self._decrypt_bank(bank) if bank is not None else None


class EmployeeExperienceService:
    """Previous employment / PF continuity (market-parity onboarding-data pass, part 4) — a
    plain one-to-many list, not effective-dated history like Statutory/Bank/Compensation.
    `create_experience` always inserts a new independent row (no "current row" to close, no
    `expected_version` on create); `delete_experience` is the only mutation path after that,
    gated by the row's own `version` for optimistic concurrency, mirroring `close_statutory`'s
    shape but as a soft-delete rather than a field update. No covering-employment check (unlike
    Bank/Statutory/Compensation) — a candidate's past-employer history has no relationship to
    their own current employment period."""

    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._repo = EmployeeExperienceRepository()
        self._employee_repo = EmployeeRepository()
        self._employee_service = EmployeeService(session, self._settings)
        self._audit = AuditService()

    async def _assert_employee_visible(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
        include_former: bool = False,
    ) -> None:
        visible_ids = (
            await self._employee_service.resolve_visible_employee_ids(
                company_id, scope, caller_employee_id, include_former=include_former
            )
            if scope is not None
            else None
        )
        employee = await self._employee_repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")

    async def create_experience(
        self,
        company_id: UUID,
        employee_id: UUID,
        body: EmployeeExperienceCreate,
        *,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeExperienceRead:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )

        now = datetime.now(UTC)
        experience_id = uuid4()
        experience = await self._repo.insert_experience(
            self._session,
            data={
                "id": experience_id,
                "company_id": company_id,
                "employee_id": employee_id,
                "company_name": body.company_name,
                "designation": body.designation,
                "from_date": body.from_date,
                "to_date": body.to_date,
                "last_ctc_minor": body.last_ctc_minor,
                "reason_for_leaving": body.reason_for_leaving,
                "had_prior_pf_membership": body.had_prior_pf_membership,
                "previous_uan": body.previous_uan,
                "previous_pf_account_number": body.previous_pf_account_number,
                "previous_esi_ip_number": body.previous_esi_ip_number,
                "document_id": body.document_id,
                "version": 1,
                "created_at": now,
                "updated_at": now,
            },
        )

        read = employee_experience_to_read(experience)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_EXPERIENCE_CREATED",
            entity_type="employee_experience",
            entity_id=experience_id,
            after=employee_experience_to_audit_dict(read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return read

    async def list_experiences(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> list[EmployeeExperienceRead]:
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        experiences = await self._repo.list_experiences(
            self._session, company_id=company_id, employee_id=employee_id
        )
        return [employee_experience_to_read(e) for e in experiences]

    async def get_experience(
        self,
        company_id: UUID,
        employee_id: UUID,
        experience_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> EmployeeExperienceRead:
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        experience = await self._repo.get_experience(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            experience_id=experience_id,
        )
        if experience is None:
            raise NotFoundError("Resource not found")
        return employee_experience_to_read(experience)

    async def delete_experience(
        self,
        company_id: UUID,
        employee_id: UUID,
        experience_id: UUID,
        *,
        expected_version: int,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        current = await self._repo.get_experience(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            experience_id=experience_id,
        )
        if current is None:
            raise NotFoundError("Resource not found")

        now = datetime.now(UTC)
        deleted = await self._repo.delete_experience(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            experience_id=experience_id,
            expected_version=expected_version,
            now=now,
        )
        if deleted is None:
            refreshed = await self._repo.get_experience(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                experience_id=experience_id,
            )
            if refreshed is None:
                raise NotFoundError("Resource not found")
            raise StaleResourceError(
                "This experience record has been modified by another request",
                current=employee_experience_to_audit_dict(employee_experience_to_read(refreshed)),
            )

        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_EXPERIENCE_DELETED",
            entity_type="employee_experience",
            entity_id=experience_id,
            before=employee_experience_to_audit_dict(employee_experience_to_read(current)),
            ip=ip_address,
            user_agent=user_agent,
        )


class EmployeeEducationService:
    """Education history (market-parity onboarding-data pass, part 5) — mirrors
    `EmployeeExperienceService`'s exact shape (plain one-to-many list, no covering-employment
    check, soft-delete the only mutation path after insert)."""

    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._repo = EmployeeEducationRepository()
        self._employee_repo = EmployeeRepository()
        self._employee_service = EmployeeService(session, self._settings)
        self._audit = AuditService()

    async def _assert_employee_visible(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
        include_former: bool = False,
    ) -> None:
        visible_ids = (
            await self._employee_service.resolve_visible_employee_ids(
                company_id, scope, caller_employee_id, include_former=include_former
            )
            if scope is not None
            else None
        )
        employee = await self._employee_repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")

    async def create_education(
        self,
        company_id: UUID,
        employee_id: UUID,
        body: EmployeeEducationCreate,
        *,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeEducationRead:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )

        now = datetime.now(UTC)
        education_id = uuid4()
        education = await self._repo.insert_education(
            self._session,
            data={
                "id": education_id,
                "company_id": company_id,
                "employee_id": employee_id,
                "qualification": body.qualification,
                "institution_name": body.institution_name,
                "year_of_passing": body.year_of_passing,
                "document_id": body.document_id,
                "version": 1,
                "created_at": now,
                "updated_at": now,
            },
        )

        read = employee_education_to_read(education)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_EDUCATION_CREATED",
            entity_type="employee_education",
            entity_id=education_id,
            after=employee_education_to_audit_dict(read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return read

    async def list_educations(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> list[EmployeeEducationRead]:
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        educations = await self._repo.list_educations(
            self._session, company_id=company_id, employee_id=employee_id
        )
        return [employee_education_to_read(e) for e in educations]

    async def get_education(
        self,
        company_id: UUID,
        employee_id: UUID,
        education_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> EmployeeEducationRead:
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        education = await self._repo.get_education(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            education_id=education_id,
        )
        if education is None:
            raise NotFoundError("Resource not found")
        return employee_education_to_read(education)

    async def delete_education(
        self,
        company_id: UUID,
        employee_id: UUID,
        education_id: UUID,
        *,
        expected_version: int,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        current = await self._repo.get_education(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            education_id=education_id,
        )
        if current is None:
            raise NotFoundError("Resource not found")

        now = datetime.now(UTC)
        deleted = await self._repo.delete_education(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            education_id=education_id,
            expected_version=expected_version,
            now=now,
        )
        if deleted is None:
            refreshed = await self._repo.get_education(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                education_id=education_id,
            )
            if refreshed is None:
                raise NotFoundError("Resource not found")
            raise StaleResourceError(
                "This education record has been modified by another request",
                current=employee_education_to_audit_dict(employee_education_to_read(refreshed)),
            )

        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_EDUCATION_DELETED",
            entity_type="employee_education",
            entity_id=education_id,
            before=employee_education_to_audit_dict(employee_education_to_read(current)),
            ip=ip_address,
            user_agent=user_agent,
        )


class EmployeeDependentService:
    """PF/Gratuity nominee declaration + ESI family details (market-parity onboarding-data
    pass, part 6) — mirrors `EmployeeEducationService`'s exact shape (plain one-to-many list, no
    covering-employment check, soft-delete the only mutation path after insert), plus two things
    neither Experience nor Education need: `aadhaar_number_enc` is DATA-01-encrypted at create
    time (same `create_bank`-style up-front-id-then-encrypt pattern), and each nominee scheme's
    (`is_pf_nominee`/`is_gratuity_nominee`) share percentage is validated against the sum of the
    employee's *other* nominee dependents in that same scheme before insert — a DB `CHECK` cannot
    aggregate across sibling rows, so this is the one place that rule can live."""

    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._repo = EmployeeDependentRepository()
        self._employee_repo = EmployeeRepository()
        self._employee_service = EmployeeService(session, self._settings)
        self._audit = AuditService()
        self._crypto = PiiCryptoService(self._settings)

    async def _decrypt_dependent(self, dependent: "EmployeeDependent") -> EmployeeDependentRead:
        plaintext = await self._crypto.decrypt_column(
            self._session,
            ciphertext=dependent.aadhaar_number_enc,
            table="employee_dependent",
            column="aadhaar_number_enc",
            record_id=dependent.id,
        )
        return employee_dependent_to_read(dependent, decrypted_aadhaar_number=plaintext)

    async def _assert_employee_visible(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
        include_former: bool = False,
    ) -> None:
        visible_ids = (
            await self._employee_service.resolve_visible_employee_ids(
                company_id, scope, caller_employee_id, include_former=include_former
            )
            if scope is not None
            else None
        )
        employee = await self._employee_repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")

    async def _assert_percentage_within_limit(
        self, company_id: UUID, employee_id: UUID, body: EmployeeDependentCreate
    ) -> None:
        if body.is_pf_nominee:
            existing = await self._repo.sum_pf_nominee_percentage(
                self._session, company_id=company_id, employee_id=employee_id
            )
            total = existing + (body.pf_nominee_share_percentage or 0)
            if total > 100:
                raise NomineePercentageExceededError(
                    field="pf_nominee_share_percentage", scheme="PF", total=total
                )
        if body.is_gratuity_nominee:
            existing = await self._repo.sum_gratuity_nominee_percentage(
                self._session, company_id=company_id, employee_id=employee_id
            )
            total = existing + (body.gratuity_nominee_share_percentage or 0)
            if total > 100:
                raise NomineePercentageExceededError(
                    field="gratuity_nominee_share_percentage", scheme="Gratuity", total=total
                )

    async def create_dependent(
        self,
        company_id: UUID,
        employee_id: UUID,
        body: EmployeeDependentCreate,
        *,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeDependentRead:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        await self._assert_percentage_within_limit(company_id, employee_id, body)

        now = datetime.now(UTC)
        # DATA-01 (plan §2.4/§2.5) — `dependent_id` is generated up front, same convention
        # `EmployeeBankService.create_bank` uses for `account_number_enc`, so it is available to
        # bind the AAD before the row is ever persisted.
        dependent_id = uuid4()
        encrypted_aadhaar = await self._crypto.encrypt_column(
            self._session,
            plaintext=body.aadhaar_number_enc,
            table="employee_dependent",
            column="aadhaar_number_enc",
            record_id=dependent_id,
        )
        dependent = await self._repo.insert_dependent(
            self._session,
            data={
                "id": dependent_id,
                "company_id": company_id,
                "employee_id": employee_id,
                "full_name": body.full_name,
                "relationship": body.relationship,
                "date_of_birth": body.date_of_birth,
                "gender": body.gender,
                "is_minor": body.is_minor,
                "guardian_name": body.guardian_name,
                "guardian_relationship": body.guardian_relationship,
                "aadhaar_number_enc": encrypted_aadhaar,
                "is_pf_nominee": body.is_pf_nominee,
                "pf_nominee_share_percentage": body.pf_nominee_share_percentage,
                "is_gratuity_nominee": body.is_gratuity_nominee,
                "gratuity_nominee_share_percentage": body.gratuity_nominee_share_percentage,
                "is_esi_dependent": body.is_esi_dependent,
                "document_id": body.document_id,
                "version": 1,
                "created_at": now,
                "updated_at": now,
            },
        )

        # Reuses the plaintext already in hand (`body.aadhaar_number_enc`) rather than issuing an
        # immediate, redundant decrypt of what this same call just encrypted.
        read = employee_dependent_to_read(
            dependent, decrypted_aadhaar_number=body.aadhaar_number_enc
        )
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_DEPENDENT_CREATED",
            entity_type="employee_dependent",
            entity_id=dependent_id,
            after=employee_dependent_to_audit_dict(read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return read

    async def list_dependents(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> list[EmployeeDependentRead]:
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        dependents = await self._repo.list_dependents(
            self._session, company_id=company_id, employee_id=employee_id
        )
        return [await self._decrypt_dependent(d) for d in dependents]

    async def get_dependent(
        self,
        company_id: UUID,
        employee_id: UUID,
        dependent_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> EmployeeDependentRead:
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        dependent = await self._repo.get_dependent(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            dependent_id=dependent_id,
        )
        if dependent is None:
            raise NotFoundError("Resource not found")
        return await self._decrypt_dependent(dependent)

    async def delete_dependent(
        self,
        company_id: UUID,
        employee_id: UUID,
        dependent_id: UUID,
        *,
        expected_version: int,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        current = await self._repo.get_dependent(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            dependent_id=dependent_id,
        )
        if current is None:
            raise NotFoundError("Resource not found")
        current_read = await self._decrypt_dependent(current)

        now = datetime.now(UTC)
        deleted = await self._repo.delete_dependent(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            dependent_id=dependent_id,
            expected_version=expected_version,
            now=now,
        )
        if deleted is None:
            refreshed = await self._repo.get_dependent(
                self._session,
                company_id=company_id,
                employee_id=employee_id,
                dependent_id=dependent_id,
            )
            if refreshed is None:
                raise NotFoundError("Resource not found")
            raise StaleResourceError(
                "This dependent record has been modified by another request",
                current=employee_dependent_to_audit_dict(await self._decrypt_dependent(refreshed)),
            )

        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_DEPENDENT_DELETED",
            entity_type="employee_dependent",
            entity_id=dependent_id,
            before=employee_dependent_to_audit_dict(current_read),
            ip=ip_address,
            user_agent=user_agent,
        )


class EmployeeDocumentService:
    """An employee's ongoing document store (post-onboarding document management) — HR/Admin
    upload/delete/review, gated by `EMPLOYEE.UPDATE_SENSITIVE`; read access (list, with
    presigned download URLs) is gated by `EMPLOYEE.VIEW_DOCUMENTS`, `SELF`-scoped for the base
    `EMPLOYEE` role so an employee can see their own documents read-only.

    Unlike `OnboardingDocumentService`, there is no case-status writability gate — the only gate
    on every method here is `_assert_employee_visible` (identical body to
    `EmployeeExperienceService`'s own) plus whatever permission the caller's route resolved.
    `Employee.status` (active/terminated/etc.) is never consulted: a terminated employee's
    documents remain fully visible/manageable to anyone whose scope already covers them, same as
    every other employee sub-resource in this module."""

    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._repo = EmployeeDocumentRepository()
        self._employee_repo = EmployeeRepository()
        self._employee_service = EmployeeService(session, self._settings)
        self._storage = DocumentStorageService(self._settings)
        self._audit = AuditService()

    async def _assert_employee_visible(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None,
        caller_employee_id: UUID | None,
        include_former: bool = False,
    ) -> None:
        visible_ids = (
            await self._employee_service.resolve_visible_employee_ids(
                company_id, scope, caller_employee_id, include_former=include_former
            )
            if scope is not None
            else None
        )
        employee = await self._employee_repo.get_employee(
            self._session,
            company_id=company_id,
            employee_id=employee_id,
            visible_employee_ids=visible_ids,
        )
        if employee is None:
            raise NotFoundError("Resource not found")

    @logged_operation("documents.employee_document.upload", logger_name="hrms.documents")
    async def upload_document(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        document_type: str,
        filename: str,
        content_type: str,
        data: bytes,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeDocumentRead:
        """`content_type` (the client's `UploadFile.content_type`) is accepted for interface
        compatibility but never trusted or persisted — same SEC-04 posture as
        `OnboardingDocumentService.upload_document`, the stored `content_type`/object-key
        extension are both derived from `sniff_document_content_type(data)` instead."""
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        if document_type not in EMPLOYEE_DOCUMENT_TYPES:
            raise InvalidEmployeeDocumentTypeError(document_type)
        if len(data) > EMPLOYEE_DOCUMENT_MAX_SIZE_BYTES:
            raise EmployeeDocumentTooLargeError(EMPLOYEE_DOCUMENT_MAX_SIZE_BYTES)

        sniffed = sniff_document_content_type(data)
        if sniffed is None:
            raise UnsupportedEmployeeDocumentContentError()
        sniffed_content_type, extension = sniffed
        display_filename = sanitize_display_filename(filename)

        now = datetime.now(UTC)
        document_id = uuid4()
        s3_key = safe_employee_document_object_key(
            company_id=company_id,
            employee_id=employee_id,
            document_id=document_id,
            extension=extension,
        )
        await self._storage.put_object(key=s3_key, body=data, content_type=sniffed_content_type)

        document = await self._repo.insert_document(
            self._session,
            data={
                "id": document_id,
                "company_id": company_id,
                "employee_id": employee_id,
                "document_type": document_type,
                "s3_key": s3_key,
                "original_filename": display_filename,
                "content_type": sniffed_content_type,
                "size_bytes": len(data),
                "status": "PENDING",
                "uploaded_at": now,
                "created_at": now,
                "updated_at": now,
                "source_onboarding_document_id": None,
            },
        )
        read = employee_document_to_read(document)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_DOCUMENT_UPLOADED",
            entity_type="employee_document",
            entity_id=document_id,
            after=employee_document_to_audit_dict(read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return read

    async def list_documents_with_urls(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> list[EmployeeDocumentWithUrlRead]:
        """The only list method this service exposes — a presigned GET URL per document for
        every caller who can see the list at all (HR/Admin and the SELF-scoped employee alike).
        Unlike onboarding's split `list_documents`/`list_documents_with_urls`, there is no
        "candidate might still replace an unreviewed upload" case here to justify withholding
        the URL from one of the two caller types."""
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        documents = await self._repo.list_documents(
            self._session, company_id=company_id, employee_id=employee_id
        )
        result = []
        for document in documents:
            url = await self._storage.presigned_get_url(
                key=document.s3_key,
                response_content_disposition=content_disposition_attachment(
                    document.original_filename
                ),
            )
            result.append(employee_document_to_read_with_url(document, url))
        return result

    async def get_photo(
        self,
        company_id: UUID,
        employee_id: UUID,
        *,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
    ) -> tuple[bytes, str]:
        """The newest PHOTO on the record that is a picture and was not rejected, as bytes: shown
        inside a screen, where the browser's content policy refuses the storage's own URLs."""
        await self._assert_employee_visible(
            company_id,
            employee_id,
            scope=scope,
            caller_employee_id=caller_employee_id,
            include_former=True,
        )
        documents = await self._repo.list_documents(
            self._session, company_id=company_id, employee_id=employee_id
        )
        for document in reversed(documents):  # listed oldest first
            if (
                document.document_type == "PHOTO"
                and document.status != "REJECTED"
                and document.content_type.startswith("image/")
            ):
                return await self._storage.get_object(key=document.s3_key), document.content_type
        raise NotFoundError("Resource not found")

    @logged_operation("documents.employee_document.delete", logger_name="hrms.documents")
    async def delete_document(
        self,
        company_id: UUID,
        employee_id: UUID,
        document_id: UUID,
        *,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        document = await self._repo.get_document(
            self._session, company_id=company_id, employee_id=employee_id, document_id=document_id
        )
        if document is None:
            raise NotFoundError("Resource not found")

        before = employee_document_to_audit_dict(employee_document_to_read(document))
        await self._storage.delete_object(key=document.s3_key)
        await self._repo.delete_document(self._session, document=document)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_DOCUMENT_DELETED",
            entity_type="employee_document",
            entity_id=document_id,
            before=before,
            ip=ip_address,
            user_agent=user_agent,
        )

    @logged_operation("documents.employee_document.review", logger_name="hrms.documents")
    async def review_document(
        self,
        company_id: UUID,
        employee_id: UUID,
        document_id: UUID,
        *,
        status: str,
        rejection_reason: str | None,
        actor_user_id: UUID | None,
        scope: DataScope | None = None,
        caller_employee_id: UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeDocumentRead:
        await self._assert_employee_visible(
            company_id, employee_id, scope=scope, caller_employee_id=caller_employee_id
        )
        document = await self._repo.get_document(
            self._session, company_id=company_id, employee_id=employee_id, document_id=document_id
        )
        if document is None:
            raise NotFoundError("Resource not found")

        now = datetime.now(UTC)
        updated = await self._repo.update_review(
            self._session,
            document=document,
            status=status,
            rejection_reason=rejection_reason,
            verified_by_user_id=actor_user_id,
            now=now,
        )
        read = employee_document_to_read(updated)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_DOCUMENT_REVIEWED",
            entity_type="employee_document",
            entity_id=document_id,
            after=employee_document_to_audit_dict(read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return read

    async def migrate_from_onboarding(
        self,
        company_id: UUID,
        employee_id: UUID,
        onboarding_document: Any,
        *,
        actor_user_id: UUID | None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> EmployeeDocumentRead:
        """Called once per document, from `OnboardingActivationService.activate_case`, for every
        `OnboardingDocument` row belonging to the case being activated. `onboarding_document` is
        untyped (`Any`) deliberately — the employee module never imports onboarding's model
        classes (the dependency direction between these two modules runs the other way; see this
        module's `document_validation.py` docstring), so this method only ever reads plain
        attributes off whatever row-like object the caller passes (duck-typed: `document_type`,
        `s3_key`, `original_filename`, `content_type`, `size_bytes`, `status`,
        `verified_by_user_id`, `verified_at`, `rejection_reason`, `uploaded_at`, `id`).

        Copies the source document's bytes to a **new** `employee/...`-prefixed S3 object rather
        than reusing the source's own `onboarding/...` key — `delete_document` above calls
        `storage.delete_object` on whatever key a row holds, and the source `OnboardingDocument`
        row is never deleted by activation (it stays reachable from the old onboarding case's own
        admin view indefinitely). Sharing one S3 object between two independently-deletable rows
        would let deleting the migrated copy silently break the source row's still-live download
        link. The one-time extra GET+PUT per document (bounded by the existing 10MB cap, at the
        already-infrequent activation event) buys full lifecycle independence between the two
        rows. No re-validation (sniff/size-cap) of the bytes happens here — they were already
        validated once, at original upload time, under the same rules.

        Preserves `document_type`/`original_filename`/`content_type`/`size_bytes`/`status`/
        `verified_by_user_id`/`verified_at`/`rejection_reason`/`uploaded_at` as-is from the
        source — an already-`VERIFIED` onboarding document stays `VERIFIED` here; a `PENDING`
        one stays `PENDING`, now awaiting review in its new, permanent home. Does not re-run
        `_assert_employee_visible`: activation is a system-initiated action composing the
        employee module's services with no acting caller's own visibility to narrow against,
        same `scope=None`/`caller_employee_id=None` posture every other sub-resource call in
        `OnboardingActivationService.activate_case` already uses."""
        extension = ""
        if "." in onboarding_document.s3_key.rsplit("/", 1)[-1]:
            extension = "." + onboarding_document.s3_key.rsplit(".", 1)[-1]
        document_id = uuid4()
        new_key = safe_employee_document_object_key(
            company_id=company_id,
            employee_id=employee_id,
            document_id=document_id,
            extension=extension,
        )
        data = await self._storage.get_object(key=onboarding_document.s3_key)
        await self._storage.put_object(
            key=new_key, body=data, content_type=onboarding_document.content_type
        )

        now = datetime.now(UTC)
        document = await self._repo.insert_document(
            self._session,
            data={
                "id": document_id,
                "company_id": company_id,
                "employee_id": employee_id,
                "document_type": onboarding_document.document_type,
                "s3_key": new_key,
                "original_filename": onboarding_document.original_filename,
                "content_type": onboarding_document.content_type,
                "size_bytes": onboarding_document.size_bytes,
                "status": onboarding_document.status,
                "verified_by_user_id": onboarding_document.verified_by_user_id,
                "verified_at": onboarding_document.verified_at,
                "rejection_reason": onboarding_document.rejection_reason,
                "uploaded_at": onboarding_document.uploaded_at,
                "created_at": now,
                "updated_at": now,
                "source_onboarding_document_id": onboarding_document.id,
            },
        )
        read = employee_document_to_read(document)
        await self._audit.record(
            self._session,
            company_id=company_id,
            actor_user_id=actor_user_id,
            action="EMPLOYEE_DOCUMENT_MIGRATED_FROM_ONBOARDING",
            entity_type="employee_document",
            entity_id=document_id,
            after=employee_document_to_audit_dict(read),
            ip=ip_address,
            user_agent=user_agent,
        )
        return read
