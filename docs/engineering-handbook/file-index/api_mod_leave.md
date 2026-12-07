# 21b — File Index: API module `leave`

`apps/api/src/hrms/modules/leave/`

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/hrms/modules/leave/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `approval_chain.py` | 70 | Leave approval-chain stage resolution (LEAVE_DECISION_LOG.md LD-05/LD-23). | `effective_stage_sequence()`, `next_approval_stage()` |
| `decision_center.py` | 339 | Leave decision-center read model (`GET /v1/leave-applications/decision-center`). | `class DecisionSummary`, `class DecisionTabCounts`, `class Colleague`, `class DecisionItem`, `class DecisionCenter`, `async build_decision_center()` |
| `dependencies.py` | 74 | FastAPI `Depends()` wiring for the Leave module's services. | `get_leave_type_service()`, `get_leave_combination_rule_service()`, `get_leave_policy_service()`, `get_leave_policy_setup_service()`, `get_leave_ledger_service()`, `get_leave_application_service()`, `get_leave_year_setting_service()`, `get_statutory_leave_minimum_service()` … (+1) |
| `exceptions.py` | 772 | Module-specific AppError subclasses for the Leave module. | `class LeavePolicyCodeAlreadyExistsError`, `class LeaveTypeCodeAlreadyExistsError`, `class LeaveTypeCompOffAlreadyExistsError`, `class LeaveTypeInUseError`, `class LeavePolicyDraftAlreadyExistsError`, `class LeavePolicyVersionNotDraftError`, `class LeavePolicyVersionPreviousVersionRequiredError`, `class LeavePolicyVersionOverlapError` … (+43) |
| `models.py` | 532 | ORM models owned by the Leave module. | `class LeaveType`, `class LeavePolicy`, `class LeavePolicyVersion`, `class LeaveLedgerEntry`, `class LeaveApplication`, `class LeaveApplicationDay`, `class LeaveApplicationAction`, `class LeaveCombinationRule` … (+4) |
| `permissions.py` | 71 | Permission codes owned by the Leave module (LEAVE_DECISION_LOG.md LD-08). | — |
| `policy_setup.py` | 86 | Create a leave policy with its rules in one transaction, optionally publishing and assigning it, so a failure at any step leaves nothing half-made. | `class LeavePolicySetupService` |
| `reconciliation.py` | 1124 | AC-03 / owner decision P-E (16 Nov 2026) - approved leave follows the calendar it sits on. | `_full_scope()`, `class LeaveCalendarDiscrepancy`, `class ReconciliationResult`, `class ReconciliationPreviewItem`, `class ReconciliationPreview`, `class ReconciliationRun`, `class LeaveCalendarReconciliationService`, `async reconcile_after_calendar_change()` |
| `repository.py` | 1512 | Thin, session-passed-in repositories for the Leave module — mirrors `attendance.repository`'s `AttendancePolicyRepository` shape (identity CRUD + version CRUD, insert-new/close-previous publish). | `async _advisory_lock()`, `class LeaveTypeRepository`, `class LeavePolicyRepository`, `class LeaveBalanceRow`, `class LeaveLedgerRepository`, `class LeaveApplicationRepository`, `class LeaveApplicationDayRepository`, `class LeaveApplicationActionRepository` … (+4) |
| `router.py` | 1104 | HTTP routes for the Leave module — thin layer only, per Module Standard §2. | `async list_leave_types()`, `async create_leave_type()`, `async get_leave_type()`, `async update_leave_type()`, `async list_leave_policies()`, `async setup_leave_policy()`, `async create_leave_policy()`, `async get_leave_policy()` … (+33) |
| `schemas.py` | 1047 | Pydantic request/response shapes for the Leave module (L1/L2/L4). | `_format_timestamp()`, `_check_choice()`, `class LeaveTypeCreate`, `class LeaveTypeUpdate`, `class LeaveTypeRead`, `leave_type_to_read()`, `leave_type_to_audit_dict()`, `build_leave_type_update_values()` … (+50) |
| `service.py` | 4503 | Business logic for the Leave module — the public interface for other modules (Module Standard). | `class LeaveTypeService`, `class LeaveCombinationRuleService`, `class LeaveYearSettingService`, `class StatutoryLeaveMinimumService`, `_negative_floor()`, `_year_end_split()`, `_annual_entitlement_days()`, `class LeavePolicyService` … (+10) |
| `tasks.py` | 218 | Celery tasks owned by the Leave module — L3's monthly accrual (LEAVE_DECISION_LOG.md LD-06), L5's comp-off credit + expiry sweep (LD-07/LD-14), and the year-end sweep (yearly accrual + carry-forward cap enforcement, LD-20/LD-21). | `class _LeaveTask`, `_dispatch()`, `async _list_active_company_ids()`, `async _accrue_company_async()`, `accrue_company()`, `run_monthly_accrual()`, `async _credit_comp_off_async()`, `credit_comp_off()` … (+7) |
| `year.py` | 78 | Leave year boundary computation (client spec §10, LEAVE_DECISION_LOG.md LD-20/LD-21). | `class LeaveYearSettingData`, `_safe_date()`, `_anchor_month_day()`, `leave_year_start_for()`, `is_leave_year_start()` |

**Totals for this document:** 15 files, 11,531 lines.