# Mobile bug and finding register

Audit date: 8 Dec 2026. Repository `HRMS` on `test` at `341fe9d`, the same commit as `origin/test`. Every other document in this folder refers to findings by the IDs below and does not restate them.

## How to read this register

**Priority** follows the brief: P0 Critical, P1 High, P2 Medium, P3 Low, P4 Improvement.

**Verification status**

| Status | Meaning |
|---|---|
| Confirmed (executed) | Reproduced by running code in this audit |
| Confirmed (code path) | Followed line by line through mobile and API source. Not run on a device |
| Confirmed (configuration) | Read directly from build or platform configuration |
| Suspected | The code suggests a defect, but a server-side guard may prevent the harm. Needs a running API |
| Risk | Not a defect today. It becomes one under a stated condition |

The totals count only Confirmed findings. Suspected and Risk items are listed but not counted.

## Totals

| Priority | Confirmed | Suspected / Risk (not counted) |
|---|---|---|
| P0 | 0 | 0 |
| P1 | 4 | 0 |
| P2 | 6 | 0 |
| P3 | 9 | 2 |
| P4 | 2 | 1 |

No P0 was found. That does not mean no P0 exists: authorization and tenant isolation were checked only in the mobile code and by reading the API source. See `SECURITY_AND_PRIVACY_AUDIT.md`.

## Index

| ID | Priority | Status | Title |
|---|---|---|---|
| MOB-001 | P1 | Confirmed (configuration) | Android release build cannot be distributed |
| MOB-002 | P1 | Confirmed (executed) | File downloads save HTTP error bodies as the file and skip token refresh |
| MOB-003 | P1 | Confirmed (code path) | A failed profile load at start-up leaves the app without a profile until it is restarted |
| MOB-004 | P1 | Confirmed (configuration) | iOS cannot be built or receive push as configured |
| MOB-005 | P2 | Confirmed (code path) | Approvals inbox and Home count include requests the viewer cannot decide |
| MOB-006 | P2 | Confirmed (code path) | The correction form offers types the employee's policy will always refuse |
| MOB-007 | P2 | Confirmed (code path) | Signing out while offline leaves a valid 30-day refresh credential on the phone |
| MOB-008 | P2 | Confirmed (code path) | Punch and leave idempotency keys live only in memory |
| MOB-010 | P2 | Confirmed (code path) | Exported payroll and attendance files stay in the cache after sign-out |
| MOB-011 | P2 | Confirmed (configuration) | No native crash, ANR or release-health monitoring |
| MOB-009 | P3 | Confirmed (code path); harm Suspected | A 502/503/504 response on a plain punch or leave submit is treated as final |
| MOB-012 | P3 | Confirmed (code path) | Push content shows on the lock screen and keeps arriving after the session expires |
| MOB-014 | P3 | Confirmed (code path) | Unknown routes fall through to go_router's default error page |
| MOB-015 | P3 | Confirmed (code path) | Approvals inbox makes one request per employee and miscounts the user's own requests |
| MOB-016 | P3 | Confirmed (code path) | Approve and Reject dialogs show no in-flight state |
| MOB-017 | P3 | Confirmed (code path) | Employee-specific notifications open the employee list |
| MOB-018 | P3 | Confirmed (code path) | The long-lived refresh token is less protected than the short-lived access token |
| MOB-019 | P3 | Confirmed (executed) | Release build warns about an NDK version mismatch |
| MOB-022 | P3 | Confirmed (code path) | Session expiry during a form discards what the user typed |
| MOB-013 | P3 | Risk | Token emails can link to an unverified custom URL scheme |
| MOB-023 | P3 | Suspected | Weekly schedule meaning after `074cf1f` is not verified on mobile |
| MOB-020 | P4 | Confirmed | Dependencies and the Flutter SDK are well behind current releases |
| MOB-021 | P4 | Confirmed | Remaining web-to-mobile gaps |
| MOB-024 | P4 | Risk | No automated accessibility guideline checks |

---

## P1 findings

### MOB-001: Android release build cannot be distributed

