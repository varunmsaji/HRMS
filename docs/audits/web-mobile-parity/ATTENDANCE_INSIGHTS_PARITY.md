# Attendance insights parity

Audit date: 29 Nov 2026. Evidence is the current source on `test`. Nothing was run in a browser or on a phone.

## What both apps already do

Web page: `apps/web/src/app/app/attendance/page.tsx`.
Mobile screen: `apps/mobile/lib/features/attendance/presentation/attendance_insights_screen.dart`.

Shared, and backed by the same API:

- Focus-day rate, KPIs, comparison, distribution, trend, punctuality, weekday absence, department and branch breakdown, from `GET /v1/attendance/summary` (`apps/api/src/hrms/modules/attendance/summary.py`). Web reshapes it in `apps/web/src/lib/attendance/summary.ts`. Mobile reads it in `AttendanceRepository.attendanceSummary`.
- Pattern alerts from `GET /v1/attendance/pattern-alerts`.
- Six on-screen reports (daily, present/absent, late/early, hours, overtime, payroll attendance). The first five also have a server file. Payroll attendance is on-screen only on both (`SERVER_REPORTS` in `reports-panel.tsx`; `serverReports` in `attendance_export.dart`).
- Muster built from loaded days, plus a server file from `GET /v1/attendance/export/muster`.
- Headline figures open a person list. On the web that list is Who's In on the same page. On the phone, `_openTeam` pushes `/app/team-attendance` with `date`, `bucket`, `flag` and `missing`.

Both clients warn when the day list is truncated (web loads at most 10,000 days; mobile `daysMaxPages` is 20 × 500). The on-screen table and the server export can differ. Web states this in `REPORT_SOURCE_NOTE` (`reports-panel.tsx`). Mobile exports already use the server endpoints.

## How the web filters actually work

State: `DashboardFilters` in `apps/web/src/lib/attendance/dashboard.ts`.
Controls: `apps/web/src/components/attendance/dashboard/toolbar.tsx`.
URL: `parseFilters` / `serializeFilters`. The page initialises from `useSearchParams` and writes the query string back (`page.tsx` around the `serializeFilters` effect). Filters survive refresh and a shared link. They are not written to local storage.

Every population control is a **single** `<select>`, not multi-select. They combine with AND.

| Control | Query key on the page | Sent to summary, export and pattern alerts | What it matches |
|---|---|---|---|
| Department | `dept` = UUID or `unassigned` | `department_id` | Server: assignment in force **on that attendance date** (`SummaryFilters` docstring in `summary.py`). The Who's In list uses the employee's **current** directory department (`applyPopulationFilters`) |
| Branch | `branch` = UUID or `unassigned` | `branch_id` | Same split as department |
| Shift | `shift` | `shift_id` | `attendance_day.shift_id` |
| Employment status | `estatus` | `employee_status` | `Employee.status` (ACTIVE, PROBATION, and so on). This is not the attendance-day status |
| Legal entity, labelled "Company" | `entity` | **Not sent** | Period panels only. `summaryQuery` omits it. Comment on `legalEntityId`: "Scopes the attendance-period panels only — attendance days carry no company." Shown only when more than one legal entity is loaded |

`summaryQuery` (`apps/web/src/lib/attendance/summary.ts`) sends `date_from`, `date_to`, and, when set, `employee_id`, `shift_id`, `employee_status`, `department_id`, `branch_id`.

Pattern alerts reuse that query, drop the dates, and set `as_of` to the focus date (`page.tsx`, `patternQuery`).

Muster export and report export pass the same `summaryQuery` map (`MusterHeatmap.exportQuery`, `ReportsPanel.exportQuery`). Formats are csv, xlsx and pdf. PDF muster is refused past 62 days (`pdfRegisterError`). Any export past 366 days, or ending in the future, is refused (`exportWindowError`).

Drill filters (`bucket`, `flag`, `lateBand`, `weekday`, `scope`) are **not** sent to the summary. Charts stay on the whole filtered population. The person list is narrowed afterwards by `applyDrillFilters`.

