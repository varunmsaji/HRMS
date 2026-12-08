# 05 — Frontend Deep Dive (Web and Mobile)

Depth: infrastructure files read in full (✅): web `lib/api/client.ts`, `lib/auth/*`, `components/providers.tsx`, `app/layout.tsx`, `app/app/layout.tsx`, `middleware.ts`, `lib/security/csp.ts`, `lib/leave-type/*` (as the sample feature), mobile `core/api/api_client.dart` (first 100 lines), `main.dart`, `core/providers.dart`, `core/router/app_router.dart` (imports + head), `core/resource/resource_config.dart` (head). Individual pages/screens: index-level only (⚠️) — see doc 21f–21k.

## PART 1 — WEB (`apps/web`)

### 1.1 Stack and conventions ✅
Next.js 16 **App Router** (`src/app`), React 18, TypeScript (strict path alias `@/…` → `src/…`), Tailwind 3 + shadcn-style primitives in `src/components/ui` (Radix under the hood), `lucide-react` icons. Dev: `next dev --port 3000 --webpack` (webpack, not Turbopack). Node 20 in Docker.

### 1.2 Directory responsibilities
```
src/
  middleware.ts          ← per-request CSP nonce + security headers (runs on every non-static route)
  app/
    layout.tsx           ← root: Inter font, <Providers>, metadata from request host, `await connection()` (no prerender)
    page.tsx             ← public landing page
    login/ register/ forgot-password/ reset-password/ verify-email/ accept-invite/ onboarding/   ← public auth pages
    platform/            ← operator console (separate login)
    app/                 ← AUTHENTICATED shell: layout.tsx guards with useAuth(); ~30 feature folders:
                           attendance, employees, leave-*, payroll, shifts, rosters, branches, departments,
                           designations, grades, holiday-calendars, work-calendars, weekly-off-patterns,
                           policy-*, settings, setup, notifications, me, dashboard, users …
    error.tsx global-error.tsx app/app/error.tsx   ← error boundaries
  components/
    ui/                  ← primitives (button, dialog, toast…)
    layout/app-shell     ← sidebar/top bar
    common/              ← loading-state, toast, client-error-listener …
    <domain>/            ← forms and tables per feature (e.g. leave-type/leave-type-form.tsx)
  lib/
    api/{client,errors,types}.ts    ← HTTP layer
    auth/                           ← auth-context, token-storage, use-permissions, landing, validate-login
    <domain>/{types,use-*,validate-*}.ts   ← per-feature types, data hooks, form validation/payload builders
    security/csp.ts  observability/  dates/  settings-guide/ …
  hooks/                 ← shared hooks
```
Rule of thumb: **page = orchestration + state; component = presentation; lib/<domain> = types, validation, hooks, API calls.**

### 1.3 Rendering model ✅ (important and unusual)
* Every page is **rendered per request** — `app/layout.tsx` calls `await connection()` from `next/server`. Reason (comment): the strict CSP uses `script-src 'nonce-…' 'strict-dynamic'`; Next can only stamp the per-response nonce on its framework scripts while rendering *for a request*, so a build-time prerendered page would be unhydratable. Consequence: no static generation, no CDN caching of HTML; every navigation hits the Node server (`next start` / standalone).
* Most feature pages begin with `"use client"` — they are **client components** that fetch data in `useEffect` after hydration. Server components are used for the layout/metadata only. This is a deliberate "SPA inside App Router" approach: simple auth (token in browser storage) at the cost of no server-side data fetching.

### 1.4 Auth and routing ✅
```mermaid
flowchart TD
  A[Root layout → Providers: ToastProvider → ClientErrorListener → AuthProvider] --> B[AuthProvider useEffect: loadSession from localStorage]
  B -->|none| U[status=unauthenticated]
  B -->|exists| C[GET /auth/me → user{permissions[], …}]
  C --> D[status=authenticated]
  U --> E[/app layout: router.replace '/login']
  D --> F[AppShell → page]
  G[apiClient 401 + failed refresh] --> H[clearSession + SESSION_EXPIRED_EVENT] --> U
```
* **`AuthContext`** (`lib/auth/auth-context.tsx`): `useState` holds `{status: loading|authenticated|unauthenticated, session, user}`; `login`, `applyTokenResponse`, `logout` wrapped in `useCallback`; the context value is `useMemo`-ed to avoid re-rendering all consumers; a `window` event (`hrms:session-expired`) lets the non-React API client notify React without an import cycle.
* **Permissions in the UI:** `usePermissions()` returns `can(code)` / `canAny([...])` from `user.permissions` — *hide actions the user cannot perform*; the server still enforces (comment: "never blocks a request itself").
* **Guard:** `app/app/layout.tsx` returns a loading state while `status==="loading"`, `null` while redirecting. Gated content is *absent*, not disabled.
* **Multi-company:** `session.companyId` + `companies[]`; every request sends `X-Company-Id` from the session; server verifies it matches the token (doc 04).
* **Employee vs manager mode:** `lib/auth/use-employee-mode.ts`, `landing.ts` choose the post-login landing route ⚠️.

