# 21b — File Index: API module `onboarding`

`apps/api/src/hrms/modules/onboarding/`

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/hrms/modules/onboarding/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `access.py` | 37 | Branch access for onboarding cases. | `case_access()` |
| `dependencies.py` | 70 | FastAPI `Depends()` wiring for the onboarding module's services. | `get_onboarding_case_service()`, `get_onboarding_activation_service()`, `get_onboarding_document_service()`, `get_onboarding_review_service()`, `get_onboarding_invitation_service()`, `get_onboarding_token_service()`, `async get_onboarding_case_from_token()` |
| `document_validation.py` | 83 | Content-based validation for onboarding document uploads (SEC-04, docs/audits/UPLOAD_BATCH_B_FILE_VALIDATION.md). | `sniff_document_content_type()`, `sanitize_display_filename()`, `safe_document_object_key()`, `content_disposition_attachment()` |
| `email_outbox.py` | 400 | Transactional e-mail outbox (B13, Workstream A). | `class Claimed`, `backoff_seconds()`, `async enqueue_email()`, `async dispatch()`, `_new_token()`, `_row_to_claim()`, `async fail_exhausted()`, `async _claim_one()` … (+6) |
| `email_sender.py` | 524 | Minimal onboarding-scoped email sender (O3) — plan §8.4 option (a): | `_classify_http()`, `_classify_smtp()`, `_accepted()`, `class EmailSender`, `_mask_tokens()`, `_caller_kind()`, `async record_email()`, `class _Recording` … (+8) |
| `email_templates.py` | 135 | Email copy for the onboarding module — one function per template, returning `(subject, html_body, text_body)` so `EmailSender.send` never has to know about template rendering. | `build_invite_email()`, `build_changes_requested_email()`, `build_activated_email()` |
| `exceptions.py` | 357 | Module-specific AppError subclasses for the onboarding module — defined locally rather than reused from `employee/exceptions.py`, following that module's own stated convention (each module owns its own error shapes). | `class DuplicateActiveOnboardingCaseError`, `class InvalidDesignationReferenceError`, `class InvalidDepartmentReferenceError`, `class InvalidBranchReferenceError`, `class InvalidLegalEntityReferenceError`, `class OnboardingTokenInvalidError`, `class OnboardingSectionNotWritableError`, `class OnboardingCaseNotInvitableError` … (+12) |
| `invitation_compose.py` | 357 | HR-editable onboarding invitation: | `class Placeholder`, `format_date()`, `format_expiry()`, `class InvitationValues`, `class RenderedInvitation`, `_invalid()`, `_check_placeholders()`, `validate_subject_template()` … (+11) |
| `invitation_rich_text.py` | 462 | Structured rich-text body for the onboarding invitation. | `_bad()`, `class _Budget`, `_expect_dict()`, `_check_keys()`, `_children()`, `validate_href()`, `_reject_reserved_target()`, `_host_of()` … (+20) |
| `invitation_schemas.py` | 117 | Request/response schemas for the HR-editable invitation (compose / preview / history). | `class InvitationPlaceholderRead`, `class InvitationTemplateRead`, `class InvitationComposeRead`, `class InvitationPreviewRequest`, `class InvitationPreviewRead`, `class OnboardingInviteSendRequest`, `class OnboardingMessageRead` |
| `invitation_service.py` | 367 | HR-editable invitation: | `_ttl_days()`, `_iso()`, `candidate_display_name()`, `class OnboardingInvitationService` |
| `invitation_templates.py` | 110 | Built-in onboarding invitation templates HR can pick in the composer. | `class InvitationTemplate` |
| `models.py` | 218 | ORM models owned by the onboarding module (O1 — data model + admin create/list/detail). | `class OnboardingCase`, `class OnboardingToken`, `class OnboardingDocument`, `class OnboardingSectionReview`, `class OnboardingMessage` |
| `permissions.py` | 27 | Permission codes owned by the onboarding module. | — |
| `public_router.py` | 132 | Public, unauthenticated HTTP routes for the onboarding module — O2 (token-authenticated case read + section write), O4's own `submit` (the wizard's completion step), and O5 (document upload/list/delete — review is admin-only, `hrms.modules.onboarding.router`). | `async get_public_onboarding_case()`, `async update_onboarding_section()`, `async submit_onboarding_case()`, `async upload_onboarding_document()`, `async list_onboarding_documents()`, `async delete_onboarding_document()` |
| `public_summary.py` | 39 | Names of the role HR offered, for the candidate's welcome screen (read-only). | `async public_role_summary()` |
| `repository.py` | 358 | Pure-query repository for the onboarding module — no business rules (Module Standard §2), mirroring `employee/repository.py`'s own convention exactly. | `class OnboardingCaseRepository`, `class OnboardingTokenRepository`, `class OnboardingDocumentRepository`, `class OnboardingSectionReviewRepository` |
| `router.py` | 366 | HTTP routes for the onboarding module — thin layer only, per Module Standard §2. | `async create_onboarding_case()`, `async list_onboarding_cases()`, `async get_onboarding_status_counts()`, `async get_onboarding_case()`, `async send_onboarding_invite()`, `async get_invitation_compose()`, `async preview_invitation()`, `async list_onboarding_messages()` … (+6) |
| `schemas.py` | 713 | Pydantic request/response schemas for the onboarding module — O1 (case create/list/detail), O2 (token issuance + public section read/write), O5 (documents), and O6 (section review + changes-requested loop). | `class OnboardingCaseCreate`, `class OnboardingCaseCancelRequest`, `class OnboardingCaseRead`, `_format_timestamp()`, `onboarding_case_to_read()`, `onboarding_case_to_audit_dict()`, `class PersonalInfoSection`, `class AddressInfoSection` … (+25) |
| `service.py` | 1849 | Business logic for the onboarding module — O1 (case create/list/detail), O2 (token issuance + public section read/write), O3 (send-invite, backed by the minimal `EmailSender`), O4 (submit, the wizard's own completion step), O5 (document upl | `async _ensure_case_under_review()`, `async _maybe_auto_verify_case()`, `_address_info_to_employee_fields()`, `_emergency_contact_to_employee_fields()`, `class OnboardingCaseService`, `class OnboardingTokenContext`, `class OnboardingTokenService`, `class OnboardingDocumentService` … (+2) |
| `status_counts.py` | 36 | Per-status onboarding case counts (`GET /v1/onboarding-cases/status-counts`) for the tab strip on the onboarding list. | `class OnboardingStatusCounts`, `async onboarding_status_counts()` |
| `tasks.py` | 31 | Celery tasks for the transactional e-mail outbox (`email_outbox.py`). | `deliver_outbox_message()`, `sweep_email_outbox()` |

**Totals for this document:** 23 files, 6,789 lines.