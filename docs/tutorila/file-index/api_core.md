# 21a — File Index: API core, shared, entrypoints, ops, seed

`apps/api/src/hrms/{core,shared,ops,seed,ingestion}` plus `apps/api/entrypoints/`.

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/hrms/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 2 | HRMS application package. | — |
| `app.py` | 255 | — | `async lifespan()`, `create_app()` |
| `main.py` | 12 | Application entry alias. | — |
| `pii_backfill.py` | 344 | DATA-01 — the existing-data backfill (`docs/audits/DATA_01_PII_ENCRYPTION_IMPLEMENTATION_PLAN.md` §6). | `class BackfillResult`, `async discover_plaintext_counts()`, `async _encrypt_and_verify()`, `async backfill_employee_column()`, `async backfill_employee_bank()`, `async backfill_onboarding_bank_info()`, `async run_full_backfill()` |

## `src/hrms/core/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `celery_app.py` | 408 | — | `create_celery_app()`, `dispatch_per_company()`, `_log_unhandled_task_failure()`, `_log_task_retry()`, `_log_task_unknown()`, `_log_task_rejected()`, `_configure_worker_logging()`, `_propagate_request_id()` … (+2) |
| `idempotency.py` | 201 | (unparsable) | — |
| `links.py` | 32 | Links embedded in token emails (API audit H-3). | `mobile_link()`, `mobile_text()`, `mobile_html()` |
| `security_headers.py` | 48 | SEC-05 (PLATFORM_READINESS_SECURITY_AUDIT_2026-09-17 §5) — baseline production security headers for every response. | `class SecurityHeadersMiddleware` |
| `storage.py` | 162 | Thin S3-compatible wrapper — first built for onboarding document upload (O5, plan §8.3) as `modules/onboarding/document_storage.py`, moved here once a second consumer (`modules/employee_import`, bulk employee CSV import) needed the same S3  | `_storage_category()`, `_track_storage()`, `class DocumentStorageService` |
| `task_policy.py` | 42 | EH-B-04 — why each background task does or does not retry. | — |
| `uploads.py` | 130 | Bounded-upload primitives for untrusted file uploads (SEC-03, docs/audits/UPLOAD_BATCH_B_FILE_VALIDATION.md). | `class _UploadTooLargeError`, `class MaxUploadSizeMiddleware`, `async read_upload_bounded()` |

## `src/hrms/core/audit/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `models.py` | 32 | — | `class AuditLog` |
| `redact.py` | 70 | DATA-01 — mandatory audit-log redaction (`docs/audits/DATA_01_PII_ENCRYPTION_IMPLEMENTATION_PLAN.md` §7). | `mask_account_number()`, `mask_pan()`, `mask_aadhaar()`, `mask_sensitive()` |
| `service.py` | 64 | — | `_status_of()`, `class AuditService` |

## `src/hrms/core/auth/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `common_passwords.py` | 72 | SEC-10 (RELEASE_HARDENING_PHASE_3A_SECURITY_REMEDIATION.md) — a small, bundled list of the most common passwords (from public breach-corpus frequency lists, e.g. | `is_common_password()` |
| `company_access.py` | 51 | Company-lifecycle gate for tenant (non-platform) requests. | `_error_for()`, `assert_can_sign_in()`, `assert_request_allowed()` |
| `dependencies.py` | 102 | — | `async get_current_user()`, `_access_rejected()`, `async get_optional_user()` |
| `jwt.py` | 47 | — | `_utcnow()`, `create_access_token()`, `decode_access_token()` |
| `passwords.py` | 43 | — | `hash_password()`, `verify_password()`, `is_password_strong_enough()` |
| `refresh_cookie.py` | 53 | SEC-06 (RELEASE_HARDENING_PHASE_3A_SECURITY_REMEDIATION.md) — the HttpOnly cookie that replaces returning the refresh token in a JSON response body. | `set_refresh_cookie()`, `clear_refresh_cookie()` |
| `tokens.py` | 11 | — | `generate_refresh_token()`, `hash_token()` |
| `types.py` | 11 | — | `class AuthenticatedUser` |

## `src/hrms/core/config/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 4 | — | — |
| `settings.py` | 868 | — | `_is_weak_secret()`, `_split_comma_list()`, `_normalize_web_app_base_url()`, `_web_app_base_url_is_unsafe_outside_development()`, `_is_allowed_compreface_url()`, `class Settings`, `get_settings()` |

