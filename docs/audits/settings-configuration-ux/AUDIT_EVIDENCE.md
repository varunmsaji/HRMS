# Audit evidence

- **Date:** 2026-12-08
- **Branch:** `test`
- **Mode:** read-only. No application code, configuration or data was changed. The only files created are the 13 documents in this folder.

## 1. Method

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

## 2. Files and modules inspected

### API (`apps/api/src/hrms/`)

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

### Web (`apps/web/src/`)

| Area | Files |
|---|---|
| Settings and setup | `app/app/settings/page.tsx`, `settings/[module]/page.tsx`, `settings/guide/page.tsx` (size only), `setup/page.tsx`; `components/layout/nav-items.ts`, `sidebar-nav.tsx`; `components/settings/*`; `lib/settings/item-status.ts`; `lib/settings-guide/content.json` |
| First run | `components/company/welcome-setup-dialog.tsx`, `setup-checklist-card.tsx`; `app/app/dashboard/page.tsx`; `lib/auth/use-employee-mode.ts`, `landing.ts`; `app/register/page.tsx` (approval text) |
| Policies | `components/policy/new-policy-page.tsx`, `policy-detail-page.tsx`; `components/policy-assignment/publish-assign-dialog.tsx`, `check-employee-panel.tsx`; the four `*-policy-version-form.tsx` files (labels) |
| Masters and calendars | `app/app/{company,legal-entities,branches,departments,designations,grades,shifts,shifts/[id],work-calendars,holiday-calendars,weekly-off-patterns,attendance-geofences,attendance-periods,attendance-digests,leave-types,leave-year-setting,leave-combination-rules,statutory-leave-minimums,payroll/*,users,policy-assignments,policy-resolution}/page.tsx` (headers, dialogs, list tools); the `[id]` pages' deactivate dialogs |
| Employees and onboarding | `app/app/employees/page.tsx`; `components/employee/employment-panel.tsx`, `assignment-panel.tsx`, `assignment-form.tsx`; `app/app/onboarding/page.tsx`, `onboarding/[id]/page.tsx` |
| Shared | `lib/api/errors.ts` (`describeLifecycleError`) |

### Mobile (`apps/mobile/lib/`)

`core/router/app_router.dart`, `core/nav/nav_entries.dart`, `features/shell/settings_hub_screen.dart`, `features/onboarding/presentation/setup_screen.dart`, `features/organisation/domain/org_resources.dart` (header), `features/attendance/presentation/policy_setup_screen.dart` (header). The list of presentation screens was also reviewed.

### Prior documents read

`docs/audits/COMPANY_ADMIN_UX_AUDIT_2026-11-26.md` (in full).

## 3. Representative commands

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

## 4. Screens inspected in a browser

**None.**

- A local stack was running (web :3000, API :8000, Postgres :5432).
- The login page was opened in the in-app browser. The documented demo account from `apps/api/src/hrms/seed/constants.py` was tried twice and refused with "Invalid email or password". The local database does not contain the seeded demo company.
- No company was registered and no account was created. That would have written data, which this audit's scope forbids.
- There were no pre-existing Settings screenshots in `test-results/` or `apps/web/test-results/`. Playwright specs exist only for policy followers and the work calendar.

**Consequence.** Every statement about layout, spacing, overflow, contrast, focus order or mobile rendering is inferred from markup and is labelled that way. All behavioural findings come from code. Where a finding's runtime effect was not demonstrated, the register marks it "confirmed from code; not run in a browser" (F-03, F-31) or files it as an unverified risk (R-01 to R-04).

### Extra checks on the HR admin findings (F-03, F-31)

| Check | Result |
|---|---|
| Read every HR_ADMIN backfill migration in full, including the pattern-based `_CODES` migrations | None grants an `ORG.*` master code or `DASHBOARD.COMPANY.VIEW`. No migration mentions `DASHBOARD` or `ORG.BRANCH` at all. |
| Organisation permission-matrix test | Does not cover HR_ADMIN |
| A comment in `apps/web/src/lib/auth/landing.ts` assumes HR_ADMIN holds `DASHBOARD.COMPANY.VIEW` | The grants in code contradict it. The "verified in-browser" remark there refers to the employee and reporting-manager case. |
| One read-only `SELECT` (transaction set `READ ONLY`) against the local Postgres, through the API's own settings | **Inconclusive.** The connection role is subject to row-level security and sees 0 `role` rows. Nothing was written. |

Conclusion: F-03 and F-31 are confirmed from code (registration grants, migrations, route guards, web mode logic). The runtime check is still to do; see each finding's acceptance criteria.

## 5. Limitations and things not inspected

- **Platform admin console** (`apps/web/src/app/platform/*`, `modules/platform/*`): these files had uncommitted changes from another session and were deliberately left unread and untouched.
- **Rosters** (board, grid, schedule, publish validation) and **geofence** detail: surveyed only.
- **Notification preferences, integrations, security settings:** none exist (searched).
- **Automation Centre:** out of scope.
- **Leave-year change effect on balances** (R-03) and **pay run with an unsalaried employee** (R-04) were not traced to the end.
- **The Settings guide page** rendering was not reviewed. Its JSON content was.
- **Mobile:** route- and menu-level review only. Individual screen layouts were not read.

## 6. Pre-existing working-tree state

At the start there were uncommitted modifications and untracked files, mainly the platform admin role work and other audit folders. They were not made by this audit, and they were left exactly as found. Nothing was staged, committed or pushed, and no branch was switched.