- **Module / role:** Release. All roles.
- **Where:**
  - `apps/mobile/android/app/build.gradle.kts:37`: `signingConfig = signingConfigs.getByName("debug")`.
  - `apps/mobile/lib/core/api/api_client.dart:22-25`: `API_BASE_URL` defaults to `http://localhost:8000`.
  - `pubspec.yaml`: `version: 0.1.0`, with no `+build` number.
  - There is no `android/app/google-services.json`, so push is off.
- **Evidence:** Read from configuration. The earlier attendance audit filed this as ATT-MOB-001 (`docs/audits/attendance-only-production-readiness/04_FLUTTER_MOBILE_AUDIT.md`). It is unchanged.
- **Reproduce:** Run `flutter build apk --release` without `--dart-define=API_BASE_URL=…`.
- **Expected:**
  - A release-signed binary.
  - A production HTTPS API URL that cannot be forgotten.
  - A build number that increases with each release.
  - Push configured.
- **Actual:**
  - The binary is debug-signed, which Play rejects.
  - It points at localhost over cleartext HTTP, which release Android blocks.
  - `versionCode` is always 1.
  - Push is silently disabled (`push_messaging.dart`, `tryCreate`).
- **Root cause:** Template settings were never replaced, and there are no flavours or build-time guards.
- **Business impact:** The app cannot be put in employees' hands through a store.
- **Security impact:** A debug-signed build can be replaced by anyone holding the public debug key. That is low risk once the app is distributed through a store.
- **Fix:**
  - Use an upload keystore kept outside git.
  - Make a release build fail when `API_BASE_URL` is not HTTPS.
  - Add `+N` to `version`.
  - Add the Firebase config per environment.
- **Tests:** A build-time assertion or CI step that fails a release build without an HTTPS URL. Install a release build on a device.
- **Dependencies:** A production API hostname, a Firebase project and a Play Console account.

### MOB-002: File downloads save HTTP error bodies as the file and skip token refresh

- **Module / role:** Core API client.
  - Employee: monthly statement.
  - Manager and HR: register and report exports, face review photos.
  - Payroll: bank advice.
- **Where:** `apps/mobile/lib/core/api/api_client.dart`.
  - Lines 155-158: a non-2xx `DioException` is caught and its response kept.
  - Lines 160-164: for `ResponseType.bytes` it returns a `DownloadedFile` *before* the `!ok` check at line 173.
  - Callers:
    - `attendance_month_card.dart:96-105`: statement.
    - `attendance_export_dialog.dart:71`: exports.
    - `face_enrollment_admin_card.dart:72-75`: review photos.
    - `pay_run_detail_screen.dart:256-264`: bank advice.
- **Evidence:** Executed. A probe test outside the repo stubbed Dio with 401, 403, 404 and 500 JSON error responses (`AUDIT_EVIDENCE.md`, E-07). For all four, `download()` *returned* a file whose bytes were the JSON error body. For 401 the only request made was the download itself: no `/auth/token/refresh`.
- **Reproduce (deterministic):** The month card's next-month chevron has no upper bound (`attendance_month_card.dart:84-86, 137`).
  1. Open Attendance.
  2. On the month card, tap › to go to next month.
  3. Tap Download, then "Statement (PDF)".

  The API answers 422 `VALIDATION_ERROR`, "A statement cannot cover a month that has not begun" (`apps/api/src/hrms/modules/attendance/statement.py:41`).
- **Reproduce (401 variant, timing-dependent):** The download must be the first request after the 15-minute access token expires. This is less common than it sounds: the 30-second notification poll and the screen's own loads usually refresh the token first, through the normal path. One way in is tapping Download immediately on resume, racing the resume poll.
- **Expected:**
  - 401: refresh the token and retry.
  - Other errors: show "Could not download the statement" with the reference.
- **Actual:**
  - The share sheet opens with `statement_YYYY-MM.pdf` containing JSON, which the PDF viewer reports as corrupt.
  - The bank advice CSV contains the error envelope.
  - Review photos render as broken images instead of being skipped.
  - The error snackbar never appears.
