# Phase 1.1 implementation plan: hardening, reliability and release readiness

Baseline: the Phase 1 audit (`FINAL_AUDIT_SUMMARY.md` and the documents it points to), recorded at branch `test`, HEAD `601b239`, PR #81. The goal was to harden the existing four templates, engine, database security, notification delivery, web screen and mobile integration. It was not to add features: no new template, no e-mail, no Phase 2.

## Boundaries kept

Local and disposable only. No staging, production, VPS, live FCM or real notification. Nothing staged, committed, stashed, reset or cleaned; the 49 unrelated uncommitted entries (shift, schedule, roster, mobile attendance, other documents) were checked after every gate and not touched. PR #81 not merged. The only workflow change is one added line in the strict migration step.

## Order and gates

| Gate | Scope | Result |
|---|---|---|
| 0 | repository, PR, working tree, monitoring architecture, each audit finding re-verified in source | done; baseline in `PHASE_1_1_EXECUTION_LOG.md` |
| 1 | F-01 branch-aware probation recipients; F-02 migration test in the strict CI job | done; `SECURITY_FIXES.md`, `MIGRATION_TESTING.md` |
| 2 | F-03 stable idempotency identity plus version gate; F-04 visible invalid-rule markers | done; `IDEMPOTENCY_AND_VERSIONING.md` |
| 3 | F-05 metrics, heartbeats, alerts, dashboard panels, host-monitor signals; operator runbook | done; `MONITORING_AND_ALERTING.md`, `OPERATOR_RUNBOOK.md` |
| 4 | F-06 reassigned approver, F-07 edge cases, F-08 web, F-09 and F-10 cleanup, F-11 and F-12 execution behaviour; mobile tap tests | done, with four product decisions recorded and not taken (`REMAINING_ISSUES.md`) |
| 5 | full local verification of every applicable CI check | done except Playwright (see below); `TEST_RESULTS.md` |
| 6 | final report | in the chat reply and `REMAINING_ISSUES.md` |

## Decisions taken, and why

- **F-03: both options, in this order.** Take the template version out of the idempotency key (so a bump can never re-key a day's work) and keep it as metadata; and gate a rule saved under another version (switched off, audited, flagged, needs an administrator to turn it on). Either alone is unsafe: the first lets an incompatible template run unreviewed, the second resends when an administrator re-enables on the same day. Comparison table in `IDEMPOTENCY_AND_VERSIONING.md`.
- **F-04: markers, not silence.** One visible `SKIPPED` marker per rule, reason and day; only the time-zone marker is dated with the UTC day it was noticed, and it is labelled so.
- **F-06: one subject per reviewer.** The daily check still runs once per rule per business date (D5, unchanged), so a reassigned approver is reminded at the next business day's check, not the next week, and nobody is told twice.
- **F-12: renew the lease, do not shorten it, do not add `acks_late`.** A live sweep renews every 30 seconds; a stalled one stops when it finds its lease lost; the 20-minute lease and the 30-minute task limit stay. `acks_late` would redeliver a task whose sweep is still leased (no gain) and could loop on a task that hits the hard limit, and the existing task policy deliberately forbids blind re-queueing.
- **Execution detail endpoint: not built.** Every field a detail view would show is already in the history row; adding an endpoint would add a second place that must apply the visibility tiers for no new information.
- **Product rules not invented.** Missing-punch daily repetition (F-11), "consecutive" versus "repeated" absence, a manager fallback, whether the absence template should exclude inactive staff: recorded in `REMAINING_ISSUES.md` and pinned by tests that say what the code does today.

## Verification approach

Every change has a test written first or alongside, run as the real runtime role where security matters, and a deliberate-break control where it was cheap (F-01 tests against the pre-fix code; the promtool tests against a wrong series; the lease test with renewal switched off). Concurrency evidence is classified, not blended (database-level only; no multi-process run).
