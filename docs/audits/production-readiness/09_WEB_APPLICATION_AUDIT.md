# 09 — Web Application Audit

**Commit:** `325f11a` · **Date:** 2026-12-13
**Important:** no screen was rendered in a browser during this audit. Everything below is from source, static checks and unit tests. Visual, responsive and accessibility findings are carried forward from earlier audits or marked UNKNOWN.

## 1. Checks executed in this audit

| Check | Command | Result |
|---|---|---|
| Typecheck | `npx --no-install tsc --noEmit` | **Exit 0** (local `.next` types from a previous build; CI runs `next typegen` first) |
| Unit/component tests | `npx --no-install vitest run` | **184 files, 1,383 tests passed** (27.5 s); expected jsdom noise ("navigation to another Document", 403 fixture logs) |
| Lint | `npx --no-install eslint .` | **Exit 1: 122 problems (121 errors, 1 warning)**: `react-hooks/set-state-in-effect` 97, `@next/next/no-assign-module-variable` 14, `react-hooks/preserve-manual-memoization` 4, `react/no-unescaped-entities` 4, `exhaustive-deps` 1, `no-deprecated` 1, `react-hooks/refs` 1 |
| Production build | — | **NOT RUN** (writes `.next`; CI ran it successfully on this commit) |
| Playwright e2e | — | **NOT RUN** (needs a running stack; not in CI) |

## 2. Navigation and access
- 104 pages (inventory in `01` §2). Separate platform console with its own auth.
- Role-based menus: on web, an HR admin who is also an employee may get the employee-only menu (settings audit F-31, carried forward). Mobile decides the menu from permissions.
- Unauthorised API calls return 403/404. Pages handle errors through `error.tsx` boundaries (`app/error.tsx`, `error.tsx`, `global-error.tsx`).
- Deep links: dynamic routes for every record type.
- **Missing pages:** privacy/terms (F-02), change password and MFA (F-15), employee bulk import (API exists).

## 3. Forms and reliability (source)
- API client (`src/lib/api/client.ts`):
  - request id per call;
  - `AbortSignal.timeout`;
  - single-flight refresh across tabs (Web Locks);
  - idempotency keys on required endpoints;
  - `If-Match` versions on effective-dated edits (mobile tests mirror the same contract).
- **Defect F-03 (web side):** any non-OK refresh, including 429 rate limiting, clears the session and shows "session expired" (`client.ts:221, 282-284`). A transient server limit becomes a logout.
- New date picker across all date fields (`1c74368`); UTC label consistency fix (`e98d87e`); Shift Rosters Coverage page 404 fixed (`325f11a`). Recent fixes for missing pages and labels suggest routing and labelling regressions are not caught by CI. A Playwright smoke run over all routes would catch 404s like the one fixed in `325f11a`.

## 4. Code quality
- The 97 `set-state-in-effect` errors indicate a widespread pattern of synchronising state in effects. This causes extra render passes and can produce stale or flickering UI on slow networks. Not a security issue. ESLint is non-blocking in CI (F-24).
- 14 `no-assign-module-variable` errors: assignments to a variable named `module` in client code; usually harmless, but they break Next's module handling in some bundling modes.

## 5. Security (web)
- Nonce CSP (`src/middleware.ts`) with a dedicated CSP e2e suite (not in CI).
- Tenant tokens are not in web storage. The platform token is in `sessionStorage` (F-25).
- The company login code is stored in `localStorage` (`login/page.tsx:30-38`). This is a convenience identifier, not a secret.

## 6. UX consistency and accessibility
Carried forward (source-level, not rendered) from `COMPANY_ADMIN_UX_AUDIT_2026-11-26.md`, `ATTENDANCE_PAGE_UX_AUDIT_2026-11-18.md` and `settings-configuration-ux/*`:
- the setup checklist misleads;
- five progress views disagree;
- weekly offs can be set in three places;
- terminology differs between screens (e.g. "Designation" vs "Job title");
- empty dropdowns for HR admins (lookups permission gap).

Accessibility: mobile tests check touch targets and text scaling. No web accessibility audit (axe or screen reader) exists. **UNKNOWN.**

## 7. Web findings
| ID | Item | Sev |
|---|---|---|
| F-03 | Refresh 429 treated as session expiry | P1 |
| F-05 | No browser verification; Playwright not in CI | P1 |
| F-02 | No privacy/terms pages | P1 |
| F-15 | No change password / MFA UI | P2 |
| — | No bulk-import UI | P2 |
| F-24 | 121 ESLint errors, non-blocking | P3 |
| F-25 | Platform token in `sessionStorage` | P3 |
| — | Web accessibility never audited | P3 (UNKNOWN) |
