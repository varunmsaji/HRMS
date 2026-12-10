# Security and privacy audit (mobile)

Method: source and configuration review, plus one local probe. Nothing was sent to a running API. No real data was accessed and no destructive test was run.

## 1. Controls in place (verified by reading)

| Area | Control | Evidence |
|---|---|---|
| Access token | Stored in Keychain/Keystore via `flutter_secure_storage`. Lifetime 15 min (API default) | `core/auth/token_storage.dart`; `apps/api/.../settings.py:129` |
| Refresh token | Never handled by app code. It is an HttpOnly cookie in a persisted jar, excluded from Android backup, device transfer and iCloud | `api_client.dart:72-75`, `data_extraction_rules.xml`, `AppDelegate.swift`, `cookie_storage.dart` |
| Transport | Release Android blocks cleartext (only the debug manifest allows it). iOS has no ATS exceptions | `android/app/src/debug/AndroidManifest.xml`, `Info.plist` |
| Tenant isolation | `X-Company-Id` comes from the server's token response, not from user input. The API scopes every query by company | `api_client.dart:127-130` |
| Authorization | The client route guard is explicitly UX only. Decisions are enforced server-side, with self-approval and approver-mismatch codes | `nav_entries.dart:194`, `attendance/service.py:6537-6556` |
| Navigation from notifications | Only relative `/app/...` paths. `//` and `://` are refused | `app_notification.dart:52-56` |
| Error exposure | No raw server text without a reference. Release error widget shows fixed text. Diagnostics carry no message bodies | `main.dart:70-98`, `app_diagnostics.dart`, `test/core/error_exposure_guard_test.dart` |
| Logging | Two `debugPrint` calls, debug-only, no personal data. No Dio log interceptor | grep (E-11) |
| Hard-coded secrets | None found in `lib/`. Firebase config is not committed. The repository has gitleaks in CI | grep (E-11), `.gitleaks.toml` |
| Face data | Frames held in memory and cleared after each attempt. Liveness is judged server-side. A client "liveness passed" claim is never trusted | `punch_controller.dart:307`, `face_punches/me` docstring |
| Location | Foreground only, one fix per punch, no background permission | `AndroidManifest.xml`, `Info.plist` usage strings |
| Backups | `allowBackup="false"`, `fullBackupContent="false"` | `AndroidManifest.xml` |
| Idempotent writes | Punches, leave and payroll adjustments | MOB-008 and MOB-009 for the gaps |

## 2. Findings

| ID | Priority | Summary |
|---|---|---|
| MOB-007 | P2 | Signing out offline leaves a valid 30-day refresh cookie on disk |
| MOB-010 | P2 | Bank advice, directory and statement exports stay in the cache after sign-out. The filename from `Content-Disposition` is used unsanitised |
| MOB-012 | P3 | Full notification text on the lock screen. Pushes continue after the session expires until the next sign-in |
| MOB-018 | P3 | The refresh cookie sits in a plaintext file, while the short-lived access token is in secure storage |
| MOB-013 | P3 (Risk) | Token emails may use the claimable `hrms://` scheme if `mobile_app_link_base` is set. The default is off |
| MOB-001 | P1 | A debug-signed release, and the default base URL is HTTP |
| MOB-011 | P2 | No native crash visibility, so security-relevant crashes are unseen |
| MOB-020 | P4 | Dependency CVE status not verified |

## 3. Session and data lifecycle

```mermaid
stateDiagram-v2
  [*] --> SignedOut
  SignedOut --> SignedIn: login (token saved, cookie set)
  SignedIn --> SignedIn: 401 → refresh → replay
  SignedIn --> Expired: refresh rejected
  Expired --> SignedOut: TokenStorage cleared, cookie left (already revoked)
  SignedIn --> SignedOut: logout online (server clears cookie)
  SignedIn --> SignedOutWithCookie: logout offline (MOB-007)
  SignedIn --> NoProfile: /auth/me fails (non-401) (MOB-003)
```

These remain on the device after sign-out:

| Item | Remains? | Notes |
|---|---|---|
| Access token | No | n/a |
| Refresh cookie | Yes when offline | MOB-007 |
| Remembered identifier and company code | Yes | Intended (MOB-UX-030). "Not you?" clears them |
| Exported files | Yes | MOB-010 |
| In-memory Riverpod caches | No | Data providers are auto-disposed, or keyed on the user id (`notificationPopupProvider`) |
| FCM token | Unregistered server-side on a normal sign-out; not on expiry | MOB-012 |

## 4. Authorization and IDOR

- The mobile app sends IDs it received from the API (employee, request, run). It never builds IDs from user input.
- IDOR protection therefore rests entirely on the API's company and scope checks. These were reviewed only at the approval-decision points.
- **No request-level IDOR test was run**, for example fetching another employee's `/attendance/employees/{id}/statement` as an employee. It needs an isolated API and two test accounts. This is the most important security verification still outstanding (see Phase 5 in `REMEDIATION_ROADMAP.md`).

## 5. Not verified

- Behaviour of the production TLS certificate and host. There is no certificate pinning, which is acceptable if the decision is recorded.
- Android `targetSdk` and `minSdk` values, which come from the Flutter defaults for 3.29.2 and were not printed.
- Whether rooted or jailbroken devices should be refused. There is no policy and no detection.
- Push payload content for every notification type.
