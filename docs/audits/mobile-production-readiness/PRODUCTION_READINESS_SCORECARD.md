# Production readiness scorecard (mobile)

Status values: **Pass**, **Conditional** (acceptable once named items are fixed), **Fail**, **Not verified** (no evidence either way). No overall percentage is given: any open P1 blocks release on its own.

| Category | Status | Evidence | Outstanding | Required action |
|---|---|---|---|---|
| Functional completeness | Conditional | Inventory covers employee, manager, HR and administrator workflows. Parity gaps are administrator conveniences | MOB-006, MOB-021 | Backend decision on correction types. Record the web-only items |
| User journey reliability | **Fail** | Traced journeys (`USER_FLOW_AUDIT.md`) | MOB-003, MOB-002, MOB-005 | Phase 0 and Phase 1 |
| API integration | Conditional | 679 generated contract fixtures parse. Envelope, refresh, If-Match and idempotency are consistent | MOB-002, MOB-009, MOB-023; live contract test not run | Fix downloads. Run the live contract test |
| Data correctness | Conditional | Mobile shows server values; times in the company zone | MOB-005 (counts), MOB-015 (own-request count) | Backend "awaiting me" view |
| UI/UX | Not verified | Code and goldens only | MOB-016, MOB-017, MOB-022, MOB-014 | Device pass (Phase 5) |
| Authentication | **Fail** | Token storage, single-flight refresh, three-outcome refresh | MOB-003, MOB-007 | Phase 0 and Phase 1 |
| Authorization | Conditional | Client guard is UX only. Server checks the approver and self-approval | No request-level IDOR test run | Two-account IDOR checks against an isolated API |
| Security and privacy | Conditional | Backup exclusion, no cleartext in release, no secrets, no raw errors | MOB-007, MOB-010, MOB-012, MOB-018, MOB-013 (risk) | Phase 1 |
| Error handling | Conditional | ERR references, an exposure guard, a release error widget, readable 403 and 409 messages | MOB-002, MOB-009 | Phase 0 and Phase 2 |
| Performance | Not verified | No measurements | MOB-015 | Measurements in Phase 4 |
| Stability | Conditional | `mounted` and `active` guards, auto-dispose, global error handlers | MOB-003, MOB-008, MOB-011 | Phases 0–2 |
| Accessibility | Not verified | Tooltips on 46 of 50 icon buttons, 70 Semantics wrappers, contrast test | MOB-024 | Guideline tests and a screen-reader pass |
| Android release readiness | **Fail** | `build.gradle.kts`, `pubspec.yaml`, missing Firebase config | MOB-001, MOB-019. Release build not completed here | Phase 0 and a Phase 5 device pass |
| iOS release readiness | **Fail** | Podspec minimums, project target, no entitlements | MOB-004. No macOS build | Decide scope. Phase 5 |
| Monitoring and crash reporting | **Fail** | Dart-only `/client-errors` | MOB-011 | Phase 1 |
| Testing and regression | Conditional | 1,664 tests pass. Fixtures in CI | Gaps listed in `TEST_COVERAGE_AUDIT.md` section 3. No device or live API tests | One test per fix, a release-build CI job, a live contract run |

## Release blockers

1. MOB-001: Android release packaging.
2. MOB-002: downloads report success on failure.
3. MOB-003: no profile after a failed start-up load.
4. MOB-004: iOS, **if** iOS is in the release scope. Otherwise record it as deferred.
5. No device pass and no run against a real API has ever been recorded.

## Final verdict

**Not ready for production.**

To move to **"Conditionally ready for a controlled rollout"**, all of the following are needed:

- Fix MOB-001, MOB-002 and MOB-003, and either fix MOB-004 or explicitly defer iOS.
- Fix MOB-007, MOB-010 and MOB-011.
- Run a recorded device pass (Phase 5) on a release-signed Android build against an isolated, non-production API.
- Run the two-account IDOR checks.
