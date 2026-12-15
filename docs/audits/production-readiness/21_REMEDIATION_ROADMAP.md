# 21 — Remediation Roadmap

**Commit:** `325f11a` · **Date:** 2026-12-13 · **Plan only. Nothing here has been implemented.**
Effort guesses (S = ≤1 day, M = 2–4 days, L = 1–2 weeks) are rough. Every item ends with its verification, because "fixed" means "fixed and verified".

---

## Phase A — Critical blockers (before any real customer data)

| # | Task | Findings | Scope | Risk | Prio | Effort | Tests / acceptance |
|---|---|---|---|---|---|---|---|
| A1 | Refresh, reset and verify limits keyed by token family/user/email plus a high per-IP ceiling; web and mobile treat 429 on refresh as transient | F-03 | `identity/router.py`, `shared/rate_limit.py`, `web/src/lib/api/client.ts`, mobile API client | Low | 1 | S–M | Integration test: 11th refresh from one IP still succeeds for distinct users; client test: 429 keeps the session. Load test: 200 users, one IP, zero logouts |
| A2 | Close the legacy salary POST: same checks as `/salary/setup` (compensation permission in scope, no self-edit) or remove it; move mobile to `/salary/setup` | F-10 | `payroll/router.py:383`, `service.py:1409`, mobile `employee_salary_panel.dart` | Low | 1 | S | 403 tests for out-of-scope and self; mobile contract test |
| A3 | Decide and implement payroll visibility for branch-limited HR | F-09 | `core/rbac/service.py` prefixes or payroll read filters | Medium (policy) | 1 | S–M | Test: out-of-branch payslip → 404 (or HR has no payroll grant) |
| A4 | Seed guard plus remove the demo credentials doc; verify the production DB has no seed users | F-04 | `scripts/seed.py`, docs | Low | 1 | S | Seed refuses outside development; production query returns 0 seed emails |
| A5 | Closed-neighbour reconciliation: flag or adjust when a re-owned punch's old day is closed | F-12 | `attendance/service.py` `_recalculate_neighbours` | Medium | 2 | M | Month-boundary night-shift integration test |
| A6 | Privacy notice, terms, consent capture (first login, face enrolment), written data-rights and retention procedure | F-02 | web pages, mobile screen, consent table, legal text | Legal | 1 | M (+ legal) | Consent recorded per user; screenshots |
| A7 | Key escrow plus restore drill (DB + MinIO + PII decrypt) on a fresh host; confirm backup timer and alerts live | F-06 | Ops | Low | 1 | S–M | Drill log with RPO/RTO |
| A8 | Encrypt or delete laptop production dumps; rotate TLS key if exposed; retire the production key from `dev-vps-db.sh` before real data | F-07, F-08 | Ops | Low | 1 | S | No plaintext production artefacts on laptops |
| A9 | Face liveness on wherever face punch is enabled | F-21 | config / UI warning | Low | 2 | S | Photo-of-photo test refused on device |

## Phase B — Core workflow reliability

| # | Task | Findings | Effort | Acceptance |
|---|---|---|---|---|
| B1 | Reassign for regularization and OT; re-route prompt on manager deactivation; optional HR escalation after N days | F-11 | M | No unapprovable request after deactivation |
| B2 | TDS: 87A marginal relief, previous-employer income (12B), surcharge, or a written limitation in the pilot contract | F-20 | M–L | Golden tests against published tax tables |
| B3 | Owner decisions on open policy items affecting the pilot | F-23 | owner time | Decision log signed |
| B4 | Setup readiness fixes (checklist prerequisites, single readiness model, HR lookup access, CONFIG_ERROR notifies HR) | No register ID; carried forward from `17` and the existing settings remediation roadmap | M–L | Per `docs/audits/settings-configuration-ux/SETTINGS_REMEDIATION_ROADMAP.md` |
| B5 | Employee bulk-import UI (web) | No register ID; gap from `11` (parity) | M | Import a 500-row file end to end |
| B6 | Single-admin payroll guidance (explain maker-checker, or allow a documented second approver) | F-34 | S | UI shows who can approve |
| B7 | Statutory return exports (PF ECR, ESI, PT) if the pilot customer needs them | F-35 | L | Files accepted by the portals' validators |

