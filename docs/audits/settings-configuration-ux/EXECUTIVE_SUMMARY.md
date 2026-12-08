# Settings and initial company setup audit: executive summary

- **Date:** 2026-12-08
- **Type:** read-only, source-code audit of web, API and mobile. No screens were rendered (`AUDIT_EVIDENCE.md`).
- **Scope:** every Settings screen, the first-run setup journey, configuration dependencies, policies, roles, and web versus mobile.

## Overall assessment

The configuration *engine* is strong. Rules fail closed instead of guessing, policies are versioned with effective dates, calendar changes go through a real impact preview, and master data in use cannot be deactivated. The Settings *screens* are also better organised than most HRMS products: module pages list steps in setup order with live status, policies start from templates, and there is a written guide.

The weakness is the layer between the two: **telling a new admin what is actually ready**.

- The setup checklist leaves out what is required to place an employee, and counts things as done too early.
- Five different progress views disagree with each other.
- HR administrators are shut out of the lookups they need to do their own job.
- A first-time admin will hit a dead end at their first employee, and may be told setup is complete when nobody's attendance can yet be calculated.

None of this needs a business-rule change. The fixes are in readiness logic, permissions and wording.

## The biggest problems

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

## Major usability risks

- **Silent coverage gaps.** Gaps produce `CONFIG_ERROR` days that tell employees "HR has been told". Nothing tells HR, and the dashboard shows them as "incomplete" (F-08).
- **Leave looks set up when only one type is.** One covered leave type marks all leave as set up, and applications for the other types are refused (F-09).
- **Timezone locks without warning.** The timezone becomes unchangeable once attendance exists, and no form warns about this (F-11).
- **Weekly offs in three places.** They can be set in three places, and one of them (company working days) does nothing (F-13).

## Recommended direction

1. **Fix the wrong signals first.** This is cheap, mainly backend work: checklist items and counting, the spec references in the UI, and the false "HR has been told".
2. **Unblock HR admins.** Give them read access to the lookups they need, and decide admin navigation from what each user can open (as mobile already does).
3. **One server-side readiness model** that every surface renders. It covers organisation, working time, attendance, leave and payroll readiness, plus a per-person gap report.
4. **Safe changes.** Every change that affects calculated days shows who, which dates and which locked months are excluded, then asks for acknowledgement. Use the calendar impact preview as the pattern.
5. **Guided setup hub.** This is a dashboard with stages, not a wizard. Each step opens the real screen. It includes a single "Add employee" flow and optional starter defaults. After go-live it becomes "Setup & health".

Details: `RECOMMENDED_SETTINGS_EXPERIENCE.md`. Phases and acceptance criteria: `SETTINGS_REMEDIATION_ROADMAP.md`.

## Answers to the 17 questions

### 1. Is the current Settings section logically organised?

**Mostly yes.** Five modules, sections in setup order, live status, and search. The main problems:

- Attendance is overloaded (11 screens).
- The leave year and statutory minimums are hidden or out of order.
- Weekly offs are split three ways.
- Two cards lead to one page.
- The web hub is not filtered by permission.

See `SETTINGS_INFORMATION_ARCHITECTURE.md`.

### 2. Can a first-time HR administrator configure the company without assistance?

**Not reliably.** Templates, the work-calendar wizard and the guide get them far. However, they will:

- hit empty dropdowns at the first employee (F-01, F-16)
- see conflicting progress counts (F-06)
- possibly be told they are done while nobody is calculable (F-02)

An HR admin (rather than a company admin) cannot place staff one at a time, because the profile and onboarding pickers are empty. Only spreadsheet import, which matches names on the server, still works for them (F-03). An HR admin who is also an employee does not see the admin menu on web (F-31).

### 3. What is the correct sequence for initial setup?

1. Confirm timezone and currency.
2. Add the legal entity, then branches, departments and job titles.
3. Add the holiday list and the work calendar (guided), then shifts.
4. Publish the attendance policy (whole company), then the correction policy, then optionally overtime.
5. Set the leave year, then leave types, then statutory minimums, then one policy per type.
6. Add people *with* their job and placement.
7. Check everyone is covered.
8. Invite the team, including a second admin before payroll.
9. Set up payroll when the first pay month is near.

Rules should come before people because every employed day without rules becomes a `CONFIG_ERROR` day. See `INITIAL_SETUP_USER_JOURNEY.md` §4.

### 4. Which settings are mandatory and which are optional?

**Required for attendance:**

- timezone
- legal entity, branch, department, job title
- work calendar
- a shift (or an accepted no-shift rule)
- attendance policy
- employment and placement for each person

**Recommended:** the correction policy (without it, correction requests are refused) and holiday lists.

**Optional:** grades, overtime, geofences (unless the location check is on), and combination rules.

**Leave** needs the leave year, the types, and a policy for every type. **Payroll** needs verified statutory rates, salaries, a closed attendance month and two approvers. See `CONFIGURATION_DEPENDENCY_AUDIT.md` §5.

### 5. Which configuration dependencies are confusing or poorly communicated?

- Employee placement depends on four masters (F-01, F-16).
- Coverage: every person needs a calendar, policy and shift (F-07, F-10).
- One leave policy is needed per type (F-09).
- Statutory minimums block leave-policy publish, yet they are listed after leave policies.
- Payroll prerequisites appear only at pay-run time (F-17).
- Weekly offs: profile versus calendar versus pattern assignment (F-13).