- **Root cause:** The bytes early-return sits before the status check, and Dio's default `validateStatus` means error responses arrive in the catch block.
- **Business impact:** The UI reports success when the backend failed. Any refusal the server can return (422, 403/404 scope, 409 state, 429, 5xx) reaches the user as a corrupt file with no explanation. A payroll user could forward an error file as a bank advice. Mobile shows Bank advice only for closed runs, so the 409 is an unlikely trigger; a 5xx or 401 is not.
- **Security impact:** None leaks: the body is the user's own error envelope.
- **Fix:** Check the status before the bytes branch. For a non-2xx bytes response, decode the body as JSON when possible and throw `ApiError`, so the existing 401-refresh path runs.
- **Tests:** An `ApiClient.download` test for each of 200, 401 then refresh then 200, 403, 404, 500 and 502. Add a widget test that the statement download shows the error snackbar.
- **Dependencies:** None. Mobile only. Also bound the month card's › at the current month (UX, same file).

### MOB-003: A failed profile load at start-up leaves the app without a profile until it is restarted

- **Module / role:** Authentication. All roles, with the worst effect on employees.
- **Where:** `apps/mobile/lib/features/auth/state/auth_controller.dart:45-58`.
  - A non-401 failure of `GET /auth/me` sets `AuthState(status: authenticated, user: null)`.
  - `me()` has exactly one caller, so nothing retries it.
- **Evidence:** Confirmed (code path).
  - `landingPathFor(null)` returns `/app/dashboard` (`auth_state.dart`).
  - `usesEmployeeSurface(null)` is false.
  - `guardRedirect` returns null for a null user.
  - The Attendance tab shows "No employee record" (`attendance_self_screen.dart:130-135`).
  - Push registration and the notification poller both require a user.
  - No test covers recovery from this state.
- **Reproduce:**
  1. Sign in.
  2. Kill the app.
  3. Turn on flight mode, or point the build at an API answering 503.
  4. Open the app, then restore the network.
- **Expected:** The profile loads once the network returns, or a retry control is offered.
- **Actual:**
  - The employee lands on the administrator dashboard, which answers 403 or shows nothing useful.
  - Attendance says "No employee record", so the employee cannot punch.
  - No push registration and no notification polling happen.
  - Only killing and reopening the app recovers.
- **Prior audit:** The symptom was noted, but not filed as a finding, in `docs/audits/attendance-only-production-readiness/04_FLUTTER_MOBILE_AUDIT.md` §7.1 ("A network failure on that call can leave `user == null` …"). It is still present.
- **Root cause:** The profile is treated as load-once. The comment at line 52 accepts the null state without a recovery path.
- **Business impact:** On a weak mobile network at the workplace gate, the most common time to open the app, an employee cannot check in.
- **Security impact:** None.
- **Fix:**
  - Keep the splash, or a "Can't reach the server – Retry" state, until the profile loads.
  - Alternatively, retry `me()` on resume, on connectivity change and on pull-to-refresh.
- **Tests:**
  - A controller test where `me()` fails, then succeeds on retry.
  - A router test showing no landing on `/app/dashboard` with a null user.
- **Dependencies:** None.

### MOB-004: iOS cannot be built or receive push as configured

- **Module / role:** Release (iOS). All roles.
- **Where:**
  - `ios/Runner.xcodeproj/project.pbxproj`: `IPHONEOS_DEPLOYMENT_TARGET = 12.0`, and no `DEVELOPMENT_TEAM`.
  - There is no `ios/Podfile`.
  - There is no `Runner.entitlements` and no `aps-environment`.
  - `Info.plist` has no `UIBackgroundModes` entry for `remote-notification`.
  - There is no `GoogleService-Info.plist`.
- **Evidence:** Configuration. The podspecs in `~/.pub-cache` declare these minimums:
  - `google_mlkit_face_detection 0.13.1` and `google_mlkit_commons 0.11.0`: iOS 15.5.
  - `firebase_messaging 15.2.10`: iOS 13.0.

  No iOS build was attempted: there is no macOS or Xcode here.
