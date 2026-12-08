# Phase 1 implementation status (Flutter only)

> **Updated 7 Dec 2026.** Committed in `968ba58` and on `origin/test`. On 7 Dec `flutter analyze` reported no issues and `flutter test` passed (1,512 passed, 2 skipped). Still not tried on a device or against a running API. The "Nothing is staged or committed" line below is the 29 Nov state.

Date: 29 Nov 2026. Branch `test`, base commit `2cc4790`. Nothing is staged or committed.
Scope: login code, attendance filters, filter-aware export, chart drill-downs. No backend, database, web, VPS or deployment change.

| Stage | Feature | Status |
|---|---|---|
| 1A | Company login code on the company profile | Implemented, automated tests pass |
| 1B | Attendance filters (department, branch, shift, employment status) on summary, pattern alerts, both exports | Implemented, automated tests pass |
| 1C | Late-band and weekday drill-down lists | Implemented, automated tests pass |

None of it has been run on an emulator or a phone. Device QA is still required (see the end).

## 1A Company login code

- `company_profile_screen.dart`: a "Company code" card under the header, full code in a monospace selectable text, a copy button (`Clipboard.setData`, snackbar "Company code copied", and a fallback message if the clipboard throws).
- Shown only when the caller holds `ORG.COMPANY.MANAGE` and `login_code` is a non-blank string. The API already answers 403 to everyone else, so this is a second guard. Null, empty and blank values show no card.
- `buildProfilePatch` and the form spec are untouched, and a test proves `login_code` never reaches the PATCH.
- API reused: `GET /v1/companies/current`. No new permission, endpoint or storage.

## 1B Attendance filters and exports

