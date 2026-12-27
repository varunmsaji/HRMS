# Payroll — Implementation Plan (payroll readiness step 5)

| Field | Value |
|---|---|
| Status | **APPROVED 2026-09-23** — D1–D6 accepted as recommended (product owner: varun). D8 decided 2026-09-24 (no net-pay rounding); D9 confirmed 2026-09-24 (maker–checker stays mandatory, no toggle — deliberately not made admin-configurable, unlike other payroll policy inputs, since it's a financial control); D7, D10, D11 confirmed 2026-09-24 as built — **all 11 decisions now signed off, nothing left awaiting confirmation** |
| Date | 2026-09-23 |
| Scope source | `docs/product/17_SRS_Phase1_Core_Modules.md` §7 (FR-PAY-001…025), `docs/product/VERSION_1_ROADMAP.md` rows 16, 37–44 |
| Binding rules | `docs/audits/PAYROLL_BUSINESS_DECISIONS.md` (decisions 1–18, PD-2), `docs/adr/0005-payroll-snapshot-immutability.md`, `docs/audits/PAYROLL_FOUNDATION_CONTRACT.md` Part C (C1–C10) |

---

## 1. What this plan is for

The SRS describes the whole of Payroll — 25 requirements covering salary structures, a formula
builder, statutory deductions, income tax, loans, reimbursements, bonus, payslips, bank files,
statutory returns, accounting vouchers and full & final settlement. That is several months of work
and cannot be one slice.

This plan splits it into **seven phases**, each shippable and testable on its own, ordered so
that the first usable result — a correct, locked monthly pay run with payslips — arrives as early
as possible, and every later phase adds to it without reworking it.

## 2. What already exists (verified 2026-09-23)

| Input Payroll needs | Where it is | State |
|---|---|---|
| Legal entity + PF/ESI codes, TAN, PAN | `organisation.LegalEntity` | Ready |
| Employment spells, pay basis (MONTHLY / DAILY_WAGE) | `employee.Employment` | Ready (decision 1) |
| Annual CTC, effective-dated | `employee.EmployeeCompensation` (`annual_ctc_minor`, INR minor units) | Ready — **no component breakup** (deferred to Payroll by design) |
| PF/ESI/PT/LWF applicability, VPF, tax regime | `employee.EmployeeStatutory` | Ready |
| UAN, PAN | `employee.Employee` | Ready (PAN encrypted) |
| Bank account | `employee.EmployeeBank` | Ready (encrypted) |
| Paid days, LOP days, not-employed days, OT minutes per class | `attendance.AttendancePeriodSummary` — frozen per **legal-entity** period at close | Ready (steps 1–3) |
| OT multipliers per day class | `attendance.OvertimePolicyRateRow.multiplier_decimal` | Stored, reference only today |
| Leave encashment owed | `leave` ledger `ENCASHMENT` entries with a `reference_id` (decision 11) | Ready — payroll must pick them up |
| Attendance engine version per day | `attendance_day.engine_version` | Ready (PAY-008) |
| Salary components, structures, statutory rates, pay runs, payslips | — | **Nothing exists** |

## 3. Fixed design rules (from signed-off decisions — not open)

1. **One pay run per legal entity per calendar month** (decisions 14, 18; FR-PAY-025).
2. **A pay run reads only a `CLOSED` attendance period** of the same legal entity covering exactly
   that month, and only its frozen summary rows — never live `attendance_day` rows (PD-2, C1, C2).
3. **Proration = calendar days**: monthly amount × paid days ÷ days in the month (decision 17).
   Not-employed days are neither paid nor LOP (decision 2).
4. **Snapshot then compute** (ADR-0005): every input is copied into the run before computation;
   computation is a pure function of the snapshot; every line stores its calculation trace
   (FR-PAY-024).
5. **A finalised run never changes.** Corrections flow as arrears in a later run (decision 15,
   FR-PAY-023). Once a month's run is finalised, the attendance period for it can no longer be
   reopened (decision 15).
6. **Money is integer minor units (paise) and `Decimal`**, never `float` (C7).
7. **Variance gate** before finalise: flagged changes must each be acknowledged with a reason
   (FR-PAY-014).
8. Permissions via `core/rbac` and `DataScope` (C8); an audit row for every run transition (C10).
9. Statutory rates are **effective-dated data, never hard-coded**, and need compliance sign-off
   before go-live (FR-PAY-005).

## 4. Phases

### Phase 5.1 — Salary structure (setup)

*FR-PAY-001, 003, 004 (simplified). No formula builder yet.*

- `salary_component` master per company: code, name, type (`EARNING` / `DEDUCTION` /
  `EMPLOYER_CONTRIBUTION`), calculation (`FIXED` / `PERCENTAGE_OF_CTC` / `PERCENTAGE_OF` another
  component / `BALANCING` — the remainder that makes the total equal CTC), flags: taxable, PF
  wage, ESI wage, prorated by paid days, show on payslip. System components seeded: Basic, HRA,
  Special Allowance (balancing), Employer PF, Employer ESI.
- `salary_structure` template: ordered components with values, effective-dated versions
  (draft → publish, same pattern as attendance policies).
- `employee_salary` assignment: employee → structure version, effective-dated, **driven by the
  existing `EmployeeCompensation` CTC** (no second place to store CTC). A breakup preview API
  returns monthly and annual amounts per component.
- Web: component list, structure editor with live CTC breakup preview, salary tab on the employee.

**Status: done 2026-09-24** (migration `20261004105000`). As built:

- Tables `salary_component`, `salary_structure`, `salary_structure_version`,
  `salary_structure_line`, `employee_salary` (RLS `tenant_isolation`; `employee_salary` has a GiST
  no-overlap per employee and a CHECK that exactly one of structure / daily rate is set).
- Calculation types: `FIXED`, `PERCENTAGE_OF_CTC`, `PERCENTAGE_OF_GROSS`,
  `PERCENTAGE_OF_COMPONENT`, `BALANCING`; optional monthly cap; `applies_when`
  (`ALWAYS` / `PF_APPLICABLE` / `ESI_APPLICABLE`). The pure solver (`payroll/breakup.py`) finds
  gross by bisection so `gross + employer contributions = monthly CTC` exactly (D2); computed
  lines round to the rupee, the balancing line absorbs the rest.
- Seeded per company on first use: system components `BASIC`, `HRA`, `SPECIAL_ALLOWANCE`,
  `EMPLOYER_PF`, `EMPLOYER_ESI`; while a company has no structure, `STANDARD` (Basic 50 % of
  gross, HRA 40 % of Basic, Special Allowance balancing, employer PF 12 % of Basic capped at
  ₹1,800, PF-applicable only) and `STANDARD_METRO` (HRA 50 %), published from 2000-01-01.
  Employer ESI is not in the defaults — it arrives with the statutory master (5.3).
- API: `/v1/payroll/salary-components`, `/v1/payroll/salary-structures` (+ versions: create
  draft, `PUT …/lines`, `…/publish`, `DELETE` draft, `…/preview`),
  `/v1/employees/{id}/salary` (history, assign), `/v1/employees/{id}/salary/breakup?as_of=`,
  `/v1/payroll/salary-assignments/bulk`. Setup is gated by the new `PAYROLL.SETUP_MANAGE`
  (COMPANY_ADMIN + HR_ADMIN); salary reads reuse `EMPLOYEE.VIEW_COMPENSATION` with its DataScope.
- An assignment is refused unless, on its first day, the employee is employed, has a CTC
  (monthly-paid), and the structure has a published version that fits that CTC. Daily-wage
  employees get a daily rate instead (D5).
- `SalaryStructureService.breakup_as_of` is the seam the pay-run engine (5.2) will call.
- Web: Settings → Payroll → Salary Components / Salary Structures (draft editor, publish, CTC
  preview, bulk assign), and a Salary tab on the employee.

### Phase 5.2 — Pay run core (the first usable result)

*FR-PAY-007, 008, 009, 014, 015, 023, 024, 025.*

- `pay_run` per (legal entity, month) with lifecycle
  `DRAFT → INPUTS_LOCKED → COMPUTED → APPROVED → FINALISED → PAID`
  (the SRS's `UNDER_REVIEW` folds into `COMPUTED` + the variance gate). Rollback allowed only
  before `FINALISED`.
- **Lock inputs**: refuses unless the entity's attendance period for the month is `CLOSED`;
  snapshots per employee: frozen summary row, salary structure version + component amounts,
  pay basis, statutory profile, bank account reference, leave encashment entries, approved OT
  minutes per class with the multipliers.
- **Compute** (pure function over the snapshot): prorated earnings, LOP deduction, OT pay,
  leave encashment, gross, deductions (statutory ones arrive in 5.3 — until then zero, and a run
  cannot be finalised with statutory-applicable employees unless 5.3 is live — see D6), net,
  rounding to the rupee. One `pay_run_line` per employee per component with its trace.
- **Validation** (FR-PAY-015 subset): negative net, zero net for an employed employee, missing
  bank account, employee in the summary but not in the run and vice versa, missing salary.
- **Variance gate** vs the previous finalised run of the same entity; threshold configurable
  (default 15 %); finalise blocked until each flag has a reason.
- **Finalise**: immutable; blocks reopening that attendance period (new check in
  `AttendancePeriodService.reopen`).
- Web: pay run list per entity, run detail (employees, totals, validation, variance
  acknowledgement), per-employee breakdown with trace.

**Status: built 2026-09-24** (migration `20261004106000`). D8 decided (no rounding); D7, D9,
D10 and D11 were implemented as recommended in §8 and still need the product owner's
confirmation. As built:

- Tables `payroll_setting` (variance threshold, default 15 %), `pay_run` (unique per company,
  legal entity and month), `pay_run_employee` (input snapshot JSONB, totals, issues, variance) and
  `pay_run_line` (per component, with a JSONB trace). RLS `tenant_isolation` on all four.
- Lifecycle `DRAFT → INPUTS_LOCKED → COMPUTED → APPROVED → FINALISED → PAID`; rollback to `DRAFT`
  (drops the snapshot) or `INPUTS_LOCKED` (drops computed pay) before `FINALISED`; a `DRAFT` run
  can be deleted. Every transition carries `If-Match` and writes an audit row.
- **Immutability** is enforced in `PayRunRepository`: every write to a run, its employees or its
  lines is conditioned on the run not being `FINALISED`/`PAID` (only `mark_paid` moves
  `FINALISED → PAID`). There is no database trigger — the codebase has none elsewhere and the
  append-only `leave_ledger` is protected the same way.
- **Lock inputs** reads the entity's attendance period covering exactly the month and refuses
  unless it is `CLOSED` (PD-2, `AttendancePeriodService.closed_period_for_month`). Per employee
  (employed in the entity during the month, or present in the frozen summary) it snapshots: the
  summary; the month split into **segments** wherever employment, CTC, statutory profile, salary
  assignment or structure version changes, each with its resolved breakup or daily rate; payable
  overtime per day class with the multiplier of the OT policy version that applied that day
  (approved minutes not taken as comp-off, from the days the period locked); leave `ENCASHMENT`
  entries effective in the month and owned by the entity (decision 14's ownership rule); a bank
  reference with the last four digits only.
- **Compute** is `engine.compute_employee`, a pure function of the snapshot: calendar-day
  proration (decision 17) — LOP is excluded by proration, so there is no separate LOP line; paid
  days apportioned across segments by employed days; OT per D3 (full-month Basic ÷ (days × 8) ×
  multiplier; daily rate ÷ 8 for daily-wage); encashment per D4; daily wage per D5. Net pay is
  **not rounded** — paid to the paisa (D8, decided 2026-09-24; `rounding_minor` stays in the
  schema, always 0, so rounding can be switched on later without a migration). Deductions are
  zero until 5.3.
- **Validation** (errors block approval): `NOT_IN_ATTENDANCE`, `EMPLOYMENT_MISSING`,
  `SALARY_MISSING`, `SALARY_BASIS_MISMATCH`, `CTC_MISSING`, `BREAKUP_FAILED`,
  `SUMMARY_UNUSABLE` (a summary frozen before `paid_days`), `NOT_EMPLOYED`,
  `OT_MULTIPLIER_MISSING`, `STATUTORY_PENDING` (D6 — any PF/ESI-applicable employee),
  `NEGATIVE_NET`, `BANK_MISSING`, `BANK_ACCOUNT_MISSING`. Warnings: `ZERO_NET`, `BASIC_MISSING`.
- **Variance** (D10) against the entity's previous finalised run: flagged when net pay changes by
  more than the company threshold (or moves off zero). Each flag needs a reason before approval;
  an acknowledgement survives a recompute only if the net pay is unchanged.
- **Approve** (D9): refused to the user who last computed the run, and while any employee has an
  error or a variance is unacknowledged, or if the attendance period was reopened since the inputs
  were locked (its version moved). **Finalise** re-checks the period; once finalised,
  `AttendancePeriodService.reopen` refuses with `ATTENDANCE_PERIOD_PAYROLL_FINALISED`
  (decision 15). Late corrections wait for arrears (5.5, D7).
- **Pay date** (D11): defaults to the first weekday after the month ends and can be changed
  until finalised. Holidays are not consulted, and there is no per-entity default rule yet.
- Permissions: `PAYROLL.RUN_VIEW`, `PAYROLL.RUN_PROCESS` (COMPANY_ADMIN, HR_ADMIN) and
  `PAYROLL.RUN_APPROVE` (COMPANY_ADMIN only). `GET/PUT /v1/payroll/settings` uses
  `PAYROLL.SETUP_MANAGE`.
- API: `/v1/payroll/pay-runs` (list, create), `/{id}` (get, `PATCH` pay date, `DELETE` draft),
  `/{id}/lock-inputs`, `/compute`, `/approve`, `/finalise`, `/mark-paid`, `/rollback`,
  `/{id}/employees`, `/{id}/employees/{employee_id}` (lines, trace, snapshot),
  `/{id}/employees/{employee_id}/acknowledge-variance`.
- Web: a **Payroll** item in the main nav → pay run list (entity filter, create, variance
  threshold setting) and run detail (totals, blocking banner, actions by status and permission,
  employee table with issues and variance acknowledgement, per-employee breakdown with trace,
  rollback, pay date).
- Known limits: lock-inputs runs synchronously with several queries per employee (fine for
  hundreds of employees, not tens of thousands); an encashment entry dated in a month whose run
  is already finalised is not picked up by a later run until arrears (5.5) exist; an employee
  who left before the month but has an encashment dated in it is not paid by any run (F&F, 5.7).

### Phase 5.3 — Statutory deductions

*FR-PAY-005, 006 (profile exists).*

- Effective-dated `statutory_rate` master: PF (employee 12 %, employer EPF/EPS split, wage ceiling
  ₹15,000, admin/EDLI charges, VPF), ESI (0.75 % / 3.25 %, ₹21,000 ceiling, contribution-period
  rule), PT slabs per state and frequency, LWF per state. Seeded values marked **unverified** until
  compliance sign-off.
- Engine: employee PF/ESI/PT/LWF deductions and employer contributions from the component flags.
- Validation: PF/ESI applicability mismatch, missing UAN/IP number.

**Status: built 2026-09-24** (migration `20261004107000`). As built:

- Table `statutory_rate` (per company, RLS): `scheme` `PF` / `ESI` (national) or `PT` / `LWF`
  (per `state_code`), effective-dated with a GiST no-overlap per scheme and state, `parameters`
  JSONB validated per scheme, `notes`, `is_seeded`, and `verified_at` / `verified_by_user_id` —
  the compliance sign-off. A new rate from a later date closes the open one; correcting a rate in
  place clears its verification. Permission `PAYROLL.STATUTORY_MANAGE` (COMPANY_ADMIN, HR_ADMIN).
- **Seeded unverified** on first use (`DEFAULT_STATUTORY_RATES`): PF (12 % / 12 %, EPS 8.33 %,
  ceiling ₹15,000, EDLI 0.5 %, admin 0.5 %, no EPS from 58) from 2014-09-01; ESI (0.75 % /
  3.25 %, ceiling ₹21,000, no employee share up to ₹176 a day) from 2019-07-01; PT Maharashtra
  from 2023-07-01 and Karnataka from 2025-04-01. No LWF rates are seeded. **Every seeded value
  must be checked by compliance before it is verified.**
- **Engine** (`statutory.py`, pure): PF on earned `is_pf_wage` components (a daily-wage
  employee's wages count) capped at the ceiling unless the employee contributes on higher wages
  (`pf_wage_ceiling_opt_out`); employer share split into EPS (on wages up to the ceiling) and
  EPF; EDLI and admin charges; VPF (fixed or %). PF amounts round half-up to the rupee. ESI on
  earned `is_esi_wage` components plus overtime, rounded up to the next rupee, no employee share
  at or below the daily exemption. Coverage is the statutory profile's `is_esi_applicable`; a
  gross above the ceiling is a warning, since coverage runs to the end of the contribution period.
  PT by the profile's `pt_state_code` on the month's gross, by gender where a slab says so, with
  per-month overrides (the February instalment). LWF in the rate's months, same state.
- The structure's `EMPLOYER_PF` / `EMPLOYER_ESI` lines still split CTC (D2) but are no longer
  paid in a run — the run computes employer contributions from the statute on earned wages.
- Snapshot: each employee's lock-time snapshot now carries `statutory` — the profile as of their
  last day in the entity in the month, UAN, date of birth, gender, and the rates in force at month
  end. Inputs locked before 5.3 are refused (`STATUTORY_NOT_SNAPSHOTTED`).
- Validation: `PF_RATE_MISSING`, `ESI_RATE_MISSING`, `LWF_RATE_MISSING`, `STATUTORY_UNVERIFIED`
  (errors — block approval), and since 2026-12-27 `PT_RATE_MISSING` and
  `STATUTORY_PROFILE_MISSING`; `UAN_MISSING`, `ESI_IP_MISSING`, `ESI_ABOVE_CEILING` (warnings). D6's blanket `STATUTORY_PENDING` block is gone.
- Web: Settings → Payroll → **Statutory Rates** (list with verified status, new rate, correct,
  verify; forms per scheme with slab editors). The pay run breakdown shows deductions and the
  employer contributions.
- Known limits: the ₹500 PF admin minimum per establishment is not applied; EPS eligibility is
  only the age rule (members who joined after Sep 2014 above the ceiling are not excluded); LWF
  uses the PT state; the web slab editor keeps one month override per PT slab.

### Phase 5.4 — Payslips and bank advice

*FR-PAY-017 (PDF, publish to ESS), FR-PAY-018 (generic CSV first).*

- Payslip PDF per employee from the finalised run (earnings, deductions, employer
  contributions, pay days, LOP, leave balance, net in words); published to employee self-service.
- Bank advice: generic CSV/NEFT file, encrypted download with access log. Bank-specific formats
  later.

**Status: built 2026-09-24** (migration `20261004108000`). As built:

- **Payslip data** comes from the run's lines and input snapshot. At finalise, each employee's
  `pay_run_employee.payslip_details` captures the header facts — company and legal entity (name,
  address, PAN, TAN), designation, department, joining date, masked PAN (only the last four
  characters; Aadhaar is never decrypted) — and leave balances on the last day of the month.
  A published payslip therefore never changes. Net pay is also shown in words (Indian numbering,
  `payroll/words.py`).
- **Who sees what:** HR (`PAYROLL.RUN_VIEW`) views any computed run's payslips — a preview
  (`is_final` false) until the run is finalised. Employees (`PAYROLL.PAYSLIP_VIEW_OWN`, granted
  to the EMPLOYEE role at SELF scope) list and open only their own, only from `FINALISED`/`PAID`
  runs, via `/v1/me/payslips` using the employee id from their token; anything else is a 404.
- **PDF:** the payslip is a print-ready web page — "Print / save as PDF" uses the browser, and the
  app shell is hidden in print. No server-side PDF library was added; generating PDFs on the
  server (e.g. for emailing payslips) needs a new dependency and is a follow-up.
- **Bank advice** (`GET /v1/payroll/pay-runs/{id}/bank-advice`, `PAYROLL.BANK_ADVICE_DOWNLOAD`,
  COMPANY_ADMIN only): a generic CSV (code, name, account holder, account number, IFSC, bank,
  amount, narration) for every employee paid by bank transfer with a positive net, for a
  `FINALISED`/`PAID` run. The full account number is decrypted from the bank record the snapshot
  references; the file is built on demand, never stored, sent with `Cache-Control: no-store`,
  free-text cells are guarded against spreadsheet formula injection, and every download writes a
  `PAYROLL_BANK_ADVICE_DOWNLOADED` audit row (row count and total, no account numbers). Cash and
  cheque employees are left out, to be paid separately. Bank-specific formats are a follow-up.
- Web: **My Payslips** in the main nav (employees with a linked record); a **Payslip** link per
  employee and a **Bank advice (CSV)** button on the pay run page.

### Phase 5.5 — Arrears

*FR-PAY-010, AC-PAY-023.1.*

- Detect after a month is finalised: retrospective CTC revisions, attendance/leave corrections
  (period reopened before finalise is fine; after finalise, corrections land in a later
  period — see D7), and missed employees.
- Compute the per-component, per-month differential and post it as `ARREARS` lines in the next
  run, with a month-wise breakup on the payslip.

**Status: built 2026-09-24** (migration `20261004109000`). As built:

- **What triggers arrears** (checked when a run locks its inputs, for each earlier finalised run
  of the same legal entity in the last 12 months that the employee is in):
  - a **backdated salary change** — a compensation (CTC), statutory profile or salary assignment
    row overlapping that month, or a structure version published for it, recorded *after* the
    month was finalised, and which actually changes the month's resolved salary; or
  - a **day correction** (D7, `pay_adjustment`): HR records `±n` paid days against a finalised
    run for one employee, with a reason (half-day steps; the result must stay within the month's
    payable days). The finalised attendance period stays closed.
- **How much:** the month is re-snapshotted — current salary data over its frozen attendance
  (plus all day corrections for it, paid or pending), its own statutory rates — and recomputed in
  full by the same engine. The difference from what was paid for it (the month's own lines plus
  arrears for it in finalised runs since) is paid as `ARR_<component>` lines of the same type:
  earnings raise gross, statutory differences (e.g. PF on arrear wages) are deductions or
  employer contributions. A negative difference recovers an overpayment.
- **Never twice:** `pay_run_arrear` attributes every arrears amount to its month and source run.
  Finalising re-checks that nothing has been paid for those months since the inputs were locked,
  and marks the day corrections applied — only if they are still pending; otherwise
  `PAY_RUN_ARREARS_STALE` (roll back and lock again).
- Payslip: arrears lines carry the month-wise breakup ("Aug 2026: ₹5,000.00").
- API: `GET/POST /v1/payroll/adjustments`, `DELETE /v1/payroll/adjustments/{id}` (pending only)
  — `PAYROLL.RUN_VIEW` / `PAYROLL.RUN_PROCESS`.
- Web: on a finalised run, **Correct days** per employee and a list of the month's corrections
  (pending / paid as arrears, withdraw while pending).
- Known limits: arrears are paid only to employees in the current run — a leaver's arrears wait
  for full & final settlement (5.7); corrections other than paid days (OT, encashment) are not
  supported; the lookback is 12 months.

**Holds (2026-12-27):** one employee can be held back from a run (`pay_hold`,
`pay_run_employee.is_held`) and is paid as arrears once released. See
`docs/product/modules/07_PAYROLL.md` §4.7a.

### Phase 5.6 — Income tax (TDS)

*FR-PAY-011.* Both regimes, slabs/surcharge/cess as effective-dated data, annual projection,
declarations and proofs, previous-employer income, monthly TDS. The largest single phase.

**Status: built 2026-09-24** (migration `20261004110000` — widens the two `statutory_rate` CHECK
constraints to a fifth scheme; no new table). Deliberately a **base-version v1**, not the full
FR-PAY-011: new tax regime only, no declarations, no previous-employer income, no surcharge
computation (marginal relief on the 87A rebate was added on 2026-12-27). As built:

- **`TDS` reuses `statutory_rate`** as a fifth national scheme (`state_code` NULL, like PF/ESI) —
  same effective-dated, seeded-unverified, compliance-signs-off-before-use shape as PF/ESI/PT/LWF.
  Seeded per company on first use: FY 2025-26 new-regime slabs (nil to ₹4L, 5–30% up to ₹24L+),
  ₹75,000 standard deduction, full Section 87A rebate at or below ₹12L taxable, 4% cess, a
  surcharge warning above ₹50L (not computed).
- **Engine** (`income_tax.py`, pure): Section 192's average-rate method — projects the year's
  income from what has actually been paid so far (queried from `pay_run_line` on the same
  employee/legal-entity's `FINALISED`/`PAID` runs this financial year — arrears are already
  ordinary lines in the run that pays them, so no separate query) plus this month's rate
  continuing for the rest of the year; taxes the projection net of the standard deduction; divides
  what's still owed by the months left to collect it. Runs on the month's gross *after* arrears are
  folded in — correct under cash-basis TDS. Never recomputed for an arrears item's own historical
  month (only the outer, current month gets a TDS line).
- **Verification is required only once real tax is actually due** — an employee under the rebate
  threshold isn't blocked by an unverified slab table they'll never need (same reasoning as why
  PF/ESI/PT only gate on verification when applicable to that employee).
- **Old regime blocks the run** (`TDS_OLD_REGIME_NOT_SUPPORTED`) rather than being silently
  mis-taxed. **No PAN blocks the run** when tax is actually due (`PAN_MISSING_FOR_TDS`) instead of
  auto-deducting the Section 206AA penal flat rate. **High projected income only warns**
  (`TDS_SURCHARGE_NOT_COMPUTED`) — surcharge itself isn't computed.
- Tests: `tests/unit/modules/payroll/test_income_tax.py` (the pure tax math — rebate, slabs, cess,
  YTD carry-forward arithmetic, old regime, missing PAN, unverified-only-when-due, surcharge
  warning), `tests/integration/modules/payroll/test_income_tax.py` (a real high earner taxed and
  blocked until verified; YTD proven to read an actually finalised prior run, not re-derive it).
- Web: Settings → Payroll → Statutory Rates gained a TDS row (seed summary, Verify, and a
  scheme-specific edit form — standard deduction/rebate limit/cess/surcharge threshold plus a
  from/to/percent slab editor).
- Known limits (the v1 scope, not bugs): no Chapter VI-A declarations or proofs, no HRA/LTA
  exemption, no previous-employer income (Form 12B) — an employee who joined mid-year from another
  employer is under-withheld relative to their true annual income unless HR handles it manually;
  no old-regime support; no surcharge; arrears are not re-taxed for their original month (see above — this is by design, not
  an oversight).

### Phase 5.7 — Everything else

Statutory files (PF ECR, ESI, PT challan, Form 24Q / Form 16), accounting voucher, payroll reports
and register, full & final settlement (salary to last day, leave encashment, gratuity, notice pay,
negative leave recovery per decision 8), loans, reimbursements, bonus / off-cycle runs, formula
builder. Each is a separate slice once 5.1–5.6 are stable.

## 5. Suggested order and size

| Phase | Depends on | Rough size |
|---|---|---|
| 5.1 Salary structure | — | ~1 week |
| 5.2 Pay run core | 5.1 | ~2 weeks |
| 5.3 Statutory | 5.2 | ~1 week (+ compliance sign-off on rates) |
| 5.4 Payslips + bank advice | 5.2 (5.3 for complete payslips) | ~1 week |
| 5.5 Arrears | 5.2 | ~1 week |
| 5.6 TDS | 5.3 | ~2–3 weeks |
| 5.7 Remainder | 5.2–5.6 | separate slices |

5.1 → 5.2 → 5.3 → 5.4 gives a legally usable monthly payroll for companies whose employees are
below the TDS threshold or whose TDS is handled outside the system for the first months.

## 6. Module shape

`apps/api/src/hrms/modules/payroll/` following the Module Standard (models, repository,
service, schemas, router, permissions, exceptions, tasks). Cross-module reads only through
services: `EmployeeCompensationService.get_compensation_as_of`, `EmploymentService`,
`EmployeeStatutoryService`, `EmployeeBankService`, `AttendancePeriodService` (closed period +
frozen summary for an entity and month), `LeaveLedgerService` (encashment entries).

New permissions (proposal): `PAYROLL.SETUP_MANAGE`, `PAYROLL.RUN_VIEW`, `PAYROLL.RUN_PROCESS`,
`PAYROLL.RUN_APPROVE`, `PAYROLL.RUN_FINALISE`, `PAYROLL.PAYSLIP_VIEW_OWN`. Maker ≠ checker:
the user who computes a run cannot approve it.

## 7. Risks

- **Statutory values** are legal facts; wrong seed data pays people wrongly. Mitigation: rates as
  data with an "unverified" flag that blocks finalise until signed off.
- **TDS complexity** is the largest schedule risk; phasing it after 5.4 keeps it off the critical
  path for the first usable payroll.
- **Arrears correctness** depends on every input being snapshotted in 5.2 — the snapshot shape
  must be designed for 5.5 from day one.
- Existing employees have CTC but no salary structure — a bulk "assign structure" tool is needed
  in 5.1 or the first run cannot happen.

## 8. Decisions needed before Phase 5.1 / 5.2 starts

| # | Question | Recommendation |
|---|---|---|
| D1 | Default salary structure: which components and splits? | Basic 50 % of monthly gross, HRA 40 % of Basic (50 % metro), Special Allowance balancing; employer PF inside CTC |
| D2 | Is employer PF/ESI **inside** CTC (deducted from gross) or on top? | Inside CTC (most common in India) |
| D3 | OT pay base: hourly rate from Basic, from gross, or a fixed rate? | (Basic + DA) ÷ (days in month × 8 h) × multiplier — the Factories Act basis |
| D4 | Leave encashment rate base | Basic ÷ days in month per day (matches most EL policies) |
| D5 | Daily-wage employees: how is their rate stored? | Daily rate on the salary assignment; pay = daily rate × paid days |
| D6 | May a run be finalised before statutory deductions (5.3) exist? | No — 5.2 ships behind 5.3 for any entity with PF/ESI-applicable employees |
| D7 | After a month is finalised, where does a late attendance correction go? | It is made in the next open period as an arrears adjustment; the finalised period stays closed |
| D8 | Net pay rounding | ~~Round to the nearest rupee~~ — **decided 2026-09-24: no rounding for now**, net pay is paid to the paisa |
| D9 | Who approves a pay run? | HR prepares, a separate user with `PAYROLL.RUN_APPROVE` (Finance / Company Admin) approves; same user cannot do both |
| D10 | Variance threshold | 15 % per employee net pay, configurable per company |
| D11 | Pay date | Configurable per legal entity; default the 1st working day of the next month |

**2026-09-23:** D1–D6 approved as recommended. **2026-09-24:** D8 decided — no net-pay rounding
for now. D9 confirmed — maker–checker stays a hard rule, deliberately not exposed as a company
setting even though the base-version principle is that admin-needed policy should be
configurable (a financial-control exception, not an oversight). D7, D10, D11 confirmed as built —
next-month arrears for late corrections, 15% variance threshold (already a company setting), pay
date defaulting to the first weekday after month-end (editable per run). All 11 decisions (D1–D11)
are now signed off; changing any of them later is a small, local change.