### 6. Which pages should be consolidated?

- Weekly-off patterns into work calendars.
- "Rules by Group" and "Check a Person's Rules" into one "Who follows what" entry.
- The welcome dialog, dashboard banner, Settings banner and `/app/setup` into one Setup & health hub.
- Add employee, Employment and Assignment into one flow.

### 7. Which pages should be separated?

- Split the Attendance module into "Working time" (calendars, shifts, punch locations) and "Attendance rules" (the three policies and emails).
- Move Attendance Periods out of Settings; it is a monthly operation.
- Separate Users from Setup.

### 8. Which forms are unnecessarily complicated?

- **Company profile:** 25 fields, one Save, an unused working-days field.
- **Adding an employee:** three saves on two screens.
- **Policy editors:** not too complicated in rules, but they need a plain-language summary at the top and worked examples (leave accrual, the sandwich rule).

### 9. Which settings need contextual explanations?

The top ten are listed in `TERMINOLOGY_AND_HELP_IMPROVEMENTS.md` §3. The most important:

- "Who follows this policy?" and how precedence works
- "Rules start on" for a past date
- attendance result bands
- the missing-shift rule
- leave year types
- the sandwich rule
- carry-forward and encashment
- branch timezone

### 10. Where can users accidentally misconfigure the system?

- A back-dated policy publish (F-04).
- A leave-year change (F-05).
- Partial leave coverage (F-09).
- Employees with no shift (F-10).
- Duplicate departments, job titles, branches and legal entities (F-15).
- Changing the company's working days and expecting an effect (F-13).
- Deactivating a shift that future rosters use (R-01, unverified).

The full list is in `CONFIGURATION_DEPENDENCY_AUDIT.md` §7.

### 11. Are there missing configuration validations?

Yes:

- A leave-year change with existing balances (F-05).
- Duplicate-name warnings (F-15).
- Impact previews for policy publish and assignment (F-14).
- A coverage check before declaring a module ready (F-07).
- Roster and scope-assignment checks on deactivation (R-01, R-02, to verify).

### 12. Are settings permissions correct?

**On the server, yes.** Every settings route is guarded and there is no bypass. The defects are in how permissions fit together:

- HR admins lack read access to the lookups their employee and onboarding permissions depend on (F-03).
- Web admin navigation is keyed to a permission only Company admins hold (F-31).
- The web Settings hub is not filtered by permission (F-12).

The deliberate rule that HR admins do not *manage* policies or structure should stay. See `ROLE_AND_PERMISSION_AUDIT.md`.

### 13. Does the web and mobile experience make sense?

**Mostly.** Mobile has near-full parity and better permission filtering. Recommendations:

- Keep org masters, holidays, geofences, Check a person, users and period lock on mobile.
- Make policy, salary-structure and leave-year *editing* web-only, and view-only on mobile.
- Add the digest toggles and in-context help to mobile.

See `WEB_MOBILE_SETTINGS_PARITY.md`.

### 14. What should the ideal initial setup dashboard look like?

A full-page "Set up <company>" hub:

- One readiness bar per module.
- Seven stages, each with done, left, blocked (with the reason and a link), skipped or later.
- A people-gap line ("12 added · 9 ready · 3 have no shift [Fix 3]").
- An optional "starter settings" card.
- A "payroll needs a second approver" prompt.

Completion is computed live on the server, and web and mobile render the same data. A mock-up is in `RECOMMENDED_SETTINGS_EXPERIENCE.md` §2-§3.

### 15. What are the ten most important improvements?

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

### 16. What should be redesigned first?

The setup checklist and the readiness logic (Phase 1, then Phase 3). Every other surface depends on it: the dashboard, Settings, mobile and the future hub. It is mostly backend work and removes the most misleading signals. The HR-admin access fixes (Phase 2) run in parallel because they are independent and block real users.

### 17. What should remain unchanged?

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

## Documents in this audit

| File | Contents |
|---|---|
| `SETTINGS_INVENTORY.md` | Every settings screen, operation, permission and dependency |
| `INITIAL_SETUP_USER_JOURNEY.md` | Today's first-run journey, gaps, the recommended sequence and the improved journey |
| `SETTINGS_INFORMATION_ARCHITECTURE.md` | Current and recommended structure; consolidate and separate |
| `CONFIGURATION_DEPENDENCY_AUDIT.md` | Fail-closed rules, dependency diagram and matrix, readiness definitions, change safety |
| `SETTINGS_PAGE_UX_AUDIT.md` | Screen-by-screen review and cross-page consistency |
| `POLICY_CONFIGURATION_AUDIT.md` | Policy lifecycle, assignment, precedence, impact |
| `ROLE_AND_PERMISSION_AUDIT.md` | Role matrix, server versus client enforcement, role-specific problems |
| `WEB_MOBILE_SETTINGS_PARITY.md` | Availability and recommended mobile scope |
| `TERMINOLOGY_AND_HELP_IMPROVEMENTS.md` | Wording table and contextual help |
| `RECOMMENDED_SETTINGS_EXPERIENCE.md` | Target design: hub, readiness model, guided configuration, ongoing management |
| `SETTINGS_REMEDIATION_ROADMAP.md` | **Findings register** (F-01 to F-31, R-01 to R-04) and phased plan |
| `AUDIT_EVIDENCE.md` | Files, commands, browser attempt, limitations |

Implementation has not started and waits for separate approval.
