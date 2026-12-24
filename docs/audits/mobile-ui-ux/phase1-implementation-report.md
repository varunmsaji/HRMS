# Mobile UI/UX — Phase 1 implementation report

Branch `test`, HEAD `bc12bf6`. Nothing is staged, committed, pushed or deployed. No goldens were regenerated.

**Status: all 5 items implemented. Item 5 (approval button size) was done afterwards, once the file's owner confirmed no one else is working in it (see the Item 5 addendum at the end).**

## 0. Repository state and conflicts

- The tree already held 113 uncommitted paths from other work: the icon-registry migration, theme and test-font changes, ~70 golden PNGs, and a few `apps/web` files. I did not touch any of them.
- **The original audit is not at `docs/audits/mobile-ui-ux/`.** The closest document is `docs/audits/mobile-production-readiness/UI_UX_AUDIT.md`. The findings below come from reading the code, not from that audit.
- **Item 5 blocker.** The `Size(0, 44)` Approve/Reject buttons are in `lib/core/requests/decision_center_view.dart` (`DecisionCardFooter`, lines 397 and 405). Both are **added lines in another developer's uncommitted diff**, not committed code, so the 44 dp is part of their in-progress footer redesign and they are the right person to set it to 48. I did not edit the file. `request_screens.dart` and `app_theme.dart` are also dirty.
- The other approve/reject surfaces I checked are not below 48 dp. `shift_swaps_screen.dart` and the `request_screens.dart` buttons use theme buttons, and the theme minimum is 48 (`EmployeeTokens.minTarget`). `leave_application_detail_screen.dart`, `onboarding_case_detail_screen.dart`, `face_enrollment_admin_card.dart` and `approvals_screen.dart` are clean in git and set no explicit button size, `shrinkWrap` or tap-target override (only `SizedBox` spacers). I did not measure any of these in a widget test or on a device.
- **Icon-guard failure is not mine.** `app_shell.dart` has 14 direct `Icons.*` references against a baseline of 12 (see §7).

## 1. Initial findings (from code inspection)

| Area | Finding |
|---|---|
| Home reads | The target is `lib/features/home/presentation/employee_home_screen.dart`, not `features/shell/`. It read every section with `.valueOrNull`. A failed leave, corrections or approvals read looked the same as "nothing pending". The punch card already had its own retry. |
| Leave balance | Home has no leave-balance card. `homeBalancesProvider` only supplies leave-type names. The "Couldn't load leave balance" example in the brief therefore has no card to attach to. |
| Connectivity and caching | No connectivity package and no response cache exist. Riverpod keeps the previous value while a refresh is in flight or has failed. `ApiClient` already separates `NetworkError` (no response) from `ApiError` (an HTTP response). |
| Time | Times were 12-hour everywhere except `formatClock24` calls in `today_status_panel.dart` (4), Home (2) and `raise_correction.dart` (2). `face_enrollment_window.dart` had its own copy of the 12-hour code. Nothing followed the device setting. |
| Profile | `_Header` took `onProfile` and `name` and ignored both. The profile route `/app/me` exists, but Home had no visible way to it. |
| Approval buttons | 44 dp in the decision-center footer. See §0. |

## 2. Files changed

New:
- `lib/core/api/server_reachability.dart`
- `lib/core/device_clock_sync.dart`
- `lib/features/home/presentation/home_section_state.dart`
- `test/home_failure_states_test.dart` (26 tests)
- `test/server_reachability_test.dart` (8 tests)
- `test/time_format_preference_test.dart` (8 tests)

Edited:
- `lib/core/api/api_client.dart`: two one-line hooks.
- `lib/core/time.dart`
- `lib/main.dart`: the `builder` is wrapped in `DeviceClockSync`.
- `lib/features/home/presentation/employee_home_screen.dart`
- `lib/core/widgets/employee/today_status_panel.dart`
- `lib/features/attendance/presentation/raise_correction.dart`
- `lib/features/attendance/domain/face_enrollment_window.dart`
- `test/correction_prefill_test.dart`: one assertion changed (see §6).

## 3. Changes