Attendance-status dropdown and KPI clicks are focus-date drills (`scope` empty). Needs-attention items use `scope=range`. Late bands and weekday bars use `scope=window` (the fetched window, at least 14 days). Clicking the active drill again clears it (`drill()` in `page.tsx`).

### Late bands

Defined once for the UI in `LATE_BANDS` (`dashboard.ts`): 1–15, 16–30, 31–60, over an hour. The comment says these match `summary.py`. A day counts only when `is_late` is set and both check-in and check-out exist. Minutes below 1 are treated as 1. `PunctualityPanel` calls `onViewBand(band.key)` only when `count > 0`. The page then sets `flag=late`, `scope=window`, `lateBand=key`, switches to the Today list, and scrolls to it.

### Weekday bars

`WeekdayPanel` calls `onSelectWeekday(index)` only when `absent > 0`. Index 0 is Monday (UTC calendar date, `weekdayIndex`). The page sets `bucket=ABSENT`, `scope=window`, `weekday` to that index.

Chart totals come from the summary endpoint. The drill list is the days the page managed to load, then filtered. If the day fetch truncated, the list can be shorter than the chart. The page already shows that note. Parity means copying this, not inventing a second count.

## Why mobile does not filter

`AttendanceRepository.attendanceSummary` requests only `date_from` and `date_to` (`attendance_repository.dart`). `patternAlerts` sends `as_of` only. `musterExportPath` and `reportExportPath` (`attendance_export.dart`) send dates and format only.

`attendance_insights_screen.dart` has no department, branch, shift or employment-status state. Exports therefore cover every employee the caller's attendance scope can see.

`_openTeam` always uses the focus date. That matches KPI tiles. It does not match late bands or weekday bars, which count the whole window. Team attendance (`team_attendance_screen.dart`, route query `date`, `bucket`, `flag`, `missing`) is a single day. Opening it for a weekday bar would show the wrong population.

The backend does not need a change for department, branch, shift or employment status. Confirmed on:

- `GET /attendance/summary` (`router.py` `get_attendance_summary`)
- `GET /attendance/export/muster` (`export_muster_register`)
- `GET /attendance/reports/{report}/export` (`export_attendance_report`)
- `GET /attendance/pattern-alerts` (`get_attendance_pattern_alerts`)

Each builds `SummaryFilters` and resolves `visible_employee_ids` from `ATTENDANCE.VIEW` before counting. A filter cannot widen the caller's scope. Downloads set `Cache-Control: no-store` and the export services record an audit (router docstring: "Each download is audited"). Generation is synchronous: the handler returns the file bytes. There is no export job.

`employee_status` is a free string up to 25 characters on the API. The web only offers statuses present in the loaded directory. Mobile should do the same, not invent a list.

Do not add `legal_entity_id` to these calls. The API does not accept it on summary or export, and the web does not send it.

## Mobile UX

Do not copy the web toolbar. Use one control that fits a phone.

- App-bar action "Filter", with a count when any population filter is set.
- Modal bottom sheet, not a permanent form. Four single-selects: Department, Branch, Shift, Employment status, each with an "All" row and an "Unassigned" row for department and branch. Single-select because each API parameter accepts one value. Multi-select would be a new API.
- Chips under the app bar for what is active. A chip removes that one filter and reloads.
- Reset and Apply. Apply closes the sheet and reloads summary, pattern alerts and the day list. Do not filter the summary in Dart.
- Keep the filter in a Riverpod provider for this visit so a drill-down and back does not clear it. Web also puts filters in the URL. A go_router query is optional and not required for the first release. Do not persist filters across sign-out.
- Empty: the existing empty copy, plus "Nothing matches these filters" when the summary's focus headcount is zero because of a filter.
- Errors: the existing summary error card. A failed filter request must not leave the previous population on screen labelled as the new filter.
- The day list used for muster, reports and drills must run the same `applyPopulationFilters` rules as the web (current department and branch from the directory, shift and employment status on the day or employee). Summary cards follow the server, which uses the assignment on the date. That split already exists on the web. Document it in the sheet subtitle in one sentence so HR is not surprised. Do not "fix" it in this parity pass.