- **Expected:** `pod install` succeeds, the app signs, and push is delivered.
- **Actual:**
  - CocoaPods will refuse ML Kit against a 12.0 target. This is inferred from the podspecs; the build was not run.
  - Push cannot be delivered without the APNs entitlement.
- **Business impact:** No iOS release is possible.
- **Fix:**
  - Commit a Podfile with `platform :ios, '15.5'` and raise the project target to match.
  - Add the entitlements, background mode, team and Firebase plist.
- **Tests:** A CI job on macOS running `flutter build ios --no-codesign`, plus a device pass.
- **Dependencies:** An Apple Developer account, a macOS runner, and a decision on whether iOS is in scope for the first release.

---

## P2 findings

### MOB-005: Approvals inbox and Home count include requests the viewer cannot decide

- **Module / role:** Approvals. Manager and HR.
- **Where:**
  - `apps/mobile/lib/features/approvals/data/approvals_repository.dart:111-118`: queues are filtered by `request_status=SUBMITTED` / `record_status=PENDING` / `application_status=SUBMITTED` only.
  - API `apps/api/src/hrms/modules/attendance/service.py:6584-6596`: in a `MANAGER_THEN_HR` chain, the manager's approval sets only `approval_stage = "HR"`, and `status` stays `SUBMITTED`.
  - API `service.py:6543-6556`: a caller who is not the stage's approver gets `REGULARIZATION_APPROVER_MISMATCH`.
  - Leave has a three-level chain (LD-23, `leave/schemas.py:36`).
- **Evidence:** Confirmed (code path) in mobile and API source. The web list pages have the same filter, so this is not mobile-only.
- **Reproduce:**
  1. Set a correction policy to "Manager, then HR".
  2. The employee submits a correction.
  3. The manager approves it.
  4. The manager reopens the Approvals inbox.
- **Expected:** The item leaves the manager's inbox and count.
- **Actual:**
  - The item stays, counted on Home.
  - Approve opens and fails with "You are not the resolved approver for this … current stage".
  - Company-wide HR see every manager-stage item they cannot yet decide.
- **Root cause:** The inbox reuses the permission-scoped list endpoints, which mean "pending somewhere", not "waiting on me".
- **Business impact:** Pending counts are inflated, managers lose trust, and they make repeated failed taps.
- **Fix:** Use an "awaiting me" view.
  - The API already has `decision-center?tab=` for leave and regularization.
  - Or add `awaiting_me=true` to the list endpoints.
  - Then filter on `approval_stage` and `resolved_approver_manager_id`.
- **Tests:** API: an awaiting-me filter for each chain and stage. Mobile: inbox excludes HR-stage items for the manager.
- **Dependencies:** A backend change. Coordinate with web.

### MOB-006: The correction form offers types the employee's policy will always refuse

- **Module / role:** Attendance corrections. Employee and manager.
- **Where:**
  - `apps/mobile/lib/features/attendance/domain/request_resources.dart:51`: the options are a fixed list including `EARLY_DEPARTURE_APPROVAL`.
  - API `service.py:6141-6148`: refuses any type not in the resolved policy's allowed types, and fails closed.
  - DB constraint `alembic/versions/20261103090000_break_management.py:298-315`: neither `attendance_regularization_request` nor `regularization_policy_allowed_type` allows `EARLY_DEPARTURE_APPROVAL`, and no later migration adds it.
- **Evidence:** Confirmed (code path). This was ATT-REG-001 in the earlier attendance audit and is still open.
- **Expected:** Only the types the employee's policy allows are offered.
- **Actual:**
  - "Leaving early (ask in advance)" is always refused with `REGULARIZATION_TYPE_NOT_ALLOWED`.
  - Other types not on the employee's policy are offered and then refused.
- **Business impact:** A dead-end option in a core employee flow.
- **Fix:**
  - Backend: decide whether `EARLY_DEPARTURE_APPROVAL` is supported. Either add it via a migration (human-merged) or remove it from `schemas.py:127`.
  - Mobile and web: read the allowed types from the resolved policy before showing the form.
