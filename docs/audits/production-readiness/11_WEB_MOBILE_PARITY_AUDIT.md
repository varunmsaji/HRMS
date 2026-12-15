# 11 — Web and Mobile Parity Audit

**Commit:** `325f11a` · **Date:** 2026-12-13
**Basis:** feature-presence comparison by code search (re-checked for the gaps below), plus `docs/audits/web-mobile-parity/CURRENT_STATUS_2026-12-07.md` (carried forward). **No behaviour was compared at runtime.** Both clients share one API, so business rules and validation are enforced server-side and are identical by construction. Client-side validation and wording may differ.

## 1. Parity matrix (essential outcomes)

| Business task | Web | Mobile | API | Classification |
|---|---|---|---|---|
| Log in, session refresh | Yes | Yes | Yes | Same (both hit F-03) |
| Change password | No | No | No | Backend limitation (F-15) |
| Punch in/out | Web punch | GPS + face punch | Yes | Intentional difference |
| Attendance history / calendar / statement | Yes | Yes | Yes | Parity |
| Attendance filters, drill-downs, exports | Yes | Yes (`968ba58`) | Yes | Parity (committed, unverified on device) |
| Regularization request / approve | Yes | Yes | Yes | Parity |
| OT approve | Yes | Yes | Yes | Parity |
| Single approvals inbox | Separate lists | Unified inbox | Yes | Intentional difference |
| Leave apply / approve / balances | Yes | Yes | Yes | Parity |
| Payslips (self) | Yes | Yes | Yes | Parity |
| Employee records and actions | Yes | Yes | Yes | Parity |
| Employee salary setup | `/salary/setup` | **legacy `/salary` POST** | Both | **Inconsistent implementation**: mobile bypasses scope and compensation checks (F-10) |
| Onboarding cases | Yes | Yes | Yes | Parity |
| Rosters / schedules | Many views | Schedule screens | Yes | Partial; weekly-schedule response compatibility after `074cf1f` **not verified** (carried forward) |
| Shift-hour labels in pick-lists | Yes | **No** | Yes | Missing mobile feature (P3) |
| Attendance digest settings | Yes | **No** | Yes | Missing mobile feature (P3; admin task, web acceptable) |
| Automation Centre management | Yes | **No** (deep links only) | Yes | Missing mobile feature (P4; admin task) |
| Employee bulk import | **No** | **No** | Yes | Missing on both (P2) |
| Setup / settings | Full | Read views and partial | Yes | Intentional (setup is a desktop task) |
| Platform console | Yes | No | Yes | Intentional |
| Push notifications | — | Code yes, **config no** | Yes | Missing (F-22) |
| Privacy notice / consent | No | No | No | Missing on both (F-02) |

## 2. Can users complete the same essential tasks on both platforms?
- **Employee:** yes for punch, history, regularization, leave and payslips, if the mobile app can be installed (F-01) and push works (F-22).
- **Manager:** yes (approvals on both).
- **HR/Admin:** web is the primary tool. Mobile covers records and approvals, but salary changes from mobile go through the weaker endpoint (F-10).

## 3. Not verified
- Behaviour inside matching screens.
- Wording, visual and accessibility parity.
- Device behaviour.