### 1.5 The API layer ✅ (`lib/api/client.ts`, 317 lines) — walkthrough in doc 04 §3.2
Features worth knowing: `DataEnvelope`/`ListEnvelope` unwrapping (`rawEnvelope` for pagination), `ifMatch` → `If-Match` header for optimistic concurrency, `newIdempotencyKey()` helper, 30 s default / 120 s transfer timeouts via `AbortController`, caller-supplied `AbortSignal` (cancelled requests throw `AbortError`, not `ApiError`), multipart `FormData` passthrough (no forced JSON header), `download()` returning `{blob, filename}` from `Content-Disposition`, single-flight refresh + cross-tab Web Lock.

### 1.6 A feature, end to end (leave types) ✅
1. **Route:** `app/app/leave-types/page.tsx` (407 lines, client component) — `usePermissions`, local state (`leaveTypes`, `loading`, `error`, `createOpen`, `createValues`, `createErrors`, `creating`, `editing`…).
2. **Types:** `lib/leave-type/types.ts` (`LeaveType`, payload types).
3. **Validation & payloads:** `lib/leave-type/validate-leave-type.ts` — pure functions: `validateLeaveTypeForm(values)` returns an errors object; `buildLeaveTypeCreatePayload(values)` maps camelCase form state → snake_case API body (`is_paid_default`, …); `leaveTypeToFormValues` the reverse. Being pure, they are unit-tested (`*.test.ts`).
4. **Data hook:** `lib/leave-type/use-leave-types.ts` — the standard pattern: `useEffect` + `let current = true` cancellation flag + `apiClient.get("/leave-types")`; returns `[]` on error ("or when the user may not read them").
5. **Form component:** `components/leave-type/leave-type-form.tsx`.
6. **Submit:** `apiClient.post("/leave-types", payload)` → on success refetch + toast; on `ApiError` map `error.details[].field` to field errors.
7. **Server:** `leave/router.py` → `POST /leave-types` requires `LEAVE.TYPE_MANAGE` (`GET /leave-types` only needs a tenant context — doc 08) → service → repository.

This **validate → build payload → call → reflect server errors** shape repeats in ~30 domains (`lib/*`), which is why the file index shows parallel `lib/<domain>` and `components/<domain>` folders.

### 1.7 State management ✅
No global store. Layers: **component state** (`useState`), **context** (auth, toast), **module-level singletons** (refresh promise), **URL** (`use-initial-tab.ts`, query params ⚠️), **localStorage** (session). Data is **not cached** across pages: each page refetches. Trade-offs: simple and explicit; duplicates requests, no stale-while-revalidate, hand-rolled loading/error each time. *Alternatives:* TanStack Query/SWR (cache, dedupe, retries), React Server Components with server fetch (needs cookie-based sessions instead of bearer from localStorage).

### 1.8 Forms ✅/⚠️
Controlled inputs + hand-written validators; no form library. Server-side validation errors (`details[].field`) are reflected. Date/timezone helpers in `lib/dates`, `lib/timezones.ts` (company-timezone rendering, ADR-0010).

### 1.9 Performance ⚠️
Per-request rendering (no static HTML); webpack production build; `next/font` self-hosted Inter; code-splitting by route (App Router default). No `React.lazy`/dynamic imports counted (not searched ❓); lists are paginated server-side (`getList` with `page/per_page`).

### 1.10 Error handling & observability — doc 13 §7. Security — doc 12 §5.

### 1.11 Testing ✅ (doc 17): 178 test files under `src` (Vitest + Testing Library + jsdom), Playwright e2e in `e2e/` (2 specs: `policy-followers.e2e.ts`, `work-calendar.e2e.ts`, plus `support.ts`/`global-setup.ts`) and CSP e2e.

---

## PART 2 — MOBILE (`apps/mobile`)

### 2.1 Stack ✅
Flutter (Dart ≥3.7), **Riverpod 2** (`flutter_riverpod`), **go_router 14**, **dio 5** + persistent cookie jar, `flutter_secure_storage`, camera + ML Kit face detection, geolocator, Firebase Messaging (optional).