- **Tests:** A form test that the options equal the policy's allowed types. API: a schema and constraint parity test.
- **Dependencies:** A backend decision. The migration needs human review under `AGENTS.md`.

### MOB-007: Signing out while offline leaves a valid 30-day refresh credential on the phone

- **Module / role:** Authentication. All roles.
- **Where:**
  - `auth_controller.dart:85-96`: logout posts `/auth/logout`, which is best-effort, then clears only `TokenStorage`.
  - `api_client.dart`: `_cookieJar` is never cleared. No `deleteAll` exists anywhere in `lib/`.
- **Evidence:** Confirmed (code path). When `/auth/logout` succeeds, the server's `clear_refresh_cookie` response removes the cookie. When it fails, nothing does.
- **Reproduce:** Turn on flight mode, sign out, then inspect `ApplicationSupport/.cookies/` (needs a debug build or a rooted device).
- **Expected:** The local credential is removed whatever the network does. Revocation is retried later, or the user is told.
- **Actual:**
  - The `hrms_refresh` cookie remains on disk and stays valid server-side until it expires.
  - The UI shows the user as signed out.
- **Business impact:** On shared or handed-over phones, a "signed-out" session stays recoverable by anyone with file access.
- **Security impact:** Credential retention. API defaults: `jwt_refresh_ttl_days = 30` and `jwt_access_ttl_minutes = 15` (`apps/api/src/hrms/core/config/settings.py:129-131`). Production values were not checked.
- **Fix:** Call `cookieJar.deleteAll()` in `finally`. Optionally queue the revoke for the next launch.
- **Tests:** A logout test with `/auth/logout` failing asserts the jar is empty.

### MOB-008: Punch and leave idempotency keys live only in memory

- **Module / role:** Attendance punch and leave apply. Employee.
- **Where:**
  - `punch_controller.dart:102-107`: `_plainPending` and `_facePending`.
  - `leave_apply_screen.dart:207`.
  - `mark_attendance_screen.dart:132-153`.
- **Evidence:** Confirmed (code path). This was ATT-MOB-002 in the earlier audit and is unchanged.
- **Expected:** A retry after the app is killed reuses the key of a punch whose outcome is unknown.
- **Actual:** The key is lost when the process dies. A retry may record a second punch if the first one landed. The server's repeat-punch guard may refuse it; that was not verified.
- **Fix:** Persist pending keys with direction and timestamp until a definitive answer arrives. Clear them on sign-out.
- **Tests:** Controller test: keep the key, simulate a restart, retry with the same key.

### MOB-010: Exported payroll and attendance files stay in the cache after sign-out

- **Module / role:** Exports. HR, payroll and employee.
- **Where:**
  - `core/export/file_share.dart:12-15`.
  - `core/export/csv_export.dart:22-25`.
  - `pay_run_detail_screen.dart:259-263`.
  - All write into `getTemporaryDirectory()` and nothing deletes the files.
- **Evidence:** Confirmed (code path).
- **Actual:** Bank advice CSVs (account numbers), employee directory CSVs, statements and registers stay in the app cache across sign-outs and user changes until the OS evicts them.
- **Security impact:** Personal and financial data at rest.
- **Fix:**
  - Write to a per-export subfolder and delete it after the share sheet closes.
  - Purge the export folder on sign-out and on start.
  - Sanitise `filename` from `Content-Disposition`; it is currently used unsanitised in the path.
- **Tests:** The export helpers leave no file behind, and sign-out purges the folder.

### MOB-011: No native crash, ANR or release-health monitoring

- **Module / role:** Operations.
- **Where:**
  - `main.dart:70-85`: Dart errors only.
  - `core/diagnostics/app_diagnostics.dart`: an in-memory ring of 20 entries; reports only `5xx`, `flutter`, `platform` and `handled` errors; at most 10 per session; sent to `POST /client-errors`.