- New `domain/attendance_filters.dart`: `AttendanceFilters` (single value each, combined with AND), `toQuery()` (the one place parameters are built), `applyPopulationFilters` (a port of the web function), option builders.
- Query parameters, as the API and `summaryQuery` on the web use them: `department_id`, `branch_id` (a UUID or the literal `unassigned`), `shift_id`, `employee_status`. A department or branch value that is neither is dropped, not sent. Legal entity is not a filter, as the audit found.
- Sent to: `GET /v1/attendance/summary`, `GET /v1/attendance/pattern-alerts`, `GET /v1/attendance/export/muster`, `GET /v1/attendance/reports/{report}/export`. Dates and `format` are unchanged. With no filters the requests are byte-for-byte what they were.
- Apply is server first: the summary and pattern alerts are requested for the new filters, and the filters are replaced only if that succeeds. On failure the sheet stays open with the reason and the old filters and figures stay.
- UI: a Filter action in the app bar (badge with the count), a bottom sheet with four single-select dropdowns each with an "All" row (department and branch also offer "Unassigned"), Reset, Apply, and removable chips with "Clear all". The export dialog names the active filters.
- Choices: departments and branches from the employee directory plus the summary breakdown (as the web's `groupOptions`), shifts from `GET /shifts` (only if the caller holds `ORG.SHIFT.MANAGE`), statuses from the employees loaded (offered only when there are two or more). A control with nothing to offer is left out.
- The directory (`GET /employees/directory/rows`) is read only when the sheet is first opened, or on reload while a department or branch filter is on. The first load makes no directory request (an existing test requires that).
- The lists of people (heatmap, reports, work hours) are narrowed from the loaded days by `applyPopulationFilters`, because `/attendance/days` takes no filters. This is what the web does. It was not changed.
- Kept as on the web, on purpose: department and branch **totals** follow the assignment on each day (server), the **lists** follow each person's current department and branch (directory). The sheet says so in one sentence. When the directory cannot be read, department and branch leave the lists alone rather than guess.

## 1C Chart drill-downs

- New `domain/attendance_drilldown.dart`: `lateBands` (same four bands as the API's `LATE_BANDS` and the web), `inLateBand` (late flag, both punches present, minutes below 1 count as 1), `absentWeekdayRows` (bucket ABSENT, Monday = 0 from the calendar date, via the existing `weekdayIndexIso`).
- New `attendance_drill_screen.dart`: title, date window, active filters, a count, "Show more" paging (25 at a time), tap a row for the day. Back returns to Insights with filters and range as they were.
- Insights: each late band with a count above zero is tappable; weekday bars with absences above zero are tappable (`ChartBar.onTap`, new, optional). `TotalsPunctuality.bands` now keeps the band `key`; `WeekdayStat` keeps the server `index`.
- The list is built from the loaded window (the range widened to at least 14 days), narrowed to the active filters, as the web's `scope=window`. The chart figure is the server's count over every record. The list is the days the phone loaded (up to 10,000), and the existing partial-data sentence is shown on the list when the load stopped early. The two are not presented as one count.
- KPI tiles still open Team attendance on the focus day. `team_attendance_screen.dart` and its routes are untouched.

## Files changed (all under `apps/mobile`)

Changed: `lib/core/forms/choice_sources.dart` (one public label helper), `lib/features/attendance/data/attendance_repository.dart`, `domain/attendance_export.dart`, `domain/attendance_totals.dart`, `presentation/attendance_export_dialog.dart`, `presentation/attendance_insights_screen.dart`, `presentation/attendance_reports_screen.dart`, `presentation/insight_charts.dart`, `lib/features/employees/domain/employee_directory.dart` (`DirectoryRow` keeps `department_id` and `branch_id`), `lib/features/organisation/presentation/company_profile_screen.dart`.

New: `domain/attendance_filters.dart`, `domain/attendance_drilldown.dart`, `presentation/attendance_filter_sheet.dart`, `presentation/attendance_drill_screen.dart`.

## Tests

New: `test/attendance_filters_test.dart` (29), `test/attendance_drilldown_test.dart` (18). Extended: `test/company_profile_test.dart` (+7 tests, 12 total).

Covered: each filter alone and combined; clearing one keeps the rest; reset; `unassigned`; invalid values dropped; query for muster and every server report with dates; no-filter requests unchanged; summary and pattern alerts receive the filters; a failed apply keeps the old filters; filters survive a range change; export carries filters; empty population message; controls hidden when the caller cannot list shifts or employees; every band boundary (1, 15, 16, 30, 31, 60, 61); null and zero minutes; open day and not-late day excluded; the shared parity fixture (`api/tests/fixtures/attendance_metrics_parity.json`); weekday matching including a year end; drill from the screen with a filter on; paging; empty list; truncation note; band or weekday with a zero count is not tappable; login code visible, hidden, copied, blank, 403, never in the PATCH.

Commands, run from `apps/mobile` with `~/flutter/bin` on the path:

```
flutter test test/company_profile_test.dart          # 12 passed
flutter test test/attendance_filters_test.dart       # 29 passed
flutter test test/attendance_drilldown_test.dart     # 18 passed
flutter analyze                                      # see the delivery report
flutter test                                         # see the delivery report
```

## Deviations from the audit

1. Test fakes: three existing test files (`attendance_pulse_test.dart`, `attendance_insights_test.dart`, `attendance_export_test.dart`) implement `AttendanceRepository` by hand. Adding the optional `filters` parameter to `attendanceSummary` and `patternAlerts` made their overrides invalid, so those signatures (and one import) were updated. No assertion was changed.
2. The audit said directory data feeds the person lists. It is loaded lazily (first sheet open) instead of on every load, to keep the first load as cheap as before.
3. Employment status choices need `GET /employees`, which the screen already read for names. That read now also feeds statuses; the separate name loader was replaced by it (same label helper).

## Remaining limitations

- Person lists under a department or branch filter need the employee directory (`EMPLOYEE.VIEW_ALL`). Without it those two filters change the totals but not the lists, as on the web.
- Only the first 2,000 employees in the loaded days are looked up in the directory, the web's ceiling.
- Filters live for the visit to the screen. They are not in the URL and are not saved across sign-out.
- The drill list is limited by the 10,000-day load, so it can be shorter than the chart figure.
- Employee status values are shown from the loaded employees; an unusual value is shown title-cased.

## Device QA still required

Nothing was run on a device or emulator. Check on a small and a large Android screen: the Filter sheet with a long department list and large text; chips wrapping; applying with the network off; the export file actually contains only the filtered rows (compare with an unfiltered export); band and weekday taps (bar tap targets are 34 px wide); the copy button on the company profile; session expiry while the sheet is open.