### 2.2 Layout ✅
```
lib/
  main.dart                ← bootstrap (below)
  core/
    api/       api_client.dart (dio, envelope, refresh, request-id), api_error.dart, cookie_storage.dart, envelope.dart
    auth/      auth_types, permissions (constants added screen by screen), surface (employee vs manager surface), token_storage
    router/    app_router.dart (go_router config, large)
    resource/  ResourceConfig + generic list/detail screens → one pair of screens serves many CRUD resources
    forms/ requests/ nav/ theme/ widgets/ diagnostics/ export/ time.dart format.dart json.dart validation.dart providers.dart
  features/<domain>/{data,domain,presentation,state}
    data/         repositories (HTTP calls)
    domain/       pure Dart models + business helpers (e.g. attendance/domain/day_explanation.dart, punch_form.dart)
    presentation/ screens & widgets
    state/        Riverpod controllers/providers (e.g. attendance/state/punch_controller.dart)
```
Domains: approvals, attendance (largest: 98 Dart files), auth, dashboard, employees, home, leave, notifications, onboarding, organisation, payroll, profile, shell, splash.

### 2.3 Bootstrap ✅ (`main.dart`)
`WidgetsFlutterBinding.ensureInitialized()` → `installGlobalErrorHandlers()` → `initTimeZones()` → `ApiClient.getInstance()` (async: opens the persisted cookie jar) → wires `AppDiagnostics.instance.sink` to `POST /client-errors` (unless `--dart-define=CLIENT_ERROR_REPORTING=false`) → `FirebasePushMessaging.tryCreate()` (no-op instance if Firebase isn't configured) → `runApp(ProviderScope(overrides:[apiClientProvider.overrideWithValue(apiClient), pushMessagingProvider.overrideWithValue(push)], child: HrmsApp()))`. The `apiClientProvider` is declared to `throw UnimplementedError` and **overridden in main()** because it needs async init — a standard Riverpod pattern.

### 2.4 API client ✅
Base URL from `--dart-define=API_BASE_URL` (default `http://localhost:8000`; Android emulator needs `http://10.0.2.2:8000`). Mirrors the web client: `/v1` envelope, `Authorization` + `X-Company-Id`, `X-Request-Id` (`req_<millis>_<hex>`), 401→refresh→retry with a `Completer` for single-flight, **cookie jar persists the HttpOnly `hrms_refresh` cookie** exactly like a browser (`dio_cookie_manager`), timeouts 10/30/60/120 s. Contract parity with the API is enforced by CI: fixtures exported from Pydantic schemas feed Flutter tests (`apps/mobile/tool/export_contract_fixtures.py`, `test/fixtures/contract`).

### 2.5 Navigation ✅/⚠️
`go_router` with redirect logic keyed on `authControllerProvider` state and the **surface** (`core/auth/surface.dart`: employee vs manager/admin) — `employee_theme_scope` and `nav_entries` adapt UI per surface. Public routes: login, register, forgot/reset, verify-email, accept-invite, public onboarding. Many setup screens are *configured* rather than hand-coded via `ResourceConfig`/`resource_screens` (branches, departments, calendars, leave/payroll resources) — "list, create, view, edit (PATCH with `If-Match`), deactivate/reactivate".

### 2.6 Face capture (mobile-specific) ✅/⚠️
`google_mlkit_face_detection` for on-device framing/pose (`face_framing.dart`, `face_pose_tracker.dart`, `active_liveness*.dart`), `camera` plugin, multi-frame capture sent as multipart to `/attendance/face-punches/me` after fetching a liveness session (doc 11). "Active liveness" in the mobile app (`active_liveness_test.dart`) is a client-side UX challenge **in addition to** the server's passive check — it does not replace server-side verification (the server never trusts the client).

### 2.7 Testing
`apps/mobile/test` (≈131 files incl. tool): domain logic tests, widget tests, contract fixture tests, export tests; CI runs `flutter analyze` and `flutter test` on Flutter 3.29.2.

## PART 3 — Web ⇄ Mobile parity
Shared contract: same endpoints, envelopes, error codes, request-id scheme, idempotency/If-Match conventions; "attendance metrics parity" fixture `apps/api/tests/fixtures/attendance_metrics_parity.json` (commit `21314ae`). Docs tracking gaps: `docs/audits/` "web vs mobile" files ❓ not read.

## Practice
1. Add a read-only field to the leave-type table: change `types.ts`, the page's table, and (if the API lacks it) the Pydantic `Read` schema — then run `export_contract_fixtures.py`.
2. In `client.ts`, find the exact line that prevents a refresh storm; explain what breaks without the Web Lock.
3. In the mobile app, `X-Company-Id` is attached at `core/api/api_client.dart:127`.