- **Evidence:** Configuration. No Crashlytics or Sentry dependency. Native crashes, ANRs and out-of-memory kills (for example in the camera or ML Kit) are never reported.
- **Business impact:** After rollout, crashes on employee devices would be invisible.
- **Fix:** Choose an approved crash reporter, or extend `/client-errors` with a native hook. Add release-health dashboards and alerting.
- **Dependencies:** A privacy decision on a third-party processor. This is recorded as unapproved in `app_diagnostics.dart`.

---

## P3 findings

### MOB-009: A 502/503/504 response on a plain punch or leave submit is treated as final

- **Where:**
  - `punch_controller.dart:167`: the key is kept only when `status == 0`.
  - `leave_apply_screen.dart:217`: same rule.
  - Face punch uses `facePunchOutcomeUnknown` (`attendance_repository.dart:265`), which also treats `SERVICE_UNAVAILABLE` and `UNKNOWN_ERROR` as unknown.
- **Evidence:** Confirmed inconsistency. The harm is Suspected: a gateway 504 can follow a committed write, and a retry then uses a new key. The server's repeat-punch and overlapping-leave checks probably refuse the duplicate; not verified.
- **Fix:** Use one "outcome unknown" rule for every idempotent mutation.

### MOB-012: Push content shows on the lock screen and keeps arriving after the session expires

- **Where:**
  - API `notification/push.py:66-68`: sends the full `title` and `body` as an FCM `notification`.
  - Mobile `push_registration.dart`, header comment: on session expiry the token stays registered until the next sign-in or until FCM reports it dead.
- **Evidence:** Confirmed (code path).
- **Impact:** Leave decisions and face-enrollment outcomes are readable on a locked phone. A previous user's notifications reach a phone that has been handed over.
- **Fix:**
  - Use generic push text ("You have a new update") with details in the app.
  - On session expiry, call `deleteToken()` locally so FCM drops the registration.

### MOB-014: Unknown routes fall through to go_router's default error page

- **Where:** `app_router.dart:134` sets no `errorBuilder`.
- **Evidence:** Confirmed (code path). Every `action_url` the API builds today maps to a route (`API_INTEGRATION_AUDIT.md`, section 3). A future URL, an old notification after a route rename, or an external `hrms://app/...` link would show the framework's "Page Not Found".
- **Fix:** An `errorBuilder` that shows the branded "That item is no longer available" screen and links to Home.

### MOB-015: Approvals inbox makes one request per employee and miscounts the user's own requests

- **Where:**
  - `approvals_repository.dart:191-202`: one `GET /employees/{id}` per distinct requester, up to about 60 per load.
  - `approvals_repository.dart:141`: the user's own items are subtracted only from page 1.
- **Evidence:** Confirmed (code path). Not measured.
- **Fix:** Have the list endpoints return the employee's name, as the decision centres already do. Subtract the user's own requests server-side.

### MOB-016: Approve and Reject dialogs show no in-flight state

- **Where:** `core/requests/request_screens.dart:485-528`.
- **Evidence:** Confirmed (code path). `If-Match` makes a second tap fail with 409 rather than duplicate the decision. The second handler then calls `setLocal` after the dialog has closed, which raises an uncaught error recorded in diagnostics.
- **Fix:** Disable the buttons and show progress while the request is in flight.

### MOB-017: Employee-specific notifications open the employee list

- **Where:** `notifications/domain/app_notification.dart:71`. There is no `/app/employees/:id` route.
- **Evidence:** Confirmed (code path). The probation reminder and the `automation/catalogue.py:678` rules link to a specific employee.
- **Fix:** Add an employee-record route. The record screens exist (MOB-UX-045) but are only reachable from the list.

### MOB-018: The long-lived refresh token is less protected than the short-lived access token

- **Where:**
  - `api_client.dart:72-75`: `PersistCookieJar(FileStorage)` writes plaintext files under Application Support.
  - `token_storage.dart`: the 15-minute access token goes in Keychain/Keystore.
- **Evidence:** Confirmed (code path). Mitigated by the app sandbox and by backup exclusion (`data_extraction_rules.xml`, `cookie_storage.dart`).
- **Fix:** Use a cookie-jar storage backed by `flutter_secure_storage`.

