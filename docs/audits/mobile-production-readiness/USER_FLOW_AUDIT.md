# User flow audit

Every journey below was traced through the source, from screen to provider to repository to API route to response to UI. None was run on a device or against a running API. The status column records what the code does, not observed behaviour.

Status legend: **OK** means traced end to end with no defect found. **Defect** means a defect was found, with its ID from `BUG_REGISTER.md`. **Unverified** means it depends on something not inspectable here.

## 1. Employee journeys

| # | Journey | Expected path | Failure and recovery behaviour in code | Status |
|---|---|---|---|---|
| E1 | First-time sign-in (email, or company code + employee ID) | `POST /auth/login` → save session → `GET /auth/me` → `/app/home` | Field errors are shown inline. The identifier and company code are remembered; the password never is (`login_prefs.dart`). | OK |
| E2 | Returning user, cold start | Splash → stored session → `GET /auth/me` → Home | A 401 refreshes once. A rejected refresh goes to login with "session expired" and returns to the same screen. **A network or 5xx failure on `/auth/me` leaves no profile and nothing retries** | **MOB-003** |
| E3 | Access token expires mid-use | Any call → 401 → `POST /auth/token/refresh` → replay | Single-flight refresh (`_refreshOnce`). An unreachable refresh keeps the session and reports a network error. **Downloads skip this path** | OK, except **MOB-002** |
| E4 | Plain punch in | Attendance or Home → geofence policy → one GPS fix if required → `POST /attendance/punches/me` with idempotency key → refresh today | Buttons disabled while busy. A geofence refusal opens "Punch not recorded" with retry. Repeat-punch and too-early warnings are shown as cards. No response keeps the key. **A gateway 5xx drops the key; a killed app drops it too** | OK, except **MOB-008**, **MOB-009** |
| E5 | Face punch | Geofence preflight → `POST …/liveness-sessions` → camera with active liveness → fresh GPS fix → `POST /attendance/face-punches/me` | Frames are cleared after each attempt. An expired challenge says "took too long". Camera denial is explained. An unknown outcome keeps the key and says a retry is safe | OK (camera untested on a device) |
| E6 | Navigate away during a punch | `PunchUi.active` becomes false → no dialogs; controller auto-disposes with its keys | The request finishes server-side, and the next screen re-reads today | OK |
| E7 | Punch out, then check history | `/attendance/days` (14 business days in company zone), month card, day detail | Times are shown in the company zone (`core/time.dart`) | OK |
| E8 | Download monthly statement | Month card → `GET /attendance/employees/{id}/statement` → share sheet | **An error body is shared as the PDF; a 401 is not refreshed** | **MOB-002** |
| E9 | Apply for leave | `/leave-types`, `/leave-balances` → form → `POST /leave-applications` with `Idempotency-Key` | Busy flag. Field errors are mapped. A 403 is explained. Asks before discarding edits. **A gateway 5xx drops the key** | OK, except **MOB-009** |
| E10 | Request an attendance correction | Day → correction form → `POST /regularizations` | **Offers types the policy refuses, including one never allowed** | **MOB-006** |
| E11 | View a payslip | `/app/me/payslips` → `/:runId` → PDF and print | Errors use the shared error view | OK |
| E12 | Open a notification (in app, banner, push tap from cold start) | `action_url` → `safeNotificationPath` → route | A push tap waits for sign-in. Unsafe URLs fall back to the notification centre. **Employee links open the list (MOB-017); an unknown path shows the framework error page (MOB-014)** | OK, minor defects |
| E13 | User with no shift, no attendance records, no balances, no notifications | Empty states ("No leave types yet", no-records states) | Empty and failed states are separate (`ApprovalQueue.failed`, `StateMessage`) | OK by code; visual not verified |
| E14 | Session expires while filling a form | Redirect to `/login`, then back to the route after sign-in | **Typed input is lost** | **MOB-022** |
| E15 | Sign out | Confirm → unregister push → `POST /auth/logout` → clear storage → `/login` | **Offline: the refresh cookie stays. Exports stay in the cache.** | **MOB-007**, **MOB-010** |

## 2. Manager journeys

| # | Journey | Expected path | Failure and recovery behaviour in code | Status |
|---|---|---|---|---|
| M1 | See what needs a decision | Home card → `/app/approvals` → four parallel queues (20 per kind) + one `GET /employees/{id}` per requester | A failed queue shows "couldn't load", not empty. **Items at a stage the manager cannot decide are listed and counted.** One request per employee | **MOB-005**, **MOB-015** |
| M2 | Approve or reject | Item → detail → dialog → `POST …/approve` with `If-Match: version` | 403 self-approval or approver mismatch, and 409 "already moved on", are all explained. **No in-flight state** | OK, except **MOB-016** |
| M3 | Swipe to decide | `Dismissible.confirmDismiss` opens the same dialog; the swipe never decides by itself | n/a | OK |
| M4 | Concurrent decision by another approver | Second `If-Match` → 409 → "Refresh to see its current state" | n/a | OK |
| M5 | Network fails during approval | `NetworkError` → message in the dialog; the dialog stays open | A retry after a decision that actually landed gets 409, which is safe | OK |
| M6 | Team attendance | `/app/team-attendance?date&bucket&flag&missing` → team day | Quick chips, period-close and "not calculated" notices | OK by code |
| M7 | Manager with no team | Team screens return empty lists | Empty state | Unverified visually |
| M8 | Old notification for a request already decided | Item route → detail reloads → decided state, no buttons (`isPending`) | n/a | OK |

