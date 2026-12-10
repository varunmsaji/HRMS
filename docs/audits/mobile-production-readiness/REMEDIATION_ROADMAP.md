# Mobile remediation roadmap

A plan only. Nothing here has been started. Work happens on `test` and reaches `main` by pull request, per `AGENTS.md`. Backend migrations need human review.

## Overview

| Phase | Findings | Owner | Blocks release |
|---|---|---|---|
| 0: Critical blockers | MOB-001, MOB-002, MOB-003, MOB-004 (decision) | Mobile, plus release accounts | Yes |
| 1: Core journey reliability and data at rest | MOB-005, MOB-006, MOB-007, MOB-008, MOB-010, MOB-011 | Mobile + backend | Yes, except MOB-005 and MOB-006 (see below) |
| 2: API and error consistency | MOB-009, MOB-014, MOB-015, MOB-023, MOB-012 | Mobile + backend | No |
| 3: UI/UX and accessibility | MOB-016, MOB-017, MOB-022, MOB-024 | Mobile | No |
| 4: Performance and stability | Measurements; MOB-018, MOB-019, MOB-020 | Mobile | No |
| 5: Device and release verification | All fixed items, IDOR checks | QA | Yes |
| 6: Controlled rollout | Monitoring, support, acceptance | Product and ops | Yes |

Phase 1 marks MOB-005 and MOB-006 as not blocking because both behave the same on web today. Ship them with the backend change; don't hold the mobile release for them.

---

## Phase 0: Critical blockers

**Order:**

1. MOB-002. Smallest and mobile-only.
2. MOB-003.
3. MOB-001.
4. Decide on MOB-004.

| Item | Likely files | Acceptance criteria | Tests |
|---|---|---|---|
| MOB-002 | `core/api/api_client.dart` | A non-2xx download throws `ApiError` with the envelope's code and reference. A 401 refreshes and retries. A 2xx is unchanged | Unit tests for 200, 401→refresh→200, 401→rejected, 403, 404, 500 and 502 without an envelope. A widget test that the statement download shows the error snackbar |
| MOB-003 | `features/auth/state/auth_controller.dart`, `splash_screen.dart`, `app_router.dart` | With a stored session and `/auth/me` failing (non-401), the user sees a "Can't reach the server – Retry" state, not the dashboard. A retry or resume loads the profile and routes normally | Controller: fail then succeed. Router: no landing on `/app/dashboard` with a null profile |
| MOB-001 | `android/app/build.gradle.kts`, `pubspec.yaml`, CI | Upload keystore from CI secrets or a local file outside git. `version: x.y.z+N`. A release build fails if `API_BASE_URL` is missing or not `https://`. Firebase config injected per environment | CI job `flutter build appbundle --release` with a test URL |
| MOB-004 | `ios/` | Either a committed Podfile (`platform :ios, '15.5'`), the project target raised, entitlements with `aps-environment`, `UIBackgroundModes` set to `remote-notification` and a team, **or** a written decision that iOS is deferred | macOS CI `flutter build ios --no-codesign` |

**Manual check:** install the release APK on a phone pointed at an isolated API, sign in and download a statement.

**Close when:**

- all four items are accepted;
- CI builds a release artefact;
- the manual check is recorded in `AUDIT_EVIDENCE.md` or a follow-up report.

## Phase 1: Core journey reliability and data at rest

| Item | Depends on | Likely files | Acceptance criteria | Tests |
|---|---|---|---|---|
| MOB-007 | none | `auth_controller.dart`, `api_client.dart` (expose the jar clear) | The cookie jar is empty after any sign-out, online or offline | Logout with a failing `/auth/logout` |
| MOB-010 | none | `core/export/*`, `pay_run_detail_screen.dart`, the sign-out hook | Exports go in a dedicated subfolder, are deleted after sharing, and are purged on sign-out and at start. Filenames are sanitised | Unit tests on the helpers |
| MOB-008 | none | `punch_controller.dart`, `leave_apply_screen.dart`, `mark_attendance_screen.dart`, a small secure-store helper | Pending keys persist until a final answer. Cleared on sign-out. Expire after 24 h | Simulated restart reuses the key |
| MOB-011 | Privacy decision | `main.dart`, Android and iOS native setup | Native crashes and ANRs reach an approved sink. Release builds report version and build number | A forced test crash in a debug-only path |
| MOB-005 | **Backend:** an "awaiting me" filter or endpoint | API leave and attendance list endpoints; `approvals_repository.dart`; web list pages | The inbox and Home count show only items the viewer can decide now | API tests for each chain and stage. Mobile inbox test with stage data |
| MOB-006 | **Backend decision** (migration requires human merge) | `attendance/schemas.py` or a new migration; `request_resources.dart`; web `regularization/types.ts` | The form offers exactly the resolved policy's allowed types. `EARLY_DEPARTURE_APPROVAL` is either storable or removed everywhere | A schema and constraint parity test. A form-options test |

