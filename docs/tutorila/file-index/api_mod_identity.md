# 21b — File Index: API module `identity`

`apps/api/src/hrms/modules/identity/`

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/hrms/modules/identity/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `dependencies.py` | 15 | — | `get_identity_service()` |
| `email_templates.py` | 51 | Email copy for the identity module — same `(subject, html_body, text_body)` shape as `onboarding.email_templates`/`account_invite.email_templates`. | `build_email_verification_email()`, `build_password_reset_email()` |
| `permissions.py` | 12 | Permission codes owned by the identity / settings domain (B1 subset). | — |
| `router.py` | 195 | — | `async login()`, `async refresh_token()`, `async forgot_password()`, `async reset_password()`, `async verify_email()`, `async resend_verification_email()`, `async logout()`, `async get_me()` … (+2) |
| `schemas.py` | 138 | — | `class LoginRequest`, `class RefreshRequest`, `class ForgotPasswordRequest`, `class ResetPasswordRequest`, `class VerifyEmailRequest`, `class ResendVerificationRequest`, `class CompanySummary`, `class TokenResponseData` … (+6) |
| `service.py` | 602 | — | `class IdentityService` |

**Totals for this document:** 6 files, 1,013 lines.