## 3. HR and administrator journeys

| # | Journey | Status |
|---|---|---|
| H1 | Employee list, create employee (sectioned form), record tabs | OK by code; tests in `employees_screen_test`, `employee_record_*` |
| H2 | Onboarding: case list → detail → verify or reject sections and documents → activate | OK by code |
| H3 | Register and report export (filter-aware) | **MOB-002** for error responses |
| H4 | Face enrollment review (approve or reject with photos) | **MOB-002**: a missing angle renders as a broken image |
| H5 | Pay run: detail → bank advice → share | **MOB-002**, **MOB-010** |
| H6 | Policy setup (attendance, overtime, correction, leave), assignments, resolution | OK by code (`policy_setup_test`, `set_policies_test`) |
| H7 | Company profile, including the company login code | OK by code (`company_profile_test`) |
| H8 | Restricted user opens an administrator link | `guardRedirect` → landing page. **Not applied while the profile is missing** (MOB-003) |
| H9 | Membership revoked or account disabled | Next refresh → 401/403 → session cleared → login. If `/auth/me` returns a non-401 instead, the app falls into the MOB-003 state. **Unverified** which status the API returns |

## 4. Key flows

### Authentication and refresh

```mermaid
sequenceDiagram
  participant S as Screen
  participant C as ApiClient
  participant T as TokenStorage
  participant A as API
  S->>C: request
  C->>T: load access token
  C->>A: call (Bearer, X-Company-Id)
  A-->>C: 401
  C->>A: POST /auth/token/refresh (cookie), single flight
  alt refreshed
    A-->>C: 200 new token
    C->>T: save
    C->>A: replay request
  else rejected (400/401/403)
    C->>T: clear
    C-->>S: ApiError 401 → AuthController → /login (session expired)
  else unreachable (timeout or 5xx)
    C-->>S: NetworkError (session kept)
  end
  Note over C: ResponseType.bytes returns before this logic runs (MOB-002)
```

### Punch

```mermaid
flowchart TD
  A[Tap Punch in] --> B{busy?}
  B -- yes --> Z[ignored]
  B -- no --> C[GET geofence-policy/me]
  C --> D{policy}
  D -- DISABLED --> F
  D -- OPTIONAL/REQUIRED --> E[one GPS fix]
  E -- refused & REQUIRED --> E2[Location needed dialog] --> E
  E --> F[POST punches/me + idempotency key]
  F -- 2xx --> G[Punched in · refresh today]
  F -- no response --> H[keep key · say retry is safe]
  F -- 502/503/504 --> I[new key next time · MOB-009]
  F -- geofence 4xx --> J[Punch not recorded · retry]
  F -- repeat/too-early 4xx --> K[warning card]
  H -. app killed .-> L[key lost · MOB-008]
```

## 5. Web and mobile parity reassessment (7 Dec baseline)

Re-checked against `341fe9d` by searching both clients (E-10).

- The 7 Dec status document covers commits up to `1e26ec7`. Only two commits have landed since then: `ece262f` (`.gitignore`) and `341fe9d` (nginx and deployment). Neither adds a web or mobile feature.
- The 7 Dec document records `HEAD`/`origin/test` as `76628d4`. That SHA is actually `origin/main`, the 23 Nov merge of PR #80; see `AUDIT_EVIDENCE.md` §1.

| Gap | Still open | Recommendation | Reasoning |
|---|---|---|---|
| Automation Centre management | Yes | **Keep web-only.** Record it in `INTENTIONAL_PLATFORM_DIFFERENCES.md` | A low-frequency administrator task built around dry runs and run history, which suits a large screen. Mobile already opens automation notification links |
| Shift-hour labels in pick-lists | Yes | **Port to mobile** after confirming the API with `current_start_time` is deployed | Small. Avoids HR picking the wrong shift on the phone. Fixtures already exist |
| Attendance digest settings | Yes | **Keep web-only** for now | A set-once preference for managers and HR |
| Employee bulk import | Yes (both clients) | **Web first**, never mobile | Spreadsheet upload and row-error review are desktop tasks |
| Mobile-only: face punch, GPS punch, push, Approvals inbox | n/a | Keep. The inbox's stage issue (MOB-005) affects the web list pages too | n/a |

These are recommendations only. The parity documents in `docs/audits/web-mobile-parity/` have uncommitted edits that are not part of this audit and were not changed.
