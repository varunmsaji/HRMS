# Settings inventory

This is what exists today: web routes (`apps/web/src/app/app/...`), the API endpoints behind them, the permission each list endpoint checks, and the operations offered. Mobile availability is in `WEB_MOBILE_SETTINGS_PARITY.md`. Findings are in the register (`SETTINGS_REMEDIATION_ROADMAP.md`).

## Where Settings lives

- **Sidebar:** "Settings" (`/app/settings`) under Administration. It is shown to every non-employee user, with no permission filter (F-12).
- **Settings hub:** five module cards plus search (labels and descriptions only, F-21) and a "Settings guide" link (`/app/settings/guide`, driven by `apps/web/src/lib/settings-guide/content.json`).
- **Module page** (`/app/settings/[module]`): numbered sections ("steps"). Each holds item cards with a live status ("3 shifts", "2 policies · 1 not assigned"), a progress card from the setup checklist, and, for Attendance and Leave, a "Who follows which rules" summary of what the whole company follows today.
- **Source of truth for the menu:** `apps/web/src/components/layout/nav-items.ts` (`SETTINGS_MODULES`, `SETTINGS_SHARED_GROUP`).
- **First-run surfaces:**
  - welcome dialog (`components/company/welcome-setup-dialog.tsx`)
  - dashboard "Finish setting up" banner
  - Settings banner
  - `/app/setup`

  See F-06.

## Lifecycle vocabulary actually implemented

| State | Applies to |
|---|---|
| Active / Inactive (deactivate, reactivate) | Every master and policy. For org masters, the `DELETE` endpoint means deactivate, never a hard delete. |
| Draft → Published, with `effective_from` and `effective_to` | Shift versions; attendance, overtime, correction and leave policy versions; salary structure versions |
| Discard draft | Shift versions, policy versions |
| Delete (guarded hard delete with typed confirmation and blockers) | Shifts only (`ShiftDeletionBlockedError`, `ShiftDeleteConfirmationMismatchError`) |
| Delete | Holiday calendars, weekly-off patterns, work calendars, combination rules, statutory minimums, rosters (guarded by in-use and impact checks where they affect days) |
| Effective-dated assignment (open or closed) | Policy assignments, employee assignments |
| Open / Closed (lock, unlock) | Attendance periods |
| Verified / unverified | Statutory rates |

There is no "Archived" state anywhere. There is no version comparison (F-29).

## Inventory by module

Permission codes are those checked by the screen's list endpoint (`require_permission`). "Roles" lists default roles holding that code at registration (`organisation/service.py` `register_company`). CA = Company admin, HR = HR admin.

### A. Company & structure (`/app/settings/organisation`)

| Screen | Purpose | Operations | API and permission | Roles | Hard dependencies |
|---|---|---|---|---|---|
| Company Profile `/app/company` | Identity, region (timezone, currency), contact, locale, working days, business hours, branding, company code | View; edit (one long form) | `/companies/current` · `ORG.COMPANY.MANAGE` | CA | Timezone locks once attendance exists (F-11); working days are unused (F-13) |
| Legal Entities `/app/legal-entities`, `/[id]` | Registered employer: PAN, TAN, CIN, GSTIN, PF, ESI, LWF, signatory | List, add (dialog), edit, deactivate/reactivate | `/legal-entities` · `ORG.LEGAL_ENTITY.MANAGE` | CA | None; needed by Branch, Employment and Pay run |
| Branches `/app/branches`, `/[id]` | Offices: address, state, timezone, location and geofence radius | List; add; quick "Set up your company" when no legal entity exists; edit; deactivate | `/branches` · `ORG.BRANCH.MANAGE` | CA | Legal entity |
| Departments `/app/departments`, `/[id]` | Units; optional branch, parent (≤5 levels), head | List, add, edit, deactivate | `/departments` · `ORG.DEPARTMENT.MANAGE` | CA | None |
| Designations `/app/designations`, `/[id]` | Job titles; optional department and grade | List, add, edit, deactivate | `/designations` · `ORG.DESIGNATION.MANAGE` | CA | None |
| Grades `/app/grades`, `/[id]` | Levels: CTC band, notice, probation, approval limit | List, add, edit, deactivate | `/grades` · `ORG.GRADE.MANAGE` | CA | None |

