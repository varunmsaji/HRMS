# 05 — Module Functional Audit

**Commit:** `325f11a` · **Date:** 2026-12-13

---

## 1. Payroll (high risk)

### 1.1 Rules implemented (source: `modules/payroll/engine.py` docstring and code; `statutory.py` read in full)

| Rule | Implementation |
|---|---|
| Proration | Calendar days: `monthly × paid_days ÷ days_in_month`. LOP is excluded by proration; no separate LOP line (decision 17) |
| Mid-month changes | Month split into segments of constant inputs; paid days apportioned by employed days |
| Overtime | `full-month Basic ÷ (days × 8) × multiplier` of that day's OT policy version; missing multiplier is an ERROR |
| Encashment | Basic ÷ days in month per day |
| Daily wage | rate × paid days |
| Rounding | Each line half-up to the paisa; **net not rounded** (D8). PF/EPS/EDLI/admin half-up to the rupee; ESI **up** to the rupee |
| PF | On earned `is_pf_wage` components (Basic default), capped at the ceiling unless opted out; EPS 8.33% of capped wages, none from age 58 (`eps_age_limit`); EPF = employer total − EPS; EDLI and admin on wages |
| ESI | On earned `is_esi_wage` components plus OT; coverage from the statutory profile; employee share waived when average daily wage ≤ exemption limit; above-ceiling gross only warns (contribution period rule) |
| PT / LWF | State slabs (gender-specific allowed), per-month overrides |
| TDS | New regime only, §192 average-rate projection, standard deduction, 87A rebate without marginal relief, no surcharge (warns), no Form 12B, no PAN blocks (`income_tax.py:1-35`) |
| Rates as data | Every statutory rate is effective-dated, snapshotted with the run, and must be **verified** by compliance: unverified → `STATUTORY_UNVERIFIED` ERROR → approval blocked |
| Arrears | Earlier finalised months recomputed; difference paid as `ARR_<component>` lines |
| Maker-checker | Approver ≠ user who computed (`service.py:3246`) |

### 1.2 Worked examples: **executed** against `compute_statutory` (pure function; default seeded parameters from `service.py:3523-3535`)

Script: session scratchpad `payroll_example.py`, run with the project venv. Results with hand verification:

**Case A.** Basic ₹15,000 + HRA ₹3,000; 30-day month; 28 paid days. Earned Basic 14,000, HRA 2,800, gross 16,800. PF and ESI applicable, age 30.

| Line | Engine | Hand check |
|---|---:|---|
| PF_EMPLOYEE | 1,680.00 | 14,000 × 12% = 1,680 ✓ |
| EPS_EMPLOYER | 1,166.00 | 14,000 × 8.33% = 1,166.20 → 1,166 ✓ |
| EPF_EMPLOYER | 514.00 | 1,680 − 1,166 ✓ |
| PF_EDLI | 70.00 | 0.5% × 14,000 ✓ |
| PF_ADMIN | 70.00 | 0.5% × 14,000 ✓ |
| ESI_EMPLOYEE | 126.00 | 0.75% × 16,800 = 126.00 ✓ |
| ESI_EMPLOYER | 546.00 | 3.25% × 16,800 = 546.00 ✓ |

Net (hand-computed from the documented engine rules, not executed): gross 16,800 − PF 1,680 − ESI 126 − PT (state slab; e.g. Maharashtra ₹200 for gross above ₹10,000, ₹300 in February) = **₹14,794.00**. The PT figure depends entirely on the slab data the company enters; it was not executed here.

**Case B.** Earned Basic ₹25,000 (above the ₹15,000 ceiling), age 59, PF only → PF_EMPLOYEE 1,800 (capped) ✓; **EPS 0** (age ≥ 58) ✓; EPF_EMPLOYER 1,800 ✓; EDLI 75 ✓; admin 75 ✓.

**Case C.** ESI wages ₹4,000 over 26 paid days (₹153.85/day ≤ ₹176 limit) → **no employee ESI**, employer 130.00 (3.25% × 4,000) ✓.

**Case D.** PF rate not verified → lines computed (EPS 1,250 = 15,000 × 8.33% = 1,249.50 → half-up ✓) **and** `ERROR STATUTORY_UNVERIFIED` ✓, which blocks approval.

**Conclusion:** the statutory arithmetic is correct for these cases, with traceable formulas. Not checked: PT and LWF slab data (customer-state specific), TDS projection, arrears, and the full engine (segments and OT), which this audit did not execute.

### 1.3 Payroll risks
F-10 (legacy salary POST), F-09 (branch visibility), F-20 (TDS limits), F-13 (synchronous compute), no statutory return or challan files (ECR, ESI, Form 16/24Q: none found by search), no payslip PDF or email distribution verified.

---

## 2. Attendance
- **Strengths:**
  - snapshotted approvers;
  - strict self-approval block;
  - punch ownership for cross-midnight;
  - durable recalc queue (`attendance.run_recalc_requests` every 5 min);
  - period finalise is fail-closed with 12 blocker codes and recalculates open days first;
  - CI in UTC to catch host-clock use;
  - 86 integration and 59 unit test files.
- **Risks:**
  - F-12 (closed neighbour);
  - F-11 (no regularization/OT reassign);
  - F-21 (liveness default off);
  - F-23 (open policy decisions);
  - `CONFIG_ERROR` days notify nobody (carried forward);
  - daily calculation at one fixed time in one timezone (fine while only Asia/Kolkata is allowed).

## 3. Leave
- **Strengths:** multi-stage chain, reassign, idempotency, period-open check, reconciliation module, year-end and comp-off sweeps, 47 integration test files.
- **Risks:** leave year changeable without safeguard; one covered type marks all leave as set up (settings F-09, carried forward). Accrual and carry-forward logic not read in this audit.

## 4. Employee / organisation
- **Strong:** effective dating with ABA-safe versioning, manager-change impact flow, composite FKs for branch/shift.
- **Gaps:** no bulk-import UI; setup readiness signals misleading (carried forward).

## 5. Onboarding / invites
Atomic activation, token portals without RLS (by design, app-checked by token hash: `account_invite/repository.py:61-63`), outbox-backed email. Delivery unverified.

## 6. Notification
Owner-checked reads and writes (`get_owned`), dedupe via `ON CONFLICT DO NOTHING` (`repository.py:25-33`), device registration. Push not configured (F-22). No retention (F-16).

## 7. Automation
Reminders only; per-company fan-out; retention; RLS-tested. Detail carried forward from `docs/audits/automation-centre/`.

## 8. Platform
Company approval and suspension, ADMIN/SUPER_ADMIN split (`d4f18dd`), email log and log reader super-admin only. Single factor (F-15); token in `sessionStorage` (F-25).
