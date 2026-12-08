# 21b — File Index: API module `account_invite`

`apps/api/src/hrms/modules/account_invite/`

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/hrms/modules/account_invite/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `dependencies.py` | 17 | FastAPI `Depends()` wiring for the account-invite module's service. | `get_account_invite_service()` |
| `email_templates.py` | 78 | Email copy for the account-invite module — one function per template, same `(subject, html_body, text_body)` shape as `onboarding.email_templates`. | `class LoginDetails`, `login_details_text()`, `login_details_html()`, `build_account_invite_email()` |
| `exceptions.py` | 175 | Module-specific AppError subclasses for the account-invite module — defined locally, following the same per-module-owns-its-own-error-shapes convention `onboarding/exceptions.py` states. | `class AccountInviteInvalidError`, `class EmployeeAlreadyHasAccountError`, `class EmployeeMissingEmailError`, `class InvalidRoleCodeError`, `class SelfRoleChangeNotAllowedError`, `class UserAlreadyInCompanyError`, `class RoleRequiredError`, `class AccountCreationConflictError` … (+5) |
| `models.py` | 56 | ORM model for the account-invite module (`docs/modules/employee/ 41_EMPLOYEE_ACCOUNT_PROVISIONING_LOGIN_AUDIT_AND_PLAN.md` Phase 2) — the mechanism that finally lets an `Employee` (or a second admin/HR user) get a real login `User`. | `class AccountInvite` |
| `public_router.py` | 62 | Public, unauthenticated HTTP routes for the account-invite module. | `async get_public_account_invite()`, `async accept_account_invite()` |
| `repository.py` | 201 | Pure-query repository for the account-invite module — no business rules (Module Standard §2), mirroring `organisation/repository.py`'s own convention exactly. | `class AccountInviteRepository` |
| `router.py` | 137 | Authenticated HTTP routes for the account-invite module — issuing invites and assigning roles. | `async invite_employee()`, `async list_users()`, `async invite_user()`, `async assign_user_roles()`, `async set_user_branches()` |
| `schemas.py` | 98 | Pydantic request/response models for the account-invite module. | `class AccountInviteRead`, `class PublicAccountInviteRead`, `class AcceptInviteRequest`, `class UserInviteRequest`, `class UserSummary`, `class RoleAssignmentRequest`, `class BranchAccessRequest` |
| `service.py` | 779 | Business logic for the account-invite module — `docs/modules/employee/ 41_EMPLOYEE_ACCOUNT_PROVISIONING_LOGIN_AUDIT_AND_PLAN.md` Phase 2. | `_needs_branches()`, `class AccountInviteService` |

**Totals for this document:** 10 files, 1,604 lines.