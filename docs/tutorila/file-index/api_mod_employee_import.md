# 21b — File Index: API module `employee_import`

`apps/api/src/hrms/modules/employee_import/`

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/hrms/modules/employee_import/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `dependencies.py` | 17 | FastAPI `Depends()` wiring for the employee_import module's service. | `get_employee_import_service()` |
| `exceptions.py` | 99 | Module-specific AppError subclasses for employee_import. | `class ImportBatchNotFoundError`, `class ImportRowLimitExceededError`, `class ImportFileTooLargeError`, `class ImportHeaderInvalidError`, `class ImportFileEmptyError`, `class ImportFileUnreadableError`, `class ImportQueueUnavailableError` |
| `models.py` | 48 | ORM models owned by the employee_import module. | `class EmployeeImportBatch`, `class EmployeeImportRowError` |
| `permissions.py` | 11 | employee_import defines no permission codes of its own — every endpoint reuses `EMPLOYEE.BULK_IMPORT`, defined in `employee/permissions.py` (see that module's docstring for why it lives there: | — |
| `repository.py` | 93 | Pure-query repository for employee_import — no business rules (Module Standard §2). | `class EmployeeImportRepository` |
| `router.py` | 105 | HTTP routes for employee_import — thin layer only, per Module Standard §2. | `async import_access()`, `async create_employee_import()`, `async get_employee_import_template()`, `async get_employee_import_reference_data()`, `async get_employee_import()`, `async list_employee_import_errors()` |
| `schemas.py` | 188 | Pydantic request/response schemas for employee_import. | `class EmployeeImportRow`, `class EmployeeImportBatchRead`, `class EmployeeImportRowErrorRead`, `_format_timestamp()`, `batch_to_read()`, `row_error_to_read()` |
| `service.py` | 634 | Business logic for employee_import. | `_index_by_code_or_name()`, `_lookup()`, `_sanitize_raw_row()`, `class _ResolvedReferences`, `class EmployeeImportService` |
| `tasks.py` | 39 | Celery tasks owned by employee_import. | `async _process_batch_async()`, `process_batch()` |

**Totals for this document:** 10 files, 1,235 lines.