# Mobile production readiness: executive summary

Audit date: 8 Dec 2026. Scope: `apps/mobile`, a Flutter app of 245 Dart files and 50,946 lines, checked against `apps/api` on branch `test` at `341fe9d`. This is an audit only. No application code was changed.

## Verdict: not ready for production

The app's code is in better shape than its release packaging.

- The core workflows are carefully built. Punch, leave, approvals and notifications all have:
  - idempotency keys;
  - optimistic concurrency (`If-Match`);
  - error references;
  - permission-aware navigation.
- The analyzer is clean and 1,664 unit and widget tests pass.

Four P1 findings still block release:

| ID | Blocker |
|---|---|
| MOB-001 | The Android release is debug-signed, defaults to `http://localhost:8000`, has no build number and no Firebase config |
| MOB-002 | Every file download (statements, exports, bank advice, review photos) returns the server's error body as the file and skips the token refresh. The UI reports success when the server failed. Reproducible by downloading next month's statement |
| MOB-003 | If the profile fails to load at start-up (weak network), the app stays without a profile until it is restarted. An employee then sees "No employee record" and cannot punch |
| MOB-004 | iOS cannot be built as configured: a 12.0 target against ML Kit's 15.5 minimum, no Podfile, no push entitlement. This blocks release only if iOS is in the first release |

There is also no evidence that any build of this app has ever run against a real API on a real phone. Every result in this audit comes from source reading, the unit and widget suite, or a local probe.

## Findings at a glance

| | P0 | P1 | P2 | P3 | P4 |
|---|---|---|---|---|---|
| Confirmed | 0 | 4 | 6 | 9 | 2 |
| Suspected / Risk (not counted) | 0 | 0 | 0 | 2 | 1 |

Full details are in `BUG_REGISTER.md`.

## Major risks beyond the P1s

- **Approvals.** The inbox and the Home count include requests at a stage the viewer cannot decide (MOB-005). In a "Manager, then HR" chain the manager keeps seeing items they already approved. The web has the same behaviour; the fix belongs in the backend.
- **Device data after sign-out.**
  - Signing out offline leaves a valid 30-day refresh cookie on disk (MOB-007).
  - Exported bank-advice and statement files are never deleted (MOB-010).
  - Push text shows on the lock screen and keeps arriving after a session expires (MOB-012).
- **Operations.** There is no native crash or ANR reporting (MOB-011). Problems on employee phones after rollout would go unseen.
- **Duplicate punches.** Idempotency keys are lost if the app is killed (MOB-008), and the plain punch treats a gateway 5xx as a final answer (MOB-009).
- **A dead-end option.** The correction form offers "Leaving early (ask in advance)", which the database cannot store, so it is always refused (MOB-006). This needs a backend decision.

## What was verified and what was not

| Verified in this audit | Not verified |
|---|---|
| `flutter analyze`: no issues | Any run on a physical device or emulator |
| `flutter test`: 1,664 passed, 2 skipped, 0 failed | Any request to a running API (the live contract test was not run, by design) |
| A probe reproducing MOB-002 | A release APK build: blocked by a stale local Gradle cache (E-09) |
| Contract fixtures: 679 API schema samples, exercised by the suite | iOS build: no macOS available |
| `flutter pub outdated` | Performance, memory, battery, accessibility with real assistive technology |
| Configuration of Android and iOS | Whether the API on the VPS has the 7 Dec shift fields deployed |

## Recommended next steps

1. **Phase 0** (`REMEDIATION_ROADMAP.md`):
   - Fix MOB-002 and MOB-003. Both are small and mobile-only.
   - Set up release signing, the HTTPS base-URL guard, build numbers and Firebase (MOB-001).
   - Decide whether iOS is in the first release (MOB-004).
2. Clear sign-out data and purge exports (MOB-007, MOB-010). Add crash reporting (MOB-011).
3. Fix in the backend: an "awaiting me" approvals view (MOB-005) and the allowed correction types (MOB-006).
4. **Before any rollout:** run one device pass on a release-signed build against a non-production API, following the journeys in `USER_FLOW_AUDIT.md`.

Pre-existing uncommitted work was left untouched. It is listed in `AUDIT_EVIDENCE.md`.
