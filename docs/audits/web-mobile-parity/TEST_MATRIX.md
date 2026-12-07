# Test matrix

Audit date: 29 Nov 2026. None of these were executed for this audit. "Exists" means a test file was seen in the tree. Device and browser rows are plans, not results.

## Already in the tree (do not weaken)

| Area | Where | What it locks |
|---|---|---|
| Web filter query and department ids | `apps/web/src/lib/attendance/dashboard.test.ts`, `summary` tests, `apps/web/src/app/app/attendance/page.test.tsx` | `department_id`, `unassigned`, drill scope, pattern-alert query |
| Web export paths | `apps/web/src/lib/attendance/export.test.ts` | Muster and report URLs include filters and format. Window and PDF limits |
| Web band and weekday clicks | `insight-components.test.tsx` | Band key `16_30`, weekday index, zero-count bars are not buttons |
| Web digest save | `apps/web/src/app/app/attendance-digests/page.test.tsx` | PUT body |
| Web company code | `apps/web/src/app/app/company/page.test.tsx` | Code is shown with a copy control |
| Shift labels | `apps/web/src/lib/shift/label.test.ts` (untracked) | Fixed, flexible, unpublished. Not on `test` until committed |
| Mobile metrics | `apps/mobile/test/metrics_parity_test.dart` | Shared attendance figures with the web fixture |
| API summary and export | attendance integration tests (not re-run) | Scope and filters on the server |
| API import | employee import tests (not re-run) | Row cap, duplicates, claim-once |

## Web — keep current behaviour

| Case | Expect |
|---|---|
| No new filter params | Summary request unchanged |
| Department and branch together | Both ids on summary, pattern alerts, muster export, and report export |
| Legal entity selected | Period panels change. Summary URL does not gain `legal_entity_id` |
| Employment status | `employee_status` sent. Attendance-status dropdown still sets `bucket` only |
| Late band click | Who's In shows complete late days in that band over the window. Click again clears |
| Weekday bar click | Absent days on that weekday in the window |
| Export with a filter | File request includes the same ids as the summary. Not asserted by downloading a real file in this audit |
| Caller without `ATTENDANCE.VIEW` | 403, no file |
| Digest page | Unchanged PUT shape |
| Company code card | Still visible to company managers, still absent when null |

## Mobile — to add with the work

| Case | Expect |
|---|---|
| Filter sheet Apply | Summary, pattern alerts, and day load include the ids. Empty values omitted |
| Unassigned department | `department_id=unassigned` |
| Reset | Requests return to dates only |
| Chip remove | One param dropped, others kept |
| Export while a department is selected | Muster and report paths include `department_id`. Format and the 62-day PDF rule unchanged |
| Export with no filter | Paths match today's `attendance_export.dart` |
| Late band tap | List uses the port of `inLateBand`. A band with count 0 does not navigate |
| Weekday tap | Monday is index 0. List is absent days in the loaded window, not Team attendance for today |
| KPI tile | Still opens Team attendance for the focus day |
| Truncated day load | Drill list shows the partial-data note |
| Company code present | Shown, copy control present, not on the edit payload |
| Company code null | Block hidden |
| User without `ORG.COMPANY.MANAGE` | Company screen still redirected |
| Digest load and save | PUT sends both booleans. Deployment off shows the note and still saves |
| User without `ATTENDANCE.POLICY_MANAGE` | Digest row hidden. Direct route redirects |
| Shift label, after API release | Same strings as `label.test.ts`, including overnight `22:00–06:00` with the ends not swapped |
| Small width and large text | Filter sheet and code row usable at a narrow width. This needs an emulator. **Not run** |
| Session expiry mid-filter | Existing login redirect. **Not run** |
| Network failure on Apply | Error state, previous filter not presented as the new result |

## Backend — existing, re-run when those areas are touched

| Case | Expect |
|---|---|
| Summary with `department_id` and a caller whose scope is a branch | Counts stay inside the scope even if the department spans other branches |
| Export with a filter | Rows match the summary population for the same query. Audit row written. `Cache-Control: no-store` |
| `employee_status` that matches nobody | Empty population, 200, not 500 |
| Pattern alerts with the same filters | No employee outside the summary population |
| Digest PUT | Audit `ATTENDANCE_DIGEST_SETTINGS_CHANGED`. Next digest run reads the flag. Schedule itself is not a unit test |
| Import second delivery of the same batch id | Claim skips. No duplicate employees |
| Import second upload of the same CSV | New batch. Rows with a colliding code or email error. Rows with neither can create again. This is current behaviour and must be stated in the UI |
| Import branch-restricted caller | 403 `BRANCH_RESTRICTED_IMPORT` |
| Import over 1,000 rows or 5 MB | Rejected before employees are created |

## End-to-end journeys (not run)

Same company, same day, web and phone side by side. Compare API responses, not screenshots of totals.

| Actor | Journey | Same outcome |
|---|---|---|
| Company admin | Open company profile | Both show the same `login_code` once the phone work ships. Until then, only the web shows it |
| HR with `ATTENDANCE.VIEW_ALL` | Filter Engineering, this month | Summary `focus` and `by_department` match. Export row set matches the unfiltered export intersected with that department. Phone must match the web's summary JSON, not a hand count |
| HR | Tap the 16–30 min band | The employee ids on the web list and the phone list match for the days both clients loaded. If one client truncated, the note is visible and the sets may differ |
| HR | Turn off the manager daily digest | `PUT` body identical. A later digest run sends nothing for that kind. Do not wait for 11:00 in this test. Call the service or the task in the API test suite |
| Employee | Sign in with company code and employee ID | Unchanged. The code they type is the one on the profile |
| Reporting manager without `ATTENDANCE.VIEW_ALL` | Open insights | Menu rule today requires `ATTENDANCE.VIEW_ALL` or `EMPLOYEE.VIEW_ALL` (`nav_entries.dart` `_teamView`). Do not widen that while adding filters. **UNVERIFIED against a live role assignment:** the default reporting-manager role does not hold `ATTENDANCE.VIEW_ALL` (`organisation/service.py`). Branch managers hold `EMPLOYEE.VIEW_ALL` and can open the screen |
| Operator | Platform console | Web only. No mobile case |

## Device statement

No emulator, no handset, and no browser session was used. Passing this matrix on CI widget tests is not device-level validation.
