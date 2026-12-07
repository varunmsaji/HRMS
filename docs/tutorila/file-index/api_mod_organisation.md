# 21b — File Index: API module `organisation`

`apps/api/src/hrms/modules/organisation/`

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/hrms/modules/organisation/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `calendar_impact.py` | 1486 | Work-calendar change-impact preview and safe confirmation (Work Calendar phase 3). | `class CalendarPreviewInvalidError`, `class CalendarPreviewStaleError`, `class CalendarAcknowledgementRequiredError`, `class _Change`, `class HolidayCreateChange`, `class HolidayUpdateChange`, `class HolidayCalendarUpdateChange`, `class ExceptionCreateChange` … (+25) |
| `calendar_overlay.py` | 130 | In-memory "proposed change" overlay for the calendar resolver (Work Calendar phase 3). | `class ExceptionRow`, `class ProposedAssignment`, `class CalendarOverlay` |
| `calendar_resolution.py` | 783 | Workforce Calendar resolution engine (W1). | `class HolidayData`, `class WeeklyOffRuleData`, `class CalendarExceptionData`, `_nth_occurrence_in_month()`, `_is_last_occurrence_in_month()`, `_rule_matches()`, `evaluate_weekly_off()`, `weekly_off_fraction_of()` … (+9) |
| `calendar_setup.py` | 481 | Work-calendar guided setup: | `class WorkCalendarAlreadyConfiguredError`, `class WorkCalendarSetupInvalidError`, `class WorkCalendarSetupConfig`, `class WorkCalendarSetupPreviewRequest`, `class WorkCalendarSetupConfirmRequest`, `class SetupSuggestion`, `class SetupAssignmentSummary`, `class WorkCalendarSetupStatus` … (+6) |
| `dashboard_insights.py` | 346 | Company dashboard insight cards: | `class HeadcountPoint`, `class LeaveTypeStat`, `class LeaveStatistics`, `class UpcomingBirthday`, `class RecentActivity`, `class KpiComparison`, `class CompanyDashboardInsights`, `leave_period()` … (+3) |
| `dependencies.py` | 17 | FastAPI `Depends()` wiring for the organisation module's services. | `get_organisation_service()` |
| `employee_calendar.py` | 214 | Employee self-service calendar (Work Calendar phase 2): | `class EmployeeCalendarLeave`, `class EmployeeCalendarDay`, `class EmployeeCalendarRead`, `class EmployeeCalendarService`, `get_employee_calendar_service()` |
| `events.py` | 2 | Domain events emitted by the organisation module. | — |
| `exceptions.py` | 1068 | Module-specific AppError subclasses for the organisation module. | `class TimezoneChangeBlockedError`, `class CurrencyLockedError`, `class InvalidWorkingDaysError`, `class CompanyWriteBlockedError`, `class CompanyLimitReachedError`, `class LegalEntityDeactivationBlockedError`, `class BranchDeactivationBlockedError`, `class BranchHasWorkplaceAuthorizationsError` … (+48) |
| `models.py` | 608 | ORM models owned by the organisation module. | `class CompanySetupProgress`, `class Plan`, `class PlanFeature`, `class Subscription`, `class LegalEntity`, `class Branch`, `class Department`, `class Grade` … (+14) |
| `my_work_profile.py` | 181 | Employee self-service "where and when do I work" read for the mobile Home: | `class MyShiftRead`, `class MyWorkLocationRead`, `class MyWorkProfileRead`, `class MyWorkProfileService`, `get_my_work_profile_service()` |
| `permissions.py` | 74 | Permission codes owned by the organisation module. | — |
| `policy_coverage.py` | 293 | What applies at a scope, and where it comes from, plus saving several changes at once. | `class PolicyCoverageService`, `get_policy_coverage_service()` |
| `repository.py` | 1941 | SQLAlchemy queries for the organisation module — no business rules. | `class OrganisationRepository`, `class ShiftVersionRepository`, `class HolidayCalendarRepository`, `class HolidayRepository`, `class WeeklyOffPatternRepository`, `class WorkCalendarRepository`, `class CalendarExceptionRepository`, `class PolicyAssignmentRepository` |
| `router.py` | 1817 | HTTP routes for the organisation module — thin layer only, per Module Standard §2. | `async get_registration_config()`, `async register_company()`, `async get_company_profile()`, `async update_company_profile()`, `async get_setup_checklist()`, `async get_setup_progress()`, `async get_subscription_summary()`, `async get_company_dashboard()` … (+82) |
| `schemas.py` | 2290 | Pydantic request/response shapes for the organisation module. | `class RegistrationConfigRead`, `class CompanyRegistrationRequest`, `class AddressSchema`, `class ContactInfoSchema`, `class LocaleSchema`, `class FiscalYearSchema`, `class WorkingDaySchema`, `class BusinessHoursSchema` … (+126) |
| `service.py` | 5176 | Business logic for the organisation module — the public interface for other modules. | `class OrganisationService`, `_format_optional_timestamp()`, `_format_time()`, `_parse_time()`, `_clock_minutes()` |
| `setup_checklist.py` | 173 | A live "what is still left to set up" checklist for administrators. | `class SetupChecklistItem`, `class SetupChecklistRead`, `class SetupChecklistService`, `get_setup_checklist_service()` |
| `shift_setup.py` | 53 | Create a shift with its schedule in one transaction, publishing it unless asked not to, so a failure at any step leaves no half-made shift behind. | `async setup_shift()` |
| `tasks.py` | 2 | Celery tasks owned by the organisation module. | — |

**Totals for this document:** 21 files, 17,136 lines.