**Item 1, Home failure states.**
- Each of leave requests, attendance corrections and approvals count is now loaded, empty or failed, and the three are told apart.
- A failure shows "Couldn't load your leave requests." (or "…attendance corrections." / "…approvals."), with a Retry button of at least 48×48 dp.
- Retry invalidates only that provider. Tests assert the other reads are not repeated.
- A failed read never renders a default number.
- If a refresh fails while an earlier value is held, the old value stays on screen and a "Couldn't refresh. Showing earlier data." card with Retry appears at the top of Home. This is the stale state. It works for HTTP errors too, where the connection notice does not fire. A test loads once, makes the next read return 500, and checks the data stays, the notice shows and Retry recovers.
- While loading nothing is drawn, as before.
- Not changed: employee name (the greeting falls back to "Good morning"), work profile (the shift pill is omitted; an existing test asserts that) and payslip. No card depends on them failing.

**Item 2, connectivity and freshness.**
- `ServerReachabilityTracker` records what real requests did: any HTTP response means reachable, and no response at all means unreachable.
- The Home notice appears only when a request got no response. It says "Can't reach the server" and "What you see may be out of date."
- "Last updated h:mm" appears only when a real 2xx has been seen. It is shown in the company zone. With no success on record, no time is shown.
- While a re-read is in flight it says "Reconnecting…".
- Listeners are notified only when the state flips, not on every request.
- An HTTP 500 is **not** reported as offline.
- No dependency was added. A platform connectivity package reports whether an interface is up, not whether the API is reachable, and adding one needs approval.
- There is no response cache, so no cached-data claims are made.
- No offline punch queue was added.

**Item 3, time formatting.**
- `formatHourMinute` is now the one place an hour and minute become text. It follows the device 12/24-hour setting, or an explicit `use24Hour` argument.
- `DeviceClockSync` copies `MediaQuery.alwaysUse24HourFormat` into a module-level flag. A screen already open picks up a changed setting on its next rebuild.
- **Exports are unaffected.** `lib/core/export`, `attendance_export.dart`, the payslip and employee-directory export code do not import `time.dart`; attendance exports are produced and downloaded as files, not formatted on the phone. The only caller outside screen text is `ReportColumn.render` in `attendance_reports.dart`, which feeds on-screen report rows only. So no formatted time leaves the device, and nothing there depends on the phone's 12/24-hour setting. (Checked by search, not by a guard test.)
- The eight `formatClock24` calls were switched to `formatClockTime(withZone: false)`, so the 24-hour/12-hour mix on Home and the today panel is gone. `formatClock24` is kept as an explicit 24-hour formatter.
- The face-enrollment deadline reuses the shared formatter and stays on phone-local time on purpose, as before.
- Zone handling is untouched. The company zone still decides which wall clock is shown. No stored timestamp, attendance calculation or payroll date logic changed.

