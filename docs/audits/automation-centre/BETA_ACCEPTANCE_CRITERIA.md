# Automation Centre — beta acceptance criteria

Date: 2 Dec 2026. Measurable gates for a **controlled** beta. Companion to `BETA_READINESS_HARDENING_REVIEW.md` and `BETA_OPERATIONAL_VERIFICATION_PLAN.md`.

Criteria are written so a reviewer can mark **PASS / FAIL / N/A** with evidence. They assume Gate 1 and Gate 2 remain accepted for local verification, and that F-1 and F-2 remediations are either **done** or explicitly waived with a written mitigation for a single-company, short beta.

---

## How to use

- **PASS** requires evidence from the isolated verification plan (or an authorised staging run later).
- **N/A** only when the feature is disabled for that beta cohort (example: no continuing sweeps expected).
- A single **FAIL** in a blocker section blocks beta invite.

Severity of sections:

- **Blocker** — must PASS.
- **Strong** — must PASS unless the beta written scope excludes the feature.
- **Informational** — record result; does not block a tightly scoped beta.

---

## 1. Correct execution (blocker)

| ID | Criterion | Measure | Pass |
|---|---|---|---|
| CE-1 | Enabled template runs after due time in company timezone | ≥1 successful sweep or continuing→success for each enabled template in the beta set | |
| CE-2 | Actions are notify-only as designed | Leave/OT/regularisation status and employee confirmation status unchanged by the runner | |
| CE-3 | Attendance/absence inputs come from existing engines | No divergent absence/incomplete counts vs pattern/day APIs for the fixture | |
| CE-4 | Dry-run / preview does not send | Zero notifications created by test/preview calls | |

---

## 2. No duplicate notifications (blocker)

| ID | Criterion | Measure | Pass |
|---|---|---|---|
| ND-1 | One success notification path per subject per period per rule | Count of SUCCEEDED person executions for a key = 1 after dual-tick and dual-worker runs | |
| ND-2 | Dual Beat does not double-send | Same as ND-1 under two Beat processes | |
| ND-3 | Lease takeover does not double-send | After forced lease loss, unique notify dedupe keys | |
| ND-4 | Manual retry does not resurrect SUCCEEDED | API refuses or no-ops; no second notify | |

---

## 3. Tenant isolation (blocker)

| ID | Criterion | Measure | Pass |
|---|---|---|---|
| TI-1 | Company A cannot read B’s rules or executions via API | 404/empty under A’s session for B’s ids | |
| TI-2 | Worker with A’s RLS cannot select B’s automation rows | Harness or SQL with `app.company_id` | |
| TI-3 | Notifications for A never target B’s users | Recipient user ids ⊂ A | |
| TI-4 | Metric/alert labels expose no company, employee, user, email, notification id | Exposition + stub alert payload audit | |

---

## 4. No false sweep success (blocker)

| ID | Criterion | Measure | Pass |
|---|---|---|---|
| FS-1 | `SUCCEEDED` only after complete scan | Expiry mid-continuation → `PARTIAL` / `expired_unfinished`, never `SUCCEEDED` | |
| FS-2 | Manual retry cannot close an expired unfinished sweep as success | API/engine guard from Gate 1 | |
| FS-3 | Discovery limit on unpaged templates fails visibly | `DEAD` / `discovery_limit` if exercised; N/A if all beta templates are paged | |

---

## 5. Recoverable worker failures (blocker)

| ID | Criterion | Measure | Pass |
|---|---|---|---|
| RW-1 | Worker kill mid-run recovers on next tick or lease takeover | Remaining subjects delivered or visibly FAILED/DEAD; no silent drop without History | |
| RW-2 | Heartbeat write failure does not fail the business task | Task completes; warning log acceptable | |
| RW-3 | DB blip does not mark incomplete work SUCCEEDED | After restore, state consistent with §4 | |

---

## 6. Visible stalled automation (blocker if continuation in scope; else strong)

| ID | Criterion | Measure | Pass |
|---|---|---|---|
| VS-1 | Healthy continuation does not page | Idle refreshes every tick; no `AutomationContinuationStalled` | |
| VS-2 | Stalled continuation pages | Idle > threshold → alert and/or host check | |
| VS-3 | Template-version disable does not leave a false stall | After F-3 fix: marker cleared; or N/A if waived with documented risk | |
| VS-4 | Needs attention / History show unfinished and skipped reasons | Admin UI or API lists markers | |

---

## 7. Reliable alert delivery — isolated path (blocker for monitoring-backed beta)

| ID | Criterion | Measure | Pass |
|---|---|---|---|
| AD-1 | Firing alert reaches the stub receiver | ≥1 payload with expected alertname | |
| AD-2 | Resolved notification on recovery | `send_resolved` observed | |
| AD-3 | F-1: outage beyond completion TTL still alerts | `AutomationCompletionMissing` (or agreed equivalent) fires; host monitor still fails | |
| AD-4 | F-1: recovery clears missing/stale appropriately | Alerts resolve once | |
| AD-5 | Alertmanager/Prometheus restart does not lose the firing condition silently | Returns to firing; repeats only per policy | |
| AD-6 | Real external destination | **N/A for this phase** unless separately authorised | |

