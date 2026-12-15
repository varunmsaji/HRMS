# 04 — End-to-End Business Workflow Audit

**Commit:** `325f11a` · **Date:** 2026-12-13
**Method:** each journey was traced through the code: route → dependency → service → repository → side effects. **No journey was executed in a running system** (see F-05). "Actual implementation" below means what the code does, not what was observed.

---

## 6.1 Company registration and onboarding

| Step | Role | API | Database / rules | Notes |
|---|---|---|---|---|
| Read registration config | Public | `GET /v1/companies/registration-config` | — | |
| Register | Public (rate-limited) | `POST /v1/companies/register` | **One transaction:** `user` (unique email backstop), `company` status `PENDING_APPROVAL` (default `company_approval_required=True`, `settings.py:136`) or `TRIAL`, `user_company`, roles and permissions (including EMPLOYEE_PERMISSIONS and PAYROLL.SETUP_MANAGE), `company_setup_progress`, `subscription`, `audit_log`; refresh cookie set | `organisation/service.py:317+` |
| Verify email | Public | `POST /v1/auth/email/verify` | token consumed | Per-IP 10/min (F-03) |
| Approve company | Platform admin | `platform/router.py` | status → TRIAL, trial clock starts, notification | single-factor console (F-15) |
| First login | Company Admin | `POST /v1/auth/login` | session plus refresh family | `assert_request_allowed` blocks writes while pending or suspended |
| Invite second admin / HR | Company Admin | account-invite routes | `account_invite` (no RLS by design), `branch_ids` for HR/BM | Accept by token |
| Add first employee | Admin/HR | employee routes | effective-dated chain | **Dead end risk:** placement needs LE, department, designation and branch, which the checklist does not demand (settings audit F-01, carried forward) |

**Partial-creation risk:** low. Registration is atomic (`get_session` commits once). Email sending goes through the outbox after commit, so a mail failure does not undo the company.
**Gaps:** no privacy notice or consent at registration (F-02); no MFA.

## 6.2 Initial company setup

Carried forward from `docs/audits/settings-configuration-ux/*` (8 Dec, source-level) and spot-checked:
- The setup checklist omits prerequisites for placing an employee and counts items done too early; five progress views disagree.
- HR admins could not load the lookups needed for placement (settings F-03). Commit `b35d909` "readable settings views for company structure" may address part of this; **not re-verified**.
- The timezone locks once attendance exists, without warning; the leave year can be changed any time, without safeguard.
- Policy publish with a past effective date recalculates unlocked days; the UI says otherwise.
- **Positive:** policies are versioned with effective dates; master data in use cannot be deactivated; the calendar change shows an impact preview.

## 6.3 Employee lifecycle

| Event | Implementation | Assessment |
|---|---|---|
| Create, place, assign manager/shift/policy | Effective-dated assignment chain with `If-Match` versioning (`employee/service.py` `_chained_version`) | Sound |
| Bulk import | API only (`/employee-imports`, async task) | **No UI on web or mobile** |
| Transfer / promotion / salary change | New effective-dated rows; compensation needs `EMPLOYEE.UPDATE_COMPENSATION` in scope (except the legacy salary POST, F-10) | Sound apart from F-10 |
| Manager change with pending requests | Impact preview plus confirmation token; re-routes leave, regularization and OT | Good (`employee/service.py:2455-2490`) |
| Manager deactivated / terminated | **No automatic re-route** of the manager's own approval queue | **Gap F-11** |
| Separation | Employment termination; hourly `employee.run_termination_access_sweep`; every request re-checks membership status | Sound |
| History preservation | Soft delete plus versioned rows; audit log | Sound |

## 6.4 Attendance

| Step | Implementation |
|---|---|
| Punch (web, mobile, face, GPS) | Idempotency key on mobile face punch (tests `face_punch_card_test.dart`); geofence check; face verification provider; liveness **off by default** (F-21) |
| Ownership (cross-midnight) | `punch_ownership.py` assigns each punch to a business date by shift window |
| Daily calculation | `attendance.run_daily_calculation` 09:30 daily, plus event-driven recalculation and the 5-minute recalc queue |
| Regularization | Request → MANAGER (snapshotted) → HR stage (branch-scoped); on approval, inserts punches and recalculates the request date strictly, plus neighbouring dates whose ownership changed (`b00770d`) |
| Neighbour recalculation | Closed or locked neighbours are **skipped** → F-12 |
| Period close | `validate` (persists findings) then `finalize` (recalculates open days, refuses on any blocker; lock-protected, race-safe) |
| Reopen | Refused if a finalised pay run uses the period |
| Timezone | Company/branch IANA zone; `ALLOWED_COMPANY_TIMEZONES` defaults to Asia/Kolkata only; CI runs in UTC to catch host-clock use |

**Failure scenarios:** a missing shift or policy leads to `CONFIG_ERROR` days that tell the employee "HR has been told", but nothing notifies HR (settings audit F-08, carried forward).

