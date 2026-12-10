# Settings remediation roadmap and findings register

Audit date: 2026-12-08. Read-only. This file holds the **one findings register** for the whole audit. The other documents refer to findings by ID (`F-nn`, `R-nn`) and do not repeat them.

## How to read the register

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

**Evidence** is a file path (and line where useful) relative to the repository root. Every finding is from source inspection. No screen was rendered (see `AUDIT_EVIDENCE.md`).

No P0 was found. Authorisation is enforced on the server for every settings endpoint inspected, and the most damaging changes (calendar edits, master-data deactivation, timezone changes) are already guarded.

## Findings register

### P1: setup blockers and serious configuration problems

#### F-01: The setup checklist leaves out what is needed to add a working employee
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

#### F-02: "Add your people" is marked done for an employee who cannot be calculated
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

#### F-03: HR administrators cannot see the branches, departments or designations they need to place people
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

#### F-04: Publishing a policy with a past start date rewrites past days, but the screen says it doesn't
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

#### F-05: The leave year can be changed at any time with no warning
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

#### F-31: On web, an HR admin who is also an employee loses all admin navigation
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

### P2: significant usability and workflow problems

#### F-06: Five different answers to "what do I still need to set up?"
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
- **Recommendation:** One server-defined readiness model (see `RECOMMENDED_SETTINGS_EXPERIENCE.md` §3) that feeds every surface, mobile included. Retire `setup-progress` and the welcome dialog's own step logic.
- **Depends on:** F-01, F-02.
- **Acceptance:** One API supplies all counts. A test asserts the dashboard, Settings, `/app/setup` and mobile show the same numbers for the same company.

#### F-07: No way to see who is not ready, and "Check a person" leaves out the shift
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

#### F-08: Employees are told "HR has been told", but nothing tells HR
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

#### F-09: Leave is marked set up when only one leave type has rules
- **Type / where:** DEF. Setup checklist, `LEAVE_POLICY` item.
- **Problem:** `_company_policy_live` returns true if *any* leave type has a published company-wide policy. Other active types stay unusable (`LEAVE_APPLICATION_POLICY_NOT_RESOLVED`).
- **Evidence:** `setup_checklist.py` (`_company_policy_live`).
- **Recommendation:** Mark the item complete only when every active leave type has a published policy covering everyone, or show "2 of 4 leave types have rules".
- **Acceptance:** With Casual covered and Sick not, the item is open and names Sick Leave.

#### F-10: "Create a shift" passes even if nobody works that shift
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

#### F-11: The timezone locks once attendance exists, and no form warns about it
- **Type / where:** UX. Company profile, branch form.
- **Problem:** Company and branch timezone changes are refused once computed attendance exists (`TimezoneChangeBlockedError`). The forms give no warning before that point.
- **Evidence:** `organisation/service.py:997`; `apps/web/src/app/app/company/page.tsx` (no hint).
- **Recommendation:**
  - Make "Confirm timezone and currency" the first setup step, with the text "These can't be changed once attendance has been recorded."
  - Show the lock state on the profile.
- **Acceptance:** The profile shows a lock icon and a reason once the change is blocked.

#### F-12: The web Settings hub shows areas the user cannot open
- **Type / where:** UX. `/app/settings` and module pages.
- **Role:** HR admin, branch manager.
- **Problem:** Module cards and item cards are not filtered by permission. The mobile app filters the same list by the permission each screen's API checks. On web, an HR admin opens "Attendance Policies" and gets "You do not have permission".
- **Evidence:** `apps/web/src/app/app/settings/page.tsx`; `apps/web/src/components/settings/settings-item-card.tsx` (no `can()`); `apps/mobile/lib/core/nav/nav_entries.dart:113-157`.
- **Recommendation:**
  - Reuse the mobile permission map. Hide what the user cannot open, or show it read-only with "Managed by a company admin".
  - Hide checklist items the user cannot act on.
- **Acceptance:** An HR admin's Settings page shows only Work Calendars, Holiday Calendars, Weekly-Off Patterns, Users (if granted) and whatever else they can open.

#### F-13: Weekly offs are set in three places, and one of them does nothing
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

