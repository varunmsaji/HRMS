# 17 — Product and User Experience Audit

**Commit:** `325f11a` · **Date:** 2026-12-13
**No screens were rendered in this audit.** Persona journeys below are traced from code and combined with earlier source-level UX audits: `settings-configuration-ux/*` (8 Dec), `COMPANY_ADMIN_UX_AUDIT_2026-11-26.md`, `MOBILE_UX_AUDIT_2026-11-15.md`, `mobile-production-readiness/USER_FLOW_AUDIT.md`. Those findings are labelled **(carried forward)**.

## 1. Company Admin
| Moment | Experience | Issue |
|---|---|---|
| Registration | Single form, atomic; waits for platform approval | No privacy terms to accept (F-02) |
| First login | Setup checklist and guide | Checklist omits LE, department, designation and branch, needed to place anyone; "Essentials done" too early; five progress views disagree (carried forward) |
| Setup | Policy templates, versioned policies, calendar impact preview | Timezone locks silently; leave year changeable without safeguard; weekly offs in three places (carried forward) |
| Inviting HR | Branch assignment at invite | Branch-limited HR still sees all payslips (F-09); HR lookup access gaps (carried forward) |
| Payroll | Clear lifecycle and blocking issues | Must be the approver (only COMPANY_ADMIN has `RUN_APPROVE`). A one-admin company **cannot approve its own pay run** when the admin also computed it (maker-checker). Small customers need a second admin or HR to compute. Not documented in the UI (found by source; P2 product) |
| Security | — | No MFA, no change password (F-15) |

## 2. HR Admin
- **Daily:** approvals at HR stage, onboarding, records, period close.
- **Pain:**
  - empty dropdowns without lookup permission (carried forward);
  - `CONFIG_ERROR` days notify nobody (carried forward);
  - cannot reassign stuck regularization/OT requests (F-11);
  - no bulk import screen despite API support.

## 3. Reporting Manager
- Approvals on web and mobile (unified inbox on mobile). Daily digest email.
- **Pain:**
  - no push on mobile (F-22);
  - logged out at shift start in shared offices (F-03).

## 4. Branch Manager
- Assigned-branch scope for employee, attendance and leave. Same pain as the reporting manager.

## 5. Employee
| Task | Experience | Issue |
|---|---|---|
| Install app | — | Not installable from a store (F-01) |
| Punch | GPS + face with liveness challenge, clear refusal reasons (`face_punch_card_test.dart`) | Liveness off unless enabled (F-21) |
| See attendance | History, calendar, statement; "today's placeholder ABSENT row is never called Absent" (test) | Good |
| Missed punch | Regularization flow | Good |
| Leave | Apply, balances | Good |
| Payslip | Web and mobile | Good |
| Password | Only via forgot-password | F-15 |

## 6. "Technically possible but unnecessarily hard"
1. Placing the first employee (prerequisites not signposted).
2. Finding who is not covered by a shift or policy (no per-person gap report; carried forward).
3. Moving a departed manager's queue (one employee at a time; no reassign for regularization or OT).
4. Bulk onboarding a company (API only).
5. Payroll approval in single-admin companies (maker-checker without guidance).
6. Recovering from a forced logout (F-03), since users don't know why it happened.

## 7. Terminology
Mixed "Designation" vs "Job title", "Regularization" vs "Correction". `TERMINOLOGY_AND_HELP_IMPROVEMENTS.md` has the full list (carried forward).