### B. Attendance (`/app/settings/attendance`)

| Screen | Purpose | Operations | API and permission | Roles | Hard dependencies |
|---|---|---|---|---|---|
| Shifts `/app/shifts`, `/[id]` | Timings, breaks, duty blocks, night flag, version history | List; add (templates); edit draft; publish with date; discard draft; versions tab; deactivate; guarded delete | `/shifts` · `ORG.SHIFT.MANAGE` | CA | None |
| Work Calendars `/app/work-calendars`, `/[id]`, `/setup` | Working days = weekly-off pattern + linked holiday calendars + exceptions | List; guided setup (suggest → preview → confirm); edit with impact preview; exceptions; assign | `/work-calendars` · `ORG.CALENDAR.MANAGE` | CA, HR | Weekly-off pattern |
| Holiday Calendars `/app/holiday-calendars`, `/[id]` | Holiday lists by year | List, add, add/edit/remove holidays (impact preview), year view | `ORG.HOLIDAY.MANAGE` | CA, HR | None |
| Weekly-Off Patterns `/app/weekly-off-patterns`, `/[id]` | Rest-day rules (incl. nth-week, half days) | List, add, edit (impact preview), assign by scope | `ORG.CALENDAR.MANAGE` | CA, HR | None |
| Workplace Geofences `/app/attendance-geofences` | Approved punch locations | List with filters, add, edit | `/attendance/geofences` · `ATTENDANCE.POLICY_MANAGE` or `VIEW_ALL` (mobile map) | CA | Branch with a location |
| Attendance Policies `/app/attendance-policies`, `/new`, `/[id]` | Day result bands, grace, late and early rules, missing punch, location check, advanced punch windows, face enrollment card | List; new from template; draft/publish/discard; Rules, "Who follows this" and History tabs; deactivate | `ATTENDANCE.POLICY_MANAGE` | CA | Published before assignment |
| Overtime Policies `/app/overtime-policies` (same pattern) | Eligibility, minimums, limits, rounding, night OT, comp-off, approver | Same as above | `ATTENDANCE.POLICY_MANAGE` | CA | Same |
| Correction Policies `/app/regularization-policies` (same pattern) | Who may request, how far back, proof, approver, locked days | Same as above | `ATTENDANCE.POLICY_MANAGE` | CA | Same |
| Attendance Periods `/app/attendance-periods` | Close (lock) a month before payroll | List, lock, unlock, period detail | Lock/unlock permissions | CA (lock/unlock); HR reads | Attendance exists. **Also in the primary nav** (F-25). |
| Attendance Emails `/app/attendance-digests` | Daily manager note, weekly HR summary | Toggle and settings | Digest settings permission | CA | Web only |

### C. Leave (`/app/settings/leave`)

| Screen | Purpose | Operations | API and permission | Roles | Hard dependencies |
|---|---|---|---|---|---|
| Leave Types `/app/leave-types` | CL, SL, EL…: code, paid/unpaid, statutory category, comp-off type | List, add, edit, deactivate | `LEAVE.TYPE_MANAGE` | CA | None |
| Leave Policies `/app/leave-policies`, `/new`, `/[id]` | Accrual, probation, carry-forward, encashment, negative balance, sandwich rule, maternity windows, approver, who can apply | As for attendance policies; **leave type fixed at creation** | `LEAVE.POLICY_MANAGE` | CA | Leave type; statutory minimum blocks publish below the floor |
| Leave Year `/app/leave-year-setting` *(advanced)* | Calendar, financial (Apr), custom or anniversary | Edit | `LEAVE.YEAR_SETTING_MANAGE` | CA | None (defaults to Calendar). Unguarded (F-05). |
| Leave Combination Rules *(advanced)* | Which types may be taken together | List, add, delete | `LEAVE.COMBINATION_RULE_MANAGE` | CA | Leave types |
| Statutory Minimums *(advanced)* | Legal floors per category and state | List, add, edit, delete | `LEAVE.STATUTORY_MINIMUM_MANAGE` | CA | Leave type category |

