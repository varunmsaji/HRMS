# 10 — Mobile Application Audit (Flutter)

**Commit:** `325f11a` plus **3 uncommitted mobile edits in the working tree** (`versions_section.dart`, `policy_repository.dart`, `versioned_resources_test.dart`) · **Date:** 2026-12-13
**No device or emulator was used.** Runtime behaviour is not inferred from source.

## 1. Checks executed

| Check | Command | Result |
|---|---|---|
| Static analysis | `flutter analyze --no-pub` (SDK `~/flutter`) | **No issues found** (10.4 s) |
| Tests | `flutter test --no-pub` | **All tests passed: 1,665 passed, 2 skipped** (~4 min). Contains a `google_fonts` warning about network font loading in tests |
| Release build | — | **NOT RUN** (and not in CI) |
| Device / emulator | — | **NOT RUN** |

These results describe the working tree, not HEAD exactly.

## 2. Architecture
- Riverpod state, go_router navigation (~67 routes), Dio API client with a cookie manager, feature-first folders (`01` §3).
- Contract tests read API-generated fixtures (`apps/mobile/test/fixtures/contract`). CI fails if the API schema changes without regenerating them. This is a strong parity safeguard.

## 3. Authentication and storage
| Item | Finding |
|---|---|
| Access token | `flutter_secure_storage` (`core/auth/token_storage.dart:65`) |
| Refresh token | Cookie in `PersistCookieJar(FileStorage(cookieDir))` (`core/api/api_client.dart:74`): an unencrypted file in the app sandbox (F-30, P3) |
| Refresh on 429 | Same per-IP server limit as web (F-03). Mobile client behaviour on 429 not traced |
| Base URL | `--dart-define=API_BASE_URL`, documented default local; no HTTPS enforcement at start-up (F-01) |

## 4. Device capabilities
| Capability | Source evidence | Runtime |
|---|---|---|
| Camera / face punch | `camera`, `google_mlkit_face_detection`; liveness challenge flow with idempotency key reuse on unknown outcome (`face_punch_card_test.dart`) | NOT VERIFIED |
| GPS | `geolocator`; iOS string "read once when you punch" | NOT VERIFIED |
| Push | `firebase_messaging` in code; **no `google-services.json` / `GoogleService-Info.plist`** → no push in any build (F-22) | — |
| File upload / export / share | `file_picker`, `share_plus`, `pdf`, `printing` | NOT VERIFIED |
| Background execution | None (location is not tracked in the background) | — |

## 5. Release readiness (F-01)
| Item | State |
|---|---|
| Android release signing | **Debug key** (`android/app/build.gradle.kts:37`) |
| App identity | `com.staffspectrum.hrms_mobile`; `pubspec.yaml` description "A new Flutter project.", version `0.1.0` |
| Android permissions | INTERNET, POST_NOTIFICATIONS, CAMERA, FINE/COARSE_LOCATION; `data_extraction_rules.xml` present |
| iOS | Deployment target 12.0; camera and location usage strings present; signing and team **not checked** |
| Code shrinking / obfuscation | Not enabled (carried forward from 21 Nov; not re-checked) |
| Network security config / cert pinning | None found (carried forward) |
| Crash reporting | None (F-14) |
| Minimum supported version / force update | None (carried forward B-4) |
| CI build | None |
| Debug output | 7 `print`/`debugPrint`/`kDebugMode` references in `lib/` (low; not reviewed individually) |

## 6. Prior mobile audit
`docs/audits/mobile-production-readiness/` (8 Dec) contains a bug register and a scorecard. Its UX and flow findings are carried forward and were not re-verified here. Read `BUG_REGISTER.md` alongside this document.

## 7. Mobile findings
| ID | Item | Sev |
|---|---|---|
| F-01 | Not distributable (signing, metadata, URL, CI build, version gate) | P1 |
| F-22 | Push not configured | P2 |
| F-10 | Salary panel uses the legacy unscoped POST (`employee_salary_panel.dart:113`) | P2 |
| F-21 | Liveness depends on server default (off) | P2 |
| F-30 | Refresh token in file cookie jar | P3 |
| — | No integration tests, no device runs | P1 (part of F-05) |