**Item 4, profile access.**
- A 48 dp avatar button was added to the Home header, labelled "Your profile". It opens the existing `/app/me` route, and no second profile screen was created.
- It opens the route with `push`, as Settings does, so Back returns to Home. (Home's existing unused callback used `go`, which would have dropped Home from the stack.) A test checks Back returns to Home.
- The no-employee-record Home draws the same header, so that account gets the button too; `ProfileScreen` already handles a null employee id, and a test covers it. An approver account gets the same button (tested).
- It shows the employee's initial, or "Me" until the name loads or when the account cannot read it.
- It uses no icon, so the icon registry is unaffected.
- Auth behaviour is unchanged.
- My first version exposed a "button" with no tap action to screen readers. The new test caught it and it is fixed.
- The change is to the **employee** Home only. The employer dashboard (`dashboard_screen.dart`) has its own header and was not touched.

**Item 5, approval buttons.** Not done. See §0.

## 4. API and provider changes

None to endpoints, repositories, providers or contracts. The only change under `core/api` is two lines in `ApiClient` that report request outcomes to the tracker.

## 5. Accessibility

- Retry buttons and the profile button are at least 48×48 dp at 320, 360 and 412 dp wide and at text scale 1.0, 1.3 and 2.0.
- The error card and the connection notice are live regions, so a screen reader announces them. Retry carries the section name in its label.
- The profile button has a tooltip and a screen-reader label with a tap action.
- Not verified: contrast ratios, real TalkBack or VoiceOver behaviour, and keyboard focus order. All checks were widget tests, not a device.

## 6. Responsive testing

- The 9-cell width × text-scale matrix on the error cards is in `home_failure_states_test.dart`. It checks for no overflow and a minimum Retry size.
- The existing Home responsive tests also pass.
- Approval screens were not tested at any size, because of the blocker.

## 7. Test results (run in `apps/mobile`)

| Check | Result |
|---|---|
| `flutter analyze` | No issues. |
| New tests (42) | All pass: 26 in `home_failure_states_test.dart`, 8 in `server_reachability_test.dart`, 8 in `time_format_preference_test.dart`. |
| `test/employee_home_test.dart` and `test/time_test.dart` | Pass, 50 passed and 1 skipped (the skip is old). |
| Full suite, final run | 1843 passed, 50 skipped, 1 failed. |

The one failure is **pre-existing and not mine**: `icon_registry_guard_test.dart` reports `lib/features/shell/app_shell.dart` with 14 direct `Icons.*` references against a baseline of 12. That file is in the other developer's uncommitted work. I did not re-run it against a clean checkout, because stashing is not allowed.

My changes caused one failure on the first full run. `correction_prefill_test.dart` asserted a 24-hour "09:02" in the correction note. I changed that existing test to cover both the 24-hour and 12-hour device settings. That is a deliberate behaviour change. Please confirm you want the note to follow the device.

Golden tests ran and passed (`screens_golden_test.dart` cases such as `today_panel_states` appear in the run, not as skips), and none were regenerated. I did not check whether the golden images contain any of the times I changed, so passing does not prove those images are unaffected.

## 8. Screenshots and golden comparisons

None captured. I did not run the app on a device or emulator.

## 9. Remaining issues

1. **Approve/Reject at 44 dp** in `decision_center_view.dart`. Raise `minimumSize` to 48 once the other developer's footer change is committed, or coordinate with them. Duplicate-tap and loading guards need a test at that point.
2. Home face-status failure: `homeFaceStatusProvider` failing hides the face-setup card, and `faceRequired` stays at its default. I did not change this, as it is punch-business logic. It needs a decision on whether a plain punch is allowed when face status is unknown.
3. A changed device 12/24-hour setting reaches already-open screens only on their next rebuild.
4. The connection notice is on Home only. Other screens show their own errors as before.
   A request that connects but then times out (`receiveTimeout`) is also reported as "Can't reach the server", because `ApiClient` raises `NetworkError` for it too. The server was reached but slow, so the wording is slightly off. Separating the two needs a change to the `NetworkError` type, which I did not make.
5. `employee_home_screen.dart` still uses direct Material icons in older code, as it did before. I added none.
6. I did not run the full golden set against the changed time formats. If any golden shows a 24-hour time from the old code, it will need an approved regeneration.

## 10. Recommended next phase

1. Resolve the decision-center footer and finish item 5, with a test for 48 dp, duplicate taps and permission-denied states.
2. Use the reachability notice on the other employee screens.
3. Decide the face-status-unknown behaviour (item 9.2).
4. Only if product wants it: caching and offline reads. Offline punching stays out until product and backend agree.

## Addendum: item 5 (approval buttons)

The user confirmed there is no other developer, so the uncommitted `decision_center_view.dart` changes were treated as the user's own work and edited in place.

- `DecisionCardFooter` in `lib/core/requests/decision_center_view.dart`: Reject and Approve `minimumSize` raised from 44 to 48 dp. Nothing else in the file changed: behaviour, permission gating (no callbacks means no buttons), the outlined-red versus filled distinction and the swipe shortcut are as before. The footer is used by the leave and attendance-correction decision centers.
- New `test/decision_footer_targets_test.dart` (13 tests): both buttons at least 48 dp at 320, 360 and 412 dp and text scale 1.0, 1.3 and 2.0 with no overflow; each button calls its own callback once per tap; no Approve/Reject without callbacks; button kinds stay distinct; both have screen-reader labels.
- Not covered by a new test: loading and duplicate-submit guards. They live in the screens' decide flow (a confirmation step opens first), which I did not change; `decision_centers_test.dart` still passes.
- Full suite after the change: 1856 passed, 50 skipped, 1 failed (the same `icon_registry_guard_test` on `app_shell.dart`). `flutter analyze` is clean.
