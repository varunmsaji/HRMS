# 02 — Feature Completion Matrix

**Commit:** `325f11a` · **Date:** 2026-12-13

## Status definitions (not combined)

| Code | Meaning in this matrix |
|---|---|
| **Impl** | Source code exists |
| **Tested** | Relevant automated tests passed: API unit tests (run in this audit), API integration/security tests (CI run 48543853816 on this commit), web Vitest / mobile flutter test (run in this audit) |
| **Int** | Real components tested together: API integration tests against real Postgres/Redis/MinIO in CI |
| **UI** | Screen rendered and inspected: **none in this audit** |
| **RT** | Exercised in a running local environment: **none in this audit** |
| **Stg** / **Prod** | Verified in staging / production: **none** |
| **Incomplete / Broken / Unknown** | As defined in the brief |

"Yes (CI)" means passed in CI on this commit but was not re-run here. Every UI, RT, Stg and Prod column is **No** for every row. They are left out of the table to keep it readable, and that **No** is the most important fact in this matrix.

## Matrix

| Feature | Impl API | Impl Web | Impl Mobile | Tested | Int | Notes / status |
|---|---|---|---|---|---|---|
| Company self-registration | Yes | Yes | No (web only) | Yes (CI) | Yes (CI) | Atomic in one request; approval required by default |
| Email verification | Yes | Yes | — | Yes (CI) | Yes (CI) | Delivery not verified |
| Platform approval of companies | Yes | Yes | — | Yes (CI, 3 int files) | Yes (CI) | Single-factor console login (F-15) |
| Login, refresh, logout | Yes | Yes | Yes | Yes | Yes (CI) | **Broken under NAT load (F-03)** |
| Password reset | Yes | Yes | Yes | Yes (CI) | Yes (CI) | Per-IP limit (F-03) |
| Change password (signed in) | **No** | No | No | — | — | **Incomplete** (F-15) |
| MFA | **No** | No | No | — | — | **Incomplete** |
| Invite user / accept invite | Yes | Yes | Partial | Yes (CI) | Yes (CI) | Branch assignment on invite |
| Org masters (LE, branch, dept, designation, grade) | Yes | Yes | Read views | Yes | Yes (CI) | HR admin lookup access gaps (settings audit F-03, carried forward) |
| Holiday, work calendars, weekly-off patterns | Yes | Yes | Read | Yes | Yes (CI) | Weekly offs settable in 3 places (carried forward) |
| Setup checklist / readiness | Yes | Yes | Partial | Yes | Yes (CI) | Misleading readiness (settings audit F-01/F-02/F-06, carried forward) |
| Employee CRUD, effective-dated sub-records | Yes | Yes | Yes | Yes | Yes (CI) | Strong versioning |
| Employee bulk import | Yes | **No** | **No** | Yes (CI) | Yes (CI) | **Incomplete:** no UI on either client |
| Onboarding (case, candidate portal, documents, activation) | Yes | Yes | Yes | Yes | Yes (CI) | Email delivery unverified |
| Manager change with pending-request re-routing | Yes | Yes | Yes | Yes | Yes (CI) | Good |
| Termination and access removal | Yes | Yes | Yes | Yes (CI) | Yes (CI) | Hourly sweep plus per-request membership check |
| Web punch | Yes | Yes | — | Yes | Yes (CI) | |
| Mobile GPS punch / geofence | Yes | — | Yes | Yes | Yes (CI, geofence RLS) | Not verified on a device |
| Face punch + liveness | Yes | Face setup | Yes | Yes (unit; cv2 tests NOT RUN locally) | Partial | Liveness off by default (F-21); not on a device |
| Day calculation engine (grace, late, early, half-day, OT detection, breaks) | Yes | Views | Views | Yes (59 unit + 86 int files) | Yes (CI) | Policy decisions open (F-23) |
| Cross-midnight shifts, punch ownership | Yes | — | — | Yes | Yes (CI) | F-12 at closed boundaries |
| Rosters and schedules | Yes | Yes (many views) | Yes | Yes | Yes (CI) | |
| Regularization request/approve | Yes | Yes | Yes | Yes | Yes (CI) | No reassign (F-11) |
| Overtime approve | Yes | Yes | Yes | Yes | Yes (CI) | No reassign (F-11) |
| Recalculation queue | Yes | — | — | Yes | Yes (CI) | Every 5 min |
| Attendance period validate/finalize/reopen | Yes | Yes | Partial | Yes | Yes (CI) | Strong blockers; synchronous (F-13) |
| Attendance reports / muster / exports (CSV/XLSX/PDF) | Yes | Yes | Yes | Yes | Yes (CI) | In-request generation (F-32) |
| Attendance digests | Yes | Yes | **No settings screen** | Yes | Yes (CI) | Parity gap |
| Leave types, policies (versioned), year, combination rules, statutory minimums | Yes | Yes | Partial | Yes (47 int files) | Yes (CI) | Leave year changeable without safeguard (carried forward) |
| Leave apply/approve/reject/cancel, multi-stage, reassign | Yes | Yes | Yes | Yes | Yes (CI) | Good |
| Accrual, comp-off, year-end, encashment | Yes | Partial | Partial | Yes (CI) | Yes (CI) | Not read line by line in this audit |
| Salary components/structures (versioned) | Yes | Yes | Partial | Yes (15 int files) | Yes (CI) | |
| Employee salary setup | Yes | Yes | Legacy endpoint | Yes | Yes (CI) | **F-10** |
| Pay run lifecycle, maker-checker | Yes | Yes | Views | Yes | Yes (CI) | Synchronous compute (F-13) |
| Statutory PF/ESI/PT/LWF | Yes | Rates UI | — | Yes + executed examples | Yes (CI) | Rates must be compliance-verified (good) |
| TDS (new regime) | Yes (v1) | — | — | Yes | Yes (CI) | **Incomplete for some employees** (F-20) |
| Arrears / adjustments | Yes | Yes | — | Yes | Yes (CI) | |
| Payslips (employee self-service) | Yes | Yes | Yes | Yes | Yes (CI) | Branch scope (F-09) |
| Bank advice | Yes | Yes | — | Yes (CI) | Yes (CI) | COMPANY_ADMIN only |
| Notifications in-app | Yes | Yes | Yes | Yes | Yes (CI) | |
| Push notifications | Yes (API) | — | Yes (code) | Unit | No | **Not configured** (F-22) |
| Automation Centre | Yes | Yes | **No** (deep links only) | Yes (16 int files) | Yes (CI) | Reminds only, never decides |
| Privacy notice / consent / data rights | **No** | **No** | **No** | — | — | **Incomplete** (F-02) |
| Data retention purge | Partial (automation, face) | — | — | Partial | — | **Incomplete** (F-16) |
| Error tracking | **No** | **No** | **No** | — | — | **Incomplete** (F-14) |
| Mobile release distribution | — | — | **No** | — | — | **Incomplete** (F-01) |

## Counts (major features above: 47 rows)
- Implemented in API: 43
- **Incomplete:** 7 (change password, MFA, bulk-import UI, privacy/consent, retention, error tracking, mobile release)
- **Broken (confirmed in code):** 1 (F-03, forced sign-out under shared-IP load)
- **Verified in the UI, at runtime, in staging or in production:** 0