**Independent of the backend:** MOB-007, MOB-010 and MOB-008. MOB-011 depends only on the privacy decision.

## Phase 2: API and error consistency

| Item | Change | Test |
|---|---|---|
| MOB-009 | One `outcomeUnknown(error)` used by every idempotent write | Plain punch and leave keep the key on 502/503/504 |
| MOB-014 | `errorBuilder` with a branded "no longer available" screen | Unknown-route test |
| MOB-015 | API returns requester names on lists; own requests excluded server-side | Request-count test on the inbox |
| MOB-023 | Add `WeeklySchedule`, `NotificationRead` and the decision-centre models to the fixture export | Fixture test |
| MOB-012 | Generic push text, coordinated with the backend `push.py`. `deleteToken()` on session expiry | Push registration test |

## Phase 3: UI/UX and accessibility

- **MOB-016:** busy state in the decision dialog.
- **MOB-017:** an `/app/employees/:id` route to the existing record screens.
- **MOB-022:** re-authenticate over the current screen, or keep drafts for leave and correction forms.
- **MOB-024:** `meetsGuideline` tests (tap targets, labels, contrast) on Home, Attendance, Leave apply, Approvals and Login. One TalkBack pass.
- **Acceptance:** guideline tests pass. Manual screen-reader notes recorded.

## Phase 4: Performance and stability

- **Measure:** the six items in `PERFORMANCE_AND_STABILITY_AUDIT.md` section 4, on a low-end Android phone.
- **Targets to agree:**
  - Interactive punch button within 3 s on 4G.
  - Inbox within 3 s.
  - No ANR during a face punch.
- **Hardening:**
  - MOB-018: cookie jar on secure storage.
  - MOB-019: pin the NDK.
  - MOB-020: dependency upgrades on a branch, with the full suite, plus `dart pub` advisory or OSV scanning in CI.

## Phase 5: Device and release verification

**Needs approval** for an isolated API with seeded test data and test accounts (employee, manager, HR, administrator) and an Android device. iOS also needs a Mac and a device if it is in scope.

1. Install the release-signed build. Run journeys E1–E15, M1–M8 and H1–H9 from `USER_FLOW_AUDIT.md` and record the results.
2. Run `test/live/live_contract_test.dart` against the isolated API.
3. **IDOR:** as an employee, request another employee's statement, day and payslip by ID, and expect 403 or 404. As a manager, decide a request outside the team, and expect 403.
4. Network chaos: flight mode during a punch, during leave submit and during a decision. Kill the app mid-punch.
5. Permissions: deny camera, deny location, turn location services off.
6. Push: delivery, tap from cold start, tap from background, no push after sign-out.

**Close when:** every journey passes or has a filed defect, and the results are written to a dated report.

## Phase 6: Controlled rollout readiness

**Pilot:** one company and fewer than 50 employees, Android only unless MOB-004 is done.

**Prerequisites:**

- Crash and ANR dashboards are watched daily (MOB-011).
- Every `/client-errors` 5xx is triaged.
- There is a support runbook covering:
  - "can't punch";
  - session expiry;
  - face enrollment;
  - how to read an `ERR-` reference from the diagnostics.
- Rollback: the previous build stays in the Play internal track, and an API version-compatibility check is in place.

**Exit criteria:** two weeks with no P1, a crash-free session rate at or above the agreed target, and no duplicate punches in the audit log.
