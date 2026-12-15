# 06 — Cross-Module Data Consistency

**Commit:** `325f11a` · **Date:** 2026-12-13 · Source-level. No database was queried for orphaned or inconsistent rows.

## 1. Consistency contracts that hold (Confirmed, source)

| # | Contract | Mechanism | Evidence |
|---|---|---|---|
| C1 | Payroll uses only closed attendance | lock-inputs requires a closed period; stores period id and version | `payroll/service.py:2924-2953` |
| C2 | A paid month's attendance cannot silently change | reopen refused when a finalised run exists | `has_finalised_run_for_period` |
| C3 | Leave and attendance agree before close | `LEAVE_CALENDAR_MISMATCH`, `PENDING_LEAVE`, `WORK_ON_LEAVE_UNRESOLVED`, `LEAVE_BALANCE_SHORTFALL` blockers | `attendance/service.py:7860-8198` |
| C4 | Leave decisions only in open periods | `_ensure_period_open` | `leave/service.py:3484` |
| C5 | Concurrent leave and period close serialise | advisory lock ordering (leave-dates → period-close → balance) | handbook 06:101 |
| C6 | OT counted equals OT approved | `OVERTIME_INTEGRITY`, `OVERTIME_MINUTES_*` checks | `attendance/service.py:7254-8143` |
| C7 | Manager change re-routes pending approvals | impact token | `employee/service.py:2455-2490` |
| C8 | Effective-dated chains cannot be overwritten blindly | `If-Match` with `_chained_version` | `employee/service.py` |
| C9 | Corrections after payment flow through arrears | arrears recompute | `payroll/engine.py` |
| C10 | Tenant consistency across parent/child | composite `(company_id, id)` FKs for branch, shift, `user_branch_access` | migrations `20261031090000`, `20261122090000` |

## 2. Where consistency can break

| ID | Scenario | Effect | Sev |
|---|---|---|---|
| F-12 | A regularization in an open month re-owns a punch from a closed neighbour day | Punch counted on both days; possible double pay | P2 |
| F-10 | Salary structure or daily rate changed via the legacy POST | Pay changes without the compensation audit trail and checks of `/salary/setup` | P2 |
| F-11 | Approver deactivated | Requests stuck → period cannot close → payroll delayed | P2 |
| S-1 | Policy published with a past effective date | Unlocked past days recalculated while the UI says they keep their rules (settings audit F-04, carried forward) | P2 |
| S-2 | Leave year changed mid-year | Entitlement windows shift without safeguard (settings audit F-05, carried forward) | P2 |
| S-3 | Company timezone locked after first attendance, without warning | A wrong initial timezone cannot be fixed (settings audit F-11, carried forward) | P3 |
| S-4 | Payroll vs employee module visibility | Branch-limited HR sees pay in payroll but not in the employee module (F-09) | P2 |

## 3. Verification needed
- Integration test for F-12 at a month boundary with a night shift.
- Orphan scan on a copy of production:
  - punches without an attendance day;
  - leave ledger rows without an application;
  - pay-run employees without an employment covering the period;
  - assignments referencing inactive branches.
  **NOT RUN** (needs a database).
