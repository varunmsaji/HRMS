# Test coverage audit (mobile)

## 1. Results from this audit

| Check | Command | Result |
|---|---|---|
| Static analysis | `flutter analyze` | **No issues found** (3.3 s) |
| Unit and widget suite | `flutter test --reporter compact` | **All tests passed: 1,664 passed, 2 skipped, 0 failed** (5 min 58 s) |
| Download probe (outside the repo) | `flutter test <scratchpad>/download_error_probe_test.dart` | Reproduced MOB-002 for 401, 403, 404 and 500 |
| Live contract test | `test/live/live_contract_test.dart` | **Not run.** Needs an isolated API and test credentials; refuses port 8000 by design |
| Device harness | `test/device/device_check_main.dart` | **Not run.** Needs an emulator or device |
| Release build | `flutter build apk --release` | **Not completed.** Stale local Gradle cache (E-09) |
| iOS build | n/a | **Not possible.** No macOS |

The 7 Dec parity audit reported 1,512 passed and 2 skipped. The 152 extra tests are **unattributed**. The 7 Dec document already lists `968ba58` and `1e26ec7` as unit-tested, and no mobile code changed after them. The likeliest cause is that the 7 Dec count was taken before those commits, but this was not proven.

## 2. What the suite covers well

There are 133 test files.

- **Auth and session:**
  - `core/token_refresh_test.dart`: the three outcomes of a refresh.
  - `login_test.dart`.
  - `router_navigation_test.dart`.
  - `surface_and_permissions_test.dart`.
  - `permission_matrix_test.dart`.
- **Errors:**
  - `core/api_error_handling_test.dart`.
  - `error_screens_test.dart`.
  - `error_exposure_guard_test.dart`, a static guard against raw messages.
- **Punch:**
  - `punch_controller_test.dart`.
  - `core/punch_idempotency_test.dart`.
  - `punch_location_flow_test.dart`.
  - `core/punch_location_payload_test.dart`.
  - `punch_warning_test.dart`.
  - `outside_shift_window_test.dart`.
  - Face and liveness tests: `active_liveness_*`, `face_*`.
- **Contracts:** `contract_fixtures_test.dart`, 679 fixtures generated from the API schemas and enforced in CI.
- **Concurrency:** `if_match_headers_test.dart`.
- **Approvals and decisions:** `approvals_test.dart`, `decision_centers_test.dart`, `request_screens_test.dart`.
- **Notifications:** `notifications_test.dart`, `notification_popup_test.dart`, `notification_tap_flow_test.dart`, `push_registration_test.dart`, `deep_link_test.dart`.
- **Visual:** golden tests for key screens and components. Theme isolation and contrast tests.

## 3. Gaps that let real defects through

| Gap | Defect it would have caught |
|---|---|
| No test of `ApiClient.download` with a non-2xx response | MOB-002 |
| No test of start-up with `/auth/me` failing (network or 5xx) and later recovery | MOB-003 |
| Approvals tests stub flat lists with no `approval_stage` | MOB-005 |
| Correction form tests do not compare options with the policy's allowed types | MOB-006 |
| Logout tests do not cover a failed `/auth/logout` or the cookie jar | MOB-007 |
| No test that persisted idempotency keys survive a restart | MOB-008 |
| No test of the plain-punch key on 502/503/504 | MOB-009 |
| No test that export files are cleaned up | MOB-010 |
| No `errorBuilder` or unknown-route test | MOB-014 |
| No `meetsGuideline` accessibility tests | MOB-024 |
| No contract fixtures for `NotificationRead`, `WeeklySchedule` or the decision-centre models | MOB-023 |
| No release-build CI job (Android or iOS) | MOB-001, MOB-004, MOB-019 |

## 4. Structural limits

- **Every test fakes the API.** Tests use `FakeApiClient`, or `ApiClient.withDio` with a stub adapter. Compatibility is established only by the generated fixtures, which test parsing but not endpoint paths, methods, query names or status codes. The live contract test would close that gap and is GET-only.
- **No device, camera, GPS or push tests run in CI.** The device harness fakes the API, GPS and sign-in. It is a manual tool.
- **No end-to-end test crosses mobile and API.** Example: punch on mobile, then see it on web.
- **CI runs `flutter analyze` and `flutter test` only.** Pinned Flutter 3.29.2, `.github/workflows/ci.yml:495-519`. It builds no artefact.

## 5. Tests the remediation requires

These are listed per phase in `REMEDIATION_ROADMAP.md`. The minimum is one regression test for each fixed MOB ID, as named in its register entry, plus:

- a release-build CI job;
- a run of the live contract test against an isolated API before each release.