If the beta explicitly waives Prometheus paging and relies on `hrms_monitor.sh` + on-box `job_health`, AD-3 may be waived in writing; host monitor must still FAIL on absent completion.

---

## 8. Cross-company alert inhibition (blocker for multi-company beta)

| ID | Criterion | Measure | Pass |
|---|---|---|---|
| XI-1 | Company A `AutomationSweepDead` does not suppress Company B `AutomationRuleErrors` for the same template | Both active on Alertmanager | |
| XI-2 | Scheduler-cause inhibition still suppresses its symptoms | TickStale → completion/worker/continuation suppressed | |
| XI-3 | No company id introduced to fix XI-1 | Label audit | |

Single-company beta: XI-1 may be **N/A** with written acknowledgment that enabling a second company requires the F-2 fix first.

---

## 9. Accurate history and dashboard (strong)

| ID | Criterion | Measure | Pass |
|---|---|---|---|
| HD-1 | History totals match per-person rows for a finished day | API `totals` vs SQL count | |
| HD-2 | Continuing shows in-progress, not a fake remaining count | UI/API copy | |
| HD-3 | Dashboard panels parse and show non-zero when work ran | Grafana or PromQL instant queries on isolated Prometheus | |
| HD-4 | Rule errors appear while tick/completion stay green | Counter + panel; matches Gate 2 intent | |

---

## 10. Bounded resource usage (strong)

| ID | Criterion | Measure | Pass |
|---|---|---|---|
| BR-1 | Peak subjects in memory ≤ page size order of magnitude | Instrumentation or code invariant + large fixture run | |
| BR-2 | Run respects task budget / continues rather than unbounded growth | Continuing sweeps observed under load | |
| BR-3 | Metric cardinality remains on allow-listed labels | Registry / exposition test | |

---

## 11. Safe manual retry (blocker)

| ID | Criterion | Measure | Pass |
|---|---|---|---|
| MR-1 | Retry FAILED/DEAD under cap re-attempts delivery | Status transition recorded | |
| MR-2 | Retry when lookup incomplete refuses and changes nothing | `NOT_RETRYABLE_*` (or current code equivalent) | |
| MR-3 | Retry permission enforced | Non-manager / wrong role → 403 | |
| MR-4 | Retry stays inside company | Cannot retry B’s id as A | |

---

## 12. Hardening findings gate (blocker / conditional)

| ID | Criterion | Pass condition |
|---|---|---|
| HF-1 | F-1 | **PASS (fixed)** — `AutomationCompletionMissing` + verification in `BETA_HARDENING_F1_F4_REPORT.md` |
| HF-2 | F-2 | **PASS (fixed)** — DEAD no longer inhibits RuleErrors/SweepsFailing; e2e I1–I5 |
| HF-3 | F-3 | **PASS (fixed)** — template-version / suspended / blank+invalid TZ marker cleanup |
| HF-4 | F-4 | **PASS (fixed)** — `_template_label` / `unknown` on expire path |
| HF-5 | F-5 | Accepted residual (P3) — **still open** |
| HF-6 | F-6 | Accepted design; host monitor covers single errors — **still open** |

---

## 13. Sign-off block

| Role | Name | Date | Decision |
|---|---|---|---|
| Engineering | | | PASS / FAIL |
| Operations / on-call | | | PASS / FAIL |
| Product (beta cohort scope) | | | PASS / FAIL |

**Overall:** ☐ GO ☐ CONDITIONAL GO (list waivers) ☐ NO-GO

Waivers attached: _________________________________

Evidence pack location: ____________________________

Commit / tree under test: __________________________

---

## 14. Verified facts vs assumptions

**Verified in the original hardening review (code/docs read, pre-remediation):** F-1…F-6 matched Gate 2 definitions; completion TTL 24 h; no completion `absent()` alert; DEAD inhibited RuleErrors by template.

**Verified in the F-1…F-4 verification pass (2 Dec 2026):** F-1…F-4 remediations are implemented and locally verified — see `BETA_HARDENING_F1_F4_REPORT.md`. F-5 and F-6 remain open with their original classifications. Gate 1/2 acceptance for local verification is unchanged.

**Verified in Phase 3 isolated operational verification (2 Dec 2026):** See `BETA_OPERATIONAL_VERIFICATION_REPORT.md` — **CONDITIONAL PASS**. Multi-worker/dual-Beat notify idempotency, Redis/DB interruption recovery (limited), multi-company notify isolation, and stub alert e2e (incl. F-1/F-2) passed. Manual retry (MR-*), live cross-company API/RLS in the ops harness, lease-loss/continuation chaos, and live `/metrics` scrape remain **NOT TESTED**.

**Assumptions:** Thresholds remain provisional; stub alert receipt is the monitoring bar until a real destination is authorised; product/ops must accept or close the NOT TESTED blocker items before inviting administrators.

**Recommendations:** CONDITIONAL GO only with explicit acceptance of remaining gaps (especially MR-*). Unconditional GO / production readiness is not justified.
