# Settings and initial company setup audit: complete report

- **Date:** 2026-12-08
- **Type:** read-only audit; all 13 audit documents combined into one file.

## Contents

1. [Settings and initial company setup audit: executive summary](#part-1)
2. [Settings inventory](#part-2)
3. [Initial company setup: user journey](#part-3)
4. [Settings information architecture](#part-4)
5. [Configuration dependency audit](#part-5)
6. [Settings pages: screen-by-screen UX review](#part-6)
7. [Policy configuration audit](#part-7)
8. [Roles and permissions in Settings](#part-8)
9. [Web and mobile settings parity](#part-9)
10. [Terminology and help improvements](#part-10)
11. [Recommended settings experience](#part-11)
12. [Settings remediation roadmap and findings register](#part-12)
13. [Audit evidence](#part-13)

---

<a id="part-1"></a>

## Part 1: Settings and initial company setup audit: executive summary

- **Date:** 2026-12-08
- **Type:** read-only, source-code audit of web, API and mobile. No screens were rendered ([Part 13: Audit evidence](#part-13)).
- **Scope:** every Settings screen, the first-run setup journey, configuration dependencies, policies, roles, and web versus mobile.

### Overall assessment

The configuration *engine* is strong. Rules fail closed instead of guessing, policies are versioned with effective dates, calendar changes go through a real impact preview, and master data in use cannot be deactivated. The Settings *screens* are also better organised than most HRMS products: module pages list steps in setup order with live status, policies start from templates, and there is a written guide.

The weakness is the layer between the two: **telling a new admin what is actually ready**.

- The setup checklist leaves out what is required to place an employee, and counts things as done too early.
- Five different progress views disagree with each other.
- HR administrators are shut out of the lookups they need to do their own job.
- A first-time admin will hit a dead end at their first employee, and may be told setup is complete when nobody's attendance can yet be calculated.

None of this needs a business-rule change. The fixes are in readiness logic, permissions and wording.

### The biggest problems

| # | Problem | Finding |
|---|---|---|
| 1 | The checklist leaves out the legal entity, department and job title, and marks Branch optional, although all four are required to place anyone | F-01 |
| 2 | "Essentials done" can show while employees have no job, placement or shift | F-02, F-10 |
| 3 | HR admins cannot load branches, departments, job titles, legal entities or shifts, so placement and onboarding dropdowns are empty | F-03 |
| 4 | On web, an HR admin who is also an employee gets the employee-only menu | F-31 |
| 5 | Publishing a policy with a past date recalculates unlocked days, but the screen says past days keep their rules | F-04 |
| 6 | The leave year can be changed at any time, with no safeguard; it is hidden under "Show more" | F-05 |
| 7 | Five different setup and progress views disagree | F-06 |
| 8 | There is no view of *who* is not covered (no shift, no policy); "Check a person" omits the shift | F-07 |

### Major usability risks

- **Silent coverage gaps.** Gaps produce `CONFIG_ERROR` days that tell employees "HR has been told". Nothing tells HR, and the dashboard shows them as "incomplete" (F-08).
- **Leave looks set up when only one type is.** One covered leave type marks all leave as set up, and applications for the other types are refused (F-09).
- **Timezone locks without warning.** The timezone becomes unchangeable once attendance exists, and no form warns about this (F-11).
- **Weekly offs in three places.** They can be set in three places, and one of them (company working days) does nothing (F-13).

### Recommended direction

1. **Fix the wrong signals first.** This is cheap, mainly backend work: checklist items and counting, the spec references in the UI, and the false "HR has been told".
2. **Unblock HR admins.** Give them read access to the lookups they need, and decide admin navigation from what each user can open (as mobile already does).
3. **One server-side readiness model** that every surface renders. It covers organisation, working time, attendance, leave and payroll readiness, plus a per-person gap report.
4. **Safe changes.** Every change that affects calculated days shows who, which dates and which locked months are excluded, then asks for acknowledgement. Use the calendar impact preview as the pattern.
5. **Guided setup hub.** This is a dashboard with stages, not a wizard. Each step opens the real screen. It includes a single "Add employee" flow and optional starter defaults. After go-live it becomes "Setup & health".

Details: [Part 11: Recommended settings experience](#part-11). Phases and acceptance criteria: [Part 12: Settings remediation roadmap and findings register](#part-12).

### Answers to the 17 questions

#### 1. Is the current Settings section logically organised?

**Mostly yes.** Five modules, sections in setup order, live status, and search. The main problems:

- Attendance is overloaded (11 screens).
- The leave year and statutory minimums are hidden or out of order.
- Weekly offs are split three ways.
- Two cards lead to one page.
- The web hub is not filtered by permission.

See [Part 4: Settings information architecture](#part-4).

#### 2. Can a first-time HR administrator configure the company without assistance?

**Not reliably.** Templates, the work-calendar wizard and the guide get them far. However, they will:

- hit empty dropdowns at the first employee (F-01, F-16)
- see conflicting progress counts (F-06)
- possibly be told they are done while nobody is calculable (F-02)

An HR admin (rather than a company admin) cannot place staff one at a time, because the profile and onboarding pickers are empty. Only spreadsheet import, which matches names on the server, still works for them (F-03). An HR admin who is also an employee does not see the admin menu on web (F-31).

#### 3. What is the correct sequence for initial setup?

1. Confirm timezone and currency.
2. Add the legal entity, then branches, departments and job titles.
3. Add the holiday list and the work calendar (guided), then shifts.
4. Publish the attendance policy (whole company), then the correction policy, then optionally overtime.
5. Set the leave year, then leave types, then statutory minimums, then one policy per type.
6. Add people *with* their job and placement.
7. Check everyone is covered.
8. Invite the team, including a second admin before payroll.
9. Set up payroll when the first pay month is near.

Rules should come before people because every employed day without rules becomes a `CONFIG_ERROR` day. See [Part 3: Initial company setup: user journey](#part-3) §4.

#### 4. Which settings are mandatory and which are optional?

**Required for attendance:**

- timezone
- legal entity, branch, department, job title
- work calendar
- a shift (or an accepted no-shift rule)
- attendance policy
- employment and placement for each person

**Recommended:** the correction policy (without it, correction requests are refused) and holiday lists.

**Optional:** grades, overtime, geofences (unless the location check is on), and combination rules.

**Leave** needs the leave year, the types, and a policy for every type. **Payroll** needs verified statutory rates, salaries, a closed attendance month and two approvers. See [Part 5: Configuration dependency audit](#part-5) §5.

#### 5. Which configuration dependencies are confusing or poorly communicated?

- Employee placement depends on four masters (F-01, F-16).
- Coverage: every person needs a calendar, policy and shift (F-07, F-10).
- One leave policy is needed per type (F-09).
- Statutory minimums block leave-policy publish, yet they are listed after leave policies.
- Payroll prerequisites appear only at pay-run time (F-17).
- Weekly offs: profile versus calendar versus pattern assignment (F-13).

#### 6. Which pages should be consolidated?

- Weekly-off patterns into work calendars.
- "Rules by Group" and "Check a Person's Rules" into one "Who follows what" entry.
- The welcome dialog, dashboard banner, Settings banner and `/app/setup` into one Setup & health hub.
- Add employee, Employment and Assignment into one flow.

#### 7. Which pages should be separated?

- Split the Attendance module into "Working time" (calendars, shifts, punch locations) and "Attendance rules" (the three policies and emails).
- Move Attendance Periods out of Settings; it is a monthly operation.
- Separate Users from Setup.

#### 8. Which forms are unnecessarily complicated?

- **Company profile:** 25 fields, one Save, an unused working-days field.
- **Adding an employee:** three saves on two screens.
- **Policy editors:** not too complicated in rules, but they need a plain-language summary at the top and worked examples (leave accrual, the sandwich rule).

#### 9. Which settings need contextual explanations?

The top ten are listed in [Part 10: Terminology and help improvements](#part-10) §3. The most important:

- "Who follows this policy?" and how precedence works
- "Rules start on" for a past date
- attendance result bands
- the missing-shift rule
- leave year types
- the sandwich rule
- carry-forward and encashment
- branch timezone

#### 10. Where can users accidentally misconfigure the system?

- A back-dated policy publish (F-04).
- A leave-year change (F-05).
- Partial leave coverage (F-09).
- Employees with no shift (F-10).
- Duplicate departments, job titles, branches and legal entities (F-15).
- Changing the company's working days and expecting an effect (F-13).
- Deactivating a shift that future rosters use (R-01, unverified).

The full list is in [Part 5: Configuration dependency audit](#part-5) §7.

#### 11. Are there missing configuration validations?

Yes:

- A leave-year change with existing balances (F-05).
- Duplicate-name warnings (F-15).
- Impact previews for policy publish and assignment (F-14).
- A coverage check before declaring a module ready (F-07).
- Roster and scope-assignment checks on deactivation (R-01, R-02, to verify).

#### 12. Are settings permissions correct?

**On the server, yes.** Every settings route is guarded and there is no bypass. The defects are in how permissions fit together:

- HR admins lack read access to the lookups their employee and onboarding permissions depend on (F-03).
- Web admin navigation is keyed to a permission only Company admins hold (F-31).
- The web Settings hub is not filtered by permission (F-12).

The deliberate rule that HR admins do not *manage* policies or structure should stay. See [Part 8: Roles and permissions in Settings](#part-8).

#### 13. Does the web and mobile experience make sense?

**Mostly.** Mobile has near-full parity and better permission filtering. Recommendations:

- Keep org masters, holidays, geofences, Check a person, users and period lock on mobile.
- Make policy, salary-structure and leave-year *editing* web-only, and view-only on mobile.
- Add the digest toggles and in-context help to mobile.

See [Part 9: Web and mobile settings parity](#part-9).

#### 14. What should the ideal initial setup dashboard look like?

A full-page "Set up <company>" hub:

- One readiness bar per module.
- Seven stages, each with done, left, blocked (with the reason and a link), skipped or later.
- A people-gap line ("12 added · 9 ready · 3 have no shift [Fix 3]").
- An optional "starter settings" card.
- A "payroll needs a second approver" prompt.

Completion is computed live on the server, and web and mobile render the same data. A mock-up is in [Part 11: Recommended settings experience](#part-11) §2-§3.

#### 15. What are the ten most important improvements?

1. Correct the setup checklist: add structure, require branch, count only placed employees, check coverage per leave type and shift (F-01, F-02, F-09, F-10).
2. Give HR admins read access to the org lookups (F-03).
3. Base web admin navigation on capability (F-31) and filter Settings by permission (F-12).
4. Add an impact statement and acknowledgement for back-dated policy publishes, and fix the wording (F-04).
5. Build one server readiness model behind every progress view (F-06).
6. Add a people-gaps report, and show the shift in Check a person (F-07).
7. Safeguard the leave year and move it into setup (F-05).
8. Use a single "Add employee" flow with prerequisite-aware empty states (F-16).
9. Show configuration errors as "Setup missing" to HR, with true text for employees (F-08).
10. Add policy impact previews with people counts (F-14).

#### 16. What should be redesigned first?

The setup checklist and the readiness logic (Phase 1, then Phase 3). Every other surface depends on it: the dashboard, Settings, mobile and the future hub. It is mostly backend work and removes the most misleading signals. The HR-admin access fixes (Phase 2) run in parallel because they are independent and block real users.

#### 17. What should remain unchanged?

Keep:

- fail-closed resolution and most-specific-wins precedence
- draft and publish with immutable history and effective dates
- policy and shift templates
- assigning in the publish dialog
- the calendar impact preview with the digest check
- the work-calendar guided setup
- the master-data deactivation guard and its friendly message
- the Who follows what coverage view
- the HR admin versus Company admin split for managing rules
- mobile's permission-driven menu

### Documents in this audit

| Part | Contents |
|---|---|
| [Part 2: Settings inventory](#part-2) | Every settings screen, operation, permission and dependency |
| [Part 3: Initial company setup: user journey](#part-3) | Today's first-run journey, gaps, the recommended sequence and the improved journey |
| [Part 4: Settings information architecture](#part-4) | Current and recommended structure; consolidate and separate |
| [Part 5: Configuration dependency audit](#part-5) | Fail-closed rules, dependency diagram and matrix, readiness definitions, change safety |
| [Part 6: Settings pages: screen-by-screen UX review](#part-6) | Screen-by-screen review and cross-page consistency |
| [Part 7: Policy configuration audit](#part-7) | Policy lifecycle, assignment, precedence, impact |
| [Part 8: Roles and permissions in Settings](#part-8) | Role matrix, server versus client enforcement, role-specific problems |
| [Part 9: Web and mobile settings parity](#part-9) | Availability and recommended mobile scope |
| [Part 10: Terminology and help improvements](#part-10) | Wording table and contextual help |
| [Part 11: Recommended settings experience](#part-11) | Target design: hub, readiness model, guided configuration, ongoing management |
| [Part 12: Settings remediation roadmap and findings register](#part-12) | **Findings register** (F-01 to F-31, R-01 to R-04) and phased plan |
| [Part 13: Audit evidence](#part-13) | Files, commands, browser attempt, limitations |

Implementation has not started and waits for separate approval.

---

<a id="part-2"></a>

## Part 2: Settings inventory

This is what exists today: web routes (`apps/web/src/app/app/...`), the API endpoints behind them, the permission each list endpoint checks, and the operations offered. Mobile availability is in [Part 9: Web and mobile settings parity](#part-9). Findings are in the register ([Part 12: Settings remediation roadmap and findings register](#part-12)).

### Where Settings lives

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

### Lifecycle vocabulary actually implemented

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

### Inventory by module

Permission codes are those checked by the screen's list endpoint (`require_permission`). "Roles" lists default roles holding that code at registration (`organisation/service.py` `register_company`). CA = Company admin, HR = HR admin.

#### A. Company & structure (`/app/settings/organisation`)

| Screen | Purpose | Operations | API and permission | Roles | Hard dependencies |
|---|---|---|---|---|---|
| Company Profile `/app/company` | Identity, region (timezone, currency), contact, locale, working days, business hours, branding, company code | View; edit (one long form) | `/companies/current` · `ORG.COMPANY.MANAGE` | CA | Timezone locks once attendance exists (F-11); working days are unused (F-13) |
| Legal Entities `/app/legal-entities`, `/[id]` | Registered employer: PAN, TAN, CIN, GSTIN, PF, ESI, LWF, signatory | List, add (dialog), edit, deactivate/reactivate | `/legal-entities` · `ORG.LEGAL_ENTITY.MANAGE` | CA | None; needed by Branch, Employment and Pay run |
| Branches `/app/branches`, `/[id]` | Offices: address, state, timezone, location and geofence radius | List; add; quick "Set up your company" when no legal entity exists; edit; deactivate | `/branches` · `ORG.BRANCH.MANAGE` | CA | Legal entity |
| Departments `/app/departments`, `/[id]` | Units; optional branch, parent (≤5 levels), head | List, add, edit, deactivate | `/departments` · `ORG.DEPARTMENT.MANAGE` | CA | None |
| Designations `/app/designations`, `/[id]` | Job titles; optional department and grade | List, add, edit, deactivate | `/designations` · `ORG.DESIGNATION.MANAGE` | CA | None |
| Grades `/app/grades`, `/[id]` | Levels: CTC band, notice, probation, approval limit | List, add, edit, deactivate | `/grades` · `ORG.GRADE.MANAGE` | CA | None |

#### B. Attendance (`/app/settings/attendance`)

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

#### C. Leave (`/app/settings/leave`)

| Screen | Purpose | Operations | API and permission | Roles | Hard dependencies |
|---|---|---|---|---|---|
| Leave Types `/app/leave-types` | CL, SL, EL…: code, paid/unpaid, statutory category, comp-off type | List, add, edit, deactivate | `LEAVE.TYPE_MANAGE` | CA | None |
| Leave Policies `/app/leave-policies`, `/new`, `/[id]` | Accrual, probation, carry-forward, encashment, negative balance, sandwich rule, maternity windows, approver, who can apply | As for attendance policies; **leave type fixed at creation** | `LEAVE.POLICY_MANAGE` | CA | Leave type; statutory minimum blocks publish below the floor |
| Leave Year `/app/leave-year-setting` *(advanced)* | Calendar, financial (Apr), custom or anniversary | Edit | `LEAVE.YEAR_SETTING_MANAGE` | CA | None (defaults to Calendar). Unguarded (F-05). |
| Leave Combination Rules *(advanced)* | Which types may be taken together | List, add, delete | `LEAVE.COMBINATION_RULE_MANAGE` | CA | Leave types |
| Statutory Minimums *(advanced)* | Legal floors per category and state | List, add, edit, delete | `LEAVE.STATUTORY_MINIMUM_MANAGE` | CA | Leave type category |

#### D. Payroll (`/app/settings/payroll`)

| Screen | Purpose | Operations | API and permission | Roles | Hard dependencies |
|---|---|---|---|---|---|
| Salary Components `/app/payroll/salary-components` | Earnings and deductions; 5 system components seeded on first use | List with filter, add, edit (system type locked) | `PAYROLL.SETUP_MANAGE` | CA, HR (setup) | None |
| Salary Structures `/app/payroll/salary-structures`, `/[id]` | Component bundles; `STANDARD` and `STANDARD_METRO` seeded while none exist | List, add, versions draft→publish | `PAYROLL.SETUP_MANAGE` | CA, HR | Components |
| Statutory Rates `/app/payroll/statutory-rates` | PF, ESI, PT, tax parameters; seeded **unverified** | List, edit, verify (a second person; self-verification refused) | `PAYROLL.STATUTORY_MANAGE` | CA, HR | Must be verified before a pay run |

#### E. Access & setup (`/app/settings/access`)

| Screen | Purpose | Operations | API and permission | Roles |
|---|---|---|---|---|
| Users `/app/users` | Accounts, invite, roles, branch restriction | List (paginated), filter, invite with role, change roles, set branches for HR and branch-manager roles | `SETTINGS.USER.MANAGE` / `SETTINGS.ROLE.MANAGE` | CA |
| Setup `/app/setup` | The checklist | View, jump to item | `ORG.COMPANY.MANAGE` | CA |

**Fixed role catalogue** (`apps/web/src/app/app/users/page.tsx:102`): COMPANY_ADMIN, HR_ADMIN, REPORTING_MANAGER, BRANCH_MANAGER, EMPLOYEE. There is no permission editor.

#### F. Shared: "Who follows what"

| Screen | Purpose | Operations | API |
|---|---|---|---|
| Rules by Group `/app/policy-assignments` | Tab "Set rules for a group": the coverage for one scope, with inherited value and source, editable in a batch. Tab "All assignments": history. Tab "Check a person": resolved policies for an employee and date. | Set or replace assignments (batch for policy kinds; calendar kinds go through the impact preview) | `/policy-assignments/coverage`, `/policy-assignments/batch`, `/calendar-resolution` |
| Check a Person's Rules `/app/policy-resolution` | Redirects to the "Check a person" tab | n/a | n/a |

#### G. Related configuration outside Settings

| Area | Location | Note |
|---|---|---|
| Shift Rosters (board, grid, calendar, schedule views, coverage, swaps) | Primary nav "Shift Rosters" | Date-by-date shift overrides; bulk create via `/rosters/bulk`. Not audited in depth. |
| Automation Centre | Primary nav, `AUTOMATION.VIEW` | Rules and templates; HR read-only. Out of scope. |
| Face enrollment policy | Card inside the Attendance module page | `ATTENDANCE.FACE_ENROLLMENT_MANAGE` |
| Employee placement (employment, assignment, shift, manager) | Employee profile panels | Where most configuration takes effect per person (F-16) |
| Onboarding cases | Primary nav "Onboarding" | Captures branch, department, designation and legal entity at activation (F-03) |
| Platform admin console | `/platform/*` | Company approval (new companies are `PENDING_APPROVAL` and read-only). Out of scope; files were being changed by another session and were not read. |

#### Not found (do not exist)

These were searched for and are absent:

- notification preferences per user
- an integrations page
- security settings (password policy, SSO, session)
- a custom-fields admin
- an approval-workflow designer (approvers are chosen inside each policy)
- a company-level audit-log viewer for configuration changes. Audit events are recorded but not browsable in Settings.

---

<a id="part-3"></a>

## Part 3: Initial company setup: user journey

The persona is an HR administrator holding the Company admin role. They have just registered a new company and know HR well, but not this product. Findings are referenced by ID ([Part 12: Settings remediation roadmap and findings register](#part-12)).

### 1. What a new company starts with

Registration (`organisation/service.py` `register_company`) creates:

- the company
- the admin user
- five roles and their permissions
- a setup-progress row
- a trial subscription

It creates **no configuration**: no legal entity, branch, department, designation, shift, calendar, policy, leave type or leave year (the leave year defaults to Calendar when read). Payroll is the exception: its system components and two salary structures are seeded the first time payroll is used. The admin also has **no employee record**.

If the platform requires approval, the company starts as `PENDING_APPROVAL` and is **read-only** until a platform admin approves it. Registration now says so (`apps/web/src/app/register/page.tsx:293`).

### 2. The journey today, step by step

```mermaid
journey
  title First-time admin today
  section Arrive
    Dashboard loads, welcome dialog opens: 3: Admin
    Dialog lists profile, company (legal entity), branches: 3: Admin
    Banner says 0 of 4 essentials and points to Create a shift: 2: Admin
  section Follow the banner
    Create shift from template and publish: 4: Admin
    Work calendar guided setup: 5: Admin
    New attendance policy from template, publish to whole company: 4: Admin
    Add your people via identity-only dialog: 3: Admin
  section Hit the wall
    Profile shows empty Company select (no legal entity): 1: Admin
    Branch/department/designation selects empty: 1: Admin
    Back to Settings to find Legal Entities, Branches, Departments, Designations: 2: Admin
  section Believe it is done
    Checklist shows 4 of 4 essentials done: 4: Admin
    Some employees have no shift, leave types without rules: 1: Admin
```

| # | Question from the brief | Today | Evidence / finding |
|---|---|---|---|
| 1 | What does the admin see after registration? | The dashboard with a one-time welcome dialog (profile, legal entity, branches), then a "Finish setting up: N of 4 essentials" banner. | `dashboard/page.tsx`, `welcome-setup-dialog.tsx` |
| 2 | Is it clear setup is required? | Yes: the banner and the Settings banner. | n/a |
| 3 | Does it explain what to configure? | Partly. Each item has one line. The *why*, and the consequences of skipping, are only in the Settings guide. | `setup_checklist.py` |
| 4 | Is there a checklist or wizard? | A checklist (8 items), plus one real wizard for the work calendar. | `/app/setup`, `/app/work-calendars/setup` |
| 5 | Does the user know where to start? | The dialog says "profile, legal entity, branches"; the banner says "Create a shift". They contradict each other. | F-06 |
| 6 | Are dependencies explained? | Not in the checklist. Partly in the guide. On the Branches page only (a quick legal-entity create). | F-01, F-16 |
| 7 | Can optional configuration be skipped? | Yes. Optional items are labelled. | n/a |
| 8 | Can progress be saved and resumed? | Yes, implicitly: every item is real data, and drafts persist. | n/a |
| 9 | Does the system remember completed steps? | Yes. The checklist is computed live from data. The welcome dialog is remembered per browser only. | F-06 |
| 10 | Can incomplete configuration be identified? | Only at company level, and some items count as done too early. There is no per-employee readiness. | F-02, F-07, F-09, F-10 |
| 11 | Is activation prevented when essentials are missing? | Nothing is "activated". Employees can punch at any time, and missing rules produce `CONFIG_ERROR` days. | [Part 5: Configuration dependency audit](#part-5) §1 |
| 12 | Does the system explain why an operation can't proceed? | At field level (for example "branch is required"). Missing-policy refusals are worded for administrators, not employees, and `CONFIG_ERROR` claims "HR has been told". | F-08 |
| 13 | Is there a clear "ready" moment? | "Essentials done" badge. It can be reached while nobody is calculable. | F-02 |

**Verdict.** A first-time admin can get most of the way, because the policy templates, the work-calendar wizard and the guide are good. However, they will:

- hit a dead end at the first employee
- see four different progress counts
- be told they are finished before they are

They cannot reliably configure the company without help today.

### 3. Missing or confusing steps

| Step | Problem | Finding |
|---|---|---|
| Timezone and currency | Lock silently later; not part of setup | F-11 |
| Legal entity, department, designation | Required, but absent from the checklist | F-01 |
| Branch | Required, but marked optional | F-01 |
| Leave year | Hidden under "Show more", and changeable any time | F-05 |
| Statutory leave minimums | Block leave-policy publish below the floor, but are listed after leave policies and hidden | [Part 5: Configuration dependency audit](#part-5) §4 |
| Leave coverage | One covered type marks all leave as done | F-09 |
| Shift coverage | Existence counts, not use | F-10 |
| People | Identity-only employees count; three separate screens to complete one person | F-02, F-16 |
| Correction policy | "Optional", yet without it employees cannot request a correction | §4 below |
| Users and roles | Not in setup. An HR admin invited early cannot place staff (F-03). A one-admin company cannot approve payroll (F-17). | F-03, F-17 |
| Verify | No "check everyone is covered" step | F-07 |

### 4. Recommended setup sequence (derived from dependencies)

Each step has a tag:

- **[Required]**: blocks the module.
- **[Recommended]**: the module works without it, but a common action fails.
- **[Optional]**
- **[Later]**: can be done after go-live.

| Stage | Step | Tag | Why here |
|---|---|---|---|
| **1. Company basics** | Confirm timezone and currency (company profile) | Required | Both lock once attendance or payroll start (F-11) |
| | Add the employing legal entity (statutory codes can wait) | Required | Needed by branches and employment |
| | Add branches (address, state, timezone; location if checking punch location) | Required | Needed by every placement; timezone per branch |
| | Add departments and designations | Required | Needed by every placement |
| | Grades | Optional | Only for grade-based rules or pay bands |
| **2. Working time** | Holiday calendar(s) for the year | Recommended | Otherwise holidays are working days |
| | Work calendar via the guided setup (weekly off + holidays), company-wide | Required | Without it every day is `CONFIG_ERROR` |
| | Shift(s): create from template and publish | Required | Without one, days follow the "no shift" rule |
| **3. Attendance rules** | Attendance policy: template → publish → whole company | Required | Without it every day is `CONFIG_ERROR` |
| | Correction policy → whole company | Recommended | Without it correction requests are refused |
| | Overtime policy | Optional | Only if overtime is paid or tracked |
| | Geofences / punch locations | Optional | Only if the policy's location check is on |
| **4. Leave** | Confirm the leave year | Required (for leave) | Changing it later is unguarded (F-05) |
| | Leave types | Required (for leave) | n/a |
| | Statutory minimums for statutory types | Recommended | Publishing a policy below the floor is refused, so set the floor first |
| | One published policy per leave type, whole company | Required (for leave) | Missing → applications refused |
| | Combination rules | Later | n/a |
| **5. People** | Add or import employees *with* job and placement (legal entity, joining date, branch, department, designation, shift, manager) | Required | Calculation needs employment and placement |
| | Check a few people's rules; review the readiness gaps | Required | Catches inheritance mistakes (F-07) |
| **6. Team access** | Invite HR admins, managers and employees; assign roles and branches | Recommended | Approvals route to managers and HR; payroll needs two people |
| **7. Payroll** *(deferrable)* | Statutory codes on the legal entity; verify statutory rates; review structures; assign salaries | Later until the first pay month | Pay runs are blocked otherwise |
| | Close the month's attendance period | Monthly | Pay run prerequisite |

Why rules come before people: nothing forces it, but every employed day without a calendar or policy becomes a `CONFIG_ERROR` exception until it is fixed. Setting rules first means the first attendance an admin sees is correct.

### 5. Proposed improved journey

The design is in [Part 11: Recommended settings experience](#part-11). In short:

```mermaid
flowchart LR
  A[First login] --> B["Setup hub<br/>6 stages, one progress number"]
  B --> C{Use starter defaults?}
  C -- Yes --> D["Review screen:<br/>shift, calendar, policies,<br/>leave types created as normal records"]
  C -- No --> E[Stage-by-stage, each step opens the real screen]
  D --> F
  E --> F["Add people<br/>one flow incl. job + placement"]
  F --> G["Readiness check<br/>per module + people gaps"]
  G --> H["Ready for attendance / leave<br/>badges per module"]
  H --> I["Later: payroll stage<br/>unlocks when needed"]
```

1. **First login.** A full-page setup hub replaces the dialog. It shows six stages, the one number that matters ("Attendance: 3 of 5 required steps"), and one "Continue" button.
2. **Optional starter defaults** (F-28). These create normal editable records the admin reviews.
3. **Each step opens the real screen.** It does not open a separate wizard copy, so later edits use the same pages. On return, the hub shows what was created.
4. **Blocked steps say why.** For example, "Add people: needs at least one branch, department and job title" with links.
5. **People are added in one flow** (F-16).
6. **The readiness check lists gaps by employee** (F-07). The module badges turn green only when the gaps are zero, or the admin explicitly accepts them.
7. **After setup,** the hub becomes "Company health" (gaps, unverified rates, open months) and never forces the admin back through onboarding.

### 6. How to verify the improved journey

- **Usability test:** five first-time HR users, no help. Target: "Attendance ready" for 5 imported employees in under 30 minutes, with no dead ends.
- **API tests:** one fixture per partial setup (no legal entity, identity-only employee, one of three leave types covered, shift unused). Assert readiness flags and messages.
- **Playwright:** register → approve (platform) → setup hub → starter defaults → import 5 → readiness green → punch → day calculated.

---

<a id="part-4"></a>

## Part 4: Settings information architecture

### 1. Current structure

Source: `apps/web/src/components/layout/nav-items.ts`.

```
Sidebar
├─ Workspace: Dashboard, My Profile, My Calendar, My Payslips
├─ People: Employees, Onboarding
├─ Time & Attendance: Attendance, Shift Rosters, Regularizations, Overtime
├─ Leave & Payroll: Leave, Leave Balances, Payroll, Attendance Periods
└─ Administration: Automation, Settings
       Settings hub (search · guide · 5 cards)
       ├─ Company & structure
       │    1 Company: Company Profile, Legal Entities, Branches
       │    2 People structure: Departments, Designations, Grades
       ├─ Attendance
       │    1 When people work: Shifts, Work Calendars, Holiday Calendars, Weekly-Off Patterns
       │    2 Where people punch: Workplace Geofences
       │    3 Attendance rules: Attendance, Overtime, Correction Policies (+ face enrollment card)
       │    4 Who follows which rules: company-wide summary + Rules by Group, Check a Person's Rules
       │    5 Closing the month: Attendance Periods
       │    6 Attendance emails: Attendance Emails
       ├─ Leave
       │    1 Leave types and rules: Leave Types, Leave Policies, [Show 3 more: Leave Year,
       │      Combination Rules, Statutory Minimums]
       │    2 Who follows which rules
       ├─ Payroll
       │    1 Pay setup: Salary Components, Salary Structures, Statutory Rates
       └─ Access & setup
            Users, Setup
```

### 2. Assessment

| Question | Answer | Evidence / finding |
|---|---|---|
| Logically grouped? | **Mostly yes.** Module pages show sections in setup order with live status. This is better than most HRMS products. | `settings/[module]/page.tsx` |
| Related settings together? | Mostly. Weekly offs are split across three places (F-13). Statutory minimums sit after the leave policies they constrain. | F-13 |
| Too many items? | 28 screens in 5 groups is reasonable. The hub hides nothing important except Leave Year. | F-05 |
| Too broad or fragmented? | "Attendance" carries 6 sections and 11 screens, which is heavy. "Access & setup" mixes two unrelated things. | F-25 |
| Hard-to-find settings? | Leave Year (hidden). Shift assignment (only on each employee or in Rosters). The company code. Field-level settings, because search can't find "grace" (F-21). | F-21 |
| Duplicated paths? | Rules by Group ≡ Check a Person's Rules (one page, two cards). Attendance Periods in both the sidebar and Settings. "Who follows which rules" repeated in Attendance and Leave. | F-25 |
| Labels HR understands? | Mostly. "Correction Policies" is good. "Legal Entities" versus "Company" is muddled (F-20). "Regularizations" in the sidebar versus "Correction" in Settings is inconsistent. | F-20 |
| Hierarchy too deep? | Three levels (hub → module → screen → detail tab). Acceptable with search; a sidebar sub-nav inside Settings would help. | n/a |
| Relationships understood? | The module page "steps" and the company-follows summary help. Nothing shows that *people* need placement before any of this applies. | F-01 |
| Permission-aware? | Web: no (F-12). Mobile: yes. | F-12 |

### 3. Recommended structure

Keep the module-page model. It works. Re-cut the groups around the questions an HR admin asks, and add a setup and health entry point.

```
Settings
├─ ★ Setup & health                  (new; replaces Access & setup › Setup, the welcome dialog,
│                                      the dashboard banner logic)
├─ Organisation
│    Company profile · Legal entities · Branches · Departments · Job titles (Designations) · Grades
├─ Working time
│    Holiday calendars · Work calendars (incl. weekly offs) · Shifts · Punch locations (Geofences)
├─ Attendance rules
│    Attendance policies · Correction policies · Overtime policies · Attendance emails
├─ Leave
│    Leave year · Leave types · Statutory minimums · Leave policies · Combination rules
├─ Payroll
│    Statutory rates · Salary components · Salary structures
├─ Who follows what               (one shared entry, not repeated per module)
│    Rules by group  [tabs: Set for a group · Check a person · All assignments · Coverage gaps]
└─ Team access
     Users & roles
```

Attendance Periods leaves Settings. It is a monthly operation, not a configuration, and it already sits in the sidebar under Leave & Payroll.

#### What belongs where, and why

| Category | Contents | Why | Moves from |
|---|---|---|---|
| **Setup & health** | Readiness by module, people gaps, unverified statutory rates, open months, starter defaults | A single answer to "what is left / what is wrong" (F-06, F-07, F-17) | Access & setup › Setup; dashboard banner; welcome dialog |
| **Organisation** | Company profile through grades | Who the employer is and how people are organised. All are placement prerequisites (F-01). | Company & structure (renamed). "Designations" shown as "Job titles (designations)". |
| **Working time** | Calendars, shifts, punch locations | *When and where* work happens. Splitting it from rules shortens the Attendance page from 11 items to 4. | Attendance › When people work, Where people punch |
| **Attendance rules** | Three policy kinds, digests | *How a day is judged and corrected*. Same policy framework for all three. | Attendance › Attendance rules, Attendance emails |
| **Leave** | Reordered: Leave year → Types → Statutory minimums → Policies → Combination rules | Follows the enforced dependency order (minimums block publish). Leave year is no longer hidden. | Leave (Show more removed for Leave Year and Statutory minimums) |
| **Payroll** | Reordered: Statutory rates first | Rates must be verified before any run (F-17) | Payroll |
| **Who follows what** | The existing Rules by Group page, plus a Coverage gaps tab | One place to answer "which rules apply to whom" across all kinds | Merged from two cards repeated in Attendance and Leave (F-25) |
| **Team access** | Users and roles, with role descriptions (F-30) | Separate from setup | Access & setup › Users |

#### Consolidate

| Consolidate | Reason |
|---|---|
| Weekly-Off Patterns into Work Calendars, as a tab "Weekly offs" with "Use a different weekly off for a group" | Three-place problem (F-13). Patterns rarely exist without a calendar. |
| Rules by Group + Check a Person's Rules | Already one page |
| Welcome dialog + dashboard banner + Settings banner + `/app/setup` | One readiness source (F-06) |
| Company profile "Working days" | Remove, or use only to prefill the calendar setup (F-13) |

#### Keep separate

| Keep separate | Reason |
|---|---|
| Attendance, Overtime and Correction policies | Different owners, approvers and assignment patterns. They already share one framework. |
| Holiday calendars | Reused across work calendars; often per state |
| Shifts and Rosters | Shifts are configuration; rosters are day-to-day planning and stay in the sidebar |
| Statutory rates | Need a compliance verifier, separately from structures |
| Geofences | Only needed with the location check; keep them findable from the attendance policy's location-check section |

### 4. Navigation details

- **Inside Settings:** a left sub-nav on desktop listing the eight categories with completion dots. It replaces the "back to Settings" round trip.
- **Breadcrumbs:** Settings › Attendance rules › Attendance policies › "Factory policy".
- **Permission-aware:** categories with nothing the user may open are hidden; read-only screens show a "View only" badge (F-12).
- **Search:** indexes screen names *and* field names and keywords from `content.json`, and jumps to the section (F-21).
- **Single canonical labels:**
  - "Corrections" everywhere (sidebar "Regularizations" renamed).
  - "Legal entity" everywhere, with "employing company" as explanation (F-20).
  - "Job titles (designations)".

### 5. Verification

- Card-sort or tree test with 5 HR users: find "grace period", "night shift timings", "where holidays are set", "which rules apply to Priya". Target ≥4 of 5 correct first clicks per task.
- A snapshot test of `SETTINGS_MODULES` per role (Company admin, HR admin, branch manager) asserts only openable items appear.

---

<a id="part-5"></a>

## Part 5: Configuration dependency audit

Every dependency below was traced in code (schemas, services, resolvers). Similar names alone were never taken as proof of a relationship. Finding IDs refer to the register in [Part 12: Settings remediation roadmap and findings register](#part-12).

### 1. The rule that governs everything: fail closed

The system never guesses a default rule. When something is missing, the dependent operation stops or marks the day as an error. Nothing falls back to "something sensible".

| What is missing for an employee on a date | What happens | Where | Does the admin find out? |
|---|---|---|---|
| Work calendar (no `WORK_CALENDAR` assignment at any scope) | Day becomes `CONFIG_ERROR` ("no_calendar_resolved") | `apps/api/src/hrms/modules/attendance/calculation.py:1978` | Only as an "incomplete" exception day (F-08) |
| Published attendance policy | Day becomes `CONFIG_ERROR` ("no_policy_resolved") | `calculation.py:1982` | Same (F-08) |
| Shift (no assignment shift, no roster) | The attendance policy's "When no shift can be worked out and no punches exist" decides: Incomplete or Absent | `attendance/schemas.py:95` (`missing_shift_behaviour`) | No (F-10) |
| Correction policy | The employee's correction request is refused, `REGULARIZATION_POLICY_NOT_RESOLVED` | `attendance/exceptions.py:275` | Only when someone tries |
| Overtime policy | No overtime treatment (the policy is an optional input to the engine) | `calculation.py:286` (`ot_policy: ... = None`) | No. The inference is from the optional input; the exact output was not traced |
| Leave policy for that leave type | The leave application is refused, `LEAVE_APPLICATION_POLICY_NOT_RESOLVED` | `leave/exceptions.py:198` | Only when an employee applies (F-09) |
| Employment (legal entity, joining date) | The day is `NOT_EMPLOYED`; the person cannot be placed | `employee/schemas.py:346` | No (F-02) |
| First assignment (branch, department, designation) | Refused: `AssignmentFieldsRequiredError` | `employee/service.py:2154-2161` | Yes, at save, as a field error |
| CLOSED attendance period for the legal entity and month | The pay run cannot lock inputs: `PAY_RUN_ATTENDANCE_NOT_CLOSED` | `payroll/exceptions.py:172` | At pay-run time (F-17) |
| Verified statutory rate | The pay run is blocked with "has not been verified by compliance" | `payroll/statutory.py:131-134` | At pay-run time (F-17) |
| A second approver | The user who computed a run cannot approve it (maker-checker) | `payroll/exceptions.py` `PayRunMakerCheckerError` | At approval time (F-17) |

The fail-closed design is correct and should stay. The problem is that **setup does not lead the admin to cover every employee before these failures start**, and when they happen they are reported as ordinary attendance exceptions.

### 2. How a rule reaches an employee

Policies of every kind are attached to a **scope** with an effective-dated `PolicyAssignment`. For an employee and a date, the resolver walks these scopes from most specific to least specific and takes the first match (`organisation/calendar_resolution.py:50`):

`EMPLOYEE → SHIFT → DESIGNATION → GRADE → DEPARTMENT → BRANCH → LEGAL_ENTITY → COMPANY`

How the assignment rules work:

- **Kinds:** `WORK_CALENDAR`, `WEEKLY_OFF`, `ATTENDANCE_POLICY`, `OVERTIME_POLICY`, `REGULARIZATION_POLICY`, `LEAVE_POLICY`.
- **Leave is per leave type.** Each leave type has its own assignment (`leave_type_id`).
- **One open assignment per scope and kind.** Adding one at the same scope closes the previous one. An overlap is refused (`PolicyAssignmentOverlapError`).
- **Only usable policies can be assigned.** The policy must be **published** and **active** (`PolicyNotPublishedError`, `InvalidPolicyReferenceError`).
- **Calendar kinds** (`WORK_CALENDAR`, `WEEKLY_OFF`) go through the impact preview and are refused in batch saves (`policy_coverage.py`).
- **A `WEEKLY_OFF` assignment overrides** the work calendar's own weekly-off pattern for its scope (`calendar_resolution.py:636-660`).

### 3. Dependency diagram

Solid arrows mean "must exist first" (enforced). Dashed arrows mean "used by at runtime" (resolved per employee and date).

```mermaid
flowchart TD
  CP["Company profile<br/>timezone, currency"]
  LE["Legal entity"]
  BR["Branch<br/>(timezone, location)"]
  DEP["Department"]
  DES["Designation"]
  GR["Grade (optional)"]
  GEO["Workplace geofence"]
  HC["Holiday calendar"]
  WOP["Weekly-off pattern"]
  WC["Work calendar"]
  SH["Shift (published version)"]
  ROS["Roster entries"]
  AP["Attendance policy (published)"]
  OP["Overtime policy (published)"]
  RP["Correction policy (published)"]
  LY["Leave year"]
  LT["Leave type"]
  SLM["Statutory leave minimum"]
  LP["Leave policy per type (published)"]
  PA["Policy assignments<br/>(scope + effective date)"]
  EMP["Employee identity"]
  EMPL["Employment<br/>(legal entity, joining date)"]
  ASG["Assignment<br/>(branch, dept, designation,<br/>grade, shift, manager)"]
  ATT["Daily attendance"]
  LV["Leave applications and balances"]
  OT["Overtime"]
  REG["Corrections"]
  PER["Attendance period CLOSED"]
  SC["Salary components (seeded)"]
  SS["Salary structures (seeded)"]
  STR["Statutory rates (verified)"]
  SAL["Employee salary"]
  PR["Pay run"]

  LE --> BR
  BR -.optional parent.-> DEP
  DEP -.optional.-> DES
  GR -.optional.-> DES
  BR --> GEO
  HC --> WC
  WOP --> WC
  WC --> PA
  WOP --> PA
  AP --> PA
  OP --> PA
  RP --> PA
  LT --> LP
  SLM -.blocks publish below floor.-> LP
  LP --> PA
  EMP --> EMPL
  LE --> EMPL
  EMPL --> ASG
  BR --> ASG
  DEP --> ASG
  DES --> ASG
  SH -.optional.-> ASG
  SH --> ROS
  ASG --> ROS
  PA -.resolved per date.-> ATT
  ASG -.resolved per date.-> ATT
  ROS -.overrides shift.-> ATT
  CP -.timezone.-> ATT
  BR -.timezone.-> ATT
  GEO -.if location check on.-> ATT
  ATT --> OT
  ATT --> REG
  PA -.-> LV
  LY -.-> LV
  ATT --> PER
  PER --> PR
  SC --> SS
  SS --> SAL
  ASG --> SAL
  STR --> PR
  SAL --> PR
  LE --> PR
```

### 4. Dependency matrix

| Configuration | Prerequisites (enforced) | Used by | Needed for operation? | Validation today | Known risks |
|---|---|---|---|---|---|
| Company profile | None (created at registration) | Timezone for all days; currency for payroll | Yes (timezone) | Timezone is blocked once attendance exists | No warning before the lock (F-11). Working days are unused (F-13). |
| Legal entity | None | Branch, Employment, Pay run | **Yes** (cannot place staff without it) | Name required | Not in the checklist (F-01). Duplicates possible (F-15). Labelled "Company" (F-20). |
| Branch | Legal entity | Assignment, geofence, timezone, scopes | **Yes** (first assignment) | Deactivation is blocked while it has active employees | Marked optional in the checklist (F-01). Orphaned scope assignments (R-02). |
| Department | None (optional branch and parent; depth ≤5) | Assignment, scope, approval via department head | **Yes** (first assignment) | Deactivation guard | Not in the checklist (F-01). Duplicates (F-15). |
| Designation | None (optional department and grade) | Assignment, scope | **Yes** (first assignment) | Deactivation guard | Not in the checklist (F-01). Duplicates (F-15). |
| Grade | None | Assignment (optional), scope | No | Unique code; deactivation guard | None found |
| Holiday calendar | None | Work calendar (linked) | No (a calendar can exist without holidays) | Duplicate holiday dates refused; impact preview on change | None found |
| Weekly-off pattern | None | Work calendar default; `WEEKLY_OFF` assignment | Effectively yes (through the calendar) | Impact preview; refused while in use as a default | Three places define weekly offs (F-13) |
| Work calendar | Weekly-off pattern; holiday calendars optional | Every attendance day; leave day counting | **Yes** | Guided setup; impact preview; digest-checked confirm | None found; this is the best-protected area |
| Shift | None | Assignment, roster, `SHIFT` scope | Effectively yes (without one, days follow `missing_shift_behaviour`) | Unique name; overlap and time checks; deactivation guard | Checklist passes with nobody on a shift (F-10). Future rosters (R-01). |
| Roster | Shift, employee | Overrides the shift by date | No | Bulk create exists (`/rosters/bulk`) | Not inspected in depth |
| Geofence | Branch with a location | Location check in the attendance policy | Only if location check is on | Branch deactivation checks workplace authorisations | Not inspected in depth |
| Attendance policy | None to create; published to assign | Every attendance day | **Yes** | Draft→publish; effective dates; must be published to assign | Back-dated publish recalculates without saying so (F-04). No impact preview (F-14). |
| Overtime policy | Same | Overtime | No (optional) | Same | Same as above |
| Correction policy | Same | Correction requests | No, but without it corrections are refused | Same | Optional in the checklist, while missing it blocks a common employee action |
| Leave year | None (defaults to Calendar if never set) | Balances, accrual, carry-forward | Yes (implicitly) | Concurrency check only | Changeable any time (F-05, R-03). Hidden as advanced. |
| Leave type | None | Leave policy, assignments | Yes for leave | Unique code | No "no policy yet" status (F-09) |
| Statutory leave minimum | Leave type category | **Blocks leave-policy publish below the floor** (`leave/service.py:1068`) | No | Enforced at publish | Should be set *before* leave policies; listed after them and hidden |
| Leave policy | Leave type (fixed at creation) | Applications, balances | Yes, one per leave type | Draft→publish; per-type assignment | Checklist counts one type as all (F-09) |
| Combination rules | Leave types | Leave applications | No | Unique rule | None found |
| Policy assignment | Published, active policy; valid scope | All resolution | Yes | No overlap at a scope; version check | No company-wide "who is not covered" view (F-07) |
| Employee | None | Everything | Yes | Seat limit | Identity-only employees count as "set up" (F-02) |
| Employment | Employee, legal entity | Attendance population, payroll | Yes | Date sanity | Empty select when no legal entity exists (F-16) |
| Assignment | Employment; branch, department, designation on the first row | Every scope resolution | Yes | Required fields; manager-change impact | HR admin cannot load the options (F-03) |
| Users and roles | None | Approvals, maker-checker | Yes for payroll approval | Fixed roles; branch restriction for HR/branch manager | A single-admin company cannot approve payroll (F-17) |
| Salary components and structures | Seeded on first use | Employee salary | Payroll only | System components locked | None found |
| Statutory rates | Seeded, **unverified** | Pay run | Payroll only | Verification needed; self-verification refused | Not tracked in setup (F-17) |
| Attendance period | Attendance exists | Pay run | Payroll only | Lock and unlock permissions | Not tracked in setup (F-17) |

### 5. Readiness, defined from the code

This is what "ready" actually means. It is the basis for the readiness model in [Part 11: Recommended settings experience](#part-11) §3.

| Readiness | Condition (all must hold) |
|---|---|
| **Organisation ready** | Timezone and currency confirmed; ≥1 active legal entity; ≥1 active branch; ≥1 active department; ≥1 active designation |
| **People ready** (per employee) | Active employee with a current employment **and** a current assignment |
| **Attendance ready** (per employee and date) | Calendar resolves; a published attendance policy resolves; a shift resolves (assignment or roster), **or** the admin accepts the policy's missing-shift behaviour; if the location check is on, the branch has a location or geofence |
| **Corrections ready** | A published correction policy resolves (otherwise requests are refused) |
| **Overtime ready** (optional) | A published overtime policy resolves, and approvers can be resolved (reporting manager, department head or HR, depending on "Who approves") |
| **Leave ready** (per leave type) | Leave year confirmed; the type is active; a published policy for that type resolves for the employee; statutory minimum set if the type has a statutory category |
| **Payroll ready** (per legal entity and month) | Legal entity statutory codes present; statutory rates verified; salary assigned to each active employee; the month's attendance period CLOSED; at least two users can run and approve (maker-checker) |

### 6. Correct setup order (derived)

The hard dependencies only force this order:

```
legal entity → branch → (department, designation) → employment + assignment
weekly-off pattern (+ holiday calendars) → work calendar → assignment
leave type → statutory minimum (if any) → leave policy → assignment
any policy: draft → publish → assign
```

Everything else is ordering by *consequence*. Calendars and policies are not required to *create* employees. However, every day an employee spends employed without a calendar or attendance policy is a `CONFIG_ERROR` day. Those days are recalculated when the calendar is assigned (the calendar service queues recalculation, AC-02), but they show as exceptions in the meantime. So set the rules before adding people, or add people with a joining date that is not in the past.

The recommended order is in [Part 3: Initial company setup: user journey](#part-3) §4.

### 7. Configurations that save successfully but break things elsewhere

| Saved successfully | Breaks or misleads later | Finding |
|---|---|---|
| An employee with identity only | Checklist says people are added; no attendance is calculated | F-02 |
| A shift that nobody is assigned | Checklist done; days follow the missing-shift rule | F-10 |
| One of several leave types covered | Checklist done; other types refuse applications | F-09 |
| An attendance policy published with a past date | Unlocked past days recalculated | F-04 |
| A change to the leave year | Unknown effect on balances | F-05, R-03 |
| Company working days changed | Nothing changes, though the guide says they set the default week | F-13 |
| A duplicate department or designation | Split reporting, ambiguous scopes, import name lookups may pick either | F-15 |
| A shift deactivated while future rosters use it | Possibly a roster pointing at an inactive shift | R-01 |
| A policy published but assigned only to a branch | Everyone else is uncovered; the checklist link offers to create another policy | F-18 |

### 8. Changes after use: what is protected

| Change | Protected? | How |
|---|---|---|
| Edit a published policy or shift version | Yes | Immutable; publish a new version with a later date |
| Calendar, holiday or weekly-off change | Yes, strongly | Impact preview, digest-checked confirm, locked-period acknowledgement, recalculation of unlocked days |
| Deactivate a branch, department, designation, grade or shift | Yes, for active employees | `MasterDataInUseError`. Rosters and scope assignments are not checked (R-01, R-02). |
| Deactivate a branch with workplace authorisations | Yes | `_assert_no_workplace_authorizations` |
| Timezone change | Yes (blocked) | Blocked once attendance is computed; no warning beforehand (F-11) |
| Leave-year change | **No** | F-05 |
| Re-assign a policy at a scope | Partly | Closes and replaces; publish dialog says "Replaces X from this date"; no count of people (F-14) |
| Locked attendance months | Yes | Recalculation skips locked days |
| Audit trail | Yes | Every create, update, publish, deactivate and assignment records an audit event (`AuditService.record` calls throughout the services inspected) |

### 9. Misconfiguration cases from the brief (§9)

Validated means the server refuses the bad input. Warned means the UI tells the admin before they commit. Every create, update, publish, deactivate and assignment in the inspected services writes an audit event, so "Audited" is yes throughout. There is no screen to browse those events (see [Part 11: Recommended settings experience](#part-11) §6).

| Case | Validated? | Warned? | Downstream effect | Reversible? | Finding |
|---|---|---|---|---|---|
| Overlapping or invalid shift times | Yes. Breaks and duty blocks must sit inside the shift and not overlap, with midnight wrap handled (`_interval_overlaps`). Version dates cannot overlap (`ShiftVersionOverlapError`). Two *different* shifts may share hours, which is legitimate because a person has one shift per day. | Field errors | n/a | Publish a new version | n/a |
| Assigning incompatible policies | Partly. A policy must be published and active; a leave policy's type must match the assignment; there is one open assignment per scope. "Incompatible" combinations across kinds (for example an overtime policy expecting a night window with a shift lacking the night flag) are not cross-checked. | The publish dialog says Replaces or Overrides | Applies from the effective date | A new assignment closes the old one | F-14 |
| Publishing an incomplete roster | **Not inspected** | n/a | n/a | n/a | n/a |
| Deactivating configuration still in use | Masters (branch, department, designation, grade, shift): blocked while active employees use them. Policies: allowed, and current followers keep it. Future rosters and scope assignments are not checked. | Masters: only after the attempt (a clear message). Policies: vague dialog. | Policies continue silently | Reactivate | F-23, R-01, R-02 |
| Changing an effective date unexpectedly | Published versions are immutable; a new version must start after the current one | "This starts in the past" only | Back-dated publish recalculates unlocked days | Only by publishing again | F-04 |
| Duplicate departments or designations | **No** (also branches and legal entities). Shifts and grade codes are unique. | No | Ambiguous scopes and import matches | Deactivate the duplicate | F-15 |
| Removing a holiday already used | Yes, through the impact preview, with a digest-checked confirm and locked-period acknowledgement | Yes (people, days, approved leave) | Unlocked days recalculated; dated changes adjust approved leave | Re-add the holiday (recalculated again) | n/a (keep) |
| Changing weekly offs after leave is approved | Yes, through the impact preview. Approved leave is reported; non-dated changes need HR reconciliation. | Yes | As above | Change back | n/a (keep) |
| Changing attendance rules after calculation | Allowed through a new version | Only for past dates, and the wording is wrong | Unlocked days from the start date recalculated; locked months untouched | Publish another version | F-04, F-14 |
| Payroll settings with missing dependencies | Blocked at pay run (period not closed, unverified rates, errors, maker-checker) | Only at pay run | None until a run | n/a | F-17 |
| Changing the leave year | **No** | No | Unknown | Change back (effect unknown) | F-05, R-03 |
| Changing the timezone after attendance exists | Blocked | Only after the attempt | n/a | n/a | F-11 |

---

<a id="part-6"></a>

## Part 6: Settings pages: screen-by-screen UX review

**Method.** Source inspection of each `page.tsx` and its components. **No screen was rendered** (see [Part 13: Audit evidence](#part-13)), so layout, spacing, contrast and responsive behaviour are inferred from markup, not seen. Findings use register IDs. New observations that are too small for the register are listed inline as "notes".

### 1. Patterns shared by every settings screen (good)

These patterns make Settings feel like one product rather than a set of separate pages. Keep them.

- **Shared shells.** `PageHeader` (title, description, back link), `LoadingState`, `ErrorState` (with a 403-specific message), `EmptyState`/`TableEmpty`, and `FormField` (label, description, required marker, accessible error).
- **Create, then open.** Create happens in a dialog; detail and edit happen on `/[id]`; deactivate and reactivate use a confirmation dialog on the detail page. This holds for every master (legal entities, branches, departments, designations, grades, calendars).
- **Optimistic concurrency.** Stale edits are caught with an `If-Match` version check, and the user gets a reload path.
- **One framework for all four policy kinds.** Attendance, overtime, correction and leave policies all share it (`components/policy/*`):
  - templates
  - draft and publish
  - the "Rules / Who follows this / History" tabs
  - a publish dialog that includes assignment
- **Two shared error helpers.** `describeLifecycleError` turns in-use refusals into plain language: "This department can't be deactivated: 3 active employees are still assigned to it. Reassign them first, then try again."

### 2. Inconsistencies across screens

| Pattern | Where it differs | Effect | Finding |
|---|---|---|---|
| Unsaved-changes guard | Only the shift detail page has one. The company profile (a 25-field form), the policy rule editors and the salary structure editor do not. | Lost edits on navigation | Note (new P3) |
| List tools | No search or status filter on any master list | Long lists will get hard to use | F-22 |
| Inactive records | Shown mixed into the same list, with a badge | Clutter, and inactive rows are easy to pick by mistake | F-22 |
| Header descriptions | Some are plain ("Offices and locations"); some are technical ("Composes holiday calendars, a weekly-off pattern, and dated exceptions into what kind of day…"); three cite internal spec sections | Uneven tone | F-19, terminology doc |
| Deactivate wording | "No longer available for new activity" (shift); "Existing assignments are unaffected" (policy); the legal entity dialog says "Deactivate company?" | Unclear consequence | F-23, F-20 |
| What-happens-next previews | Calendars have a full impact preview. Policies, the leave year, the timezone and masters have none. | Inconsistent safety | F-14, F-05, F-11 |
| Delete versus deactivate | Shifts have a guarded hard delete. Masters' DELETE means deactivate. Calendars and patterns delete. | Users can't predict permanence | Note: label the button "Deactivate" wherever DELETE means deactivate |

### 3. Screen by screen

The verdict column uses: **Keep** (no change), **Copy** (wording and help), **Form** (better form), **Restructure** (information restructuring), **Redesign** (layout redesign), **Merge** (consolidate).

| Screen | What works | Problems | Verdict |
|---|---|---|---|
| **Settings hub** | Search, module cards with progress, guide link, and checklist banner | Not permission-filtered (F-12). Search is shallow (F-21). The banner uses the checklist that undercounts (F-01, F-02). | Restructure (IA doc) |
| **Module page** (`/settings/[module]`) | Numbered sections in setup order; live status per item ("2 policies · 1 not assigned"); company-follows summary | Attendance carries 11 screens in 6 sections. Leave Year is hidden behind "Show more". | Restructure |
| **Setup** `/app/setup` | One list, required and optional separated, live from data | Wrong items and counting (F-01, F-02, F-09, F-10, F-18). Buried under "Access & setup". | Redesign (Setup & health) |
| **Company Profile** | Concurrency handling; field errors now mapped | One long form with a single Save and no unsaved guard. Timezone and currency lock without warning (F-11). Working days are unused (F-13). | Form: split into sections with save-per-section; show lock states |
| **Legal Entities** | Clear statutory fields; deactivate is guarded | Called "Company" in the dialog, loading and empty states (F-20). No duplicate warning (F-15). | Copy |
| **Branches** | Quick "Set up your company" when no legal entity exists (a good dependency pattern); location and radius | "under your companies" (F-20). It doesn't say that the timezone locks (F-11) or that location matters only with the location check. | Copy |
| **Departments** | Optional branch and parent, depth limit, head | The description "Company → Branch → Department" suggests a branch is required (it is optional). No duplicate warning (F-15). Head must be an existing employee, which is circular during setup. | Copy, plus help text: "You can set the head later" |
| **Designations** | Simple | "Designation" is jargon for some users (terminology doc). Duplicates (F-15). | Copy |
| **Grades** | Band, notice, probation, approval limit | Probation days here, and probation in leave policies; the relationship is not explained | Copy |
| **Shifts** list and add | Templates; validation; name uniqueness; "Lateness and grace are set in the attendance policy" | No way to see or assign who works the shift from here. Assignment happens per employee or by roster (F-10, F-07). | Restructure: add a "People on this shift" tab with bulk assign |
| **Shift detail** | Edit and publish in one go; versions tab; unsaved guard; guarded delete with blocker list | Deactivate wording (F-23); future rosters (R-01) | Copy |
| **Work Calendars** + guided setup | The best screen: suggestion → preview → confirm; impact preview on every change; exceptions | List description is technical. Weekly-offs model split (F-13). | Keep (copy tweak) |
| **Holiday Calendars** | Year view; impact on change | None found | Keep |
| **Weekly-Off Patterns** | Rich patterns (nth week, half day) with impact | Relationship to the calendar's own pattern unclear (F-13) | Merge into Work Calendars |
| **Workplace Geofences** | Filters | Disconnected from the policy's "Location check" toggle that makes them matter | Copy: cross-link both ways |
| **Attendance / Overtime / Correction Policies** | Templates; HR-friendly labels; Advanced section; publish includes assignment; History; followers tab | Back-dated publish wording (F-04). No impact preview (F-14). "(note only)" and minute units (F-26). No version diff (F-29). No unsaved guard. | Form, Copy |
| **Attendance Periods** | Clear lock model | Duplicated in the sidebar and Settings (F-25); it is an operation, not a setting | Move out of Settings |
| **Attendance Emails** | Simple toggles | Web only (F-27) | Keep |
| **Leave Types** | Code uniqueness; statutory category | Spec reference in help (F-19). The list doesn't show which types have no policy (F-09). | Copy, plus a "Rules: none yet" status per type |
| **Leave Policies** | Same strong framework; leave type fixed at creation, and said so | The statutory floor blocks publish, but the floor's screen is hidden and listed after this one | Restructure (order) |
| **Leave Year** | Plain choices with labels | Hidden; unguarded (F-05); numeric month (F-24); spec reference (F-19) | Form, Copy |
| **Combination Rules** | Plain | None found | Keep |
| **Statutory Minimums** | "No figures are pre-filled" is honest | Spec reference (F-19); order | Copy |
| **Salary Components / Structures** | Seeded defaults; system components locked; versions | "Component bundles per grade" (card text) suggests structures are per grade; this was not verified | Copy (verify) |
| **Statutory Rates** | Verification with a second person | Unverified state not surfaced in setup (F-17) | Restructure (into Setup & health) |
| **Users** | Invite with role; branch restriction for HR and branch-manager roles | No description of what each role can do (F-30). Doesn't warn that HR admins can't place people (F-03). | Copy |
| **Rules by Group** | Coverage per scope with inherited value and source; batch save; Check a person; history | Check a person omits the shift (F-07). No company-wide gap view (F-07). Two cards lead to it (F-25). | Restructure (add Coverage gaps tab) |
| **Employee: Add + Employment + Assignment** (where settings take effect) | Effective-dated; manager-change impact | Three disconnected steps; empty dropdowns with no route out (F-16); HR admins see empty lists (F-03) | Redesign |

### 4. Forms that are unnecessarily complicated

1. **Company Profile:** 25 fields, one Save, mixed concerns (identity, locale, branding, working days). Split into sections, each with its own save; remove or repurpose working days (F-13).
2. **Adding a person:** three separate saves on two screens (F-16).
3. **Attendance policy:** the form itself is well organised (common first, Advanced collapsed). The complexity is inherent, so do not simplify the rules. Add a plain-language summary at the top ("Late after 10 min; 3 late days = half day; missing punch → Incomplete") and show it again in the publish dialog. `attendance-policy-summary.tsx` already exists and could feed this.
4. **Leave policy:** many interacting toggles (probation, accrual, carry-forward, encashment, negative balance, sandwich). Add a worked example: "An employee joining on 15 June gets N days by 31 December."

### 5. Empty, loading, error and success states

| State | Today | Recommendation |
|---|---|---|
| Empty list | Consistent, with a sentence and an Add button | Add *why it matters* and *what comes next*. For example, Departments empty: "You need at least one department to place employees. Next: job titles." |
| Empty dropdown | Silent: "Select a company" with no options (F-16, F-03) | "No branches yet. Add a branch" (link), or "You can't see branches. Ask a company admin." |
| Loading | A text spinner | Fine for settings; skeletons are optional |
| 403 on a list | "You do not have permission to view departments." | Fine, but avoidable with F-12 |
| Success | Toasts: "Draft saved. It isn't live until you publish it." (good) | Extend the same pattern: after publishing, "Live from 1 Jan for the whole company (48 people)" |
| Configuration error at runtime | Shown as an incomplete day | F-08 |

### 6. Verification approach

Once a browser session is available, walk each screen at 1440 px and 375 px. Check:

- that header, actions and tabs don't overflow on the module pages
- keyboard order in the publish dialog
- contrast of muted status text ("None yet")
- that long names truncate with a tooltip in item cards

---

<a id="part-7"></a>

## Part 7: Policy configuration audit

**Scope.** This covers attendance, overtime, correction (regularization) and leave policies, plus the calendar kinds (`WORK_CALENDAR`, `WEEKLY_OFF`) wherever they share the assignment machinery. No business rule is proposed for change here. Each recommendation is about explaining the existing rules better.

### 1. The model as implemented

```mermaid
stateDiagram-v2
  [*] --> Draft: New from template or edit live rules
  Draft --> Draft: Save draft
  Draft --> [*]: Discard draft
  Draft --> Published: Publish with "Rules start on" date
  Published --> Superseded: Later version published (effective_to = day before)
  state Policy {
    Active --> Inactive: Deactivate (no new assignments, existing continue)
    Inactive --> Active: Reactivate
  }
```

- **Versions.** A policy holds versions. Only one draft can exist at a time (`PolicyDraftAlreadyExistsError`). Published versions are immutable. A new version must start after the current one (`PolicyPublishIncompleteError` when `effective_from <= current.effective_from`).
- **Assignments.** These are separate from versions: a scope plus an effective date ([Part 5: Configuration dependency audit](#part-5) §2). Only published, active policies can be assigned. Assigning at a scope that already has a policy closes the old assignment.
- **Leave policies** are fixed to one leave type for their lifetime. Each leave type has its own assignments.
- **Recalculation.** Publishing an attendance or overtime version queues recalculation for unlocked days from its start date, for everyone the policy is assigned to (`attendance/recalc.py:254`).
- **Audit.** Every create, update, version save, discard, publish and assignment change writes an audit event.

### 2. What the screens make clear, and what they don't

| Question an HR admin has | Answered? | Where / gap |
|---|---|---|
| What does this policy control? | **Mostly yes** | Labels such as "Late arrival grace (minutes)" with descriptions; the Advanced section is collapsed. A plain-language summary component exists (`*-policy-summary.tsx`) but is shown in lists and history, not at the top of the editor. |
| Who does it apply to? | **Partly** | The "Who follows this" tab lists scopes. It doesn't give a *people count*, and doesn't show people who inherit it from a wider scope (F-14). |
| When does it take effect? | Yes | "Rules start on" date; "Live rules since …"; "New rules from …" for scheduled versions |
| What happens when I create a new version? | Partly | "Published rules can't be edited … publish again with a new date." Good. |
| Does a change affect historical records? | **Wrong for past dates** | The dialog says past days keep their rules. A back-dated publish recalculates unlocked days (F-04). |
| Does it affect future calculations? | Yes, implicitly | n/a |
| Does another policy take precedence? | **Partly** | The publish dialog says "Replaces X from this date" or "Overrides the inherited X". Rules by Group shows the inherited value and its source. The precedence order is only in the guide's glossary. |
| How are conflicting policies resolved? | Not explained in the UI | The fail-closed, most-specific-wins rule. There are no same-scope conflicts, because overlap is impossible. |
| Which employees are currently affected? | No | There is no people list per policy (F-14) |

### 3. Each lifecycle operation

| Operation | Today | Assessment |
|---|---|---|
| Create | Template picker (radio cards) → name → rules → "Save & publish…" or "Save as draft" | Good. Templates give sensible starting values without hiding the rules. |
| Edit | The Rules tab edits a draft. If none exists, editing the live rules starts a draft. | Good. "Draft saved. It isn't live until you publish it." is clear. |
| Duplicate / copy | **Not available.** A second variant (for example "Factory" versus "Office") starts from a template, not from an existing policy. | MISSING. Add "Make a copy" (OPP, Phase 6). |
| Versioning | Draft, published, superseded; History tab with a date range and one-line summary | History does not show *who* published or the *reason* entered (the reason is stored). No comparison (F-29). |
| Effective dates | A date picker plus a warning when the date is in the past | Needs an impact statement (F-04). The earliest allowed date is not stated. |
| Assignment at publish | "Who follows this policy?": nobody yet, company, legal entity, branch, department, designation, grade, shift, employee | Good: it removes a separate step. The "Nobody yet" default for a brand-new policy is the main reason policies end up unassigned. Recommend defaulting to "Whole company" when no company-wide policy of that kind exists. |
| Activation / deactivation | Confirmation dialog: "can no longer be assigned to anyone new. Existing assignments are unaffected." | Accurate but incomplete. Say "The N people who follow it keep following it until you give them another policy." (F-23) |
| History | Published versions with dates | Add publisher, reason and a diff (F-29). |
| Conflicts | Prevented structurally (one open assignment per scope) | Good. Explain it in the UI: "Each group can have one attendance policy at a time." |
| Resolution | Rules by Group → Check a person (policies, with the scope they came from) | Good. Add the shift (F-07). |
| Existing assignments when re-assigning | The publish dialog notes Replaces/Overrides | Add a people count (F-14). |

### 4. Usability improvements, in priority order

| # | Improvement | Example of what the user should see | Finding |
|---|---|---|---|
| 1 | Back-dated publish impact | "Starts 10 days ago. 48 people's attendance from 1 Dec will be recalculated. November is locked and will not change. ☐ I understand." | F-04 |
| 2 | People count everywhere a policy is attached | Publish dialog: "Whole company: 48 people (6 follow a branch policy instead)." Who follows this tab: "Direct: Chennai branch (20). Inherited by: nobody." | F-14 |
| 3 | Plain summary at the top of the editor and in the publish dialog | "Late after 10 min grace · every 3rd late day is a half-day · missing punch → Incomplete · no location check" | Page UX §4 |
| 4 | Default assignment to "Whole company" when nothing company-wide exists | The default choice in "Who follows this policy?" | F-18 related |
| 5 | Precedence explained where it bites | A tooltip on "Overrides the inherited …": "A rule set for a smaller group wins over a wider one: person › shift › job title › grade › department › branch › legal entity › company." | n/a |
| 6 | Version comparison | Side-by-side for changed fields only | F-29 |
| 7 | Make a copy | "Copy this policy" opens New, prefilled from the live version | n/a |
| 8 | Leave examples | "Joining 15 Jun → 7.5 days by 31 Dec (1.25/month, probation not earning)" | Page UX §4 |
| 9 | Overtime "(note only)" fields | "For your records; not used to calculate pay" | F-26 |
| 10 | Validation before publish | Already blocks incomplete rules (`validateForPublish`). Add warnings that don't block, for example "Grace is 0 minutes: everyone a minute late is marked late." | n/a |

### 5. Assignment and employee impact

#### How assignments are made

| Assignment kind | Today |
|---|---|
| Individual or by group | Policies can be set for one person, or by branch, department, designation, grade, shift, legal entity or the whole company. This happens in the publish dialog, on the policy's "Who follows this" tab, or in Rules by Group ("Set rules for a group": every kind for one scope, saved together). |
| Exceptions | Supported: an employee-scope assignment beats every group. |
| Shifts | Shifts are **not** policy assignments. Each employee gets one through their own assignment record, or day by day through rosters (with a bulk endpoint). No group-level "this department works General shift" exists, except that a shift can be a *scope* for other policies. |

#### Can HR answer these questions?

| HR question | Can they answer it today? | Recommendation |
|---|---|---|
| Which attendance policy applies to this employee? | Yes: Check a person | Keep |
| Which shift is assigned to this employee? | Only on the employee profile or a roster; not in Check a person | Add the shift and its source to Check a person (F-07) |
| Which leave policy applies? | Yes, per leave type, in Check a person | Show all active leave types, including ones with **no** policy, flagged (F-09) |
| Which overtime policy applies? | Yes | Keep |
| Why is this policy applied? | Yes: the source scope is shown | Add a sentence: "From Chennai branch, because Priya works there." |
| What happens if I change her branch or department? | **No** | In the assignment-change dialog, show before and after for each policy kind, using the same resolver (the coverage service already computes inherited values) |

Overlapping assignments at the same scope are impossible (the open assignment closes). Across scopes, most-specific-wins applies, and the publish dialog describes the effect for the chosen target.

### 6. Things to keep

- Templates instead of empty forms.
- Draft and publish with immutable history.
- Assigning in the publish dialog.
- The "Nothing was saved" failure message when a publish fails.
- "Published, but not assigned. Assign it from the Who follows this tab." when the publish succeeds but the assignment fails.
- The fail-closed resolution.

### 7. Verification

- A test fixture of a policy followed company-wide (48) plus one branch override (20): the publish dialog shows 28 directly affected and 20 unaffected.
- A back-dated publish over a locked month: the dialog lists the locked month; after publish only unlocked days have new `calculated_at`.
- A usability task: "Make the Chennai branch use a 15-minute grace from next Monday." Success without help, and nobody outside Chennai is affected.

---

<a id="part-8"></a>

## Part 8: Roles and permissions in Settings

**Sources:**

- default grants: `apps/api/src/hrms/modules/organisation/service.py` `register_company` and later backfill migrations in `apps/api/alembic/versions/`
- route guards: `require_permission(...)` on each router
- web visibility: `apps/web/src/components/layout/*`, `lib/auth/*`
- mobile visibility: `apps/mobile/lib/core/nav/nav_entries.dart`

Findings are referenced by register ID.

### 1. Who can do what (default roles)

| Settings area | Company admin | HR admin | Reporting manager | Branch manager | Employee |
|---|---|---|---|---|---|
| Company profile, setup checklist | Manage | — | — | — | — |
| Legal entities, branches, departments, designations, grades | Manage | **No read access** (F-03) | — | — | — |
| Shifts | Manage | **No read access** (F-03) | — | — | — |
| Work, holiday and weekly-off calendars; calendar assignments | Manage | Manage | — | — | — |
| Attendance, overtime and correction policies; geofences | Manage | — | — | — | — |
| Rosters | Manage | — (read only via attendance view) | Team views | Branch views | — |
| Attendance periods lock/unlock | Manage | Read | — | — | — |
| Leave types, policies, year, combination, statutory minimums | Manage | — | — | — | — |
| Leave balances adjust, act on behalf | Yes | Yes | — | — | — |
| Payroll setup, statutory rates, run processing | Yes | Yes | — | — | — |
| Pay run approval | Yes (not the same person who processed it) | — | — | — | — |
| Users and roles | Manage | — | — | — | — |
| Automation | Manage | View | — | — | — |

The split between HR admin and Company admin is deliberate and documented in code comments: HR does not change policies, shifts or org structure. This audit does **not** recommend changing it. The defects are where that split stops HR doing HR's own job (F-03, F-31).

### 2. Frontend versus backend

| Check | Result |
|---|---|
| Is every settings endpoint authorised on the server? | **Yes.** Every list, create, update and publish route inspected uses `require_permission`. There is no implication or bypass in `core/rbac/dependencies.py`. Hiding UI is never the only control. |
| Do unauthorised actions fail safely? | Yes: a 403 with `PERMISSION_DENIED` and a `security_event` log at INFO. Pages show "You do not have permission to view …". |
| Does the web hide what users can't use? | **No** for the Settings hub and cards (F-12), and **wrongly** for the sidebar of HR admins who are also employees (F-31). Add buttons appear before the 403. |
| Does mobile hide what users can't use? | Yes. Each menu entry declares the permission its list endpoint checks, and a route guard redirects. |
| Is read-only access clear? | No screen has a read-only mode. HR admins see Attendance Periods (read) through the same page as lock/unlock. Whether the lock buttons are hidden was not checked. |
| Are sensitive settings restricted? | Yes. Timezone, currency, policies and payroll approval are Company-admin only. Statutory rates need a second verifier. Pay runs are maker-checker. |
| Too broad? | No over-broad grant found in Settings. |
| Too narrow? | Yes, in two places. HR cannot read the org masters and shifts that employee and onboarding work needs (F-03). Branch managers hold approve codes that only work when they are also the reporting manager (a code comment acknowledges this; outside Settings scope). |
| Role editor | None. The catalogue is fixed (COMPANY_ADMIN, HR_ADMIN, REPORTING_MANAGER, BRANCH_MANAGER, EMPLOYEE) with optional branch restriction. Role descriptions are not shown when assigning (F-30). |
| Platform admin | A separate console (`/platform/*`). It approves new companies; until then a company is read-only. Its files were being changed by another session and were not inspected in this audit. |

### 3. Problems by role

#### Company admin

- A new company's only user. They have no employee record, so they cannot satisfy manager-stage approvals (documented in code).
- They also cannot approve a pay run they processed. A single-admin company is therefore blocked at payroll approval (F-17).

#### HR admin

| Situation | Effect | Finding |
|---|---|---|
| Has an employee record (typical) | Employee-only sidebar on web | F-31 |
| No employee record | Full admin sidebar, but Settings shows every card. Most lead to "no permission". | F-12 |
| Placing, transferring or onboarding staff one at a time | Empty branch, department, designation, legal-entity, grade and shift lists. Spreadsheet import still works, because it resolves names on the server. | F-03 |
| Can manage calendars | Sees "Rules by Group", but policy kinds they can't manage are filtered out of coverage (`_coverage_kinds_for`). This is correct. | n/a |

#### Reporting manager and branch manager

They have no Settings needs. On web they normally hold an employee record and land in employee mode, which is fine for a reporting manager. Branch managers lose their branch employee list on web for the same reason as F-31.

#### Employee

There is no Settings access, which is correct. Configuration gaps reach them as `CONFIG_ERROR` days ("HR has been told", F-08) or refused leave and correction requests.

### 4. Recommendations

1. **Lookups for people who place staff (F-03).** Endpoints for legal entities, branches, departments, designations, grades and shifts should accept any of the `ORG.*.MANAGE`, `EMPLOYEE.CREATE`/`UPDATE`/`TRANSFER` or `ONBOARDING.*` codes, returning id, name and active flag only.
2. **Admin mode by capability (F-31).** Show admin navigation when the user can open at least one admin destination. Reuse the mobile `NavEntry` permission map in web so both apps agree.
3. **Permission-aware Settings (F-12).**
   - Filter module cards, items and checklist steps by the same map.
   - Where a user can read but not edit, show "View only, managed by your company admin."
4. **Role descriptions (F-30).** In the role dialog, show one sentence per role. For example, HR admin: "Runs people, onboarding, leave balances, calendars and payroll preparation. Cannot change attendance or leave rules, shifts or company structure."
5. **Second admin prompt (F-17).** The setup hub should recommend inviting a second admin or HR person before payroll.

### 5. Verification

- A permission-matrix test that walks each default role through every settings list endpoint. Assert HR_ADMIN can read the lookup endpoints but not manage them.
- A web test per role that snapshots the sidebar and Settings hub. An HR_ADMIN with `employee_id` shows Employees, Onboarding and Settings (calendars only).
- A parity test that web and mobile menus agree for each role.

---

<a id="part-9"></a>

## Part 9: Web and mobile settings parity

**Sources:**

- web: `apps/web/src/components/layout/nav-items.ts`
- mobile: `apps/mobile/lib/core/router/app_router.dart`, `apps/mobile/lib/core/nav/nav_entries.dart`, `apps/mobile/lib/features/shell/settings_hub_screen.dart`

Source inspection only. The mobile app was not run.

### 1. Summary

Mobile is **far closer to web than expected**. Almost every settings screen has a mobile route. Org masters use the generic `ResourceListScreen` and `FormSpec` forms that mirror the API schemas. Policies and shifts have a template-based create screen (`PolicySetupScreen`). There is a work-calendar guided setup, a calendar change-impact screen, policy assignments and resolution, and a setup screen.

Mobile also does one thing **better** than web: its settings menu is filtered by the permission each screen's API checks (F-12, F-31).

### 2. Availability by screen

| Setting | Web | Mobile | Classification | Reasoning |
|---|---|---|---|---|
| Setup checklist | ✓ | ✓ (plus a "Registration" card from `setup-progress`) | **Mobile-compatible, worth supporting** | Admins check progress on the go. The extra Registration card is a fifth progress view (F-06). |
| Company profile | ✓ | ✓ | Mobile-compatible, low priority | Rare edits; a long form is awkward on a phone |
| Legal entities, branches, departments, designations, grades | ✓ | ✓ (generic forms) | **Worth supporting** | Small forms. Adding a department or branch from a phone is realistic. |
| Shifts (create with template) | ✓ | ✓ | Worth supporting | Supervisors adjust shift timings |
| Shift versions, breaks and duty blocks in depth | ✓ | Partly (create; detail through the generic resource) | Requires product decision | Split shifts and duty blocks are hard on small screens |
| Work calendar guided setup | ✓ | ✓ | Worth supporting | Already a step flow |
| Holiday calendars | ✓ | ✓ (with year view) | **Worth supporting** | Adding a holiday at short notice is a common mobile task |
| Weekly-off patterns | ✓ | ✓ | Mobile-compatible, low priority | n/a |
| Calendar change impact | ✓ | ✓ | Keep | Safety must match on both platforms |
| Geofences | ✓ | ✓ (map) | **Better on mobile** | Standing at the site to capture the location is the natural use |
| Attendance, overtime and correction policies | ✓ | ✓ (template create) | **Web-only by design (recommended)** for editing; view on mobile | Dense rule forms; mistakes affect payroll. Mobile could show the summary and followers read-only. |
| Leave types | ✓ | ✓ | Low priority | n/a |
| Leave policies | ✓ | ✓ | **Web-only by design (recommended)** for editing | Same reasoning as attendance policies |
| Leave year | ✓ | ✓ | **Not suitable for mobile** editing until F-05 is fixed | Unguarded, high-impact change |
| Combination rules, statutory minimums | ✓ | ✓ | Low priority | n/a |
| Rules by Group / Check a person | ✓ | ✓ | **Worth supporting** (Check a person especially) | "Why was Ravi marked late?" is asked away from a desk |
| Attendance periods (lock) | ✓ | ✓ | Worth supporting | Month-end lock with approvals |
| Salary components and structures | ✓ | ✓ | Web-only by design (recommended) for editing | Tabular, high-impact |
| Statutory rates (verify) | ✓ | ✓ | Requires product decision | Verification is a compliance act and may need a desk review |
| Users and roles | ✓ | ✓ | Worth supporting | Inviting someone from a phone is common |
| Attendance emails (digests) | ✓ | ✗ | Mobile-compatible, low priority | Two toggles; easy to add (F-27) |
| Settings guide | ✓ | ✗ | **Worth supporting** as in-context help | Rather than porting the long page, link each mobile screen's "?" to its guide section (F-27) |
| Module pages with progress and the company-follows summary | ✓ | ✗ (flat grouped menu) | Worth supporting in the setup and health view | The proposed Setup & health hub should be one API rendered by both apps (F-06) |
| Face enrollment policy card | ✓ | ✓ | Keep | n/a |

### 3. Small-screen concerns (from markup, not observed)

- Generic `FormSpec` forms present every schema field in one column. For legal entities (13 fields) this means long scrolling. Group statutory codes into a collapsible section.
- Policy create on mobile renders the full rule set. Mistakes are easy and the dependency on publish date and assignment is easy to miss. This supports the "view on mobile, edit on web" recommendation above.
- Tables (structure lines, policy bands) need horizontal scrolling or a card layout. This was not verified.

### 4. Recommended mobile scope

1. **Keep and polish:**
   - setup and health
   - org masters
   - holidays
   - geofences
   - Check a person
   - users
   - period lock
2. **Change to read-only plus "Edit on web":** attendance, overtime, correction and leave policy rules; salary structures; leave year.
3. **Add:** attendance-digest toggles, and a "?" help link per screen to the guide section.
4. **Shared server contract:** setup and health readiness (F-06), people gaps (F-07) and permission-filtered menus must come from the same API on both platforms, so counts and visibility always agree.

### 5. Verification

- Run the mobile app as Company admin and as HR admin. Compare its menu with the web sidebar and Settings hub for the same account; there should be no differences after F-12 and F-31.
- Device test at 360×640: create a branch, add a holiday, check a person.

---

<a id="part-10"></a>

## Part 10: Terminology and help improvements

Every "current wording" quote below is copied from source. File paths are under `apps/web/src/` unless stated otherwise. The business meaning of a term is never changed; only the words are.

### 1. Overall

Most settings language is already plain and HR-friendly. Policy field labels in particular read well, for example:

- "Late arrival grace (minutes)"
- "Late days before a half-day (per month)"
- "When a punch in or out is missing"

The problems cluster in five places:

- internal references leaking into the UI
- the overloaded word "Company"
- two names for corrections
- error and status text that names the system's state instead of the fix
- a few technical device fields

### 2. Terminology table

| Current wording | Where | Problem | Recommended wording | Reason |
|---|---|---|---|---|
| "…one setting per company (client spec §10)." | `app/app/leave-year-setting/page.tsx:101` | Internal reference (F-19) | "The 12-month period that leave is earned, carried forward and reset in. Set this before employees have leave balances." | Says why it matters and when to set it |
| "The legal compliance floor (client spec §16) — a leave policy cannot be published below…" | `app/app/statutory-leave-minimums/page.tsx:149` | Internal reference (F-19) | "The least leave the law requires for each kind of leave in your states. A leave policy that gives less can't be published. Nothing is filled in for you: enter the minimums that apply." | Plain, keeps the rule |
| "Classifies this leave type against a legal minimum (client spec §16) — leave unset for types with no statutory floor (LOP, comp-off, bereavement, ...)." | `components/leave-type/leave-type-form.tsx:98` | Internal reference; "statutory floor" | "Which legal minimum this leave counts towards, if any. Leave blank for leave the law doesn't require, such as loss of pay, comp-off or bereavement." | n/a |
| "Legal Entities" page / "Add Company" dialog / "Loading companies…" / "No companies have been configured yet." | `app/app/legal-entities/page.tsx:130,145,164,217` | "Company" means the tenant elsewhere (F-20) | Page "Legal entities". Dialog "Add legal entity". Empty state: "No legal entity yet. A legal entity is the registered company that employs your people (the name on payslips and PF/ESI filings)." | One term per concept |
| "Company" (employment field), "Select a company", "Unknown company" | `components/employee/employment-panel.tsx:111,428`; `app/app/branches/page.tsx:95` | Same | "Employer (legal entity)", "Choose the employer", "Unknown legal entity" | n/a |
| "Physical work locations under your companies." | `app/app/branches/page.tsx:199` | Same | "Offices, sites and stores where people work. Each belongs to a legal entity." | n/a |
| "Organisational units under your branches — Company → Branch → Department." | `app/app/departments/page.tsx:158` | Suggests a branch is required (it is optional) | "Teams such as Sales or Accounts. Link a department to a branch only if it exists in one place." | Accurate |
| "Designations" | nav, pages | Jargon for some HR users | "Job titles (designations)" on the menu and page title; "Designation" in forms | Familiar word first |
| "Composes holiday calendars, a weekly-off pattern, and dated exceptions into what kind of day…" | `app/app/work-calendars/page.tsx` | Technical ("composes") | "Decides which days are working days, weekly offs and holidays. Built from a weekly-off pattern and your holiday lists." | n/a |
| "Regularizations" (sidebar) and "Correction Policies" (Settings) | `nav-items.ts` | Two names for one thing | "Corrections" everywhere, with "(regularization)" once in the policy page description | Consistency |
| "Rules by Group" and "Check a Person's Rules" | `nav-items.ts` | Two cards, one page (F-25) | One entry: "Who follows what" with tabs "Set for a group", "Check a person", "Coverage gaps" | n/a |
| "Late / early mark credit (minutes, both ends together)" | `components/attendance-policy/attendance-policy-version-form.tsx` | Hard to parse | "Count a late or early mark as worked time, up to (minutes)". Keep the existing long description as help. | Leads with the effect |
| "Oldest acceptable reading (seconds)" / "Worst acceptable GPS accuracy (metres)" | same file | Device jargon | "Refuse locations older than (seconds)" / "Refuse locations less accurate than (metres)", with help "Phones report how sure they are of a location. 100 m suits most offices." | n/a |
| "Treat repeat punches as one within (seconds)" | same file | OK, but in seconds | Keep; help "Stops a double tap counting as two punches." (exists) | n/a |
| "How it is paid (note only)", "How often (note only)" | `components/overtime-policy/overtime-policy-version-form.tsx` | "note only" is unclear (F-26) | Label "How it is paid"; help "For your records. Pay is calculated in payroll, not from this field." | n/a |
| "Per day (minutes)", "Per week (minutes)", "Per month (minutes)" | same | HR thinks in hours | "Most overtime per day" with an hours-and-minutes input (for example 2:30) | n/a |
| "Start month" + "1 = January … 12 = December." | `app/app/leave-year-setting/page.tsx:142-145` | Number for a month (F-24) | Month dropdown | n/a |
| "Published rules can't be edited, and past days keep the rules they had." | `components/policy-assignment/publish-assign-dialog.tsx:148` | Untrue for back-dated publishes (F-04) | "Published rules can't be edited. To change them, publish a new version with a later start date. Days before the start date keep their old rules." For a past date, add "Days from <date> that aren't locked will be recalculated with these rules." | Accurate |
| "This starts in the past." | same, :160 | States the fact, not the effect | "This starts in the past: attendance from <date> to today will be recalculated for <N> people. Locked months (<list>) won't change." | F-04 |
| Glossary: "…so changing a policy never rewrites the past." | `lib/settings-guide/content.json` | Untrue (F-04) | "…so a change only affects days from its start date. If you choose a start date in the past, those days are recalculated unless the month is locked." | n/a |
| Guide, Working days: "the company-wide default week; Work Calendars and Weekly-Off Patterns refine it." | `content.json` | Untrue: nothing reads it (F-13) | Remove the field. Or: "Used as the starting suggestion when you set up a work calendar. Your work calendar decides the actual working days." (only if implemented) | n/a |
| "We couldn't calculate this day. HR has been told." | `apps/api/src/hrms/modules/attendance/explanation.py:365` | HR is not told (F-08) | "We couldn't work out this day because your attendance rules aren't set up yet. Your HR team can fix this in Settings." | True and actionable |
| "Needs attention" (day status for a configuration error) | `attendance/day_classification.py:168` | Hides the cause | "Setup missing" | HR fixes settings, not punches |
| "No leave policy is configured for this employee and leave type" | `apps/api/src/hrms/modules/leave/exceptions.py:202` | Admin language shown to employees | To the employee: "You can't apply for <Sick Leave> yet. Your HR team hasn't set its rules." To admins: "<Sick Leave> has no rules for <name>. Add a leave policy or assign one." | Audience-specific |
| "No regularization policy is configured for this employee and date" | `apps/api/src/hrms/modules/attendance/exceptions.py:282` | Same | "Corrections aren't set up for you yet. Ask your HR team." | n/a |
| "This shift will no longer be available for new activity. You can reactivate it later." | `app/app/shifts/[id]/page.tsx:891` | Vague (F-23) | "Nobody new can be given this shift. If anyone is still on it, you'll be asked to move them first. You can reactivate it later." | n/a |
| "This policy can no longer be assigned to anyone new. Existing assignments are unaffected." | `components/policy/policy-detail-page.tsx:640` | The consequence is unclear (F-23) | "Nobody new can be given this policy. The <N> people who follow it now keep following it until you give them a different one." | n/a |
| Checklist "Add your offices" (optional) | `apps/api/src/hrms/modules/organisation/setup_checklist.py` | It is required (F-01) | "Add your company structure: legal entity, offices, departments and job titles", marked required | n/a |
| Checklist "Set up leave" | same | Unclear what counts (F-09) | "Set rules for each leave type (2 of 4 done)" | n/a |
| Checklist "Create a shift" | same | Existence is not use (F-10) | "Create your shifts" plus a separate readiness line "Everyone has a shift" | n/a |
| "Schedule version" (Shifts table column) | `app/app/shifts/page.tsx:225` | Internal concept | "Current timings", with a "Draft changes" tag when a draft exists | n/a |
| "Version: 3" and raw enums in views (reported 2026-11-26, C6) | company profile view | Internal | Hide versions; friendly status names | n/a |

### 3. Contextual help to add, in priority order

The settings that are hardest for non-technical HR users, and what to say. Use one-line help under the field plus an optional "Learn more" link into the guide section. Do not use long pages.

1. **"Who follows this policy?"** (publish dialog): "Choose the widest group first, usually the whole company. Add smaller groups only where the rules differ. A smaller group's rules win."
2. **Rules start on:** "Usually today or the start of next month. A past date recalculates unlocked attendance."
3. **Result bands** (attendance policy): an example table, "8 h or more = Present · 4–8 h = Half day · under 4 h = Absent". The existing "480 minutes is 8 hours" hint shows the idea is already started.
4. **When no shift can be worked out:** "Applies to people with no shift and no roster on a day. Choose Incomplete if you want to review them, or Absent if everyone must have a shift."
5. **Leave year type:** one line per choice with an example date. "Anniversary: each person's year starts on their joining date (Priya joined 15 Mar, so her year runs 15 Mar to 14 Mar)."
6. **Sandwich rule** ("Count weekly offs and holidays between two leave days"): "Fri leave + Mon leave = 4 days if on, 2 days if off."
7. **Carry forward and encashment:** a worked example with numbers.
8. **Branch timezone:** "Attendance for people at this branch is worked out in this timezone. It can't be changed after attendance is recorded."
9. **Department head:** "Used to route approvals that go to the department head. You can set it after adding employees."
10. **Statutory rates "Verify":** "A second person checks these against the latest government notification. Pay runs use only verified rates."

### 4. Recommended defaults to state explicitly

When a template is chosen, show its key values next to it, so the admin knows what they get without reading the full form. For example: "Standard office: 10 min grace, half-day after 3 lates, missing punch = Incomplete."

The templates already exist (`config.templates`). Only their description text needs these values.

### 5. Verification

- A CI grep fails on `§`, "client spec", `WD-`, `LD-` or `DEC-` inside JSX string literals and `description=` props.
- Review every changed string with one HR practitioner. They should be able to explain each field back correctly.

---

<a id="part-11"></a>

## Part 11: Recommended settings experience

This is the target design, built from the findings ([Part 12: Settings remediation roadmap and findings register](#part-12)), the dependency rules ([Part 5: Configuration dependency audit](#part-5)) and the structure in [Part 4: Settings information architecture](#part-4). No business rule changes. The design adds guidance, readiness and safety around the rules that exist.

### 1. Approach: a guided dashboard, not a wizard

| Option | Fit |
|---|---|
| Step-by-step wizard | ✗ It duplicates every screen as wizard pages, makes later edits a second path, and suits only the first day. The work calendar is the one place where a short wizard already works; keep it. |
| Checklist only (today) | ✗ It tells you *what*, not *why* or *what is blocking*. Its counting is unreliable (F-01, F-02, F-09, F-10). |
| **Guided dashboard + contextual guidance** | ✓ This is the recommendation. A setup and health hub with stages, blocked-step reasons and people gaps. Every step opens the *real* screen, which shows a slim "Setup: step 3 of 6 · Back to setup" bar while setup is incomplete. |
| Optional starter defaults | ✓ An accelerator, not a replacement (F-28) |

Why this wins: the admin learns the real screens, nothing is configured twice, and after go-live the same hub becomes the health view, so there is no onboarding to repeat.

### 2. First login

The page replaces the welcome dialog, the dashboard banner and `/app/setup`. Until "Attendance ready" is reached, `/app/dashboard` shows this hub for Company admins.

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Set up Acme Pvt Ltd                                          Guide  ?    │
│ Get attendance running first. Leave and payroll can follow.              │
│                                                                          │
│  Attendance ready   ███████░░░  5 of 7 required    Leave ░░░░ 0 of 3     │
│                                                                          │
│  ┌ Want a head start? ───────────────────────────────────────────────┐   │
│  │ Create typical settings for an Indian office: General shift       │   │
│  │ (9:30–18:30), Sunday off, a standard attendance policy, and       │   │
│  │ CL/SL/EL. You review everything before it goes live.              │   │
│  │                                        [Review starter settings]  │   │
│  └───────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│ 1 Company basics                                        ✓ Done           │
│ 2 Working time                                          ✓ Done           │
│ 3 Attendance rules                                      ● 1 left         │
│     ✓ Attendance policy, whole company                                   │
│     ○ Corrections policy (recommended): without it, people can't         │
│       ask to fix a missed punch                           [Set up]       │
│     ○ Overtime (optional)                                 [Skip] [Set up]│
│ 4 Leave                                                 ○ Not started    │
│ 5 People                                                ⚠ 3 need a shift │
│     12 people added · 9 ready · 3 have no shift           [Fix 3]        │
│ 6 Team access                                           ○ Only you       │
│     Payroll approval needs a second person                [Invite]       │
│ 7 Payroll (when you're ready)                           ○ Later          │
└──────────────────────────────────────────────────────────────────────────┘
```

Rules for the hub:

- **One number per module.** Required steps only. Optional steps never lower the percentage.
- **Blocked steps say why and link to the blocker.** For example, "People: add at least one branch, department and job title first."
- **Steps can be skipped.** "Skip" records an explicit decision, such as "We don't pay overtime". The hub stops asking, and Settings shows "Not used" instead of "None yet: needed".
- **Completion is live from data.** Nothing is ticked by hand, except Skip.

### 3. Readiness model (server-defined, one source)

This is a single endpoint, for example `GET /companies/current/readiness`. It replaces:

- `setup-checklist`
- `setup-progress` for display
- the welcome dialog steps
- the "needed" tags in `item-status.ts`

Web and mobile both render it (F-06).

```mermaid
flowchart TD
  subgraph Org["Organisation ready"]
    O1[Timezone and currency confirmed]
    O2[Legal entity] --> O3[Branch]
    O4[Department]
    O5[Job title]
  end
  subgraph Time["Working time ready"]
    T1[Company-wide work calendar]
    T2[At least one published shift]
  end
  subgraph Att["Attendance ready"]
    A1[Company-wide published attendance policy]
    A2["People ready: every active employee has<br/>employment + placement + shift (or roster)"]
    A3[No one without a resolved calendar or policy]
  end
  subgraph Lv["Leave ready"]
    L1[Leave year confirmed]
    L2[Every active leave type has a published policy covering everyone]
  end
  subgraph Pay["Payroll ready (per legal entity)"]
    P1[Statutory codes on legal entity]
    P2[Statutory rates verified]
    P3[Every active employee has a salary]
    P4[Two users can process and approve]
    P5[Month's attendance period closed]
  end
  Org --> Att
  Time --> Att
  Org --> Lv
  Att --> Pay
```

| Module | Required to show "ready" | Recommended (warning, not blocking) | Optional |
|---|---|---|---|
| Organisation | Timezone and currency confirmed; ≥1 active legal entity, branch, department and job title | Statutory codes on the legal entity | Grades |
| Working time | Company-wide work calendar; ≥1 published shift | Holiday list for the current year | Geofences (required only if the location check is on) |
| Attendance | Company-wide published attendance policy; **0 people gaps** (no placement, shift, calendar or policy) | Correction policy | Overtime policy |
| Leave | Leave year confirmed; each active leave type has a published policy that resolves for every active employee | Statutory minimums for statutory leave types | Combination rules |
| Payroll | Statutory codes; verified rates; salary for each active employee; a second approver | n/a | n/a |
| Monthly (health, not setup) | n/a | Last month's attendance period closed; no `CONFIG_ERROR` days in open months | n/a |

**How each module's number is calculated.** Required items done ÷ required items. The people-gap check counts as one item that is either done or not, with its count shown. "Skip" applies only to optional and recommended items.

**Performance.** The people-gap check runs the resolver per employee. Reuse the grouping approach in `calendar_impact.py`, which groups employees by identical placement history, and cap the work with an "at least N" result, as that service already does.

### 4. People gaps (F-07)

These appear in two places: the "People" stage on the hub, and a "Coverage gaps" tab in Who follows what.

| Gap | Fix link |
|---|---|
| No employment (no legal entity or joining date) | Employee → Job |
| No placement (branch, department or job title) | Employee → Placement, or bulk "Set placement" |
| No shift and no roster this week | Bulk "Give a shift" (new), or Rosters |
| No work calendar resolves | Who follows what → Work calendar |
| No attendance policy resolves | Who follows what → Attendance |
| No policy for leave type X | Leave policies → X |
| Unsalaried (when payroll is used) | Payroll → Salary assignments (bulk exists) |

### 5. Guided configuration details

- **Context bar on real screens during setup.** "Setup · Working time · step 2 of 3 · Next: Shifts → · Back to setup". It is hidden once the module is ready.
- **Prerequisite empty states.** Every dropdown that depends on another setting says what is missing and links to it (F-16).
- **One "Add employee" flow** (F-16):
  1. Person
  2. Job: employer, joining date, probation
  3. Placement: branch, department, job title, shift, manager

  Each step can be skipped, and the profile shows an "Incomplete" badge.
- **Starter defaults** (F-28). The review screen lists every record that will be created, with its key values. All records are created as normal drafts, then published together after the admin presses "Create and publish". The data model needs nothing new.
- **Impact before commit** for every change that affects calculated days (F-04, F-14), using the same pattern as the calendar impact preview: who, which dates, which locked months are excluded, and an acknowledgement.

### 6. Ongoing settings management (after setup)

- **The hub becomes "Setup & health".** It is never forced on the admin again. Settings › Setup & health shows:
  - readiness, which stays green unless a gap appears
  - people gaps
  - unverified statutory rates
  - open months older than the cut-off
  - `CONFIG_ERROR` days in open months
  - policies published but followed by nobody
- **New-joiner safety.** Employee creation and onboarding activation show the resolved rules ("Will follow: General shift · Standard attendance · CL/SL/EL rules") before saving.
- **Change history.** A "Recent changes" list in Settings (who changed what, when, with the reason) read from the existing audit log. This addresses the brief's "recently modified" and "configuration history" asks. Audit events are recorded today but are not browsable.
- **Search** (F-21). It indexes screen names, field names and keywords from `content.json`, and returns results like "Late arrival grace → Attendance policies › Lateness and leaving early". Typing "night shift" finds both Shifts (night flag) and Overtime policies (night overtime).
- **Filters on lists** (F-22). Name search plus Active/Inactive/All, defaulting to Active. For policies, add "Followed by nobody".

### 7. Visual and interaction direction

The goal is "calm and professional". These changes are justified by usability, not by style:

- **Keep** the existing card and module language. It is consistent, and the module page's numbered steps already communicate order.
- **Add a Settings sub-nav** with category completion dots. It removes the round trips through the hub; on mobile it is a list with chevrons.
- **Inline status chips** on every list row: Live · Draft changes · Scheduled from <date> · Inactive · Followed by N.
- **A sticky action bar** on long editors (company profile, policies) with an unsaved-changes guard (Page UX §2).
- **The same dialog anatomy** for every consequential action: title as a question, one paragraph of consequence with numbers, optional acknowledgement checkbox, then Cancel and the action.

### 8. What should stay unchanged

- Fail-closed rule resolution and most-specific-wins precedence.
- Draft and publish with immutable history; templates.
- Calendar impact preview with the digest-checked confirm.
- The master-data deactivation guard and the friendly in-use message.
- The work-calendar guided setup.
- The Who follows what coverage view (inherited value plus source).
- The HR admin versus Company admin split for *managing* rules and structure.
- Mobile's permission-driven menu (make web match it).

### 9. How to verify the experience

| Check | Method | Pass |
|---|---|---|
| First-time setup without help | Moderated usability test, 5 HR users, starting from an approved empty company | ≥4 of 5 reach Attendance ready for 5 imported employees in under 30 min, with no dead ends |
| Counts agree everywhere | API plus web plus mobile tests on fixtures | Identical readiness numbers |
| No false "done" | Fixtures for each partial setup | Each partial setup shows the correct open item and reason |
| Safe changes | Back-dated publish and leave-year change fixtures | Impact shown; acknowledgement required; locked months untouched |
| HR admin works | HR_ADMIN with an employee record, on web | Can place and onboard staff; sees only permitted settings |
| Findability | Tree test | ≥4 of 5 first-click success on "grace period", "holiday", "Priya's rules", "night shift" |

---

<a id="part-12"></a>

## Part 12: Settings remediation roadmap and findings register

Audit date: 2026-12-08. Read-only. This file holds the **one findings register** for the whole audit. The other documents refer to findings by ID (`F-nn`, `R-nn`) and do not repeat them.

### How to read the register

**Priority**

| Priority | Meaning |
|---|---|
| P0 | Serious security, data or operational consequence |
| P1 | Setup blocker or serious configuration problem |
| P2 | Significant usability or workflow improvement |
| P3 | Minor consistency or visual improvement |
| P4 | Optional enhancement |

**Type**

| Type | Meaning |
|---|---|
| DEF | Confirmed implementation defect: the code does something wrong or says something untrue |
| UX | The behaviour is correct but hard to understand or use |
| MISSING | A capability that does not exist |
| OPP | A product-design opportunity |
| RISK | An unverified risk: the code suggests a problem, but it was not proven |

**Evidence** is a file path (and line where useful) relative to the repository root. Every finding is from source inspection. No screen was rendered (see [Part 13: Audit evidence](#part-13)).

No P0 was found. Authorisation is enforced on the server for every settings endpoint inspected, and the most damaging changes (calendar edits, master-data deactivation, timezone changes) are already guarded.

### Findings register

#### P1: setup blockers and serious configuration problems

##### F-01: The setup checklist leaves out what is needed to add a working employee
- **Type / where:** DEF. Setup checklist (`/app/setup`, dashboard banner, Settings banner).
- **Role:** Company admin.
- **Problem:**
  - Placing an employee needs a legal entity, a branch, a department and a designation. Employment needs `legal_entity_id`, and the first assignment needs `branch_id`, `department_id` and `designation_id`.
  - The checklist has no item for legal entity, department or designation, and marks Branch as *optional*.
- **Evidence:** `apps/api/src/hrms/modules/organisation/setup_checklist.py` (items); `apps/api/src/hrms/modules/employee/schemas.py:346` (`EmploymentCreate.legal_entity_id` required); `apps/api/src/hrms/modules/employee/service.py:2154-2161` (`AssignmentFieldsRequiredError`).
- **User impact:** The admin follows "Next: Add your people", creates a person, then finds empty Company/Branch/Department/Designation dropdowns with no explanation.
- **Business impact:** Stalled onboarding, and support tickets in the first hour of use.
- **Recommendation:**
  - Add a required "Company structure" item: at least one active legal entity, branch, department and designation.
  - Order it before "Add your people".
  - Make Branch required.
- **Depends on:** F-06.
- **Acceptance:**
  - A new company sees the structure item first.
  - "Add your people" cannot be marked done before it.
  - The checklist API test covers all four masters.

##### F-02: "Add your people" is marked done for an employee who cannot be calculated
- **Type / where:** DEF. Setup checklist, `EMPLOYEES` item.
- **Role:** Company admin.
- **Problem:**
  - The item is complete when any active `employee` row exists.
  - The "Add Employee" dialog creates only the identity record. Employment and placement are separate panels on the profile.
  - An employee with no employment or assignment therefore counts.
- **Evidence:** `setup_checklist.py` (`has_people`); `apps/api/src/hrms/modules/employee/repository.py:125` (`count_active_employees` counts only `is_active`); `apps/web/src/app/app/employees/page.tsx:541` (dialog).
- **User impact:** "Essentials done" can be shown while no employee has a legal entity, branch, shift or joining date.
- **Business impact:** Attendance shows nothing or `NOT_EMPLOYED` for that person. The admin believes setup is finished.
- **Recommendation:** Count only employees with a current employment *and* a current assignment.
- **Depends on:** F-16.
- **Acceptance:** An identity-only employee leaves the item open, with the text "1 person still needs a job and location".

##### F-03: HR administrators cannot see the branches, departments or designations they need to place people
- **Type / where:** DEF (confirmed from code; not run in a browser). Employee profile (Employment, Assignment panels), Onboarding list and case pages.
- **Role:** HR admin.
- **Problem:**
  - `HR_ADMIN` holds every `EMPLOYEE.*` and `ONBOARDING.*` permission.
  - The only list endpoints for these masters require the matching `*.MANAGE` permission, which HR_ADMIN does not hold: `GET /legal-entities`, `/branches`, `/departments`, `/designations`, `/grades`, `/shifts`.
  - There is no read-only org permission and no permission implication.
  - The web panels swallow the 403 and show empty dropdowns.
- **Evidence:** `apps/api/src/hrms/modules/organisation/router.py:374` and `:458` (`require_permission(ORG_*_MANAGE)` on the GETs); `organisation/service.py` (HR_ADMIN grant block, roughly lines 659-720, no `ORG.*` except calendars); `apps/api/src/hrms/core/rbac/dependencies.py` (no implication or bypass); `apps/web/src/components/employee/assignment-panel.tsx:58-62`; `employment-panel.tsx:86`; `apps/web/src/app/app/onboarding/[id]/page.tsx:355-358`; `onboarding/page.tsx:146-148`.
  - The HR_ADMIN backfill migrations were read in full: `20260920090000_default_roles_backfill`, `20260926090000_approval_authority_backfill`, `20261010090000_leave_default_role_grants`, `20261026090000_hr_admin_attendance_onboarding_grants`, `20261029090000_hr_admin_calendar_grants`, `20261122090000_user_branch_access`. They grant employee, approval, leave, attendance-read, onboarding and calendar codes only.
  - No migration mentions `ORG.BRANCH`, any other org-master code or `DASHBOARD`.
  - The organisation permission-matrix test does not cover HR_ADMIN.
- **User impact:**
  - In the profile panels and the onboarding pickers, the HR admin cannot pick a branch, department, designation, company or shift, and nothing says why. HR_ADMIN is the role meant to run onboarding end to end.
  - **Workaround that still works:** spreadsheet import (`EMPLOYEE.BULK_IMPORT`, held by HR_ADMIN) resolves legal entity, branch, department and designation by *name* on the server (`apps/api/src/hrms/modules/employee_import/service.py:476-479`). HR can therefore place people in bulk, but not one at a time.
- **Business impact:** One-off hires, transfers, promotions and onboarding activations fall back to a company admin. This defeats much of the HR_ADMIN role.
- **Recommendation:**
  - Do not give HR_ADMIN the right to *manage* masters; keeping that from HR is an approved decision.
  - Give read access a holder of employee or onboarding write permissions can use: either a lightweight `GET .../options` endpoint, or accept any of the related employee and onboarding permissions on the list GET.
  - Show "You can't see branches. Ask a company admin." when a lookup is refused, instead of an empty list.
- **Depends on:** none.
- **Acceptance:**
  - An integration test signs in as HR_ADMIN, lists branches, departments, designations, legal entities, grades and shifts for selection, and creates an assignment.
  - A Playwright pass shows filled dropdowns.

##### F-04: Publishing a policy with a past start date rewrites past days, but the screen says it doesn't
- **Type / where:** DEF (the wording is wrong). Publish dialog for attendance, overtime, correction and leave policies; the Settings guide glossary.
- **Role:** Company admin.
- **Problem:**
  - The dialog says "Published rules can't be edited, and past days keep the rules they had." For a past date it adds only "This starts in the past."
  - Publishing an attendance or overtime version queues recalculation of every *unlocked* day from `effective_from` for everyone on that policy. Locked months are skipped silently.
  - The guide says changing a policy "never rewrites the past".
- **Evidence:** `apps/web/src/components/policy-assignment/publish-assign-dialog.tsx:148-160`; `apps/api/src/hrms/modules/attendance/recalc.py:254` (`request_policy_version_recalc`); `apps/web/src/lib/settings-guide/content.json` (glossary "Effective date").
- **User impact:** HR back-dates a fix expecting nothing to change, and already-reviewed days change status and overtime.
- **Business impact:** Unexpected changes to late marks, half-days and overtime feeding payroll for open months.
- **Recommendation:**
  - For a past date, show the number of people affected and the date range that will be recalculated.
  - Say which months are locked and will *not* change.
  - Require the admin to tick "I understand these days will be recalculated".
  - Correct the guide wording.
- **Depends on:** F-14.
- **Acceptance:**
  - A publish dated 10 days back shows "Recalculates up to N people's attendance from <date>. Locked months (<list>) are not changed."
  - The guide text matches the behaviour.

##### F-05: The leave year can be changed at any time with no warning
- **Type / where:** MISSING safeguard; the downstream effect is unverified (R-03). Leave Year page (`/app/leave-year-setting`), hidden under "Show more".
- **Role:** Company admin.
- **Problem:**
  - `upsert` changes the leave-year type and start freely, with only a concurrency check.
  - There is no check for existing balances, accruals or approved leave, and the page shows no warning.
- **Evidence:** `apps/api/src/hrms/modules/leave/service.py:443-520`; `apps/web/src/app/app/leave-year-setting/page.tsx`; `apps/web/src/components/layout/nav-items.ts` (`advanced: true`).
- **User impact:** An admin switching from Calendar to Financial after six months cannot tell what happens to balances, carry-forward or encashment.
- **Business impact:** Possible wrong entitlements and year-end processing.
- **Recommendation:**
  - Make the leave year a required setup step before the first leave policy is published.
  - After any balance exists, require confirmation with a plain statement of the effect, or block the change and route it through support, depending on what the leave engine actually does.
- **Depends on:** R-03.
- **Acceptance:** Changing the leave year with balances present is either blocked with a reason or confirmed with an explicit impact statement. Leave Year is no longer behind "Show more" during setup.

##### F-31: On web, an HR admin who is also an employee loses all admin navigation
- **Type / where:** DEF (confirmed from code; not run in a browser). Web sidebar and landing page.
- **Role:** HR admin, branch manager.
- **Problem:**
  - Web "employee mode" is decided by `Boolean(user.employee_id) && !can("DASHBOARD.COMPANY.VIEW")`.
  - Only COMPANY_ADMIN is granted `DASHBOARD.COMPANY.VIEW` (registration grants it to the admin role only; no migration grants it to others).
  - An HR admin with an employee record, the normal case, therefore gets the employee-only sidebar: no Employees, Onboarding, Settings, Payroll or Attendance Periods links.
  - The code comment in `landing.ts` assumes HR_ADMIN holds the permission; the grants say it does not.
  - Mobile builds its menu from permissions and is not affected.
- **Evidence:** `apps/web/src/lib/auth/use-employee-mode.ts:11`; `apps/web/src/components/layout/sidebar-nav.tsx:37-66`; `apps/web/src/lib/auth/landing.ts:3-10`; `apps/api/src/hrms/modules/organisation/service.py:577` (the only grant); the HR_ADMIN grant block (no `DASHBOARD.COMPANY.VIEW`).
- **User impact:** HR can reach admin screens only by typing URLs.
- **Business impact:** The HR role is unusable on web for any HR person who is also on the payroll.
- **Recommendation:** Decide employee mode by *what the user can administer* (any admin nav item they can open, the same rule mobile uses), not by one dashboard permission. Alternatively, grant HR_ADMIN `DASHBOARD.COMPANY.VIEW` if HR should see the company dashboard; that is a product decision.
- **Depends on:** F-12.
- **Acceptance:** An HR_ADMIN who has an employee record sees "Your work" plus the admin groups they hold permissions for, on web and mobile alike.

#### P2: significant usability and workflow problems

##### F-06: Five different answers to "what do I still need to set up?"
- **Type / where:** UX. Dashboard, Settings hub, module pages, `/app/setup`, the welcome dialog, the Settings guide.
- **Role:** Company admin.
- **Problem:** Each of these defines "needed" differently:
  1. The welcome dialog: profile, legal entity, branches. It is remembered per browser.
  2. `setup-progress`: company profile only.
  3. `setup-checklist`: 4 required and 4 optional items.
  4. Settings card status: legal entity, shift, work calendar and attendance policy are "None yet: needed". Departments and designations are not.
  5. The guide: an 11-step order that puts the profile, structure and leave year first.
- **Evidence:** `apps/web/src/components/company/welcome-setup-dialog.tsx`; `organisation/service.py` (`SETUP_STEPS`); `setup_checklist.py`; `apps/web/src/lib/settings/item-status.ts`; `content.json` (overview steps). The 2026-11-26 audit (A2) reported this. The lists have changed since, but they still disagree.
- **User impact:** The admin cannot trust any single list.
- **Recommendation:** One server-defined readiness model (see [Part 11: Recommended settings experience](#part-11) §3) that feeds every surface, mobile included. Retire `setup-progress` and the welcome dialog's own step logic.
- **Depends on:** F-01, F-02.
- **Acceptance:** One API supplies all counts. A test asserts the dashboard, Settings, `/app/setup` and mobile show the same numbers for the same company.

##### F-07: No way to see who is not ready, and "Check a person" leaves out the shift
- **Type / where:** MISSING. Rules by Group: "Check a person".
- **Role:** Company and HR admin.
- **Problem:**
  - Resolution fails closed: no calendar or no attendance policy gives `CONFIG_ERROR`, a missing shift follows `missing_shift_behaviour`, and a missing leave policy refuses applications.
  - No screen lists employees who have no placement, no shift, or no resolved calendar or policy.
  - "Check a person" covers policies but does not show the shift for the day.
- **Evidence:** `apps/api/src/hrms/modules/attendance/calculation.py:1978,1982`; `apps/api/src/hrms/modules/organisation/calendar_resolution.py:50` (fail-closed walk); `apps/web/src/components/policy-assignment/check-employee-panel.tsx` (no shift); `apps/api/src/hrms/modules/leave/exceptions.py:198`.
- **User impact:** Gaps are found one employee at a time, after the damage is done.
- **Recommendation:**
  - Add a "Readiness gaps" report with counts and lists of people missing a job placement, shift, work calendar, attendance policy, or leave policy for each active leave type. Link each to the fix.
  - Add the resolved shift (and its source: assignment or roster) to "Check a person".
- **Acceptance:** The report shows correct counts against seeded gap scenarios. "Check a person" shows the shift for the date.

##### F-08: Employees are told "HR has been told", but nothing tells HR
- **Type / where:** DEF. The employee's day explanation; the attendance overview.
- **Role:** Employee, HR.
- **Problem:**
  - A `CONFIG_ERROR` day tells the employee "We couldn't calculate this day. HR has been told."
  - No notification, digest or automation reads `CONFIG_ERROR`.
  - The company overview folds `CONFIG_ERROR` into `INCOMPLETE`, which HR reads as a missing punch.
- **Evidence:** `apps/api/src/hrms/modules/attendance/explanation.py:363-365`; `attendance/overview.py:9`; no match in `notification/`, `automation/` or `attendance/digests.py`.
- **User impact:** HR chases punches when the real cause is missing configuration.
- **Recommendation:**
  - Show configuration errors as their own line: "Can't calculate: no work calendar / no attendance rules", with a link to the fix.
  - Either notify HR, or change the employee text to "Your HR team needs to finish setting up your attendance rules."
- **Acceptance:** A seeded employee without a policy shows a "Setup missing" count on the dashboard, and the employee text is true.

##### F-09: Leave is marked set up when only one leave type has rules
- **Type / where:** DEF. Setup checklist, `LEAVE_POLICY` item.
- **Problem:** `_company_policy_live` returns true if *any* leave type has a published company-wide policy. Other active types stay unusable (`LEAVE_APPLICATION_POLICY_NOT_RESOLVED`).
- **Evidence:** `setup_checklist.py` (`_company_policy_live`).
- **Recommendation:** Mark the item complete only when every active leave type has a published policy covering everyone, or show "2 of 4 leave types have rules".
- **Acceptance:** With Casual covered and Sick not, the item is open and names Sick Leave.

##### F-10: "Create a shift" passes even if nobody works that shift
- **Type / where:** DEF/UX. Setup checklist, `SHIFT` item.
- **Problem:**
  - The item is complete when any shift has a published open version.
  - There is no default shift. Employees get a shift only through their own assignment or a roster.
  - Without one, the attendance policy's "When no shift can be worked out and no punches exist" setting decides the day: Incomplete or Absent.
- **Evidence:** `organisation/repository.py:1109`; `setup_checklist.py`; `employee/schemas.py:477` (`AssignmentCreate.shift_id`); `apps/web/src/components/attendance-policy/attendance-policy-version-form.tsx` (label).
- **Recommendation:**
  - Fold shift coverage into the people-readiness check (F-07).
  - When placing an employee, preselect the company's only shift, or the shift most used in their department.
- **Acceptance:** The readiness check reports "N people have no shift".

##### F-11: The timezone locks once attendance exists, and no form warns about it
- **Type / where:** UX. Company profile, branch form.
- **Problem:** Company and branch timezone changes are refused once computed attendance exists (`TimezoneChangeBlockedError`). The forms give no warning before that point.
- **Evidence:** `organisation/service.py:997`; `apps/web/src/app/app/company/page.tsx` (no hint).
- **Recommendation:**
  - Make "Confirm timezone and currency" the first setup step, with the text "These can't be changed once attendance has been recorded."
  - Show the lock state on the profile.
- **Acceptance:** The profile shows a lock icon and a reason once the change is blocked.

##### F-12: The web Settings hub shows areas the user cannot open
- **Type / where:** UX. `/app/settings` and module pages.
- **Role:** HR admin, branch manager.
- **Problem:** Module cards and item cards are not filtered by permission. The mobile app filters the same list by the permission each screen's API checks. On web, an HR admin opens "Attendance Policies" and gets "You do not have permission".
- **Evidence:** `apps/web/src/app/app/settings/page.tsx`; `apps/web/src/components/settings/settings-item-card.tsx` (no `can()`); `apps/mobile/lib/core/nav/nav_entries.dart:113-157`.
- **Recommendation:**
  - Reuse the mobile permission map. Hide what the user cannot open, or show it read-only with "Managed by a company admin".
  - Hide checklist items the user cannot act on.
- **Acceptance:** An HR admin's Settings page shows only Work Calendars, Holiday Calendars, Weekly-Off Patterns, Users (if granted) and whatever else they can open.

##### F-13: Weekly offs are set in three places, and one of them does nothing
- **Type / where:** UX, plus wrong documentation. Company profile "Working days", Work Calendar default pattern, Weekly-Off Pattern assignments.
- **Problem:**
  - The company profile's working days are validated, but no resolver or the calendar setup reads them: "Nothing here reads `company.working_days_pattern`".
  - A work calendar carries its own weekly-off pattern, and a separate `WEEKLY_OFF` assignment can override it by scope.
  - The guide says the profile's days are "the company-wide default week; Work Calendars and Weekly-Off Patterns refine it". That is untrue.
- **Evidence:** `apps/api/src/hrms/modules/organisation/calendar_setup.py:5`; `calendar_resolution.py:636-660`; `content.json` (Company Profile, "Working days").
- **Recommendation:**
  - Either use the profile's working days to prefill the work-calendar setup, or remove the field from the profile.
  - Explain the remaining two-level model on the Weekly-Off Patterns page: "A work calendar has a default weekly off. Assign a different pattern to a branch or team only when they differ."
- **Acceptance:** One documented source of truth. The guide matches the code.

##### F-14: Policy changes have no impact preview, unlike calendar changes
- **Type / where:** MISSING. Attendance, overtime, correction and leave policy publish; assignment changes.
- **Problem:** Calendar, holiday and weekly-off changes go through a digest-checked impact preview. Policy publishes and policy re-assignments show none: no count of affected people, no list of days that will change.
- **Evidence:** `apps/api/src/hrms/modules/organisation/calendar_impact.py`; `apps/web/src/components/work-calendar/change-impact-dialog.tsx` versus `publish-assign-dialog.tsx`.
- **Recommendation:** A lighter preview for policies: how many people follow this (directly and by inheritance), which unlocked dates will be recalculated, and which locked months are excluded.
- **Depends on:** F-04.
- **Acceptance:** Every policy publish and assignment shows a people count and a date range before confirmation.

##### F-15: Duplicate legal entities, branches, departments and designations can be created silently
- **Type / where:** MISSING. Legal Entities, Branches, Departments, Designations.
- **Problem:**
  - Shifts have a unique-name index and grades a unique code; these four have neither a constraint nor a service check.
  - Same-named departments under different branches can be legitimate, so a hard block is wrong.
- **Evidence:** no unique index in `apps/api/alembic/versions/` or `apps/api/scripts/sql/001_init_schema.sql`; compare `ShiftNameAlreadyExistsError` and `GradeCodeAlreadyExistsError`.
- **Recommendation:** Warn on create or rename when an active record has the same name under the same parent: "A department called Sales already exists in Chennai. Create another?" Block exact duplicates of legal entities.
- **Acceptance:** Creating "Sales" twice under the same branch shows the warning.

##### F-16: Adding an employee is three disconnected steps, with dead-end dropdowns
- **Type / where:** UX. Employees, then "Add Employee", then the profile panels.
- **Problem:**
  - "Add Employee" collects identity only. The user lands on the profile and must find the Employment panel (company, joining date), then the Assignment panel (branch, department, designation, shift).
  - With no legal entity or branch, the selects are empty with no link to create one. The Branches page does have a quick legal-entity create; the employee forms do not.
- **Evidence:** `apps/web/src/app/app/employees/page.tsx:541`; `apps/web/src/components/employee/employment-panel.tsx:428-440`; `assignment-form.tsx`.
- **Recommendation:**
  - One "Add employee" flow: identity, then job (company, joining date), then placement (branch, department, designation, shift, manager).
  - Skippable with a visible "incomplete" badge.
  - Empty selects explain what is missing and link to it.
- **Acceptance:** A new hire can be made calculable from one flow. An empty select shows "No branches yet. Add a branch."

##### F-17: Payroll has no readiness tracking
- **Type / where:** MISSING. Payroll settings module.
- **Problem:** The Payroll module has no checklist codes. Prerequisites surface only when a pay run fails:
  - a CLOSED attendance period for the legal entity
  - statutory rates verified by compliance
  - employee salary assignments
  - a second person to approve (maker-checker)
- **Evidence:** `nav-items.ts` (`checklistCodes: []`); `apps/api/src/hrms/modules/payroll/exceptions.py:172` (`PayRunInputsUnavailableError`) and `PayRunMakerCheckerError`; `payroll/service.py` (unverified-rate error).
- **Recommendation:** Add a "Payroll ready" group, optional until payroll is used: statutory codes on the legal entity, rates verified, salary set for active employees, a second approver exists, and the month's attendance period closed.
- **Acceptance:** A company with one admin sees "Payroll needs a second person to approve pay runs" before its first run.

##### F-18: Checklist links create new policies even when one already exists
- **Type / where:** UX. Setup checklist.
- **Problem:** The links for the attendance, correction and overtime policy items always open `/new`. If a published policy exists but is unassigned, or assigned only to a branch, the admin is sent to create a duplicate.
- **Evidence:** `setup_checklist.py` (`path=".../new"`).
- **Recommendation:** If a published policy exists, link to it with "Make it company-wide". Otherwise go to `/new`.
- **Acceptance:** With one unassigned published policy, the link opens that policy's "Who follows this" tab.

#### P3: consistency and smaller issues

##### F-19: Internal document references appear in the UI
- **Type:** DEF (wording).
- **Problem:** Three places show internal spec references to HR users:
  - "…one setting per company (client spec §10)."
  - "The legal compliance floor (client spec §16)…"
  - "Classifies this leave type against a legal minimum (client spec §16)…"
- **Evidence:** `apps/web/src/app/app/leave-year-setting/page.tsx:101`; `apps/web/src/app/app/statutory-leave-minimums/page.tsx:149`; `apps/web/src/components/leave-type/leave-type-form.tsx:98`.
- **Recommendation:** Replacement wording is in [Part 10: Terminology and help improvements](#part-10).
- **Acceptance:** A lint or grep in CI fails on `§` or "client spec" in user-facing strings.

##### F-20: "Company" means both the tenant and the legal entity
- **Type:** UX.
- **Problem:** Legal Entities page: dialog "Add Company", "Loading companies…", "No companies have been configured yet". Branches: "under your companies", "Unknown company". The Employment field label is "Company".
- **Evidence:** `apps/web/src/app/app/legal-entities/page.tsx:145,164,217`; `apps/web/src/app/app/branches/page.tsx:95,199`; `employment-panel.tsx:428`. The 2026-11-26 audit (D1) reported this, and it persists.
- **Recommendation:** "Company" for the tenant; "Employing company (legal entity)" on first use, then "Legal entity". See the terminology document.

##### F-21: Settings search only matches screen names
- **Type:** UX.
- **Problem:** Search matches item labels and one-line descriptions only. "grace", "late", "night shift", "carry forward" and "probation" find nothing, though each is a field on a policy or shift.
- **Evidence:** `apps/web/src/app/app/settings/page.tsx:95-111`; `item-descriptions.ts`.
- **Recommendation:** Index setting names and keywords (the guide's `content.json` already lists every field) and link to the screen and section.
- **Acceptance:** "grace" returns Attendance Policies → Lateness and leaving early.

##### F-22: Master lists have no search or filter
- **Type:** UX.
- **Problem:** No search, status filter or pagination on Legal Entities, Branches, Departments, Designations, Grades, Shifts, Work Calendars, Holiday Calendars, Weekly-Off Patterns or Leave Types. Users is the only paginated list.
- **Evidence:** grep of those `page.tsx` files.
- **Recommendation:** Add name search and an "Active / Inactive / All" filter, defaulting to Active, starting with Departments and Designations, which grow fastest.

##### F-23: Deactivate dialogs are vague
- **Type:** UX.
- **Problem:**
  - Shift: "This shift will no longer be available for new activity."
  - Policy: "Existing assignments are unaffected."
  - Neither says the shift change is refused while active employees use it, or that an inactive policy keeps applying to its current followers.
- **Evidence:** `apps/web/src/app/app/shifts/[id]/page.tsx:891`; `apps/web/src/components/policy/policy-detail-page.tsx:640`; `apps/api/src/hrms/modules/organisation/exceptions.py:154`.
- **Recommendation:** State what continues and what stops, and show the active-employee count before the attempt.

##### F-24: The leave year start month is typed as a number
- **Type:** UX.
- **Problem:** The field reads "1 = January … 12 = December".
- **Evidence:** `leave-year-setting/page.tsx:142-145`.
- **Recommendation:** Use a month select.

##### F-25: Duplicate and buried navigation entries
- **Type:** UX.
- **Problem:**
  - "Rules by Group" and "Check a Person's Rules" open the same page; one redirects to a tab.
  - Attendance Periods appears in both the primary nav and Settings.
  - Setup lives under "Access & setup", next to Users.
- **Evidence:** `apps/web/src/app/app/policy-resolution/page.tsx`; `nav-items.ts`.
- **Recommendation:** See [Part 4: Settings information architecture](#part-4).

##### F-26: Overtime "(note only)" fields and minute-based units are unclear
- **Type:** UX.
- **Problem:** "How it is paid (note only)" and "How often (note only)" do not say they are not used in calculation. Limits are entered in minutes ("Per week (minutes)").
- **Evidence:** `apps/web/src/components/overtime-policy/overtime-policy-version-form.tsx`.
- **Recommendation:** Use "For your records; not used in pay calculation" as help text. Accept hours and minutes (h:mm).

##### F-27: Mobile is missing the Settings guide, Attendance Emails and per-area progress
- **Type:** UX (parity).
- **Problem:** Mobile has broad settings parity, but no guide, no attendance-digest settings, and no module pages with "N of M set up".
- **Evidence:** `apps/mobile/lib/core/router/app_router.dart`; `apps/mobile/lib/core/nav/nav_entries.dart`.
- **Recommendation:** See [Part 9: Web and mobile settings parity](#part-9).

#### P4: optional enhancements

| ID | Type | Enhancement | Evidence | Benefit |
|---|---|---|---|---|
| F-28 | OPP | **Starter configuration.** Registration creates roles only. It creates no shift, calendar, policy or leave type. Payroll alone seeds defaults on first use. Offer "Set up typical Indian office defaults": General shift, Sun weekly off, a calendar, a standard attendance policy, CL/SL/EL types with policies. Everything created as normal editable records, with a review screen. | `organisation/service.py` `register_company`; `payroll/service.py:10-13` | Cuts first-run setup from about 15 screens to a review. |
| F-29 | OPP | Side-by-side version comparison for policies and shifts (History tab shows a one-line summary per version). | `policy-detail-page.tsx` (history tab) | Easier audits and change review. |
| F-30 | OPP | Role descriptions on the Users page: what each fixed role can and cannot do. There is no role editor, by design. | `apps/web/src/app/app/users/page.tsx:102` | Fewer wrong role choices (see F-03). |

#### Unverified risks (to test before relying on them)

| ID | Risk | What was seen | How to verify |
|---|---|---|---|
| R-01 | Deactivating a shift that only **future roster entries** use is allowed (the guard counts employee assignments), and the roster then points at an inactive shift. | `organisation/service.py:2418` (`_assert_master_not_in_use` checks assignments only); delete does count roster rows. | Integration test: roster next week → deactivate shift → resolve the schedule for that date. |
| R-02 | Deactivating a branch or department does not check policy assignments scoped to it. Probably harmless, since no active employees remain, but the assignments become orphaned. | `_assert_master_not_in_use` consults only `EmployeeAssignment`. | Query `policy_assignment` after deactivation; check how "Rules by Group" renders it. |
| R-03 | The effect of a leave-year change on existing balances, accrual and carry-forward is unknown (F-05). | No guard in `LeaveYearSettingService.upsert`. | Seed balances, switch CALENDAR→FINANCIAL, run accrual and year-end jobs. |
| R-04 | Pay-run behaviour for an employee with no salary assignment (an error row versus skipped) was not inspected. | `PayRunBlockedError` blocks approval on "employees with errors". | Pay-run integration test with one unsalaried employee. |

### Remediation phases

The phases are ordered by dependency. Each phase can ship on its own.

```mermaid
flowchart LR
  P1["Phase 1<br/>Fix wrong signals<br/>F-01 F-02 F-09 F-10 F-18 F-19 F-08 copy"] --> P2["Phase 2<br/>Unblock HR admins<br/>F-03 F-31 F-12"]
  P1 --> P3["Phase 3<br/>One readiness model<br/>F-06 F-07 F-17"]
  P3 --> P4["Phase 4<br/>Safe changes<br/>F-04 F-14 F-05 F-11 F-15 F-23"]
  P3 --> P5["Phase 5<br/>Guided setup<br/>F-16 F-28 F-13"]
  P5 --> P6["Phase 6<br/>Polish and parity<br/>F-20 F-21 F-22 F-24 F-25 F-26 F-27 F-29 F-30"]
```

#### Phase 1: Stop the setup screens from giving wrong signals (small, backend-led)

- **What:**
  - Checklist correctness: F-01, F-02, F-09, F-10 (the counting part), F-18.
  - Remove the spec references (F-19).
  - Make the `CONFIG_ERROR` employee text true (the copy half of F-08).
- **Why first:** These are cheap and each one currently tells an admin they are done when they are not.
- **Acceptance:**
  - Checklist API tests cover each item with seeded partial setups.
  - The CI string check for `§` and "client spec" passes.

#### Phase 2: Unblock HR administrators

- **What:** F-03 (read access to masters for HR), F-31 (admin navigation for HR admins who are also employees), F-12 (permission-filtered Settings on web).
- **Acceptance:**
  - An HR_ADMIN integration test places an employee and activates an onboarding case.
  - A web test shows the HR_ADMIN Settings hub with only openable cards.

#### Phase 3: One readiness model

- **What:**
  - A server readiness endpoint that replaces `setup-progress`, the welcome dialog's steps and the item-status "needed" flags (F-06).
  - A people-gap report and a fuller "Check a person" (F-07).
  - A Payroll readiness group (F-17).
- **Design:** [Part 11: Recommended settings experience](#part-11) §3-§4.
- **Acceptance:**
  - Dashboard, Settings, `/app/setup` and mobile show identical numbers.
  - The gap report matches seeded scenarios.

#### Phase 4: Safe changes

- **What:**
  - Impact statement and acknowledgement for back-dated publishes (F-04), and a policy impact preview (F-14).
  - Leave-year safeguards (F-05, after R-03).
  - Timezone lock messaging (F-11).
  - Duplicate warnings (F-15).
  - Clearer deactivate dialogs (F-23).
  - R-01 and R-02 verified, and fixed if real.
- **Acceptance:** Each listed action shows who and what it affects before confirmation, and tests cover the refusal paths.

#### Phase 5: Guided setup

- **What:**
  - A single "Add employee" flow (F-16).
  - The setup hub with ordered stages (see the recommended experience document).
  - The optional starter configuration (F-28).
  - A decision on the profile's working days (F-13).
- **Acceptance:** A usability test with a first-time HR admin reaches "Attendance ready" for 5 employees without help, in under 30 minutes.

#### Phase 6: Polish and parity

- **What:** Terminology (F-20), deep settings search (F-21), list search and filters (F-22), small form fixes (F-24, F-26), navigation clean-up (F-25), mobile additions (F-27), version comparison (F-29), role descriptions (F-30).

### Not for change

Keep these as they are:

- Fail-closed resolution (no guessed defaults).
- Draft → publish with effective dates.
- The calendar impact preview with a digest check.
- The master-data deactivation guard.
- Insert-new/close-previous assignments.
- Policy templates.
- The work-calendar guided setup.
- The decision that HR admins do not *manage* policies, shifts or org masters.

---

<a id="part-13"></a>

## Part 13: Audit evidence

- **Date:** 2026-12-08
- **Branch:** `test`
- **Mode:** read-only. No application code, configuration or data was changed. The only files created are the 13 documents in this folder.

### 1. Method

1. Mapped the Settings surface from the navigation definitions (`nav-items.ts`, mobile `nav_entries.dart`, `app_router.dart`) and the web route tree (`find apps/web/src/app/app -name page.tsx`).
2. Traced each configuration's prerequisites through API schemas, services and resolvers, not through names.
3. Traced the fail-closed consequences in the attendance calculation, leave, correction and payroll services.
4. Traced permissions from registration grants, backfill migrations, router guards and the web and mobile visibility logic.
5. Read the user-facing copy in pages, dialogs, the setup checklist, the guide JSON and API error messages.
6. Cross-checked against the 2026-11-26 company admin UX audit, so that items fixed since then are not re-reported:
   - The approval notice on registration is now present.
   - The profile 422 mapping has been extended.
   - The welcome dialog now marks itself seen.
   - "Add your people" is now a checklist item.

### 2. Files and modules inspected

#### API (`apps/api/src/hrms/`)

| Area | Files |
|---|---|
| Setup | `modules/organisation/setup_checklist.py`; `modules/organisation/service.py` (`register_company`, role grants, `SETUP_STEPS`, `_assert_master_not_in_use`, `_assert_timezone_change_allowed`, shift create, update, deactivate and delete, policy-assignment create and validation) |
| Resolution and calendars | `modules/organisation/calendar_resolution.py` (precedence, weekly-off override); `calendar_setup.py`; `calendar_impact.py`; `policy_coverage.py` |
| Routes and errors | `modules/organisation/router.py` (GET guards for masters, checklist, coverage); `models.py` (`PolicyAssignment`); `schemas.py` (create schemas); `exceptions.py` (`MasterDataInUseError`) |
| Employee | `modules/employee/schemas.py` (`EmploymentCreate`, `AssignmentCreate`); `service.py` (first-assignment required fields); `repository.py` (`count_active_employees`, `count_active_employees_for_master`); `modules/employee_import/service.py` (lookups) |
| Attendance | `modules/attendance/calculation.py` (`CONFIG_ERROR` reasons, OT input); `explanation.py`; `day_classification.py`; `overview.py`; `digests.py`; `recalc.py` (`request_policy_version_recalc`); `service.py` (policy publish); `schedule_service.py`; `exceptions.py` (regularization not resolved) |
| Leave | `modules/leave/models.py` (`LeaveYearSetting`); `service.py` (year upsert, statutory floor); `policy_setup.py`; `exceptions.py`; `permissions.py` |
| Payroll | `modules/payroll/service.py` (seeding docstring); `exceptions.py`; `statutory.py`; `permissions.py` |
| Authorisation | `core/rbac/dependencies.py`; `seed/constants.py`, `seed/bootstrap.py` (demo accounts only) |
| Schema history | `apps/api/alembic/versions/*` (HR_ADMIN grants, unique indexes); `apps/api/scripts/sql/001_init_schema.sql` |
| Tests (existence only) | `tests/integration/modules/organisation/test_hr_admin_policy_grants.py`, `test_permission_matrix.py` |

#### Web (`apps/web/src/`)

| Area | Files |
|---|---|
| Settings and setup | `app/app/settings/page.tsx`, `settings/[module]/page.tsx`, `settings/guide/page.tsx` (size only), `setup/page.tsx`; `components/layout/nav-items.ts`, `sidebar-nav.tsx`; `components/settings/*`; `lib/settings/item-status.ts`; `lib/settings-guide/content.json` |
| First run | `components/company/welcome-setup-dialog.tsx`, `setup-checklist-card.tsx`; `app/app/dashboard/page.tsx`; `lib/auth/use-employee-mode.ts`, `landing.ts`; `app/register/page.tsx` (approval text) |
| Policies | `components/policy/new-policy-page.tsx`, `policy-detail-page.tsx`; `components/policy-assignment/publish-assign-dialog.tsx`, `check-employee-panel.tsx`; the four `*-policy-version-form.tsx` files (labels) |
| Masters and calendars | `app/app/{company,legal-entities,branches,departments,designations,grades,shifts,shifts/[id],work-calendars,holiday-calendars,weekly-off-patterns,attendance-geofences,attendance-periods,attendance-digests,leave-types,leave-year-setting,leave-combination-rules,statutory-leave-minimums,payroll/*,users,policy-assignments,policy-resolution}/page.tsx` (headers, dialogs, list tools); the `[id]` pages' deactivate dialogs |
| Employees and onboarding | `app/app/employees/page.tsx`; `components/employee/employment-panel.tsx`, `assignment-panel.tsx`, `assignment-form.tsx`; `app/app/onboarding/page.tsx`, `onboarding/[id]/page.tsx` |
| Shared | `lib/api/errors.ts` (`describeLifecycleError`) |

#### Mobile (`apps/mobile/lib/`)

`core/router/app_router.dart`, `core/nav/nav_entries.dart`, `features/shell/settings_hub_screen.dart`, `features/onboarding/presentation/setup_screen.dart`, `features/organisation/domain/org_resources.dart` (header), `features/attendance/presentation/policy_setup_screen.dart` (header). The list of presentation screens was also reviewed.

#### Prior documents read

`docs/audits/COMPANY_ADMIN_UX_AUDIT_2026-11-26.md` (in full).

### 3. Representative commands

These are all read-only:

```bash
git status --short; git branch --show-current
find apps/web/src/app/app -name page.tsx | grep -iE 'setting|setup|polic|shift|calendar|leave|payroll|...'
grep -n "@router.get(\"/branches\"" -A12 apps/api/src/hrms/modules/organisation/router.py
grep -rn "CONFIG_ERROR" apps/api/src/hrms/modules/attendance/*.py
grep -rhoE "class [A-Za-z]+AlreadyExistsError" apps/api/src/hrms/modules
grep -l "HR_ADMIN" apps/api/alembic/versions/*.py | xargs grep -oE '"(ORG|...)\.[A-Z_.]+"'
grep -rn "DASHBOARD.COMPANY.VIEW" apps/web/src apps/api/src apps/api/alembic
grep -rhoE "path: '[^']+'" apps/mobile/lib | sort -u
python3 -c "...outline lib/settings-guide/content.json..."
```

### 4. Screens inspected in a browser

**None.**

- A local stack was running (web :3000, API :8000, Postgres :5432).
- The login page was opened in the in-app browser. The documented demo account from `apps/api/src/hrms/seed/constants.py` was tried twice and refused with "Invalid email or password". The local database does not contain the seeded demo company.
- No company was registered and no account was created. That would have written data, which this audit's scope forbids.
- There were no pre-existing Settings screenshots in `test-results/` or `apps/web/test-results/`. Playwright specs exist only for policy followers and the work calendar.

**Consequence.** Every statement about layout, spacing, overflow, contrast, focus order or mobile rendering is inferred from markup and is labelled that way. All behavioural findings come from code. Where a finding's runtime effect was not demonstrated, the register marks it "confirmed from code; not run in a browser" (F-03, F-31) or files it as an unverified risk (R-01 to R-04).

#### Extra checks on the HR admin findings (F-03, F-31)

| Check | Result |
|---|---|
| Read every HR_ADMIN backfill migration in full, including the pattern-based `_CODES` migrations | None grants an `ORG.*` master code or `DASHBOARD.COMPANY.VIEW`. No migration mentions `DASHBOARD` or `ORG.BRANCH` at all. |
| Organisation permission-matrix test | Does not cover HR_ADMIN |
| A comment in `apps/web/src/lib/auth/landing.ts` assumes HR_ADMIN holds `DASHBOARD.COMPANY.VIEW` | The grants in code contradict it. The "verified in-browser" remark there refers to the employee and reporting-manager case. |
| One read-only `SELECT` (transaction set `READ ONLY`) against the local Postgres, through the API's own settings | **Inconclusive.** The connection role is subject to row-level security and sees 0 `role` rows. Nothing was written. |

Conclusion: F-03 and F-31 are confirmed from code (registration grants, migrations, route guards, web mode logic). The runtime check is still to do; see each finding's acceptance criteria.

### 5. Limitations and things not inspected

- **Platform admin console** (`apps/web/src/app/platform/*`, `modules/platform/*`): these files had uncommitted changes from another session and were deliberately left unread and untouched.
- **Rosters** (board, grid, schedule, publish validation) and **geofence** detail: surveyed only.
- **Notification preferences, integrations, security settings:** none exist (searched).
- **Automation Centre:** out of scope.
- **Leave-year change effect on balances** (R-03) and **pay run with an unsalaried employee** (R-04) were not traced to the end.
- **The Settings guide page** rendering was not reviewed. Its JSON content was.
- **Mobile:** route- and menu-level review only. Individual screen layouts were not read.

### 6. Pre-existing working-tree state

At the start there were uncommitted modifications and untracked files, mainly the platform admin role work and other audit folders. They were not made by this audit, and they were left exactly as found. Nothing was staged, committed or pushed, and no branch was switched.