#### F-14: Policy changes have no impact preview, unlike calendar changes
- **Type / where:** MISSING. Attendance, overtime, correction and leave policy publish; assignment changes.
- **Problem:** Calendar, holiday and weekly-off changes go through a digest-checked impact preview. Policy publishes and policy re-assignments show none: no count of affected people, no list of days that will change.
- **Evidence:** `apps/api/src/hrms/modules/organisation/calendar_impact.py`; `apps/web/src/components/work-calendar/change-impact-dialog.tsx` versus `publish-assign-dialog.tsx`.
- **Recommendation:** A lighter preview for policies: how many people follow this (directly and by inheritance), which unlocked dates will be recalculated, and which locked months are excluded.
- **Depends on:** F-04.
- **Acceptance:** Every policy publish and assignment shows a people count and a date range before confirmation.

#### F-15: Duplicate legal entities, branches, departments and designations can be created silently
- **Type / where:** MISSING. Legal Entities, Branches, Departments, Designations.
- **Problem:**
  - Shifts have a unique-name index and grades a unique code; these four have neither a constraint nor a service check.
  - Same-named departments under different branches can be legitimate, so a hard block is wrong.
- **Evidence:** no unique index in `apps/api/alembic/versions/` or `apps/api/scripts/sql/001_init_schema.sql`; compare `ShiftNameAlreadyExistsError` and `GradeCodeAlreadyExistsError`.
- **Recommendation:** Warn on create or rename when an active record has the same name under the same parent: "A department called Sales already exists in Chennai. Create another?" Block exact duplicates of legal entities.
- **Acceptance:** Creating "Sales" twice under the same branch shows the warning.

#### F-16: Adding an employee is three disconnected steps, with dead-end dropdowns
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

#### F-17: Payroll has no readiness tracking
- **Type / where:** MISSING. Payroll settings module.
- **Problem:** The Payroll module has no checklist codes. Prerequisites surface only when a pay run fails:
  - a CLOSED attendance period for the legal entity
  - statutory rates verified by compliance
  - employee salary assignments
  - a second person to approve (maker-checker)
- **Evidence:** `nav-items.ts` (`checklistCodes: []`); `apps/api/src/hrms/modules/payroll/exceptions.py:172` (`PayRunInputsUnavailableError`) and `PayRunMakerCheckerError`; `payroll/service.py` (unverified-rate error).
- **Recommendation:** Add a "Payroll ready" group, optional until payroll is used: statutory codes on the legal entity, rates verified, salary set for active employees, a second approver exists, and the month's attendance period closed.
- **Acceptance:** A company with one admin sees "Payroll needs a second person to approve pay runs" before its first run.

#### F-18: Checklist links create new policies even when one already exists
- **Type / where:** UX. Setup checklist.
- **Problem:** The links for the attendance, correction and overtime policy items always open `/new`. If a published policy exists but is unassigned, or assigned only to a branch, the admin is sent to create a duplicate.
- **Evidence:** `setup_checklist.py` (`path=".../new"`).
- **Recommendation:** If a published policy exists, link to it with "Make it company-wide". Otherwise go to `/new`.
- **Acceptance:** With one unassigned published policy, the link opens that policy's "Who follows this" tab.

### P3: consistency and smaller issues

#### F-19: Internal document references appear in the UI
- **Type:** DEF (wording).
- **Problem:** Three places show internal spec references to HR users:
  - "…one setting per company (client spec §10)."
  - "The legal compliance floor (client spec §16)…"
  - "Classifies this leave type against a legal minimum (client spec §16)…"
- **Evidence:** `apps/web/src/app/app/leave-year-setting/page.tsx:101`; `apps/web/src/app/app/statutory-leave-minimums/page.tsx:149`; `apps/web/src/components/leave-type/leave-type-form.tsx:98`.
- **Recommendation:** Replacement wording is in `TERMINOLOGY_AND_HELP_IMPROVEMENTS.md`.
- **Acceptance:** A lint or grep in CI fails on `§` or "client spec" in user-facing strings.

#### F-20: "Company" means both the tenant and the legal entity
- **Type:** UX.
- **Problem:** Legal Entities page: dialog "Add Company", "Loading companies…", "No companies have been configured yet". Branches: "under your companies", "Unknown company". The Employment field label is "Company".
- **Evidence:** `apps/web/src/app/app/legal-entities/page.tsx:145,164,217`; `apps/web/src/app/app/branches/page.tsx:95,199`; `employment-panel.tsx:428`. The 2026-11-26 audit (D1) reported this, and it persists.
- **Recommendation:** "Company" for the tenant; "Employing company (legal entity)" on first use, then "Legal entity". See the terminology document.