### D. Payroll (`/app/settings/payroll`)

| Screen | Purpose | Operations | API and permission | Roles | Hard dependencies |
|---|---|---|---|---|---|
| Salary Components `/app/payroll/salary-components` | Earnings and deductions; 5 system components seeded on first use | List with filter, add, edit (system type locked) | `PAYROLL.SETUP_MANAGE` | CA, HR (setup) | None |
| Salary Structures `/app/payroll/salary-structures`, `/[id]` | Component bundles; `STANDARD` and `STANDARD_METRO` seeded while none exist | List, add, versions draft→publish | `PAYROLL.SETUP_MANAGE` | CA, HR | Components |
| Statutory Rates `/app/payroll/statutory-rates` | PF, ESI, PT, tax parameters; seeded **unverified** | List, edit, verify (a second person; self-verification refused) | `PAYROLL.STATUTORY_MANAGE` | CA, HR | Must be verified before a pay run |

### E. Access & setup (`/app/settings/access`)

| Screen | Purpose | Operations | API and permission | Roles |
|---|---|---|---|---|
| Users `/app/users` | Accounts, invite, roles, branch restriction | List (paginated), filter, invite with role, change roles, set branches for HR and branch-manager roles | `SETTINGS.USER.MANAGE` / `SETTINGS.ROLE.MANAGE` | CA |
| Setup `/app/setup` | The checklist | View, jump to item | `ORG.COMPANY.MANAGE` | CA |

**Fixed role catalogue** (`apps/web/src/app/app/users/page.tsx:102`): COMPANY_ADMIN, HR_ADMIN, REPORTING_MANAGER, BRANCH_MANAGER, EMPLOYEE. There is no permission editor.

### F. Shared: "Who follows what"

| Screen | Purpose | Operations | API |
|---|---|---|---|
| Rules by Group `/app/policy-assignments` | Tab "Set rules for a group": the coverage for one scope, with inherited value and source, editable in a batch. Tab "All assignments": history. Tab "Check a person": resolved policies for an employee and date. | Set or replace assignments (batch for policy kinds; calendar kinds go through the impact preview) | `/policy-assignments/coverage`, `/policy-assignments/batch`, `/calendar-resolution` |
| Check a Person's Rules `/app/policy-resolution` | Redirects to the "Check a person" tab | n/a | n/a |

### G. Related configuration outside Settings

| Area | Location | Note |
|---|---|---|
| Shift Rosters (board, grid, calendar, schedule views, coverage, swaps) | Primary nav "Shift Rosters" | Date-by-date shift overrides; bulk create via `/rosters/bulk`. Not audited in depth. |
| Automation Centre | Primary nav, `AUTOMATION.VIEW` | Rules and templates; HR read-only. Out of scope. |
| Face enrollment policy | Card inside the Attendance module page | `ATTENDANCE.FACE_ENROLLMENT_MANAGE` |
| Employee placement (employment, assignment, shift, manager) | Employee profile panels | Where most configuration takes effect per person (F-16) |
| Onboarding cases | Primary nav "Onboarding" | Captures branch, department, designation and legal entity at activation (F-03) |
| Platform admin console | `/platform/*` | Company approval (new companies are `PENDING_APPROVAL` and read-only). Out of scope; files were being changed by another session and were not read. |

### Not found (do not exist)

These were searched for and are absent:

- notification preferences per user
- an integrations page
- security settings (password policy, SSO, session)
- a custom-fields admin
- an approval-workflow designer (approvers are chosen inside each policy)
- a company-level audit-log viewer for configuration changes. Audit events are recorded but not browsable in Settings.
