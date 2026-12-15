# 20 — Production Readiness Scorecard

**Commit:** `325f11a` · **Date:** 2026-12-13

## How to read this

- Each area is scored 0–100 for **evidenced** readiness, not code completeness. Code that exists but has never run end to end scores in the middle, however good it looks.
- **Evidence level** per area: **S** source read in this audit · **U** unit tests run in this audit · **C** CI integration/security suites passed on this commit (run 48543853816, not re-run here) · **R** runtime, UI or device verification (**none exists for any area**).
- A high score does not override a blocker; blockers are listed per area and decide the verdict in `22`.

## Scores

| Area | Weight | Score | Weighted | Evidence | Confirmed blockers | Main deductions |
|---|---:|---:|---:|---|---|---|
| Core business functionality | 15% | 60 | 9.0 | S, U, C | F-05 | Broad feature set (439 endpoints, 104 web pages, 14 mobile features), but no journey has been run end to end (F-05); approver dead-ends (F-11); policy decisions pending (F-23) |
| Attendance, leave and payroll correctness | 20% | 60 | 12.0 | S, U, C, plus executed statutory example | — | Strong guards: period-close blockers, snapshot pay runs, maker-checker, unverified-rate block, correct PF/ESI on worked examples. Deductions: F-12 double-count risk, F-20 TDS limits, F-23 undecided rules, no runtime proof on real calendars. F-34 (single-admin approval) and F-35 (no statutory returns) were already counted here; they were registered later and do not change the score |
| Security and tenant isolation | 20% | 62 | 12.4 | S, C (RLS runtime tests for a subset) | F-02, F-03, F-04 | No P0; forced RLS on 113/120 tables; strong per-request auth. Deductions: forced sign-out under NAT (F-03), no privacy/consent (F-02), seed guard (F-04), intra-tenant payroll scope gaps (F-09, F-10), no MFA (F-15), RLS coverage not CI-enforced (F-19) |
| Database and data integrity | 10% | 70 | 7.0 | S, C | — | Dense FKs/CHECKs, versioning, idempotency, lock ordering. Deductions: no migration target guard (F-31), no retention (F-16), no populated-copy migration test |
| Backend and API reliability | 8% | 60 | 4.8 | S, U, C | — | Clean error envelope, fail-closed limiter, bounded waits. Deductions: synchronous long operations (F-13, F-32), default pool and timeouts (F-27) |
| Web application | 5% | 55 | 2.75 | S, U (tsc, 1,383 vitest pass), C (build) | — | **UI not rendered in this audit (UNKNOWN visually)**; 121 ESLint errors non-blocking (F-24); Playwright not in CI |
| Mobile application | 5% | 30 | 1.5 | S, U (analyze clean, 1,665 tests pass) | **F-01** | Cannot be released (debug signing, placeholder metadata, no push config F-22); never run on a device in this audit |
| Background jobs and integrations | 5% | 60 | 3.0 | S, C | — | Idempotent options, per-company fan-out isolation, heartbeat task. Deductions: beat single point of failure with schedule in `/tmp` (F-17), email/push delivery unverified |
| DevOps, backup and recovery | 7% | 30 | 2.1 | S only | **F-06** | Good backup script design, but installation, success and restore unproven; no deploy workflow; no rollback; no resource limits; Node 20 EOL (F-17, F-18) |
| Testing and observability | 5% | 55 | 2.75 | S, U, C | — | Large suites, RLS harness and strict QA isolation guard. Deductions: no e2e in CI, no error tracking (F-14), RLS catalog check missing (F-19) |
| **Total** | 100% | — | **57.3 / 100** | | | |

## Areas that are partly UNKNOWN

| Area | What is unknown | Why |
|---|---|---|
| Production/VPS state | Which database the VPS runs, whether demo users exist, whether backups/alerts run, TLS/headers at the host proxy, real env values | VPS out of scope |
| Web UI | Visual correctness, accessibility, responsiveness | No browser rendering performed |
| Mobile runtime | Camera, GPS, face flow, token refresh across app lifecycle on real devices | No device or emulator run |
| Performance | Any latency or throughput figure | No benchmark run; all statements in `13` are source-based |
| Email/push delivery | Deliverability, templates in real inboxes | No provider access |

## Reading the total

57/100 means a well-engineered codebase with almost no operational or end-to-end proof. The score is held down by verification and release gaps, not by fundamental design faults. Mobile and DevOps are the weakest areas. Payroll, attendance and the security model are the strongest in design, but have not been proven in use.
