# 21b — File Index: API module `platform`

`apps/api/src/hrms/modules/platform/`

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/hrms/modules/platform/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `email_log_router.py` | 127 | Platform console: read-only view of every email the application sent (`/v1/platform/emails/*`). | `class EmailNotFoundError`, `class EmailLogItem`, `class EmailLogDetail`, `_meta()`, `async list_emails()`, `async get_email()` |
| `email_templates.py` | 50 | Plain notifications to a company's admin about a platform decision. | `build_status_email()` |
| `exceptions.py` | 114 | — | `class CompanyNotFoundError`, `class InvalidCompanyTransitionError`, `class ConfirmationMismatchError`, `class PlanNotFoundError`, `class NoSubscriptionError`, `class PlatformAdminLockedError`, `class PlatformAdminNotFoundError`, `class PlatformUsernameTakenError` … (+3) |
| `log_router.py` | 114 | Platform console: read-only view of the application log files (`/v1/platform/logs/*`). | `class LogFileOut`, `class LogFilesOut`, `class LogEntriesOut`, `class InvalidLogQueryError`, `_meta()`, `async log_files()`, `async log_entries()` |
| `models.py` | 121 | ORM models for the platform super-admin console (migration 20261019090000). | `class PlatformAdmin`, `class PlatformSession`, `class PlatformAuditLog`, `class EmailLog`, `class EmailOutbox` |
| `repository.py` | 367 | (unparsable) | — |
| `router.py` | 279 | Platform console routes (`/v1/platform/*`). | `get_platform_service()`, `_info()`, `_meta()`, `async login()`, `async logout()`, `async me()`, `async dashboard()`, `async list_companies()` … (+16) |
| `schemas.py` | 161 | — | `class _Strict`, `class PlatformLoginRequest`, `class PlatformTokenData`, `class PlatformMe`, `class ReasonRequest`, `class OptionalReasonRequest`, `class TerminateRequest`, `class SubscriptionPatch` … (+11) |
| `security.py` | 94 | Platform-admin tokens and the FastAPI dependency that authenticates them. | `class PlatformPrincipal`, `create_platform_token()`, `_decode()`, `async get_current_platform_admin()` |
| `service.py` | 611 | Platform console: platform-admin sign-in and company lifecycle management. | `class RequestInfo`, `_admin_name()`, `_list_item()`, `class PlatformService` |

**Totals for this document:** 11 files, 2,039 lines.