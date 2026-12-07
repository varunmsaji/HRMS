# 21b — File Index: API module `payroll`

`apps/api/src/hrms/modules/payroll/`

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/hrms/modules/payroll/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 2 | Payroll module (`docs/modules/payroll/00_PAYROLL_IMPLEMENTATION_PLAN.md`). | — |
| `breakup.py` | 314 | Pure CTC → component breakup (payroll plan Phase 5.1, `docs/modules/payroll/ 00_PAYROLL_IMPLEMENTATION_PLAN.md`). | `class BreakupError`, `class StructureLine`, `class BreakupLine`, `class Breakup`, `_round_rupee()`, `_pct()`, `monthly_from_annual()`, `reserved_component_code_reason()` … (+6) |
| `dependencies.py` | 67 | FastAPI `Depends()` wiring for the Payroll module's services. | `get_salary_component_service()`, `get_salary_structure_service()`, `get_employee_salary_service()`, `get_payroll_setting_service()`, `get_pay_run_service()`, `get_statutory_rate_service()`, `get_payslip_service()`, `get_pay_adjustment_service()` |
| `engine.py` | 702 | Pure pay-run computation (payroll plan Phase 5.2, `docs/modules/payroll/ 00_PAYROLL_IMPLEMENTATION_PLAN.md` §3–4). | `class Issue`, `class SegmentLine`, `class Segment`, `class OvertimeInput`, `class EncashmentInput`, `class EmployeeInput`, `class PaidLine`, `class ArrearsInput` … (+11) |
| `exceptions.py` | 325 | Module-specific AppError subclasses for the Payroll module. | `_detail()`, `class SalaryComponentNotFoundError`, `class SalaryComponentCodeAlreadyExistsError`, `class SalaryComponentSystemFieldError`, `class SalaryStructureNotFoundError`, `class SalaryStructureCodeAlreadyExistsError`, `class SalaryStructureVersionNotFoundError`, `class SalaryStructureDraftExistsError` … (+23) |
| `income_tax.py` | 206 | Pure income-tax (TDS) computation (payroll plan Phase 5.6, FR-PAY-011) — **new regime only, v1 scope**. | `class TdsLine`, `class TdsIssue`, `class TdsResult`, `_pct()`, `_to_rupee()`, `financial_year_start()`, `months_remaining_in_fy()`, `_slab_tax()` … (+1) |
| `models.py` | 419 | ORM models owned by the Payroll module. | `class SalaryComponent`, `class SalaryStructure`, `class SalaryStructureVersion`, `class SalaryStructureLine`, `class EmployeeSalary`, `class PayrollSetting`, `class PayRun`, `class PayRunEmployee` … (+4) |
| `permissions.py` | 60 | Permission codes owned by the Payroll module. | — |
| `repository.py` | 1040 | SQLAlchemy queries for the Payroll module. | `class SalaryComponentRepository`, `class SalaryStructureRepository`, `class EmployeeSalaryRepository`, `class PayrollSettingRepository`, `class PayRunRepository`, `class StatutoryRateRepository`, `class PayAdjustmentRepository`, `class PayRunArrearRepository` … (+1) |
| `router.py` | 938 | HTTP routes for the Payroll module — thin layer only, per Module Standard §2. | `_meta()`, `_client()`, `async list_salary_components()`, `async create_salary_component()`, `async update_salary_component()`, `async list_salary_structures()`, `async create_salary_structure()`, `async get_salary_structure()` … (+40) |
| `schemas.py` | 1066 | Pydantic request/response shapes for the Payroll module (Phase 5.1 — salary setup; | `_format_timestamp()`, `_check_choice()`, `class SalaryComponentCreate`, `class SalaryComponentUpdate`, `class SalaryComponentRead`, `salary_component_to_read()`, `class SalaryStructureLineInput`, `class SalaryStructureCreate` … (+61) |
| `service.py` | 4316 | Business logic for the Payroll module — the public interface for other modules. | `class _SystemComponent`, `_validation_summary()`, `_default_lines()`, `_to_structure_lines()`, `_breakup_to_read()`, `_line_key()`, `_input_keys()`, `_read_keys()` … (+16) |
| `statutory.py` | 292 | Pure statutory deductions and employer contributions (payroll plan Phase 5.3, FR-PAY-005/006). | `class StatutoryLine`, `class StatutoryIssue`, `class StatutoryResult`, `_pct()`, `_to_rupee()`, `_up_to_rupee()`, `_age_on()`, `_slab()` … (+2) |
| `words.py` | 55 | Amounts in words for payslips, Indian numbering (thousand, lakh, crore). | `_below_hundred()`, `_below_thousand()`, `number_in_words()`, `rupees_in_words()` |

**Totals for this document:** 14 files, 9,802 lines.