### MOB-019: Release build warns about an NDK version mismatch

- **Where:** `build.gradle.kts:11`, `ndkVersion = flutter.ndkVersion`.
- **Evidence:** Executed (E-09): "url_launcher_android requires Android NDK 27.0.12077973".
- **Fix:** Pin `ndkVersion = "27.0.12077973"`.

### MOB-022: Session expiry during a form discards what the user typed

- **Where:** `app_router.dart:136-146`. The redirect to `/login` replaces the stack. `ReturnPath` restores the route but not form state.
- **Evidence:** Confirmed (code path) for leave apply, correction and the policy forms.
- **Fix:** Re-authenticate in a dialog over the current screen, or keep drafts for the long forms.

### MOB-013 (Risk): Token emails can link to an unverified custom URL scheme

- **Where:**
  - `AndroidManifest.xml` and `Info.plist`: `hrms://app` with no verified App Links or Universal Links.
  - API `core/config/settings.py:463-472`: `mobile_app_link_base`.
- **Condition:** If `mobile_app_link_base` is set to `hrms://app`, password-reset, invite and onboarding tokens travel in a scheme any installed app can register. The default is `""`, which is off.
- **Fix:** Use HTTPS App Links and Universal Links with hosted association files before enabling mobile links.

### MOB-023 (Suspected): Weekly schedule meaning after `074cf1f` is not verified on mobile

- **Evidence:**
  - `074cf1f` changed only `schedule_service.py` logic: who counts on a day now follows roster, then assignment, minus non-working days.
  - `WeeklySchedule` and its nested models are unchanged.
  - The mobile parser (`weekly_schedule.dart`) tolerates missing fields.
  - There is no contract fixture for the schedule models.
- **Status:** Schema-compatible by reading. The meaning on screen has not been verified against a running API.

---

## P4 findings

### MOB-020: Dependencies and the Flutter SDK are well behind current releases

- **Evidence:** `flutter pub outdated` (E-08). Examples:
  - `go_router` 14.8.1, latest 18.2.0.
  - `firebase_messaging` 15.2.10, latest 17.1.0.
  - `flutter_secure_storage` 9.2.4, latest 11.2.0.
  - `google_mlkit_face_detection` 0.13.1, latest 1.0.3.
  - `flutter_riverpod` 2.6.1, latest 3.5.0.
  - Flutter is 3.29.2, from March 2025.
- **Note:** No Dart vulnerability advisory scan was available offline. CVE status is **not verified**.
- **Fix:** Plan the major upgrades. Add `dart pub audit`, or OSV scanning, to CI.

### MOB-021: Remaining web-to-mobile gaps

- **Evidence:** Re-checked by grep (E-10). These are all still absent from mobile:
  - Automation Centre.
  - Shift-hour labels (`current_start_time`).
  - Attendance digest settings.
  - Employee bulk import, which is also absent from web.
- Recommendations per gap are in `USER_FLOW_AUDIT.md`, section 5.

### MOB-024 (Risk): No automated accessibility guideline checks

- **Evidence:**
  - No `meetsGuideline` test exists.
  - 46 of 50 `IconButton`s have tooltips.
  - There are 70 `Semantics` wrappers.
  - The text-scale clamp is applied in 13 places.
  - No screen-reader pass has been done.
- **Fix:** Add guideline tests for tap targets, labels and contrast on the main screens. Do a TalkBack and VoiceOver pass.

---

## Supplement: remaining fields for MOB-005 to MOB-024

The P1 entries above carry all 17 fields. For the rest, this table supplies the fields their entries leave out. "As above" means the entry already states it.

