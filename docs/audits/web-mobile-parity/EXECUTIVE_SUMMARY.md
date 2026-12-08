# Web and mobile parity — executive summary

> **Updated 7 Dec 2026.** The body below is the 29 Nov audit. Where it conflicts with the current state, `CURRENT_STATUS_2026-12-07.md` wins: Phase 1 and the shift API fields are now committed, and the Automation Centre is a new web-only gap.

Date: 29 Nov 2026. Branch: `test` at `2cc4790` (`origin/test`). This is a code audit. No screen was exercised on a device or in a browser, and no application code was changed.

## Current assessment

The phone already does the day-to-day work of the web app: own attendance, team attendance, insights, six reports, pattern alerts, muster, export, leave, payroll, people, onboarding, rosters, and company setup. The remaining gaps are a small set of behaviours inside screens that already exist, plus a few tools that should stay on the web.

As of 29 Nov, uncommitted work was in the working tree. It has since been committed (7 Dec, `074cf1f`, `620d1e6`) but is not on `main`. It includes shift pick-list hours (`current_start_time` and related fields on `ShiftRead`) and shift-draft concurrency. Mobile must not be built against that response until it is committed and deployed. See `SHIFT_HOURS_PARITY.md`.

## Important missing capabilities

| Gap | Where it lives today | Backend change |
|---|---|---|
| Attendance population filters (department, branch, shift, employment status) on insights, pattern alerts and export | Web sends them. Mobile calls the same endpoints with dates only | None. `GET /v1/attendance/summary`, `/attendance/export/muster`, `/attendance/reports/{report}/export` and `/attendance/pattern-alerts` already accept the filters and re-apply the caller's attendance scope |
| Late-minute band and weekday chart drills | Web filters the loaded day list in place | None, if mobile filters the days it already loaded with the same rules. Do not open the one-day Team attendance screen: those charts count a multi-day window |
| Company login code on the company profile | Returned by `GET /v1/companies/current` as `login_code`. Web shows and copies it. Mobile loads the profile and does not render the field | None |
| Attendance email switches | `GET`/`PUT /v1/attendance/digest-settings` | None. Scheduling stays on Celery |
| Shift hours in pick-lists | Uncommitted web and API only | Already drafted, not released |
| Employee bulk import UI | API only. Neither client has a screen | A list-batches endpoint is missing if history is required. Upload, template, status and row errors already exist. There is no dry-run |

Legal entity is not an attendance-population filter. On the web it is labelled "Company" and scopes attendance-period panels only (`DashboardFilters.legalEntityId` is not part of `summaryQuery`). Copying it onto summary or export would be new behaviour, not parity.

## Keep on the web

Settings guide, first-login welcome dialog, company-dashboard growth chart, birthdays, department headcount table, and the platform console. The setup checklist, the rest of the company dashboard, and every company-user setting screen already exist on the phone. Detail: `INTENTIONAL_PLATFORM_DIFFERENCES.md`.

## Phone-only, and should stay there

Face punch with server-checked liveness, GPS punch checked by the server geofence, push notifications with unregister on sign-out, and one Approvals inbox that opens the existing leave, correction, overtime and onboarding screens. A web Approvals inbox is optional (P3). It is not required for the same business outcome. Detail: `MOBILE_SPECIFIC_CAPABILITIES.md`.

## Missing on both

Employee bulk import has no UI. The API imports asynchronously (max 1,000 rows, 5 MB, company-wide permission, per-row errors, a claim so the same batch cannot run twice). A second upload of the same file is a new batch and can create people again. Detail: `EMPLOYEE_BULK_IMPORT_AUDIT.md`.

## Recommended order

1. **P1, Flutter only.** Company login code. Attendance filters, filter-aware export, chart drill-down list. No API or database change.
2. **P2, Flutter only.** Attendance digest settings screen.
3. **P2, blocked.** Shift-hour labels, after the uncommitted API fields are released. Port `shiftOptionLabel`. Do not recompute times on the phone.
4. **P2, web first.** Bulk import UI that matches the API that exists (template, upload, poll, errors). A validate-then-confirm step and an import history list need new API work and should be a later decision.
5. **P3.** Unified Approvals on the web, only if reviewers want one queue. Do not add the platform console to the phone.

## Dependencies

- Filter export and chart drills depend on the filter state from P1, not on a backend release.
- Shift labels depend on the uncommitted `ShiftRead` fields. Do not start the Flutter change against the current released schema.
- Digest settings depend only on `ATTENDANCE.POLICY_MANAGE`, which the phone already uses for attendance policies.
- Bulk import history depends on a new list endpoint. The first UI does not.

## Phases

| Phase | Changes | Days (one engineer who knows this repo) |
|---|---|---|
| 1 | Flutter: login code, filters, export query, drill-down list, tests | 8 to 9 |
| 2 | Flutter: digest screen and menu entry | 1.5 |
| 3 | Flutter: shift labels, after the API is released | 1 |
| 4 | Web: import screen on the current API | 5 to 8 |
| Later | API dry-run and batch list, only if the upload-and-poll UI is not enough | 4 to 6, plus UI |
| Later | Web Approvals inbox | 3 to 5 |

Assumptions: no visual redesign beyond the new controls, no database migration in phases 1–3, estimates exclude device QA time and review. They are planning ranges from the size of the existing screens, not a measured velocity.

## Documents

1. `ATTENDANCE_INSIGHTS_PARITY.md`
2. `COMPANY_LOGIN_CODE_MOBILE.md`
3. `ATTENDANCE_DIGEST_MOBILE.md`
4. `SHIFT_HOURS_PARITY.md`
5. `INTENTIONAL_PLATFORM_DIFFERENCES.md`
6. `MOBILE_SPECIFIC_CAPABILITIES.md`
7. `EMPLOYEE_BULK_IMPORT_AUDIT.md`
8. `CROSS_PLATFORM_ARCHITECTURE.md`
9. `IMPLEMENTATION_ROADMAP.md`
10. `TEST_MATRIX.md`
