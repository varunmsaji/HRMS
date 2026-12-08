# 21b — File Index: API module `employee`

`apps/api/src/hrms/modules/employee/`

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/hrms/modules/employee/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `coverage.py` | 90 | The one authoritative answer to "does an employment spell cover this date range?". | `class EmploymentCoverageStatus`, `class EmploymentCoverage`, `_covering()`, `_uncovered()`, `evaluate_employment_coverage()` |
| `dependencies.py` | 82 | FastAPI `Depends()` wiring for the employee module's services. | `get_employee_service()`, `get_employment_service()`, `get_employee_assignment_service()`, `get_employee_compensation_service()`, `get_employee_statutory_service()`, `get_employee_bank_service()`, `get_employee_experience_service()`, `get_employee_education_service()` … (+2) |
| `directory.py` | 132 | Read-only directory enrichment for the Employees screen: | `class DirectorySummary`, `class DirectoryRow`, `async directory_summary()`, `async directory_rows()` |
| `document_validation.py` | 66 | Content-based validation for employee document uploads. | `sniff_document_content_type()`, `sanitize_display_filename()`, `safe_employee_document_object_key()`, `content_disposition_attachment()` |
| `exceptions.py` | 694 | Module-specific AppError subclasses for the employee module. | `class StaleResourceError`, `class ManagerChangeRequiresConfirmationError`, `class EmployeeSeatLimitExceededError`, `class InvalidLegalEntityReferenceError`, `class EmploymentDatesOverlapError`, `class EmploymentNotActiveError`, `class EmployeeNotOnProbationError`, `class InvalidLastWorkingDayError` … (+28) |
| `models.py` | 506 | ORM models owned by the employee module. | `class Employee`, `class Employment`, `class EmployeeAssignment`, `class EmployeeCompensation`, `class EmployeeStatutory`, `class EmployeeBank`, `class EmployeeExperience`, `class EmployeeEducation` … (+3) |
| `permissions.py` | 198 | Permission codes owned by the employee module. | — |
| `repository.py` | 1424 | Pure-query repository for the employee module — no business rules (Module Standard §2), mirroring `organisation/repository.py`'s own convention exactly. | `class EmployeeRepository`, `class EmploymentRepository`, `class EmployeeAssignmentRepository`, `class EmployeeCompensationRepository`, `class EmployeeStatutoryRepository`, `class EmployeeBankRepository`, `class EmployeeExperienceRepository`, `class EmployeeEducationRepository` … (+2) |
| `router.py` | 1428 | HTTP routes for the employee module — thin layer only, per Module Standard §2. | `async get_directory_summary()`, `async get_directory_rows()`, `async list_employees()`, `async create_employee()`, `async get_employee()`, `async update_employee()`, `async deactivate_employee()`, `async confirm_employee()` … (+37) |
| `schemas.py` | 1298 | Pydantic request/response schemas for the employee module — E-01 (identity foundation) only. | `_validate_personal_email()`, `_validate_name()`, `_validate_dob()`, `_validate_custom_fields()`, `class _EmployeeFieldRules`, `class EmployeeCreate`, `class EmployeeUpdate`, `class EmployeeConfirmInput` … (+53) |
| `service.py` | 4372 | Business logic for the employee module — E-01 (identity foundation), E-03 (employment lifecycle), E-04 (employee assignment), E-06 (employee compensation), E-07 (employee statutory), and E-08 (employee banking). | `counts_total()`, `_impact_payload()`, `_chained_version()`, `class EmployeeService`, `class EmploymentService`, `class EmployeeAssignmentService`, `class EmployeeCompensationService`, `_fiscal_year()` … (+6) |
| `tasks.py` | 53 | Celery tasks owned by the employee module. | `async _list_active_company_ids()`, `async _enforce_company_async()`, `enforce_terminations_company()`, `run_termination_access_sweep()` |

**Totals for this document:** 13 files, 10,344 lines.