Department and branch option lists can come from the breakdown already on the summary (`by_department`, `by_branch`) plus an unassigned row, and shifts from `GET /shifts` if the caller can read them. If the caller cannot list shifts, hide the shift select, as the web hides it when `lookups.shifts` is empty (`ORG.SHIFT.MANAGE` on the web). Employment statuses come from employees already loaded for the directory. If that list is unavailable, hide the control rather than sending a guessed status.

## Filter-aware export

Change `musterExportPath` and `reportExportPath` to take the same query map as `summaryQuery`: dates, format, and any set `shift_id`, `employee_status`, `department_id`, `branch_id`. The export dialog already asks for period and format (`attendance_export_dialog.dart`). Pass the active filters through. Do not drop rows in Dart and then share that file. The server is the boundary.

The on-screen report table will still be the loaded days (possibly truncated). Keep the existing sentence that export can contain more rows. Once filters are sent, both the table's population filter and the file's query must be the same ids.

Payroll attendance stays without a server export, matching the web.

## Chart drill-down

Add a list reached from the punctuality bands and the weekday chart. Do not route these to `/app/team-attendance`.

Behaviour:

- Tap a band with count greater than zero. Title is the band label ("16–30 min"). Rows are loaded days in the fetched window where the port of `inLateBand` is true. Keep the active population filters.
- Tap a weekday bar with absent days greater than zero. Title is "Absent on Mondays" (and the other names). Rows are loaded days in the window whose bucket is ABSENT and whose weekday index matches.
- Paginate the list on the device (the days are already in memory). Web uses the Who's In pager, not a new API.
- Back returns to Insights with the filter provider intact.
- If `DaysCoverage.truncated` is set, show the same partial-data sentence the insights screen already has. Chart count and list length are then not promised to match, which is also true on the web.
- Port `LATE_BANDS` and `weekdayIndex` exactly, including "minutes below 1 count as 1" and Monday = 0 via the UTC date. Add a Dart test next to `test/metrics_parity_test.dart` with the same fixture the web and API already share, so the band a chart names is the band the list uses.

KPI tiles stay on Team attendance for the focus day. That path is already correct.

## Security

- Send filters to the server for every total and every file.
- Do not treat a hidden department as security. `resolve_visible_employee_ids` in the summary and export handlers is the boundary.
- Export stays synchronous and audited. No new permission.
- `employee_status` must be a value the UI offered, but the API will still ignore unknown employees outside the caller's scope.

## Files to change (when implementation is approved)

Mobile:

- `apps/mobile/lib/features/attendance/data/attendance_repository.dart` (`attendanceSummary`, `patternAlerts`)
- `apps/mobile/lib/features/attendance/domain/attendance_export.dart`
- `apps/mobile/lib/features/attendance/presentation/attendance_export_dialog.dart`
- `apps/mobile/lib/features/attendance/presentation/attendance_insights_screen.dart`
- New filter sheet and drill list under `apps/mobile/lib/features/attendance/presentation/`
- A small port of `inLateBand`, `LATE_BANDS` and `weekdayIndex`, with a parity test

No API, migration, or web change is required for parity. A web change would only be justified if the department "as-of date" versus "current assignment" split is later treated as a defect. That is out of scope here.

## Steps

1. Add the filter model and the query builder, with unit tests for the query string (including `unassigned` and omitted empties).
2. Thread it through summary, pattern alerts, day-list population filter, and both export paths.
3. Build the sheet, chips, empty and error states.
4. Add the band and weekday list, with the parity fixture.
5. Leave Team attendance's focus-day chips as they are.

## UNVERIFIED

- Pixel-level layout of the web toolbar "Show more" section was read from `toolbar.tsx`, not clicked.
- Whether a truncated day list has been seen in production with filters on was not measured.