| ID | Role | Reproduce | Expected / actual | Business impact | Security / data impact | Tests required | Dependencies |
|---|---|---|---|---|---|---|---|
| MOB-005 | Manager, HR | As above | As above | Inflated pending counts; failed approval taps | None | API: awaiting-me filter for each chain and stage. Mobile: inbox with stage data | Backend + web |
| MOB-006 | Employee, manager | Attendance → day → Request correction → "Leaving early (ask in advance)" → Submit | Expected: option absent or accepted. Actual: `REGULARIZATION_TYPE_NOT_ALLOWED` | Dead-end option in a core flow | None | Form options equal the policy's allowed types. API schema and DB constraint parity | Backend decision; migration needs human merge |
| MOB-007 | All | As above | As above | Signed-out phones keep a recoverable session | Credential retention, 30 days | Logout with a failing `/auth/logout` empties the jar | None |
| MOB-008 | Employee | Flight mode → Punch in (no response) → force-stop app → reopen → Punch in | Expected: same key reused. Actual: new key; a second punch is possible if the first landed | Possible duplicate punch, affecting attendance and pay | Data integrity | Simulated restart reuses the persisted key | None |
| MOB-009 | Employee | Make the gateway return 504 after the API commits a punch, then retry | Expected: same key. Actual: new key | As MOB-008, narrower | Data integrity (Suspected) | Plain punch and leave keep the key on 502/503/504 | None |
| MOB-010 | HR, payroll, employee | Export bank advice, sign out, inspect the app cache (debug build) | Expected: no file. Actual: the CSV remains | Personal and financial data at rest | Yes | Helpers leave no file; sign-out purges | None |
| MOB-011 | Ops | Force a native crash in the camera plugin | Expected: reported. Actual: nothing reported | Post-rollout failures are invisible | Indirect | Forced crash reaches the sink (debug path) | Privacy decision on a processor |
| MOB-012 | All | Lock the phone and trigger a leave decision | Expected: generic text. Actual: full title and body | Privacy on shared phones | Personal data on the lock screen | Push registration deletes the token on expiry | Backend `push.py` |
| MOB-013 | All | Set `mobile_app_link_base=hrms://app`; install a second app claiming `hrms` | Expected: only Krewoxa opens. Actual: Android offers a chooser | Account takeover via a reset token | Yes, conditional | App Links verification test on a device | Hosting `assetlinks.json` and `apple-app-site-association` |
| MOB-014 | All | `adb shell am start -d hrms://app/app/unknown` | Expected: branded "not available". Actual: framework error page | Confusing dead end | None | Unknown-route test | None |
| MOB-015 | Manager, HR | Open the inbox with 20 items per kind | Expected: a handful of requests. Actual: up to about 65 | Slow inbox on weak networks | None | Request-count test | Backend list payload |
| MOB-016 | Manager, HR | Double-tap Approve on a slow network | Expected: one request, a spinner. Actual: two requests; the second 409 is surfaced after the dialog closes | Confusing messages | None (`If-Match` prevents duplicates) | Widget test: buttons disabled while busy | None |
| MOB-017 | HR | Tap a probation reminder | Expected: the employee's record. Actual: the employee list | Extra steps | None | Route test | None |
| MOB-018 | All | Read `ApplicationSupport/.cookies/` on a rooted device | Expected: encrypted. Actual: plaintext | Hardening | Credential exposure on a compromised device | Storage adapter test | None |
| MOB-019 | Release | `flutter build apk --release` | Expected: no warnings. Actual: NDK warning | Possible native build issues | None | CI release build | None |
| MOB-020 | All | `flutter pub outdated` | Expected: current. Actual: several majors behind | Upgrade debt | CVE status unknown | Full suite after upgrades | None |
| MOB-021 | HR, admin | n/a | See `USER_FLOW_AUDIT.md` §5 | Admin convenience | None | Per feature | Backend already exists |
| MOB-022 | All | Open leave apply, let the session expire, submit | Expected: input kept. Actual: input lost after re-login | Re-entry effort | None | Widget test across a forced expiry | None |
| MOB-023 | Manager, HR | Open Shift Rosters against an API at `074cf1f` | Expected: counts follow roster, then assignment. Actual: not observed | Wrong staffing view if the meaning changed | None | Fixture for `WeeklySchedule` | Running API |
| MOB-024 | All | Run TalkBack over Home, Attendance and Approvals | Not observed | Exclusion of assistive-technology users | None | `meetsGuideline` tests | Device |