## Phase C — Web and mobile stability

| # | Task | Findings | Effort | Acceptance |
|---|---|---|---|---|
| C1 | Mobile release: keystore, app identity, versioning, required HTTPS base URL, minimum-version gate, CI signed build | F-01 | M | Internal-testing track build installs and logs in |
| C2 | Firebase per environment; test push | F-22 | S–M | Approval push arrives on device |
| C3 | Mobile refresh cookie in secure storage | F-30 | S | Cookie file absent from sandbox |
| C4 | Playwright smoke over all 104 routes plus the journey checklist in CI | F-05 | M | CI job green |
| C5 | ESLint clean, then blocking | F-24 | M | `eslint .` exit 0 in CI |
| C6 | Change password and MFA (platform and admins first) | F-15 | M | Platform login requires TOTP |
| C7 | End-to-end pass per persona (journey list `04` §9) | F-05 | M | Recorded evidence |

## Phase D — Infrastructure and operations

| # | Task | Findings | Effort |
|---|---|---|---|
| D1 | Immutable image tags (git SHA), written and rehearsed deploy and rollback runbook, host proxy config in repo | F-17 | M |
| D2 | Container memory limits; beat healthcheck; persistent beat schedule or catch-up for all daily jobs | F-17 | S |
| D3 | Node 22 LTS for web image and CI | F-18 | S |
| D4 | Error tracking for API, web and mobile with PII scrubbing; alert receiver configured | F-14, `14` A-1 | S–M |
| D5 | Retention jobs (sessions, tokens, notifications, outbox/email log, idempotency; audit policy) | F-16 | M |
| D6 | RLS catalog test plus runtime cross-tenant tests for attendance, leave and payroll tables; record in the catalog test's allow-list why each of the 7 non-RLS tenant tables is exempt | F-19, F-26 | S–M |
| D7 | Migration target guard; pre-migration backup step; migration rehearsal on an anonymised production copy | F-31, F-05 | S–M |
| D8 | Measure at 1k/5k employees; move pay-run compute, period finalise and large exports to Celery if slow | F-13, F-32 | M–L |
| D9 | Role-level `statement_timeout` / `idle_in_transaction_session_timeout`; pool sizing | F-27 | S |
| D10 | Pin gitleaks and actions by digest/SHA | F-28 | S |

## Phase E — Product polish
- Terminology unification.
- Settings IA (weekly offs in one place, leave year safeguard, timezone warning).
- Web accessibility audit.
- Mobile parity for digests, shift labels and automation (if wanted).
- Repo hygiene (F-29, F-33).
- Platform token handling (F-25).

## Order and parallelism

```
Week 1   A1 ─ A2 ─ A4 ─ A3(decision)   ║  A6 legal/product   ║  A7, A8 ops   ║  C1, C2 mobile release
Week 2   B1, A9, A5                     ║  A6 build            ║  D3, D10      ║  C1 cont.
Week 3   C7 end-to-end pass on staging (needs A1–A9, C1–C2)  →  closed pilot gate
Then     B2–B7, C3–C6, D1–D9, E
```

- **Can run in parallel:** legal/privacy (A6), ops (A7, A8, D-items), mobile release (C1, C2), and the small API fixes (A1–A4).
- **Must be sequential:**
  - A3 needs an owner decision first.
  - C7 (end-to-end) only makes sense after the Phase A fixes are merged and deployed to staging.
  - D7 (migration rehearsal) must come before any further migration deploy with real data.
  - D8 measurement must come before deciding on the async rewrite.

**Closed-pilot gate** (matches `22` Q11):
- A1–A4 and A6–A9 done and verified.
- B1 (reassignment for regularization and OT) done and verified.
- C1, C2 and C7 done and verified.
- B3 decisions recorded.
- Restore drill passed.
- For a single-admin customer, also B6 or a named second approver.

A5 (F-12) is strongly recommended before the pilot when night shifts cross a period close. It is required before public production (`22` Q12).
