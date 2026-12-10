# Audit evidence

## 1. Repository state

| Item | Value |
|---|---|
| Repository | `/media/varun/varun29/work/staff-spectrum/HRMS`, a single monorepo containing `apps/api` (FastAPI), `apps/web` (Next.js) and `apps/mobile` (Flutter) |
| Branch | `test` |
| `HEAD` = `origin/test` | `341fe9dd2e03a729a45755901a69e016112fd539` (7 Dec 2026, "fix(nginx): optional www redirect …") |
| `origin/main` | `76628d44a65f00244f08d942ec5f820f4f3a4173` (merge of PR #80) |
| `main` vs `test` | `test` is 49 commits ahead. `main` has nothing `test` lacks. The 7 Dec audit said 48 |
| Commits after the 7 Dec parity document | That document already covers `074cf1f`, `968ba58`, `620d1e6`, `e7c3132` and `1e26ec7`. Only `ece262f` (`.gitignore`) and `341fe9d` (nginx, deployment) came after, and neither touches `apps/mobile` or `apps/web` |
| Discrepancy in the 7 Dec document | It gives `HEAD`/`origin/test` as `76628d4`. `76628d4` is `origin/main`, the merge of PR #80 (23 Nov 2026). `git log 76628d4..341fe9d` lists 49 commits, including the Automation Centre work |

**Working tree before the audit.** Pre-existing work, not part of this audit, and left untouched:

```
 M docs/audits/web-mobile-parity/CROSS_PLATFORM_ARCHITECTURE.md
 M docs/audits/web-mobile-parity/EXECUTIVE_SUMMARY.md
 M docs/audits/web-mobile-parity/IMPLEMENTATION_ROADMAP.md
 M docs/audits/web-mobile-parity/PHASE_1_IMPLEMENTATION_STATUS.md
 M docs/audits/web-mobile-parity/SHIFT_HOURS_PARITY.md
?? docs/audits/web-mobile-parity/CURRENT_STATUS_2026-12-07.md
?? docs/deployment/VPS_TESTING_RELEASE_AUDIT_AND_PLAN.md
```

**Toolchain.** Flutter 3.29.2 (stable, `c236373904`), Dart 3.7.2. This matches the version pinned in CI.

## 2. Commands executed

| ID | Command (from `apps/mobile` unless stated) | Result |
|---|---|---|
| E-01 | `git branch --show-current; git rev-parse HEAD; git status --short; git fetch origin; git rev-list --left-right --count origin/main...origin/test` | See section 1 |
| E-02 | `git log --oneline 76628d4..HEAD`; `git show --stat 074cf1f` | Commit list above. `074cf1f` changed `schedule_service.py` logic, with no response-model change |
| E-03 | `flutter analyze` | `No issues found! (ran in 3.3s)` |
| E-04 | `flutter test --reporter compact` | `05:58 +1664 ~2: All tests passed!` |
| E-05 | `git status --short` after the tests | Unchanged: no golden or other artefacts written |
| E-06 | Read-only source review with `grep`, `sed` and `cat` across `apps/mobile/lib`, `apps/api/src`, `apps/api/alembic/versions`, and the Android and iOS configuration | Cited by file and line in each finding |
| E-07 | `flutter test --reporter expanded /tmp/claude-1000/s/694267811322/scratchpad/probe/download_error_probe_test.dart` (a file **outside the repo**, using `ApiClient.withDio` with a stub adapter) | Output below |
| E-08 | `flutter pub outdated --no-dev-dependencies` | 17 direct dependencies behind latest (MOB-020) |
| E-09 | `flutter build apk --release --dart-define=API_BASE_URL=https://api.invalid.example` | Output below |
| E-10 | Parity greps over `apps/mobile/lib` and `apps/web/src`: `current_start_time`, `digest-settings`, `/automation`, `employee-imports` | Mobile: none. Web: shift label, digest settings and Automation present. Bulk import: neither |
| E-11 | Secret and logging greps: `debugPrint`, `print(`, Firebase config files | 2 debug-only `debugPrint`. No Firebase config files committed |
| E-12 | Accessibility greps: `Semantics(`, `semanticLabel`, `IconButton(` with `tooltip`, `meetsGuideline` | 70 / 26 / 46 of 50 / 0 |
| E-13 | Podspec minimums under `~/.pub-cache/hosted/pub.dev` | ML Kit 15.5, Firebase 13.0, camera 12.0 |

**E-07 output** (download probe):

```
PROBE status=401 -> RETURNED FILE: {"error":{"code":"FORBIDDEN",...}} ; paths=[/x.pdf]
PROBE status=403 -> RETURNED FILE: {"error":{"code":"FORBIDDEN",...}} ; paths=[/x.pdf]
PROBE status=404 -> RETURNED FILE: {"error":{"code":"FORBIDDEN",...}} ; paths=[/x.pdf]
PROBE status=500 -> RETURNED FILE: {"error":{"code":"FORBIDDEN",...}} ; paths=[/x.pdf]
```

`paths` shows that no `/auth/token/refresh` request was made on 401.

**E-09 output** (release build, not completed):

```
- url_launcher_android requires Android NDK 27.0.12077973   (warning, MOB-019)
Execution failed for task ':app:compileFlutterBuildRelease'.
> Failed to create parent directory '/media/varun/varun26/work/staff-spectrum/HRMS/apps' …
BUILD FAILED in 11s
```

The failure comes from stale build output in the gitignored `apps/mobile/build/` folder. It references the repository's previous location, `/media/varun/varun26/...`. It is not a code defect. `flutter clean` was **not** run, to avoid deleting local caches. To complete this check, run `flutter clean` and rebuild.

## 3. Not tested, and why

| Item | Reason |
|---|---|
| Physical device or emulator runs | No device attached. Launching the emulator stack (`start-mobile.sh`) runs `alembic upgrade head` against the development database (`hrms_dev`) and starts the port-8000 API, which `test/live` describes as the shared development API. Both are out of scope |
| Any request to a running API, including `test/live` | Needs an isolated API and test accounts. The shared dev API and real data must not be used |
| IDOR and authorization at request level | Same as above |
| Release APK build | Stale local build cache (E-09) |
| iOS build, signing, push | No macOS or Xcode |
| Performance, memory, battery | No device or profiler |
| Screen reader, large text, small screens | No device |
| Dependency CVE scan | No advisory scanner available. `pub outdated` reports age only |
| Production and staging configuration, VPS deployment state | Out of scope (no production access) |

## 4. Files created by this audit

All files are new, in `docs/audits/mobile-production-readiness/`:

- `EXECUTIVE_SUMMARY.md`
- `MOBILE_FEATURE_INVENTORY.md`
- `USER_FLOW_AUDIT.md`
- `API_INTEGRATION_AUDIT.md`
- `BUG_REGISTER.md`
- `SECURITY_AND_PRIVACY_AUDIT.md`
- `UI_UX_AUDIT.md`
- `PERFORMANCE_AND_STABILITY_AUDIT.md`
- `TEST_COVERAGE_AUDIT.md`
- `PRODUCTION_READINESS_SCORECARD.md`
- `REMEDIATION_ROADMAP.md`
- `AUDIT_EVIDENCE.md`

No application code, configuration, test, migration or existing document was modified. Nothing was staged, committed, pushed, stashed or reset, and the branch was not switched. The only file written outside the repository is the probe in the session scratchpad (E-07).