## `src/hrms/core/crypto/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 4 | DATA-01 — envelope encryption for PII at rest (`docs/audits/DATA_01_PII_ENCRYPTION_IMPLEMENTATION_PLAN.md`). | — |
| `aad.py` | 19 | DATA-01 — the AAD construction convention (`docs/audits/DATA_01_PII_ENCRYPTION_IMPLEMENTATION_PLAN.md` §2.4): | `build_column_aad()`, `build_jsonb_key_aad()` |
| `errors.py` | 59 | DATA-01 — typed, fail-closed errors for the envelope-encryption path (`docs/audits/DATA_01_PII_ENCRYPTION_IMPLEMENTATION_PLAN.md` §5.5/§11). | `class EncryptionUnavailableError`, `class DecryptionUnavailableError`, `class DecryptionFailedError`, `class MalformedCiphertextError`, `class UnknownKeyVersionError`, `class NoActiveEncryptionKeyError` |
| `field.py` | 99 | DATA-01 — the pure cryptographic primitive: | `is_ciphertext_shaped()`, `encrypt_value()`, `parse_ciphertext()`, `decrypt_value()` |
| `keys.py` | 160 | DATA-01 — the DEK cache (`docs/audits/DATA_01_PII_ENCRYPTION_IMPLEMENTATION_PLAN.md` §2.1). | `derive_dev_dek()`, `class _CachedDek`, `class DekCache`, `get_dek_cache()` |
| `master_key.py` | 95 | RELEASE_HARDENING_PHASE_3A — local application-key DEK wrapping, replacing this module's previous AWS KMS dependency (`hrms.core.crypto.kms`, removed by this change). | `derive_wrapping_key()`, `fingerprint()`, `class MasterKeyService` |
| `models.py` | 46 | DATA-01 — the encryption-key registry (`docs/audits/DATA_01_PII_ENCRYPTION_IMPLEMENTATION_PLAN.md` §2.2). | `class EncryptionKey` |
| `provisioning.py` | 71 | DATA-01 — operational key-provisioning/rotation (`docs/audits/DATA_01_PII_ENCRYPTION_IMPLEMENTATION_PLAN.md` §6.9 Phase A′, §10.2). | `_wrapping_key_id()`, `async provision_initial_key()`, `async rotate_key()` |
| `registry.py` | 101 | DATA-01 — `encryption_keys` registry access (`docs/audits/DATA_01_PII_ENCRYPTION_IMPLEMENTATION_PLAN.md` §2.2). | `class EncryptionKeyRegistry` |
| `service.py` | 119 | DATA-01 — the narrow, explicit encrypt/decrypt API (`docs/audits/DATA_01_PII_ENCRYPTION_IMPLEMENTATION_PLAN.md` §2.5/§2.6, and this batch's own task item 11 "explicit decryption service"). | `class PiiCryptoService` |

## `src/hrms/core/db/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `base.py` | 28 | — | `class Base`, `class TimestampMixin`, `model_to_dict()` |
| `locks.py` | 161 | Advisory locks shared by more than one module. | `async lock_attendance_period_close()`, `async lock_employee_leave_dates()`, `async lock_payroll_finalise()`, `async lock_pay_adjustment()`, `async lock_onboarding_case_email()`, `async lock_calendar_policy_dependencies()`, `async lock_shift_swap_reference()`, `async lock_reporting_hierarchy()` |
| `post_commit.py` | 79 | Work that must happen only after the surrounding transaction has really committed. | `defer_until_commit()`, `_within()`, `_drop_rolled_back()`, `_mark_ready()`, `async run_post_commit()` |
| `session.py` | 142 | (unparsable) | — |
| `timeouts.py` | 69 | Bounded lock and statement waits for individual operations. | `is_wait_timeout()`, `async _current()`, `async bounded_waits()`, `async bounded_lock_wait()` |

## `src/hrms/core/db/models/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 26 | — | — |
| `idempotency.py` | 35 | — | `class IdempotencyKey` |
| `identity.py` | 266 | — | `_default_working_days_pattern()`, `class Company`, `class User`, `class UserCompany`, `class Role`, `class Permission`, `class RolePermission`, `class UserRole` … (+5) |

## `src/hrms/core/db/repositories/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `identity.py` | 400 | — | `class EmployeeLogin`, `class UserCompanyMembership`, `class IdentityRepository` |

## `src/hrms/core/errors/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 18 | — | — |
| `auth.py` | 32 | — | `class UnauthorizedError`, `class InvalidCredentialsError`, `class InvalidTokenError`, `class AccountLockedError`, `class EmailNotVerifiedError` |
| `base.py` | 73 | — | `class AppError`, `class NotFoundError`, `class ValidationError`, `class ConflictError`, `class PermissionDeniedError`, `class LockedError` |
| `company.py` | 43 | Errors for a company whose lifecycle status (set by a platform admin) limits what its users can do. | `class CompanyAccessError`, `class CompanyPendingApprovalError`, `class CompanySuspendedError`, `class CompanyRejectedError`, `class CompanyTerminatedError` |
| `envelope.py` | 42 | — | `error_reference()`, `class ErrorDetail`, `class ErrorBody`, `class ErrorEnvelope` |
| `handlers.py` | 403 | — | `note_error_code()`, `_error_response()`, `_http_exception_code()`, `_http_exception_message()`, `_is_bad_input()`, `_is_unique_violation()`, `register_exception_handlers()`, `_database_busy()` … (+8) |

## `src/hrms/core/observability/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `business_events.py` | 75 | Mission Phase 5 — operational business-lifecycle events that are emitted only once the transaction that produced them has really committed. | `emit_after_commit()`, `_within()`, `_drop_rolled_back()`, `_emit_committed()` |
| `classification.py` | 70 | Stable failure categories for log events (mission Phase 4 / plan §E.3). | `_sqlstate()`, `error_category()` |
| `client_errors_router.py` | 80 | EH-W-02 / EH-M-01 — `POST /v1/client-errors`: | `class ClientErrorReport`, `async report_client_error()` |
| `db_metrics.py` | 74 | SQLAlchemy engine instrumentation: | `instrument_engine()`, `pool_snapshot()` |
| `file_sink.py` | 525 | Local, per-module log files (`docs/operations/LOGGING_GUIDE.md`). | `_by_prefix()`, `_primary_channel()`, `resolve_channels()`, `_by_prefix_regex()`, `class RotatingLineFile`, `class FileLoggingConfig`, `class FileLogSink`, `current_sink()` … (+5) |
| `log_reader.py` | 130 | Read-only access to the local log files for the platform console. | `class LogFileInfo`, `class LogQuery`, `class LogPage`, `_files_newest_first()`, `list_log_files()`, `read_entries()` |
| `logging.py` | 270 | — | `class _ResilientStdout`, `dropped_log_writes()`, `class _NamedPrintLogger`, `class _NamedPrintLoggerFactory`, `_add_logger_name()`, `_level_label()`, `_render_and_route()`, `resolve_log_dir()` … (+6) |
| `metrics.py` | 280 | Prometheus-format metrics (docs/architecture/OBSERVABILITY_ARCHITECTURE.md). | `multiprocess_dir()`, `status_class()`, `record_http()`, `safe_count()`, `safe_observe()`, `build_registry()` |
| `metrics_router.py` | 39 | `GET /metrics` - Prometheus scrape endpoint, closed by default. | `async metrics()` |
| `operations.py` | 192 | Operation-level logging for service methods: | `_context()`, `log_operation_outcome()`, `logged_operation()` |
| `redaction.py` | 206 | LOG-04 — URL paths that carry a bearer token in a path segment must never reach a log line with the token intact (`docs/audits/LOGGING_ERROR_HANDLING_OBSERVABILITY_PLAN.md` §D LOG-04). | `redact_path()`, `_is_free_text_reason()`, `_is_sensitive_key()`, `redact_text()`, `_redact_value()`, `redact_event()`, `class AccessLogPathRedactionFilter` |
| `request_context.py` | 170 | LOG-01 / LOG-05 — request correlation that survives every failure path (`docs/audits/LOGGING_ERROR_HANDLING_OBSERVABILITY_PLAN.md` §D). | `resolve_request_id()`, `_header()`, `class RequestContextMiddleware` |
| `scrape.py` | 250 | Point-in-time metrics, computed when `/metrics` is scraped. | `class _Static`, `_gauge()`, `async _probe_database()`, `_probe_redis_sync()`, `_probe_jobs_sync()`, `_directory_bytes()`, `_storage_families()`, `async _gather()` … (+2) |
| `security_events.py` | 53 | LOG-07 — operational security events (`security.*`), one schema for every auth-related site. | `subject_hash()`, `security_event()` |
| `trace_context.py` | 78 | Dependency-free trace correlation (W3C Trace Context compatible). | `class TraceContext`, `new_span_id()`, `new_trace_id()`, `parse_traceparent()`, `start_context()`, `current_traceparent()` |

## `src/hrms/core/rbac/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `dependencies.py` | 56 | — | `get_rbac_service()`, `async _check_permission()`, `require_permission()` |
| `service.py` | 233 | — | `class RbacRepository`, `class RbacService` |
| `types.py` | 76 | — | `class DataScopeLevel`, `class DataScope` |

## `src/hrms/core/tenancy/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `context.py` | 103 | — | `class TenantContext`, `set_tenant()`, `tenant_scope()`, `current_tenant()`, `current_tenant_company_id()`, `set_request_id()`, `current_request_id()`, `verified_tenant_for_logging()` … (+4) |
| `dependencies.py` | 66 | — | `_parse_company_header()`, `async get_tenant_context()` |
| `middleware.py` | 30 | — | `class TenancyMiddleware` |

## `src/hrms/ingestion/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `routes.py` | 9 | — | `async ingestion_health()` |

## `src/hrms/ops/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `import_backlog.py` | 397 | Read-only reconciliation of queued employee-import messages against batch state. | `class _SyncRedis`, `class QueuedMessage`, `_as_uuid()`, `parse_message()`, `read_queue()`, `classify()`, `async _fetch_company_batches()`, `async _read_only()` … (+5) |
| `job_health.py` | 136 | Background-job health check for operators and the host monitor (mission Phases 7 and 10). | `class _SyncRedis`, `_threshold()`, `_queue_names()`, `_oldest_age()`, `collect()`, `main()` |

## `src/hrms/seed/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `bootstrap.py` | 259 | — | `async seed_b1_foundation()`, `async clear_b1_seed()`, `async _ensure_role()`, `async _ensure_role_permission()`, `async _ensure_user_company()`, `async _ensure_user_role()`, `async _ensure_user()` |
| `constants.py` | 17 | Stable identifiers for demo seed data and integration tests. | — |
| `plan_catalogue.py` | 72 | Seed the platform plan catalogue (global reference data, not tenant-scoped). | `async seed_plan_catalogue()` |

## `src/hrms/shared/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `auto_code.py` | 29 | Server-generated identifying codes (`BR-001`, `DEPT-002`, `WC-001`, ...). | `async next_auto_code()` |
| `business_time.py` | 37 | The business-date helper every UTC-derived-date defect in this programme traces back to (`TZ-06`/`NEW-02`/`NEW-05`/`SR-05`, execution gate §4, §9, §16). | `business_today()`, `business_month_start()` |
| `if_match.py` | 31 | Parsing for the `If-Match` optimistic-concurrency header, shared by every versioned write route. | `parse_if_match()` |
| `limits.py` | 13 | Upper bounds shared by request schemas, sized to the database column types so an absurd client value is a 422 at the edge rather than a driver-level overflow deep inside a write. | — |
| `pagination.py` | 127 | — | `class ResponseMeta`, `class PaginationMeta`, `class PageParams`, `pagination_params()`, `build_pagination_meta()`, `class DataEnvelope`, `class ListEnvelope`, `class MoneyAmount` … (+3) |
| `rate_limit.py` | 373 | Redis-backed sliding-window rate limiter (Document 09 §1.9). | `_log_rate_limited()`, `class RateLimitExceededError`, `class RateLimiterUnavailableError`, `_get_client()`, `async close_rate_limiter()`, `rate_limit()`, `async enforce_rate_limit()`, `async _extract_login_identity()` … (+2) |
| `timezone.py` | 73 | India V1 timezone validation and canonicalisation (execution gate §4, §5). | `validate_iana_timezone()`, `validate_allowed_company_timezone()`, `class TimezoneConfigurationError`, `resolve_zoneinfo()` |

## `src/hrms/shared/value_objects/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `date_range.py` | 16 | — | `class DateRange` |
| `money.py` | 15 | — | `class Money` |

## `entrypoints/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `api.py` | 4 | — | — |
| `beat.py` | 6 | Celery beat uses the same application object as the worker (Document 06 §2). | — |
| `ingestion.py` | 14 | — | `create_ingestion_app()` |
| `worker.py` | 13 | — | — |

**Totals for this document:** 95 files, 10,357 lines.