# Roles and permissions in Settings

**Sources:**

- default grants: `apps/api/src/hrms/modules/organisation/service.py` `register_company` and later backfill migrations in `apps/api/alembic/versions/`
- route guards: `require_permission(...)` on each router
- web visibility: `apps/web/src/components/layout/*`, `lib/auth/*`
- mobile visibility: `apps/mobile/lib/core/nav/nav_entries.dart`

Findings are referenced by register ID.

## 1. Who can do what (default roles)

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

## 2. Frontend versus backend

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

## 3. Problems by role

### Company admin

- A new company's only user. They have no employee record, so they cannot satisfy manager-stage approvals (documented in code).
- They also cannot approve a pay run they processed. A single-admin company is therefore blocked at payroll approval (F-17).

### HR admin

| Situation | Effect | Finding |
|---|---|---|
| Has an employee record (typical) | Employee-only sidebar on web | F-31 |
| No employee record | Full admin sidebar, but Settings shows every card. Most lead to "no permission". | F-12 |
| Placing, transferring or onboarding staff one at a time | Empty branch, department, designation, legal-entity, grade and shift lists. Spreadsheet import still works, because it resolves names on the server. | F-03 |
| Can manage calendars | Sees "Rules by Group", but policy kinds they can't manage are filtered out of coverage (`_coverage_kinds_for`). This is correct. | n/a |

### Reporting manager and branch manager

They have no Settings needs. On web they normally hold an employee record and land in employee mode, which is fine for a reporting manager. Branch managers lose their branch employee list on web for the same reason as F-31.

### Employee

There is no Settings access, which is correct. Configuration gaps reach them as `CONFIG_ERROR` days ("HR has been told", F-08) or refused leave and correction requests.

## 4. Recommendations

1. **Lookups for people who place staff (F-03).** Endpoints for legal entities, branches, departments, designations, grades and shifts should accept any of the `ORG.*.MANAGE`, `EMPLOYEE.CREATE`/`UPDATE`/`TRANSFER` or `ONBOARDING.*` codes, returning id, name and active flag only.
2. **Admin mode by capability (F-31).** Show admin navigation when the user can open at least one admin destination. Reuse the mobile `NavEntry` permission map in web so both apps agree.
3. **Permission-aware Settings (F-12).**
   - Filter module cards, items and checklist steps by the same map.
   - Where a user can read but not edit, show "View only, managed by your company admin."
4. **Role descriptions (F-30).** In the role dialog, show one sentence per role. For example, HR admin: "Runs people, onboarding, leave balances, calendars and payroll preparation. Cannot change attendance or leave rules, shifts or company structure."
5. **Second admin prompt (F-17).** The setup hub should recommend inviting a second admin or HR person before payroll.

## 5. Verification

- A permission-matrix test that walks each default role through every settings list endpoint. Assert HR_ADMIN can read the lookup endpoints but not manage them.
- A web test per role that snapshots the sidebar and Settings hub. An HR_ADMIN with `employee_id` shows Employees, Onboarding and Settings (calendars only).
- A parity test that web and mobile menus agree for each role.