#### F-21: Settings search only matches screen names
- **Type:** UX.
- **Problem:** Search matches item labels and one-line descriptions only. "grace", "late", "night shift", "carry forward" and "probation" find nothing, though each is a field on a policy or shift.
- **Evidence:** `apps/web/src/app/app/settings/page.tsx:95-111`; `item-descriptions.ts`.
- **Recommendation:** Index setting names and keywords (the guide's `content.json` already lists every field) and link to the screen and section.
- **Acceptance:** "grace" returns Attendance Policies → Lateness and leaving early.

#### F-22: Master lists have no search or filter
- **Type:** UX.
- **Problem:** No search, status filter or pagination on Legal Entities, Branches, Departments, Designations, Grades, Shifts, Work Calendars, Holiday Calendars, Weekly-Off Patterns or Leave Types. Users is the only paginated list.
- **Evidence:** grep of those `page.tsx` files.
- **Recommendation:** Add name search and an "Active / Inactive / All" filter, defaulting to Active, starting with Departments and Designations, which grow fastest.

#### F-23: Deactivate dialogs are vague
- **Type:** UX.
- **Problem:**
  - Shift: "This shift will no longer be available for new activity."
  - Policy: "Existing assignments are unaffected."
  - Neither says the shift change is refused while active employees use it, or that an inactive policy keeps applying to its current followers.
- **Evidence:** `apps/web/src/app/app/shifts/[id]/page.tsx:891`; `apps/web/src/components/policy/policy-detail-page.tsx:640`; `apps/api/src/hrms/modules/organisation/exceptions.py:154`.
- **Recommendation:** State what continues and what stops, and show the active-employee count before the attempt.

#### F-24: The leave year start month is typed as a number
- **Type:** UX.
- **Problem:** The field reads "1 = January … 12 = December".
- **Evidence:** `leave-year-setting/page.tsx:142-145`.
- **Recommendation:** Use a month select.

#### F-25: Duplicate and buried navigation entries
- **Type:** UX.
- **Problem:**
  - "Rules by Group" and "Check a Person's Rules" open the same page; one redirects to a tab.
  - Attendance Periods appears in both the primary nav and Settings.
  - Setup lives under "Access & setup", next to Users.
- **Evidence:** `apps/web/src/app/app/policy-resolution/page.tsx`; `nav-items.ts`.
- **Recommendation:** See `SETTINGS_INFORMATION_ARCHITECTURE.md`.

#### F-26: Overtime "(note only)" fields and minute-based units are unclear
- **Type:** UX.
- **Problem:** "How it is paid (note only)" and "How often (note only)" do not say they are not used in calculation. Limits are entered in minutes ("Per week (minutes)").
- **Evidence:** `apps/web/src/components/overtime-policy/overtime-policy-version-form.tsx`.
- **Recommendation:** Use "For your records; not used in pay calculation" as help text. Accept hours and minutes (h:mm).

#### F-27: Mobile is missing the Settings guide, Attendance Emails and per-area progress
- **Type:** UX (parity).
- **Problem:** Mobile has broad settings parity, but no guide, no attendance-digest settings, and no module pages with "N of M set up".
- **Evidence:** `apps/mobile/lib/core/router/app_router.dart`; `apps/mobile/lib/core/nav/nav_entries.dart`.
- **Recommendation:** See `WEB_MOBILE_SETTINGS_PARITY.md`.

### P4: optional enhancements

| ID | Type | Enhancement | Evidence | Benefit |
|---|---|---|---|---|
| F-28 | OPP | **Starter configuration.** Registration creates roles only. It creates no shift, calendar, policy or leave type. Payroll alone seeds defaults on first use. Offer "Set up typical Indian office defaults": General shift, Sun weekly off, a calendar, a standard attendance policy, CL/SL/EL types with policies. Everything created as normal editable records, with a review screen. | `organisation/service.py` `register_company`; `payroll/service.py:10-13` | Cuts first-run setup from about 15 screens to a review. |
| F-29 | OPP | Side-by-side version comparison for policies and shifts (History tab shows a one-line summary per version). | `policy-detail-page.tsx` (history tab) | Easier audits and change review. |
| F-30 | OPP | Role descriptions on the Users page: what each fixed role can and cannot do. There is no role editor, by design. | `apps/web/src/app/app/users/page.tsx:102` | Fewer wrong role choices (see F-03). |

### Unverified risks (to test before relying on them)

| ID | Risk | What was seen | How to verify |
|---|---|---|---|
| R-01 | Deactivating a shift that only **future roster entries** use is allowed (the guard counts employee assignments), and the roster then points at an inactive shift. | `organisation/service.py:2418` (`_assert_master_not_in_use` checks assignments only); delete does count roster rows. | Integration test: roster next week → deactivate shift → resolve the schedule for that date. |
| R-02 | Deactivating a branch or department does not check policy assignments scoped to it. Probably harmless, since no active employees remain, but the assignments become orphaned. | `_assert_master_not_in_use` consults only `EmployeeAssignment`. | Query `policy_assignment` after deactivation; check how "Rules by Group" renders it. |
| R-03 | The effect of a leave-year change on existing balances, accrual and carry-forward is unknown (F-05). | No guard in `LeaveYearSettingService.upsert`. | Seed balances, switch CALENDAR→FINANCIAL, run accrual and year-end jobs. |
| R-04 | Pay-run behaviour for an employee with no salary assignment (an error row versus skipped) was not inspected. | `PayRunBlockedError` blocks approval on "employees with errors". | Pay-run integration test with one unsalaried employee. |

## Remediation phases

The phases are ordered by dependency. Each phase can ship on its own.

```mermaid
flowchart LR
  P1["Phase 1<br/>Fix wrong signals<br/>F-01 F-02 F-09 F-10 F-18 F-19 F-08 copy"] --> P2["Phase 2<br/>Unblock HR admins<br/>F-03 F-31 F-12"]
  P1 --> P3["Phase 3<br/>One readiness model<br/>F-06 F-07 F-17"]
  P3 --> P4["Phase 4<br/>Safe changes<br/>F-04 F-14 F-05 F-11 F-15 F-23"]
  P3 --> P5["Phase 5<br/>Guided setup<br/>F-16 F-28 F-13"]
  P5 --> P6["Phase 6<br/>Polish and parity<br/>F-20 F-21 F-22 F-24 F-25 F-26 F-27 F-29 F-30"]
```

### Phase 1: Stop the setup screens from giving wrong signals (small, backend-led)

- **What:**
  - Checklist correctness: F-01, F-02, F-09, F-10 (the counting part), F-18.
  - Remove the spec references (F-19).
  - Make the `CONFIG_ERROR` employee text true (the copy half of F-08).
- **Why first:** These are cheap and each one currently tells an admin they are done when they are not.
- **Acceptance:**
  - Checklist API tests cover each item with seeded partial setups.
  - The CI string check for `§` and "client spec" passes.

### Phase 2: Unblock HR administrators

- **What:** F-03 (read access to masters for HR), F-31 (admin navigation for HR admins who are also employees), F-12 (permission-filtered Settings on web).
- **Acceptance:**
  - An HR_ADMIN integration test places an employee and activates an onboarding case.
  - A web test shows the HR_ADMIN Settings hub with only openable cards.

### Phase 3: One readiness model

- **What:**
  - A server readiness endpoint that replaces `setup-progress`, the welcome dialog's steps and the item-status "needed" flags (F-06).
  - A people-gap report and a fuller "Check a person" (F-07).
  - A Payroll readiness group (F-17).
- **Design:** `RECOMMENDED_SETTINGS_EXPERIENCE.md` §3-§4.
- **Acceptance:**
  - Dashboard, Settings, `/app/setup` and mobile show identical numbers.
  - The gap report matches seeded scenarios.

### Phase 4: Safe changes

- **What:**
  - Impact statement and acknowledgement for back-dated publishes (F-04), and a policy impact preview (F-14).
  - Leave-year safeguards (F-05, after R-03).
  - Timezone lock messaging (F-11).
  - Duplicate warnings (F-15).
  - Clearer deactivate dialogs (F-23).
  - R-01 and R-02 verified, and fixed if real.
- **Acceptance:** Each listed action shows who and what it affects before confirmation, and tests cover the refusal paths.

### Phase 5: Guided setup

- **What:**
  - A single "Add employee" flow (F-16).
  - The setup hub with ordered stages (see the recommended experience document).
  - The optional starter configuration (F-28).
  - A decision on the profile's working days (F-13).
- **Acceptance:** A usability test with a first-time HR admin reaches "Attendance ready" for 5 employees without help, in under 30 minutes.

### Phase 6: Polish and parity

- **What:** Terminology (F-20), deep settings search (F-21), list search and filters (F-22), small form fixes (F-24, F-26), navigation clean-up (F-25), mobile additions (F-27), version comparison (F-29), role descriptions (F-30).

## Not for change

Keep these as they are:

- Fail-closed resolution (no guessed defaults).
- Draft → publish with effective dates.
- The calendar impact preview with a digest check.
- The master-data deactivation guard.
- Insert-new/close-previous assignments.
- Policy templates.
- The work-calendar guided setup.
- The decision that HR admins do not *manage* policies, shifts or org masters.
