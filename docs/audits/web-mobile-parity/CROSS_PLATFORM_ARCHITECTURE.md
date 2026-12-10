# Cross-platform architecture

Audit date: 29 Nov 2026. The goal is the same business result on both clients, with layouts that fit each device. This pass compared contracts that the parity gaps depend on. It is not a second full endpoint census. Earlier parity notes (26 Nov 2026) claimed route-level coverage. This document records what was re-read for this audit, and what was not.

## Same contracts, already

- Auth cookies and bearer handling differ by platform (web cookie client, mobile token storage). Both call the same `/v1` auth routes: login, refresh, register, forgot and reset password, verify email, accept invite. **UNVERIFIED:** refresh and session-expiry UX were not clicked. Mobile router redirects to login when the session is gone (`app_router.dart` redirect). Web does the equivalent in its auth context. A side-by-side expiry test is in `TEST_MATRIX.md` and was not run.
- Permissions are strings such as `ATTENDANCE.VIEW` and `ORG.COMPANY.MANAGE`. Mobile hides menu rows (`nav_entries.dart`). Web shows more of the admin menu and lets the page get a 403. Both are safe because the API checks the permission. Mobile is stricter in the menu, which is fine.
- Data scope is server-side. Attendance summary and export call `resolve_visible_employee_ids` with the `ATTENDANCE.VIEW` scope. Clients must not filter "for security". They filter only to match what the user asked to see, inside that scope.
- Pagination: list endpoints use `page` and `per_page`. Attendance days are capped at 500 per page. Both clients page up to 10,000 rows and then say the list is truncated. Exports do not use that cap. They run a separate query for up to 366 days inside the same scope.
- Dates: attendance dates are `YYYY-MM-DD` civil dates. Weekday index is Monday = 0 from the UTC calendar date (`weekdayIndex` on the web). Shift pick-list times, once released, are `HH:mm` wall times on the shift version, not instants. Company timezone is used by the API to decide "today" (`business_today`). Clients must not recompute "today" from the device zone for attendance totals. Mobile already uses the company zone in several attendance screens (`businessToday`). **UNVERIFIED:** every mobile date label was not compared with the web for one company in a non-UTC zone.
- Errors: both clients prefer a stable message plus an `ERR-` reference (work landed 25 Nov 2026 on both). Raw exception text is not the contract.
- Downloads: `apiClient.download` on the web, `_client.download` on the phone, same paths for statements, muster, and reports. Share sheet versus browser download is the correct platform split.
- Offline: no general offline queue was found in this pass. Failed calls show an error and retry. **UNVERIFIED:** a full search for a local write queue was not done. Do not add offline punch replay as part of filter parity. A replayed punch is a security and idempotency problem of its own.
- Deep links: mobile routes mirror API `action_url` paths for leave, regularizations, overtime, onboarding, and payslips. Web uses the same path shape under `/app`.

## Duplicated rules that already caused drift

Attendance totals were moved to `GET /attendance/summary` so the two apps would stop counting rows differently. That split is done. What is still duplicated, on purpose, is the drill list:

- `applyDrillFilters`, `inLateBand`, `bucketOf`, and `weekdayIndex` run in the browser on loaded days.
- The chart numbers come from SQL in `summary.py`.

Mobile must port the drill helpers and keep a shared fixture test (`metrics_parity_test.dart` already exists for other metrics). It must not re-sum the summary.

Department and branch are also split, on the web, between SQL (assignment on that date) and the directory (current assignment) for the person list. Mobile has to copy both sides. Putting the directory filter into the summary request, or the reverse, would make the phone disagree with the web.

Shift hours must not be derived on the phone from start and end instants. The API will send the strings. See `SHIFT_HOURS_PARITY.md`.

Payroll attendance report totals are still computed on each client from loaded days (`report-basis.ts` and the mobile reports panel). The server export does not include that sixth report. Leave that as it is. Do not invent a seventh way to count payroll days.

## Filtering and sorting

Population filters for attendance are optional query parameters, one value each, AND-combined, applied in SQL, then intersected with scope. Drill filters are client-only. Sort on Who's In is client-side over the loaded page. Mobile Team attendance has its own sort and chips for one day. Insights drill-down should not invent a new sort. Match the web list's default (the existing Who's In order). **UNVERIFIED:** the exact default sort key was not copied out of `whos-in-panel.tsx` in this pass. The implementer should read that file and match it.

## What not to unify

- Do not build one component library shared by Next.js and Flutter.
- Do not add the platform session to the phone.
- Do not make mobile show every admin nav item the way the web sidebar does. Hiding unauthorized rows is the mobile rule (`nav_entries.dart` header comment: hiding is not security).

## Risks

- A phone export that forgets `department_id` will look like a security bug to HR even though the scope is still enforced. It is a correctness bug. Tests must compare the query string.
- Truncation: a filtered chart from SQL can show 40 late days while the drill list, built from 10,000 loaded rows, shows fewer. Both apps must say so. Hiding the note on the phone would be a regression.
- Shift schema (committed 7 Dec, not on `main`): a mobile model that requires the new fields will break against the released API. Keep the fields optional.
- Employee import partial commit: documented in `EMPLOYEE_BULK_IMPORT_AUDIT.md`. Not a client-contract issue until a UI exists.