## 6.5 Leave
- Multi-stage approval with snapshotted approvers, self-approval blocked, HR-stage branch scope (`leave/service.py:3434-3465`).
- Approval requires an open attendance period (`:3484`).
- Reassign supported (`router.py:896`).
- Idempotency keys required on application, adjustment and encashment.
- Balance via ledger (`LeaveLedgerService.balances_as_of`, `service.py:1270`).
- **Not read line by line:** accrual proration, carry-forward caps, encashment amounts. CI covers them with 47 integration files.
- Leave year change has no safeguard (carried forward).

## 6.6 Overtime
- Detected by the engine; approval by snapshotted manager, then HR; self-approval blocked (`attendance/service.py:7199-7206`).
- Paid in payroll at `full-month Basic ÷ (days × 8) × multiplier` of the policy version for that day; OT minutes with no multiplier is an ERROR, never guessed (`payroll/engine.py` docstring).
- Period close blocks on `PENDING_OVERTIME_APPROVAL` and `OVERTIME_INTEGRITY`.
- **Approver unavailable:** no reassign (F-11).

## 6.7 Payroll
| Stage | Guard | Evidence |
|---|---|---|
| DRAFT → INPUTS_LOCKED | Attendance period for the month must be **closed**; stores period id and version | `service.py:2924-2953` |
| COMPUTED | Pure engine from snapshot; issues ERROR/WARNING | `engine.py` |
| APPROVED | Approver ≠ computer (maker-checker); blocked while ERROR issues remain (e.g. `STATUTORY_UNVERIFIED`, `TDS_OLD_REGIME_NOT_SUPPORTED`, no PAN with tax due); `PAYROLL.RUN_APPROVE` COMPANY_ADMIN only | `service.py:3246-3258`, migration `…pay_run.py:36` |
| FINALISED / PAID | Per-legal-entity finalise lock | handbook 06 |
| Rollback | Endpoint exists (`/rollback`) | not traced in detail |
| Payslip | Employee self-service `GET /me/payslips/{run_id}` by own employee id; HR by `PAYROLL.RUN_VIEW` (not branch-scoped, F-09) | `router.py:826-867` |

**Paths to stale or inconsistent inputs:**
1. F-10: salary changed without compensation permission.
2. F-12: double count across a closed boundary.
3. Corrections after finalisation are paid as arrears (by design).

No path was found that computes a run from an **open** attendance period.

## 6.8 Approvals and notifications
- Approval notification fan-out in `notification/approvals.py` (approval, rejection, cancellation, reviewer reassignment).
- Unified inbox on mobile (`features/approvals`); separate lists on web.
- Escalation: none. Automation only sends reminders.
- Delegation: none.
- Duplicate notifications: `insert_once` in the notification repository (dedupe key).
- Deep links: mobile routes notification links, including automation ones (parity doc, carried forward).

## 6.9 Automation Centre versus scheduled jobs
- Automation (`automation.run_due` every 15 min, `run_retention` daily) is **additive**. It never approves, rejects or changes status (`automation/catalogue.py:12`). It does not replace the 15 beat jobs listed in `01` §1.3.
- Detailed audit carried forward from `docs/audits/automation-centre/*` (leases, idempotency, per-rule monitoring, RLS tests: `tests/security/test_automation_rls.py`, 16 tests).

## 6.10 Reports and exports
- Attendance summary and exports (max 366 days), muster (max 1,000,000 cells), XLSX via openpyxl, PDF via reportlab, monthly statement; scoped through the same services.
- Generated in-request (F-32). Leave and payroll reports: pay-run employee lists and bank advice. **No statutory return files** (PF ECR, ESI return, Form 16/24Q) were found. **Missing for Indian payroll operations** (P2, product gap).

---

## 9. Journey checklist for the end-to-end pass (exit criterion for F-05)

| # | Journey | Persona | Platform |
|---|---|---|---|
| 1 | Register → verify email → platform approve → first login | Company Admin | Web |
| 2 | Complete setup (LE, branch, dept, designation, grade, calendar, shift, attendance/leave/OT policies, leave year, payroll settings, statutory rates verified) | Company Admin | Web |
| 3 | Invite HR (branch-limited) → accept → HR adds an employee via onboarding → candidate fills portal → activate | HR, candidate | Web plus email |
| 4 | Employee installs signed app → logs in → GPS punch in/out over a night shift → face punch with liveness | Employee | Android and iOS |
| 5 | Missed punch → regularization → manager approves on mobile → neighbouring day recalculated | Employee, Manager | Mobile |
| 6 | Leave apply → manager approve → HR approve → balance updates; cancel one | Employee, Manager, HR | Both |
| 7 | OT detected → approved → appears in pay run | Manager, HR | Web |
| 8 | Period validate → resolve blockers → finalize | HR | Web |
| 9 | Pay run lock → compute → second admin approves → finalise → mark paid → employee sees payslip on web and mobile | HR, Company Admin, Employee | Both |
| 10 | Manager deactivated with pending requests → requests re-routed | HR | Web |
| 11 | 30 users behind one IP refresh at the same time → nobody logged out | All | Both |
| 12 | Restore last night's backup to a new host → log in → open a PAN field | Ops | — |
