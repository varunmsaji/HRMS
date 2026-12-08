# HRMS Automation Centre — Full Audit Bundle (agent handoff)

**Generated:** 2 Dec 2026  
**Branch context:** `test`  
**Purpose:** Single-file concatenation of Automation Centre audit documentation for an implementing agent.

## Current status (read this first)

**F-1…F-4 hardening status lives in one file only:**  
[`BETA_HARDENING_F1_F4_REPORT.md`](./BETA_HARDENING_F1_F4_REPORT.md)

**Verdict (2 Dec 2026):** **PASS — F-1 to F-4 formally closed.** Phase 3 isolated ops verification: **CONDITIONAL PASS** — see [`BETA_OPERATIONAL_VERIFICATION_REPORT.md`](./BETA_OPERATIONAL_VERIFICATION_REPORT.md). F-5 and F-6 remain open. Staging/production/beta invite still require separate approval.

## Agent instructions (read first)

1. This file is **documentation only**. It describes architecture, findings, and plans.
2. **Do not** treat every section as current unfinished work. Much of Phase 1 / Gate 1 / Gate 2 is already implemented in the working tree or merged history. Prefer **code** as source of truth when docs and code disagree.
3. For beta hardening F-1…F-4 status, use `BETA_HARDENING_F1_F4_REPORT.md` (not the older “still open” wording inside the concatenated beta review). F-5 and F-6 remain open.
4. Safety unless the user explicitly authorises otherwise: stay on `test`; do not reset/clean/stash; do not stage unrelated uncommitted work; do not touch `hrms_dev`, VPS, staging, or production; do not configure real alert destinations; Alembic changes need a person to merge.
5. When implementing: stage files by name (`git add path`), never `git add .`.
6. Each document below starts with a `=== BEGIN: path ===` marker.

## Table of contents

0. **`docs/audits/automation-centre/BETA_HARDENING_F1_F4_REPORT.md`** ← live F-1…F-4 status (separate file; not concatenated below)
1. `docs/audits/automation-centre/EXECUTIVE_SUMMARY.md`
2. `docs/audits/automation-centre/BETA_READINESS_HARDENING_REVIEW.md`
3. `docs/audits/automation-centre/BETA_OPERATIONAL_VERIFICATION_PLAN.md`
4. `docs/audits/automation-centre/BETA_ACCEPTANCE_CRITERIA.md`
5. `docs/audits/automation-centre/REMAINING_ISSUES.md`
6. `docs/audits/automation-centre/REMAINING_WORK_AND_ROADMAP.md`
7. `docs/audits/automation-centre/FINAL_AUDIT_SUMMARY.md`
8. `docs/audits/automation-centre/PRODUCTION_READINESS_CHECKLIST.md`
9. `docs/audits/automation-centre/RELEASE_CHECKLIST.md`
10. `docs/audits/automation-centre/FEATURE_COMPLETION_MATRIX.md`
11. `docs/audits/automation-centre/IMPLEMENTATION_STATUS.md`
12. `docs/audits/automation-centre/EXISTING_CAPABILITIES_INVENTORY.md`
13. `docs/audits/automation-centre/CURRENT_ARCHITECTURE_AUDIT.md`
14. `docs/audits/automation-centre/AUTOMATION_ENGINE_ARCHITECTURE.md`
15. `docs/audits/automation-centre/TRIGGER_AND_CONDITION_CATALOGUE.md`
16. `docs/audits/automation-centre/ACTION_AND_NOTIFICATION_CATALOGUE.md`
17. `docs/audits/automation-centre/PREBUILT_AUTOMATION_TEMPLATES.md`
18. `docs/audits/automation-centre/DATABASE_ARCHITECTURE_PROPOSAL.md`
19. `docs/audits/automation-centre/API_ARCHITECTURE_PROPOSAL.md`
20. `docs/audits/automation-centre/SECURITY_AND_TENANT_ISOLATION.md`
21. `docs/audits/automation-centre/DATABASE_SECURITY_AUDIT.md`
22. `docs/audits/automation-centre/SECURITY_FIXES.md`
23. `docs/audits/automation-centre/RELIABILITY_AND_MONITORING.md`
24. `docs/audits/automation-centre/RELIABILITY_AND_OPERATIONS_AUDIT.md`
25. `docs/audits/automation-centre/IDEMPOTENCY_AND_VERSIONING.md`
26. `docs/audits/automation-centre/SCALE_AND_BATCHING_DESIGN.md`
27. `docs/audits/automation-centre/MONITORING_AND_ALERTING.md`
28. `docs/audits/automation-centre/RULE_LEVEL_MONITORING.md`
29. `docs/audits/automation-centre/OPERATOR_RUNBOOK.md`
30. `docs/audits/automation-centre/AUTOMATION_CENTRE_UI_UX_PLAN.md`
31. `docs/audits/automation-centre/API_AND_WEB_UI_AUDIT.md`
32. `docs/audits/automation-centre/MOBILE_INTEGRATION_AUDIT.md`
33. `docs/audits/automation-centre/AI_ASSISTED_AUTOMATION_ASSESSMENT.md`
34. `docs/audits/automation-centre/TESTING_STRATEGY.md`
35. `docs/audits/automation-centre/TEST_COVERAGE_AND_GAPS.md`
36. `docs/audits/automation-centre/TEST_RESULTS.md`
37. `docs/audits/automation-centre/PHASE_1_2_TEST_RESULTS.md`
38. `docs/audits/automation-centre/MIGRATION_TESTING.md`
39. `docs/audits/automation-centre/MIGRATION_TARGET_GUARD_PROPOSAL.md`
40. `docs/audits/automation-centre/QUERY_PLAN_EVIDENCE.md`
41. `docs/audits/automation-centre/BACKEND_IMPLEMENTATION_AUDIT.md`
42. `docs/audits/automation-centre/IMPLEMENTATION_ROADMAP.md`
43. `docs/audits/automation-centre/PHASE_1_1_IMPLEMENTATION_PLAN.md`
44. `docs/audits/automation-centre/PHASE_1_1_EXECUTION_LOG.md`
45. `docs/audits/automation-centre/PHASE_1_2_EXECUTION_LOG.md`
46. `docs/audits/automation-centre/EXECUTION_SEQUENCE.md`
47. `docs/audits/automation-centre/STAGING_VERIFICATION.md`
48. `docs/audits/automation-centre/RISKS_DEPENDENCIES_AND_DECISIONS.md`
49. `docs/operations/GATE_2_INDEPENDENT_CLOSURE_REVIEW.md`
50. `docs/operations/ALERT_DELIVERY.md`
51. `docs/audits/automation-centre/AUTOMATION_CENTRE_COMPLETE_AUDIT_REPORT.txt`

---



============================================================
=== BEGIN: docs/audits/automation-centre/EXECUTIVE_SUMMARY.md ===
============================================================

# HRMS Automation Centre — executive summary

Date: 29 Nov 2026. Repository root: `/media/varun/varun29/work/staff-spectrum/HRMS`. Branch: `test` at `2cc4790`. This is a planning audit. No application code, migration, job, or dependency was changed.

The working tree already contains unrelated uncommitted work (shift labels and concurrency, mobile attendance filters and company profile, seed SQL, and other audit docs). That work was not edited.

## What already exists

The product already automates several HR jobs, each as its own Celery task with its own rules:

- Daily attendance calculation, stale-day recalculation, incomplete-day email reminders, manager daily digest, HR weekly digest (`apps/api/src/hrms/core/celery_app.py` `beat_schedule`, `apps/api/src/hrms/modules/attendance/tasks.py`).
- Leave accrual, comp-off credit and expiry, year-end carry (`leave/tasks.py`).
- Termination access sweep (`employee/tasks.py`).
- In-app notifications with a dedupe key, written in the same transaction as the business change (`notification/producer.py` `notify`). Push is a follow-on Celery task (`notification/tasks.py`).
- A transactional email outbox with an immediate send and a one-minute sweep (`platform/models.py` `EmailOutbox`, `onboarding/tasks.py` `email_outbox.sweep`).
- On-demand attendance pattern alerts (repeat late, frequent absence, missing punches, same weekday). They are a read API, not a scheduled message (`attendance/router.py` `get_attendance_pattern_alerts`).

There is no table, service, or screen where a company turns on “when X, if Y, do Z”. Each behaviour is hardcoded and deployed with the API.

## What is missing

A company cannot add, edit, schedule, or watch an automation. There is no execution history for a configurable rule. Pending approvals notify once, when they are submitted, and are not reminded or escalated by age. Probation end is stored and explicitly is not a reminder (`employee/models.py` comment on `probation_end_date`). No contract-expiry column was found on the employee module. There is no WhatsApp or SMS provider.

## What to reuse

Celery Beat and the per-company fan-out, `notify()` (in-app and the push it already triggers), the email outbox, the attendance engine and pattern-alert service as read-only inputs, the existing approval services (do not approve from the engine), RLS via `set_rls_company_id`, the audit log, and Prometheus counters in `core/observability/metrics.py`.

## Recommended shape

One company-owned rule points at a versioned system template. A template declares an allowlisted trigger, allowlisted condition fields, and allowlisted actions. A Beat sweep evaluates due rules inside that company’s RLS context. Actions call `notify()` or the email outbox. They do not recalculate attendance, post leave ledger rows, or change pay.

The first release is not a free-form builder. It is a library of a few templates the company can enable, with thresholds, recipients, and a history of runs.

## First production release

Four templates, web only:

1. Missing-punch reminder, wrapping the detector incomplete days already uses.
2. Consecutive-absence alert, wrapping `PatternAlertService` rather than a new absence counter.
3. Pending approval reminder (leave, overtime, attendance correction) after N days, notify only.
4. Probation completion reminder from `probation_end_date`, notify only. Confirmation stays a human action (`EmployeeService.confirm_employee`).

Digest on/off that already exists stays where it is. The Centre links to it. It does not grow a second switch.

## Effort (one engineer who knows this repo)

| Phase | Days |
|---|---|
| 1. Engine, RLS, four templates, web library and history | 18 to 25 |
| 2. More notify-only templates, still allowlisted. Optional second rule per template | 12 to 18 |
| 3. Mobile history and pending human actions. AI draft, off by default | 8 to 12, plus a separate AI review |

Estimates exclude device QA and review. They assume no payroll mutation and no new notification channel.

## Decisions the owner must make

Listed in `RISKS_DEPENDENCIES_AND_DECISIONS.md`. Phase 1 should wait for three of them: whether the missing-punch template may send a second message on top of the existing 10:00 email (D1), whether only company-wide administrators may author a rule (D3), and whether each template gets its own notification type (D5). Whether AI may draft a rule (D4) blocks only the later AI slice. None of those are assumed here.

## Documents

The other files in this directory are the evidence, the engine design, the template catalogue, the schema and API proposals, security, reliability, UI, AI limits, tests, the roadmap, and the open decisions.


============================================================
=== END: docs/audits/automation-centre/EXECUTIVE_SUMMARY.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/BETA_READINESS_HARDENING_REVIEW.md ===
============================================================

# Automation Centre — beta readiness hardening review

Date: 2 Dec 2026. Branch: `test` at `dfb84c5`. Read-only. No application code, migration, job, dependency, staging access, VPS access, or alert destination was changed. The uncommitted Gate 1 and Gate 2 working tree was preserved.

**Sources of the original findings (not reinvented):**

- Primary: `docs/operations/GATE_2_INDEPENDENT_CLOSURE_REVIEW.md` section 4 (F-1 to F-6).
- Cross-references: `docs/audits/automation-centre/RULE_LEVEL_MONITORING.md` (Gaps), `docs/operations/ALERT_DELIVERY.md`, `docs/operations/OBSERVABILITY_RUNBOOK.md` (F-1 note).

**Verdict of this review:** **CONDITIONAL GO** for a controlled beta after the named F-1 and F-2 remediations, plus F-3 if any beta company can produce a continuing (multi-tick) sweep. Gates 1 and 2 remain accepted for local verification only. Nothing here authorises implementation.

---

## 1. Scope and method

| In scope | Out of scope |
|---|---|
| Reconstruct F-1…F-6 from the Gate 2 closure review | Implementing fixes |
| Re-verify each against the current working tree | Staging, production, `hrms_dev`, VPS |
| Harden recommendations and tests for F-1 and F-2 | Configuring a real alert receiver |
| Classify F-3…F-6 for beta | Removing scratch infrastructure |
| Define operational verification and acceptance criteria (companion docs) | Staging execution of those plans |

Method: read the original finding text, then open the cited files and confirm the behaviour is still present. Gate 1 (scale/batching) and Gate 2 (observability) acceptance for local verification is taken as given; this review does not re-litigate those gates except where they interact with F-1…F-6.

---

## 2. Reconstructing F-1 through F-6

Exact original definitions are quoted from `GATE_2_INDEPENDENT_CLOSURE_REVIEW.md` §4. Status columns below are this review’s re-check on 2 Dec 2026.

### F-1 — Completion alert retention

**Original description (verbatim intent from Gate 2 §4):**

> The completion heartbeat can silently stop alerting. The Redis key lives 24 h (`heartbeat.py:37`), and `AutomationCompletionStale` and `AutomationWorkersNotCompleting` are plain `> 1800` comparisons with no `absent()` companion (unlike `AutomationTickMissing`). After a day without any completion the series disappears and both alerts clear while the fault continues. `job_health` and `hrms_monitor.sh` keep failing (absent reads as failing), and other alerts (queue backlog, task failures, `AutomationNothingQueued`, `AutomationTickMissing`) cover most causes, but a state where ticks stay fresh and no run ever completes without raising can be missed by Prometheus after 24 h.

| Field | Evidence |
|---|---|
| Affected code / config | `apps/api/src/hrms/modules/automation/heartbeat.py` `_TTL_SECONDS = 86_400` (line 37); `_write` sets `ex=_TTL_SECONDS` (line 48); `infra/monitoring/prometheus/alerts.yml` `AutomationCompletionStale` (`hrms_automation_completion_age_seconds > 1800`) and `AutomationWorkersNotCompleting` (same series plus fresh tick); `apps/api/src/hrms/core/observability/scrape.py` emits the gauge only when `row["value"] is not None` (lines 221–233); `job_health.py` treats `done_age is None` as failing (lines 176–181) |
| Failure scenario | Workers stop completing while Beat still ticks. For the first ~24 h Prometheus fires `AutomationCompletionStale` / `AutomationWorkersNotCompleting`. After the Redis completion key expires, the gauge is absent. Those two alerts clear. The outage continues. Tick-side alerts stay quiet if ticks keep writing |
| Still exists? | **Yes.** Confirmed: TTL still 86 400; no `absent(hrms_automation_completion_age_seconds)` rule in `alerts.yml` (search returned none); scrape still omits the gauge when the value is None |
| Gate 1 / Gate 2 change? | Gate 2 **introduced** the completion stage and the two alerts, and left this gap. Gate 1 did not change heartbeat TTL or these expressions. Independent closure recorded F-1; it was not fixed |
| Beta severity | **Must fix before beta if Prometheus is a primary operator path.** Host monitor and `job_health` still fail after 24 h, so a beta that relies only on those can document a mitigation. A multi-day beta that expects Prometheus pages will go dark on this class of fault |
| Recommended remediation | See §3 |
| Test required | See §3 |

### F-2 — Cross-company alert inhibition

**Original description:**

> Cross-company masking by inhibition. Metrics are per template, not per company, and `AutomationSweepDead` inhibits `AutomationSweepsFailing` and `AutomationRuleErrors` with `equal: [template]` (`alertmanager.yml:54-56`). A dead check in company A therefore hides company B's rule exceptions for the same template. A rule exception is not explained by a dead check anyway. Demonstrated on a real Alertmanager: `AutomationRuleErrors` for `MISSING_PUNCH` showed `suppressed` while `AutomationSweepDead` for `MISSING_PUNCH` was active; the `PENDING_APPROVAL` one stayed `active`.

| Field | Evidence |
|---|---|
| Affected code / config | `infra/monitoring/alertmanager/alertmanager.yml` lines 53–56; metrics labelled by `template` only (`RULE_LEVEL_MONITORING.md`); grouping `group_by: [alertname, template]` |
| Failure scenario | Company A’s `MISSING_PUNCH` check goes `DEAD`. Company B independently raises `automation.rule_failed` for `MISSING_PUNCH`. Alertmanager suppresses B’s `AutomationRuleErrors` because the source and target share `template=MISSING_PUNCH` |
| Still exists? | **Yes.** Inhibition block unchanged |
| Gate 1 / Gate 2 change? | Gate 2 added the inhibition. Gate 1 did not. Finding recorded, not fixed. E2e scenario 6 covers scheduler-cause inhibition only; F-2 was a manual live check |
| Beta severity | **Must fix before beta** whenever more than one company can enable the same template. A single-company beta can document the risk and still ship, but the fix is small and should not wait |
| Recommended remediation | See §4 |
| Test required | See §4 |

### F-3 — Stale continuing markers after template-version switch-off / suspended / no timezone

**Original description:**

> Stale "continuing" markers read as a stalled check in three cases. `_switch_off_outdated_rule` (switch-off for a template-version change) does not close the continuing sweep or clear its marker; a suspended company's marker is cleared only by the 03:45 housekeeping and only once its local day has passed; a company with no usable time zone cannot be expired and its marker stays. In each, `AutomationContinuationStalled` can fire for up to about a day. (An administrator's switch-off is handled correctly: it closes the sweep and clears the marker.)

| Field | Evidence |
|---|---|
| Affected code | `engine.py` `_switch_off_outdated_rule` (lines 496–530): flips `enabled` and audits; does **not** call `close_continuing_sweeps` or `_unmark_continuing`. Contrast: `close_continuing_sweeps` (347–368) used on administrator switch-off. `expire_stale_sweeps` / `_expire_unfinished` need a resolvable company zone (`_company_zone` returns None for blank/invalid) |
| Failure scenario | A continuing sweep exists; a deploy bumps the template version; the next tick disables the rule via `_switch_off_outdated_rule`; Redis marker remains; after ~1 h idle, `AutomationContinuationStalled` fires for that template until the marker’s 2-day TTL or housekeeping |
| Still exists? | **Yes.** Re-read of `_switch_off_outdated_rule` confirms no close/clear |
| Gate 1 / Gate 2? | Gate 1 introduced continuation + admin close path. Gate 2 added markers and the stalled alert. Gap is the incomplete version-mismatch path |
| Beta severity | **Must fix before beta if any beta company can produce a continuing sweep** (large subject sets / Gate 1 paging). For a tiny single-company beta that never continues, **acceptable with mitigation** (document false-positive risk; operators check History) |
| Remediation | On successful flip in `_switch_off_outdated_rule`, call the same close+unmark path as administrator disable (`close_continuing_sweeps`). For suspended / no-zone: expire or clear markers without requiring a zone (or clear when the company is skipped as `no_valid_company_timezone`). Do not invent a new product rule for suspended companies beyond that |
| Test | Integration: start a continuing sweep (budget stop), bump `template_version` so the tick disables the rule, assert sweep closed (`PARTIAL` / `rule_disabled` or an explicit version reason), Redis marker gone, and promtool / gauge shows no stalled idle for that template. Separate cases: suspended company; blank timezone |

### F-4 — Raw `template_code` on one sweep counter path

**Original description:**

> `_expire_unfinished` labels `hrms_automation_sweeps_total` with the raw stored `template_code` (`engine.py:395`) while the new metrics use `_template_label`. The value is not user-supplied, but a removed or renamed template would surface an old code as a label.

| Field | Evidence |
|---|---|
| Affected code | `engine.py` line 395: `AUTOMATION_SWEEPS.labels(row.template_code, "PARTIAL").inc()` — still raw. Line 396 correctly uses `_template_label` for `AUTOMATION_SWEEPS_UNFINISHED` |
| Failure scenario | A stored code no longer registered becomes a Prometheus label on `sweeps_total`, bypassing the `unknown` normalisation |
| Still exists? | **Yes** |
| Gate 1 / Gate 2? | Gate 2 added `_template_label`; this one call site was missed |
| Beta severity | **Acceptable with mitigation** (P3). Closed catalogue in beta; label is not user-controlled. Fix is one-line and should ride with the hardening pass |
| Remediation | Use `_template_label(row.template_code)` at line 395 (and audit other `AUTOMATION_SWEEPS.labels` call sites that take stored codes) |
| Test | Unit/integration: expire an unfinished sweep whose rule’s `template_code` is not in the registry; exposition must show `template="unknown"`, never the raw string |

### F-5 — Re-enable after disable counted as `sweep_reclaim`

**Original description:**

> A rule switched off and on again the same day is counted as a `sweep_reclaim` retry (its sweep is `PARTIAL`, which counts as a retry on claim). A small over-count; healthy continuation is correctly not counted.

| Field | Evidence |
|---|---|
| Affected code | `_claim_sweep`: `is_retry = before.status in ("FAILED", "PARTIAL", "RUNNING")` (line 826); admin/version disable closes as `PARTIAL` with `rule_disabled` |
| Failure scenario | Operator toggles a rule off then on the same business day; reclaim increments `hrms_automation_retries_total{kind="sweep_reclaim"}` |
| Still exists? | **Yes** |
| Gate 1 / Gate 2? | Gate 1 close-on-disable; Gate 2 retry metric |
| Beta severity | **Post-beta improvement** (P3). Does not hide faults. May nudge `AutomationExcessiveRetries` only under pathological toggling |
| Remediation | Treat `failure_code == rule_disabled` (and optionally expired unfinished reclaim that is productive) as not a retry, or exclude `rule_disabled` PARTIAL from `is_retry` |
| Test | Disable then enable same day with a continuing/partial sweep; assert `sweep_reclaim` does not increment; assert a true FAILED reclaim still does |

### F-6 — Single rule error below Prometheus threshold

**Original description:**

> The `AutomationRuleErrors` threshold (two in an hour) means a rule that raises only once is not alerted by Prometheus. It is still counted, charted, and caught by the host monitor (`automation_rule_failures` fails on any single `automation.rule_failed` event). Recorded as a design choice, not a defect.

| Field | Evidence |
|---|---|
| Affected code / config | `alerts.yml` `AutomationRuleErrors`: `increase(...[1h]) >= 2`; `hrms_monitor.sh` fails on any matching log event |
| Failure scenario | One exception in an hour: dashboard and counter move; Prometheus alert does not fire; host monitor does |
| Still exists? | **Yes** (by design) |
| Gate 1 / Gate 2? | Gate 2 design |
| Beta severity | **Acceptable with mitigation.** Document that a single spike is host-monitor / dashboard, not a page. Do not lower to 1 without measuring noise |
| Remediation | Optional later: warning severity at `>= 1` for 15m, keep high at `>= 2`. Not required for beta |
| Test | If changed: promtool case for one vs two increments. If kept: document and confirm host-monitor fixture still fails on one event |

---

## 3. F-1 deep dive — completion alert retention

### Mechanism (verified)

1. `record_completion()` writes Redis key `hrms:automation:completion` with TTL **86 400 seconds** (`heartbeat.py`).
2. `job_health.collect` computes age; if the key is missing, `value` is `None` and the check **fails**.
3. Scrape exports `hrms_automation_completion_age_seconds` **only when value is not None** (`scrape.py`). After TTL expiry the series is **absent**.
4. `AutomationCompletionStale` and `AutomationWorkersNotCompleting` are **comparisons** against that series. Absent series → both alerts **stop firing**.
5. Contrast: `AutomationTickMissing` uses `absent(hrms_automation_tick_age_seconds) and on() hrms_jobs_probe_up == 1`.

### Does the underlying issue remain when the alert clears?

**Yes**, for the failure class “ticks fresh, completions never happen.” Clearing is a **monitoring** failure, not a recovery. The sweep / worker fault can still be unfinished. Dashboard panels that graph the gauge show “No data”; they do not show a red stale age. Runbook host path (`job_health` / `hrms_monitor.sh`) still fails — so visibility is **split**: Prometheus quiet, host monitor noisy.

### Sweep unfinished after 24 h?

F-1 is about the **global completion heartbeat**, not a single company’s continuing sweep. A continuing sweep has its own markers (2-day TTL) and `AutomationContinuationStalled`. Those are a different signal (and interact with F-3). F-1 can clear while:

- no company run finishes without raising, or
- workers are dead / saturated,

even if database rows still show `PENDING` / `RUNNING` / `FAILED` sweeps.

### Template scope

Affects **all** templates: the completion key is one key for any successful `run_company`, not per template.

### Recommended remediation (do not implement in this phase)

Prefer **both** of the following; either alone is incomplete:

1. **Alert companion (required):** add `AutomationCompletionMissing` analogous to tick missing:

   ```text
   absent(hrms_automation_completion_age_seconds) and on() hrms_jobs_probe_up == 1
   ```

   with a `for:` long enough to ignore a fresh deploy (tick uses 30m), and annotations that point at workers / queue / universal raise. Keep the existing `> 1800` rules for the case where the key still exists but is stale.

2. **Optional TTL lengthening:** extend completion (and ideally tick) TTL beyond the longest expected outage you want Prometheus to keep an age for (e.g. 7 days). Longer TTL alone does **not** replace `absent()`: a never-written key after Redis flush still needs `absent()`.

3. **Runbook / dashboard:** state explicitly that after key expiry the gauge is absent; operators must treat `AutomationCompletionMissing` like stale; host monitor remains authoritative when Prometheus is quiet.

4. **Do not** put company ids on the completion metric.

### Test cases (must pass after remediation)

| # | Case | Expected |
|---|---|---|
| T1 | Completions stop; Redis key still present; age > 1800 | `AutomationCompletionStale` (and `AutomationWorkersNotCompleting` if tick fresh) firing |
| T2 | Same fault continues past 24 h; key expired; series absent; probe up | `AutomationCompletionMissing` firing; stale comparison alerts may be inactive; host `automation_completion` still failing |
| T3 | Recovery before 24 h (completion written again) | Stale alerts resolve; missing does not fire |
| T4 | Recovery after 24 h | Missing resolves when the gauge reappears with a fresh age |
| T5 | Alertmanager restart while Missing is active | Alert returns to firing; no duplicate storm beyond normal `group_wait` / `repeat_interval` |
| T6 | Prometheus restart / rule reload | Same; series re-evaluated from scrape |
| T7 | Repeated evaluation while still missing | One notification group; repeats only per `repeat_interval` (critical/high as configured), not per scrape |
| T8 | Fresh deploy: no completion yet, tick also absent | Prefer tick-missing / existing deploy guidance; Missing must not falsely page if inhibited by tick-missing (optional inhibit: TickMissing/TickStale → CompletionMissing, equal service) |

Promtool cases for T1–T4 and T8; Alertmanager e2e (stub receiver) for T5–T7.

---

## 4. F-2 deep dive — cross-company inhibition

### Exact configuration (verified)

```yaml
# infra/monitoring/alertmanager/alertmanager.yml:53-56
- source_matchers: [alertname="AutomationSweepDead"]
  target_matchers: [alertname=~"AutomationSweepsFailing|AutomationRuleErrors"]
  equal: [template]
```

Metrics and alerts are **per `template`**, aggregating all companies. Company id must not become a Prometheus label (`RULE_LEVEL_MONITORING.md`, label allow-list tests).

### Why this is wrong for `AutomationRuleErrors`

A `DEAD` sweep means one company’s daily check exhausted attempts. A **rule exception** in another company is an independent fault. Inhibiting it hides a tenant’s failure behind another tenant’s dead check. Gate 2 already demonstrated this on a live Alertmanager.

### Why `AutomationSweepsFailing` is subtler

Repeated `FAILED` for the same template *might* be the path to `DEAD` in one company, but with aggregation, company B’s failures are also suppressed while company A is `DEAD`. For beta, treating both targets as unsafe is the conservative call.

### Safe remediations (preserve low cardinality and privacy)

**Recommended (minimal):**

1. Remove `AutomationRuleErrors` from the `AutomationSweepDead` inhibition target.
2. Remove `AutomationSweepsFailing` from that target as well, **or** replace the whole DEAD inhibition with nothing and accept one extra page when a template is dead (operators already get `AutomationSweepDead`).
3. Keep scheduler-cause and API/DB-down inhibitions (`equal: [service]` only) — they are not per-tenant.

**Do not:**

- Add `company_id`, rule id, employee id, or email as metric or alert labels.
- “Fix” masking by making every counter per company (cardinality and privacy violation).

**Optional later (not required for beta):** a low-cardinality `scope` label with a closed set (`global`) only; does not solve multi-tenant masking. True per-tenant paging belongs in logs / History / host monitor, which already carry `company_id` in structured events.

### Test cases

| # | Case | Expected |
|---|---|---|
| I1 | Company A: `AutomationSweepDead{template=MISSING_PUNCH}` active. Company B: independent `AutomationRuleErrors{template=MISSING_PUNCH}` | Both **active**; RuleErrors **not** `suppressed` |
| I2 | Same for `AutomationSweepsFailing` if still a target today | After fix: Failures for B remain active (or only DEAD pages, by chosen design) |
| I3 | Single root cause still suppresses its own symptoms | `AutomationTickStale` still suppresses CompletionStale / WorkersNotCompleting / ContinuationStalled (`equal: [service]`); e2e scenario 6 still passes |
| I4 | Alert payloads and metric series | No `company_id`, employee, user, email, notification id in labels or annotations beyond existing runbook text; existing exposition identifier test still passes |
| I5 | Two templates | Dead on `MISSING_PUNCH` does not affect `PENDING_APPROVAL` RuleErrors (already true; keep as regression) |

Implement I1–I5 in the Alertmanager e2e harness (synthetic series, stub receiver), not only static matcher tests.

---

## 5. Classification summary for beta

| ID | Classification | Reason |
|---|---|---|
| F-1 | **Must fix before beta** if Prometheus pages are relied on; else **acceptable with mitigation** (host monitor + written operator note) for a short single-operator beta | Alert clears while fault remains |
| F-2 | **Must fix before beta** for multi-company beta; **acceptable with mitigation** only for a forced single-company beta | Tenant B silenced by tenant A |
| F-3 | **Must fix before beta if continuation can occur**; else mitigation | False stalled pages / noise |
| F-4 | **Acceptable with mitigation**; fix in same hardening PR if touching engine | Cardinality hygiene |
| F-5 | **Post-beta improvement** | Cosmetic over-count |
| F-6 | **Acceptable with mitigation** (design) | Host monitor covers singles |

---

## 6. What Gate 1 / Gate 2 did not change about these findings

Verified facts:

- Gate 1 guarantees (no false `SUCCEEDED`, paging, idempotency) still described as holding in the Gate 2 closure review; this hardening review did not re-run the 2090 integration suite.
- F-1…F-6 remain **open** in documentation and in code as cited above.
- No `AutomationCompletionMissing` alert exists.
- Inhibition still includes `AutomationRuleErrors`.

Assumptions (not re-executed here):

- Local e2e and promtool suites still pass on the current tree (last reported pass was in the Gate 2 review).
- Disk / scratch DB state is unchanged enough not to matter for this document-only pass.

---

## 7. Final recommendation

**CONDITIONAL GO** for a controlled beta after:

1. F-1: add `absent()` completion companion (and optionally longer TTL) + promtool/e2e cases T1–T8.
2. F-2: remove cross-tenant-unsafe DEAD → RuleErrors (and preferably SweepsFailing) inhibition + e2e cases I1–I5.
3. F-3: if any beta tenant can continue a sweep across ticks, close/clear on template-version disable (and no-zone / suspended marker handling).

Then execute `BETA_OPERATIONAL_VERIFICATION_PLAN.md` on an **isolated** stack (not staging/production as defined by the safety rules until separately authorised). Meet `BETA_ACCEPTANCE_CRITERIA.md` before inviting real HR administrators.

**NO-GO** if F-1 and F-2 remain open and more than one company will enable overlapping templates under Prometheus-backed on-call.

**GO** (unconditional) is not justified: real Celery/Beat multi-worker verification, real operator receipt, and threshold calibration remain unverified (`GATE_2_INDEPENDENT_CLOSURE_REVIEW.md` §7).


============================================================
=== END: docs/audits/automation-centre/BETA_READINESS_HARDENING_REVIEW.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/BETA_OPERATIONAL_VERIFICATION_PLAN.md ===
============================================================

# Automation Centre — beta operational verification plan

Date: 2 Dec 2026. Companion to `BETA_READINESS_HARDENING_REVIEW.md` and `BETA_ACCEPTANCE_CRITERIA.md`.

**This plan is not executed in this phase.** It is designed for an **isolated** verification environment (throwaway Postgres, Redis, Celery workers/Beat, local monitoring stack). It must not target staging, production, VPS, or `hrms_dev` until separately authorised. Do not configure a real external alert destination in this plan’s default path; use the loopback stub from `infra/monitoring/alertmanager/test/`.

Safety: stay on `test`; do not reset, clean, stash, revert, stage, commit, push, migrate shared databases, or remove scratch infrastructure belonging to other work.

---

## 1. Goals

Prove, with evidence artefacts, that:

1. Real Celery workers and Beat run Automation Centre tasks correctly.
2. Concurrency (multiple workers, dual Beat) does not duplicate notifications or corrupt sweeps.
3. Restarts and dependency blips recover without silent success or silent monitoring loss.
4. After F-1/F-2 remediations (if applied), alert retention and inhibition behave as designed.
5. Acceptance criteria in `BETA_ACCEPTANCE_CRITERIA.md` can be checked off.

---

## 2. Environment (isolated)

| Component | Requirement |
|---|---|
| Postgres | Disposable database; Automation migrations applied only here; RLS forced |
| Redis | Application Redis + Celery broker (may be one instance with separate DBs/keys) |
| API | Local process or compose service pointing at the disposable DB |
| Worker | ≥2 processes consuming automation / default queues |
| Beat | Configurable: first one process, then deliberately two |
| Monitoring | Local Prometheus + Alertmanager + stub receiver (`local_e2e.py` pattern or compose monitoring overlay on loopback only) |
| Companies | ≥2 active test companies (A, B) with distinct data; optional third with blank timezone |
| Rules | Enable the four templates on A; enable at least one overlapping template on B |

Record: image tags, compose files, commit SHA, whether F-1/F-2/F-3 patches are present.

**Out of band:** no production secrets, no real employee PII, no live SMTP/WhatsApp, no FCM to real staff phones unless a dedicated test project is authorised later.

---

## 3. Preflight

| # | Check | Pass |
|---|---|---|
| P1 | `promtool check rules` and `promtool test rules` on the tree under test | exit 0 |
| P2 | `amtool check-config` on Alertmanager config under test | exit 0 |
| P3 | Worker and Beat start; `health.scheduler_heartbeat` and automation tick keys appear within 20 minutes | Redis keys present |
| P4 | `/metrics` scrape shows automation gauges without company/employee labels | identifier test or manual label audit |
| P5 | Company A and B RLS: each session sees only its rules | existing harness or manual SQL with `app.company_id` |

Do not proceed to chaos tests if P1–P5 fail.

---

## 4. Correct execution (real worker + Beat)

| # | Procedure | Evidence | Pass |
|---|---|---|---|
| E1 | One Beat, ≥1 worker. Enable `MISSING_PUNCH` on A with a known incomplete day. Wait past local due time through ≥2 ticks | Exactly one employee notification; one sweep `SUCCEEDED` (or continuing then succeeded); History totals match | No duplicate notify rows / dedupe keys |
| E2 | Repeat for `ABSENCE_PATTERN`, `PENDING_APPROVAL`, `PROBATION_ENDING` with fixtures | Same as E1 per template | Status of leave/employee unchanged except notifications |
| E3 | Second tick after success | No new notification for the same subject/period | Idempotency keys unchanged count |
| E4 | Disable rule; run ticks | No new sends; continuing closed if applicable | Marker cleared on admin disable |

---

## 5. Multiple workers

| # | Procedure | Evidence | Pass |
|---|---|---|---|
| W1 | Two workers; enqueue many `run_company` tasks for A (large continuing sweep) | Lease: at most one owner; `lease_lost` may appear but subjects not double-notified | Per-subject unique success |
| W2 | Kill worker holding the lease mid-run; other worker takes over after lease expiry/renewal failure | Sweep continues or retries; final notified set has no duplicates | Execution attempt accounting coherent |
| W3 | Both workers process different companies in parallel | A and B History isolated | Cross-company query empty |

---

## 6. Multiple scheduler protection

| # | Procedure | Evidence | Pass |
|---|---|---|---|
| B1 | Run **two** Beat processes deliberately (document OPS-006 overlap) | `run_due` may double-enqueue; company tasks still idempotent | No duplicate person notifications |
| B2 | Stop one Beat | Ticks continue within 15–30 minutes | Tick age healthy |
| B3 | Stop both Beats | `AutomationTickStale` / missing path; host monitor fails | Alerts as designed |

Automation tasks must tolerate duplicate Beat; the test passes on **notification uniqueness**, not on “exactly one task enqueued”.

---

## 7. Worker restart during continuation

| # | Procedure | Evidence | Pass |
|---|---|---|---|
| C1 | Force a continuing sweep (small page size or short budget in the isolated build, or a large fixture) | Status `PENDING` / phase continuing; Redis marker present | |
| C2 | Restart all workers while continuing | Next tick resumes; marker `last` refreshes | No false `SUCCEEDED` |
| C3 | Complete the sweep | `SUCCEEDED` only when scan complete; marker cleared | Gate 1 close guard holds |

---

## 8. Redis restart

| # | Procedure | Evidence | Pass |
|---|---|---|---|
| R1 | Restart Redis during idle | Tick/completion keys missing until next runs; `absent`/stale alerts as designed; after F-1, CompletionMissing may fire until recovery | Engine tasks still succeed (heartbeat failures swallowed) |
| R2 | Restart Redis during a continuing sweep | Markers lost; stalled detection blind until next continuing write; DB still source of truth | Next tick continues from DB; no duplicate notifies |
| R3 | Confirm `hrms_jobs_probe_up` / probe-blind behaviour if scrape cannot read Redis | Alert path for blind probe | Documented |

---

## 9. Database connection interruption

| # | Procedure | Evidence | Pass |
|---|---|---|---|
| D1 | Brief pause of disposable Postgres (or reject connections) during `run_company` | Task fails or retries per Celery policy; no `SUCCEEDED` without complete scan | |
| D2 | Restore DB | Next tick recovers; idempotent delivers | No partial “success” marker without deliveries accounted |

Do not run this against `hrms_dev` or shared staging.

---

## 10. Queue backlog

| # | Procedure | Evidence | Pass |
|---|---|---|---|
| Q1 | Pause workers; let Beat enqueue many `run_company` / related tasks | Queue depth and oldest age rise; monitor/alerts for backlog if configured | |
| Q2 | Resume workers | Backlog drains; completions resume; after F-1 stale/missing clear appropriately | No notification storm beyond owed work |

---

## 11. Lease expiry, retry, recovery

| # | Procedure | Evidence | Pass |
|---|---|---|---|
| L1 | Hold a sweep without renewal (or block renewal) past `SWEEP_LEASE_SECONDS` | Another worker claims; first stops; `lease_lost` event may increment | Subjects not double-sent |
| L2 | Force person delivery failure then success | `person_attempt` retry; eventual success or DEAD after cap | History shows attempts |
| L3 | Force three unproductive sweep claims | Sweep `DEAD`; `AutomationSweepDead` | No further claims that day |

---

## 12. Duplicate prevention

| # | Procedure | Evidence | Pass |
|---|---|---|---|
| U1 | Dual Beat + dual workers + retry of same day | Count notifications per subject/period = 1 success path | DB unique keys + notify dedupe |
| U2 | Manual retry of SUCCEEDED | Refused or no-op per API rules | |
| U3 | Manual retry of FAILED | One additional attempt path; still capped | |

---

## 13. Alert delivery (isolated stub only)

| # | Procedure | Evidence | Pass |
|---|---|---|---|
| A1 | Run extended e2e including F-1 cases T1–T8 and F-2 cases I1–I5 from the hardening review | Stub receiver log | |
| A2 | Alertmanager restart mid-fire | Re-notify per repeat policy only | |
| A3 | Prometheus restart | Rules reload; same firing set | |
| A4 | **Do not** point at a real chat/mail webhook in this plan | — | |

Real operator receipt remains a **later**, separately authorised step (`ALERT_DELIVERY.md`).

---

## 14. Monitoring recovery

| # | Procedure | Evidence | Pass |
|---|---|---|---|
| M1 | After induced worker outage >30 minutes but <24 h | CompletionStale / WorkersNotCompleting fire | |
| M2 | After outage >24 h (or TTL shortened in test build) | After F-1 fix: CompletionMissing fires; host monitor still red | **Fail** if Prometheus goes fully quiet without Missing |
| M3 | Restore workers | Alerts resolve; gauge returns | |
| M4 | Company A DEAD + Company B rule errors (same template) | After F-2 fix: both visible | **Fail** if B suppressed |

---

## 15. Resource bounds

| # | Procedure | Evidence | Pass |
|---|---|---|---|
| S1 | Large fixture (thousands of subjects) on isolated DB | Memory per worker bounded by page size; duration logged | No OOM; continuation works |
| S2 | Metric cardinality | Label set closed; no per-company series | |

Exact headcount is environment-dependent; record numbers used.

---

## 16. Evidence pack (required for beta sign-off)

For each section that was run, store:

- Command lines and timestamps.
- Redis key samples (not secrets).
- Redacted History / execution ids.
- Stub alert payloads (prove no tenant identifiers in labels).
- Pass/fail against `BETA_ACCEPTANCE_CRITERIA.md`.

Do not paste production data into the repo.

---

## 17. Explicit non-goals of this plan

- Staging or production cutover.
- Threshold calibration on production-like traffic (follow-up).
- Mobile device / FCM live proof (unless a later plan authorises it).
- Implementing F-1…F-6 (separate authorisation).
- Destroying or reclaiming another agent’s scratch containers.


============================================================
=== END: docs/audits/automation-centre/BETA_OPERATIONAL_VERIFICATION_PLAN.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/BETA_ACCEPTANCE_CRITERIA.md ===
============================================================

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
| HF-1 | F-1 | Fixed **or** written waiver: single-operator beta ≤24 h **or** host-monitor-only paging with named owner |
| HF-2 | F-2 | Fixed **or** written waiver: only one company enables templates |
| HF-3 | F-3 | Fixed **or** waiver: no beta company can emit continuing sweeps |
| HF-4 | F-4 | Fixed or accepted residual (P3) |
| HF-5 | F-5 | Accepted residual (P3) |
| HF-6 | F-6 | Accepted design; host monitor covers single errors |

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

**Verified in the hardening review (code/docs read):** F-1…F-6 still match Gate 2 definitions; completion TTL 24 h; no completion `absent()` alert; DEAD inhibits RuleErrors by template; Gate 1/2 not re-executed in this document phase.

**Assumptions:** Isolated verification will be run before inviting real administrators; thresholds remain provisional; stub alert receipt is accepted as the monitoring bar until a real destination is authorised.

**Recommendations:** Do not declare unconditional GO on local Gate 1/2 acceptance alone. Use CONDITIONAL GO only with HF-1…HF-3 satisfied or waived in this table.


============================================================
=== END: docs/audits/automation-centre/BETA_ACCEPTANCE_CRITERIA.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/REMAINING_ISSUES.md ===
============================================================

# Remaining issues after Phase 1.1

Written at the end of the local implementation. Nothing here has been verified in staging or production.

## Status of every audit finding

| ID | Finding | Status | Where |
|---|---|---|---|
| F-01 | probation notices reached people who could not open the employee | **fixed, tested** | `SECURITY_FIXES.md` |
| F-02 | no automated migration downgrade or backfill test | **fixed, tested locally in the strict sandbox; the workflow change has not run on GitHub** | `MIGRATION_TESTING.md` |
| F-03 | template version in the idempotency key | **fixed, tested** (no negative control) | `IDEMPOTENCY_AND_VERSIONING.md` |
| F-04 | invalid stored rules invisible | **fixed, tested** | same |
| F-05 | no alerting or heartbeat | **built and unit-tested; never delivered or run by a real Beat** | `MONITORING_AND_ALERTING.md` |
| F-06 | reassigned approver not reminded the same week | **improved**: reminded at the next business day's check instead of next week; not same-day, by the once-per-business-date design (D5) | `test_pending_approval_reassignment.py` |
| F-07 | template edge cases | **tested; four product decisions recorded, not taken** | below |
| F-08 | web: nav gating, date filter, retry confirmation, history detail | **done except** the detail view (not justified: the history row already carries every field); no phone-width or keyboard run in a real browser | below |
| F-09 | UTC fallback in `company_tz_name` | **fixed, tested** | `SECURITY_FIXES.md` |
| F-10 | private import and N+1 in pending approval | **fixed, benchmarked**: 680 to 18 queries on the fixture | `TEST_RESULTS.md` |
| F-11 | daily missing-punch repetition | **documented and pinned by a test; rule not changed** | below |
| F-12 | lease versus task limit, `acks_late` | **fixed by lease renewal; `acks_late` rejected with reasons** | `PHASE_1_1_IMPLEMENTATION_PLAN.md` |
| F-13 | PR #81 bundles about 40 commits | **unchanged**; a person must review it | |
| F-14 | purge skips suspended companies; unexplained CI skips | skips now **explained** (88 sandbox-only, 1 destructive test); purge unchanged | `TEST_RESULTS.md` |

## Product decisions needed (nothing was invented)

1. **Missing-punch repetition (F-11).** The same incomplete day is notified again on each following business date while it is inside the look-back window and still incomplete. Neither design document says whether that is wanted. Choose: one note per day (today), or one per incomplete day.
2. **"Consecutive" versus "repeated" absence (F-07).** Four absences over three weeks alert today. The original idea was consecutive days.
3. **No manager fallback (F-07).** An employee with no reporting manager produces no manager notice for missing punches or absence. Who, if anyone, should be told instead (HR, department head)?
4. **Inactive staff in the absence template.** Missing-punch and probation exclude `employee.is_active = false`; the absence template follows the attendance summary population, which does not, so an inactive-flagged employee with an open employment and four absent days is reported.
5. **"Company-wide HR" definition (from the audit).** Defined as an HR administrator with no branch assignment. An HR whose assignments were all removed moves from "no run information" to "status only".
6. **Reassignment latency.** Is "at the next business day's check" acceptable, or must a reassigned approver be reminded on the day (that would need a second daily check, which D5 forbids until changed)?

## Open work by priority

**P0 (blocks merge or release):** none known.

**P1 (before staging or production):**
- Run `STAGING_VERIFICATION.md` in full, including real Beat and workers, alert delivery, real-browser role checks, an Android device and FCM.
- Configure alert delivery (Alertmanager or `HRMS_ALERT_COMMAND`); the repository leaves this an open decision, and no alert reaches anyone today.
- The new CI line and guard have not run on GitHub; confirm the migration job is green after the next push.
- A person reviews PR #81, which is about 40 commits and 453 files of mixed work, and merges it (the auto-merge workflow refuses because the PR changes migrations).
- Product sign-off on the decisions above.

**P2:**
- Playwright coverage of the four roles. The repository's browser harness is hard-wired to an old disk path (`/media/varun/varun13/...`) and cannot run here; either fix the harness for the current mount or write a self-contained spec.
- Phone-width and keyboard checks of the Automation screen in a real browser (class-based and unit-tested only).
- Four migration test files (`test_b13_migrations`, `test_shift_tenant_fk_migrations`, `test_shift_name_unique_migration`, `test_user_branch_access_migration`) are in no CI command and so never run in CI; one of their tests fails locally (`test_m7_role_subject_to_rls_is_refused`). Add them to the strict job once that is understood.
- A negative control for the F-03 key-stability test.
- Purge history for suspended companies.
- The earlier audit documents in this folder (`FINAL_AUDIT_SUMMARY.md`, `IMPLEMENTATION_STATUS.md`, the matrix and the roadmap) describe the state before Phase 1.1 and were not rewritten; read them with this file.

**P3:** an automation-specific inbox icon in mobile; pure unit tests for key format and the due predicate; explain the single pre-existing xfail.

**Staging-only:** items 1 to 13 of `STAGING_VERIFICATION.md`.

**Production-only:** a database backup before the three revisions are applied; a restart of API, worker **and Beat** together so the new schedule registers; confirmation of each company's time zone before any rule is enabled; the rollback ladder rehearsed once. If any environment already holds Automation rows from the pre-Phase-1.1 build, the idempotency key format changed (the template version left it): the day's work would be treated as new once. No environment is known to hold such rows.

## Things that behave differently from Phase 1 (so reviewers are not surprised)

- The idempotency key no longer contains the template version.
- A rule saved under another template version is switched off by the scheduler and audited; an administrator must turn it on again.
- `GET /stats` lists outdated rules and current "could not run" markers under `rules_needing_attention`.
- The pending-approval reminder is one notification per reviewer (so the preview's total counts notes, not requests).
- `company_tz_name` raises for an unusable zone; the template list gains `company_timezone_valid`.
- The run summary counter `timezone_skip_recorded` is now `rule_skip_recorded`.
- History accepts `date_from` and `date_to`; the Automation nav link needs `AUTOMATION.VIEW`; retry asks for confirmation.
- `job_health` reports three more checks, so environments that run it will show failing Automation stages until the first tick after the deploy.


============================================================
=== END: docs/audits/automation-centre/REMAINING_ISSUES.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/REMAINING_WORK_AND_ROADMAP.md ===
============================================================

# Remaining work and roadmap

Audit date 30 Nov 2026. Priorities: P0 blocks release, P1 is required before staging or production, P2 is important follow-up, P3 is future.

## 1. Outstanding work

### P0: release blockers
None found for merge. For production see `PRODUCTION_READINESS_CHECKLIST.md` section 5; those items are P1 below.

### P1: required before staging or production

| # | Task | Closes |
|---|---|---|
| 1 | Make probation recipients branch-aware: use the same branch-scoped reviewer resolution the approvals use, drop recipients who cannot open the employee; tests with a branch-limited HR and a multi-branch company | F-01, M-04 |
| 2 | Add `test_automation_migration.py` (upgrade, downgrade, backfill over existing roles) to the strict migration CI job | F-02 |
| 3 | Decide and implement the template-version policy (disable and audit on mismatch, or keep keys stable across compatible versions), with a test that a bump does not resend | F-03 |
| 4 | Make an invalid or unknown stored rule visible (a marker like the timezone one, in Needs attention) | F-04 |
| 5 | Alerting and a dashboard: FAILED and DEAD sweeps, a stale `automation.run_due`, retention failure; an automation heartbeat | F-05 |
| 6 | Run the staging plan: migrations on staging, two Beat plus workers, four scenarios, browser tiers, FCM, Android | R-01, M-01 |
| 7 | Short operator note (15-minute tick, time zone, reading History, rollback) | OPS-04 |
| 8 | Product sign-off: D3 tiers, "company-wide HR" definition, repeated versus consecutive absence | F-07, S-03 |
| 9 | Human review of the 40-commit PR before merge | F-13 |

### P2: important follow-up

| # | Task | Closes |
|---|---|---|
| 10 | Reassigned-approver behaviour and test (reminder within the week) | F-06 |
| 11 | Template edge-case tests: null probation date, inactive employee, locked day, weekly off, holiday, approved leave, no manager fallback | F-07 |
| 12 | Web: gate the nav item, add a history date filter, detail drawer and retry confirmation; phone-width and accessibility pass | F-08, A-04 |
| 13 | Remove the `UTC` fallback in `lookups.company_tz_name` | F-09 |
| 14 | Replace the private `_stage_reviewers` import with a public helper; batch the per-row lookups | F-10 |
| 15 | Document or change the daily repetition of missing-punch notes | F-11 |
| 16 | Align the sweep lease with the task limits; consider `acks_late` for `run_company` | F-12 |
| 17 | Mobile: pending-tap and killed-state tests; a team attendance route for manager notices | M-02, M-03 |
| 18 | Playwright spec for administrator and HR tiers and a CI step | TST-05 |

### P3
Purge suspended companies; explain CI skip counts; automation-specific inbox icon; pure unit tests for key format and due predicate; document the stats shape.

## 2. Original vision versus Phase 1

| Capability | Classification | Notes |
|---|---|---|
| Four notify-only templates | Already implemented (with F-01 to F-07 caveats) | |
| Dry-run preview, history, retry, statistics | Already implemented | |
| Role-tiered visibility | Already implemented | beyond the original plan |
| Operational monitoring and alerting | **Phase 1 incomplete** | P1 above |
| Template version management | **Phase 1 incomplete** | P1 above |
| Execution detail endpoint and drawer | Phase 1 incomplete (P2) | |
| More prebuilt templates (late arrival, low leave balance, leave return, payroll preparation reminder, missing salary structure, birthday to HR) | Phase 2 candidate | already scoped in the roadmap; each needs the same idempotency and RLS tests |
| Email action | **Blocked** | `email_outbox` has no row-level security, a nullable `company_id` and no recipient-ownership check; needs the five prerequisites in `EXECUTION_SEQUENCE.md` and its own migration; do not start before an outbox hardening change |
| Contract expiry | Blocked by missing data | no contract end date exists in the employee module |
| Document expiry | Blocked by missing data (unconfirmed) | the expiry column on employee documents was never confirmed; do not invent it in the automation schema |
| Onboarding task workflows | Not recommended inside the Centre | creating onboarding cases is a business write that belongs to the onboarding module's own button |
| Payroll reminders | Phase 2 candidate | reminders only, no amounts in the text |
| More advanced schedules (weekly, month-end) | Phase 3 candidate | needs a schedule model; keep the single 15-minute tick |
| Event-driven triggers and a transactional outbox | Phase 3 candidate, only if a template cannot be a sweep | existing events already notify; do not add a bus to duplicate them |
| Mobile execution history (read-only) | Phase 3 candidate | gated by the same visibility tiers; no rule builder on mobile |
| Advanced workflow builder | Not recommended | |
| AI-assisted drafting | Phase 3 candidate, behind an owner decision | default off, same Pydantic validation, cannot enable a rule |
| Automation conflict detection | Phase 2 candidate | warn when two enabled rules would notify the same person about the same thing |
| Two instances of one template per company | Phase 2 candidate | needs dropping the unique key and a branch story |
| Human actions (reassign approver, start onboarding) | Not recommended | |

## 3. Recommended next phase: "Phase 1.1: hardening and staging verification"

Do this before any Phase 2 template. Order of implementation:

1. Merge decision on PR #81 (a person), with the F-01 condition recorded.
2. F-01 recipient scoping with tests.
3. F-02 migration test.
4. F-03 template-version policy and F-04 invalid-rule visibility.
5. F-05 alerting and the operator note.
6. Staging run of the plan in `PRODUCTION_READINESS_CHECKLIST.md`, producing real evidence.
7. P2 items 10 to 18.
8. Only then Phase 2 (more notify-only templates, conflict detection).

### Ready-to-use implementation prompt (not executed)

```
Automation Centre Phase 1.1: hardening and staging verification

Context: PR #81 (test into main) contains the Automation Centre Phase 1. Read
docs/audits/automation-centre/{IMPLEMENTATION_STATUS,BACKEND_IMPLEMENTATION_AUDIT,
DATABASE_SECURITY_AUDIT,RELIABILITY_AND_OPERATIONS_AUDIT,REMAINING_WORK_AND_ROADMAP}.md first.
Do not start Phase 2. Do not add an email action. Do not change the four approved templates'
wording or parameters unless a task below says so. Do not touch the uncommitted shift,
schedule or roster work. Stage files by name only; never git add . or -A. Do not merge, deploy,
or touch production or the VPS.

Tasks, in order, each with tests and a short report:
1. PROBATION_ENDING recipients: replace permission_holder_user_ids with branch-aware
   resolution (as reviewer_user_ids_for_employee does) so a branch-limited HR is only told
   about employees in their assigned branches. Tests: branch-limited HR in another branch gets
   nothing; company-wide HR and the manager still do; deep link target openable by every recipient.
2. Add tests/integration/migrations/test_automation_migration.py to the strict migration job:
   upgrade, downgrade, re-upgrade over existing companies and roles (system, custom, deleted).
3. Template version policy: choose and implement (disable and audit on mismatch, or keep keys
   stable across compatible versions) and test that a version bump never resends.
4. Invalid or unknown stored rules: record a visible SKIPPED marker (once per rule per UTC day,
   like the timezone marker) and list the rule in rules_needing_attention.
5. Alerting: automation-specific heartbeat, alerts for FAILED/DEAD sweeps and a stale
   automation.run_due, dashboard for the two counters; write the operator note.
6. P2 items from REMAINING_WORK_AND_ROADMAP.md (reassigned approver, template edge cases, nav
   gate, history date filter and retry confirmation, lookups UTC fallback, lease versus task limit).
7. Produce docs/audits/automation-centre/STAGING_VERIFICATION.md only from executed evidence.

Report each task separately with changed files, tests and results. Stop and wait for approval
before any staging action.
```


============================================================
=== END: docs/audits/automation-centre/REMAINING_WORK_AND_ROADMAP.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/FINAL_AUDIT_SUMMARY.md ===
============================================================

# Final audit summary

Read-only audit of the Automation Centre Phase 1 on 30 Nov 2026. State: branch `test`, HEAD and PR #81 head `601b2398`, PR open and not merged, CI 6 of 6 green (run 46396047514). Repository `/media/varun/varun29/work/staff-spectrum/HRMS`. Evidence classes used throughout: **implemented** (code exists), **tested** (a passing test in CI), **verified in staging** (none), **verified in production** (none). Detail is in the other documents in this folder.

## A. Overall completion

| Area | Estimate |
|---|---|
| Backend | 79% |
| Database and security | 77% (database 60%, security 100%) |
| API | 86% |
| Web UI | 78% |
| Mobile integration | 53% |
| Testing | 36% |
| Operational readiness | 37% |
| **Overall Phase 1** | **68%** |

Method: 60 requirement rows from the original design documents (`FEATURE_COMPLETION_MATRIX.md`); COMPLETE 1.0, IMPLEMENTED UNVERIFIED 0.6, PARTIALLY COMPLETE 0.4, NOT IMPLEMENTED 0; component score is the average of its rows; overall is a weighted average (backend 25, web 15, operations 15, database 10, security 10, API 10, testing 10, mobile 5). It is a count of requirements met with evidence, not of files or tests. Reading: the feature code is about four-fifths complete and well tested at unit and integration level; most of the missing third is evidence and operations (nothing has run outside CI), plus the defects below.

## B. What is complete (tested in CI)

Forced-RLS tenant isolation with composite keys and narrowed grants; permissions on all three paths; idempotent, leased, retry-safe execution that never repeats a finished action; company-timezone scheduling with a visible, non-UTC invalid-zone marker; 180-day retention; notify-only with no email path; four templates reading existing business data without writing; versioned, validated, audited rules; a read-only dry run; role-tiered visibility enforced by the API with identical refusals; the web library, form, preview, history, retry and tier-aware rendering; mobile path fallback; existing jobs untouched.

## C. What is partially complete

Probation template (works, but recipients are not branch-scoped); repeated-absence template (delivered as "repeated", not "consecutive", edge semantics untested); web history (no date filter, drawer or retry confirmation) and navigation (not permission-gated); mobile deep links (probation falls back to the list; no device run; pending-tap untested); migrations (pass CI and scratch databases, not merged or applied anywhere, no automated downgrade test); monitoring (counters exist, no alerting); documentation (checklists, no operator note).

## D. What is not implemented

Template-version drift handling; visible handling of invalid stored rules; alerting; automation heartbeat; execution-detail endpoint; migration downgrade and backfill test; Playwright coverage; staging acceptance; real two-process Beat, FCM and device verification. Future capabilities in `REMAINING_WORK_AND_ROADMAP.md`: more templates, email (blocked), contract and document expiry (blocked), schedules, event triggers, mobile read-only history, AI drafting, conflict detection.

## E. Critical risks

| Risk | Class |
|---|---|
| Probation notices reach branch-limited HR for other branches (name and date in the text) | privacy (F-01) |
| A template version bump re-keys and can resend a day's notices | data integrity (F-03) |
| An invalid stored rule is silently skipped | operational (F-04) |
| Failed or dead sweeps raise no alert | operational (F-05) |
| Never run with two real Beat processes or real workers | concurrency (R-01); only database-level simulation exists |
| Push never run against FCM; no device check | delivery |
| PR #81 bundles about 40 commits and 453 files of other work under an Automation title | release hygiene (F-13) |
| Tier selection for "company-wide HR" depends on the absence of a branch-assignment row | access policy (S-03) |
| Reassigned approver not reminded within the same week | correctness (F-06) |

No cross-tenant read or write path was found.

## F. Outstanding work

P0: none for merge. P1: F-01 recipient scoping; F-02 migration test; F-03 and F-04; F-05 alerting; operator note; the staging plan; product sign-off on tiers and absence semantics; human review of the bundled PR. P2: F-06 to F-12 and mobile and Playwright follow-ups. P3: purge suspended companies, explain CI skips, minor polish. Full list in `REMAINING_WORK_AND_ROADMAP.md`.

## G. Final verdicts

| Decision | Verdict |
|---|---|
| Implementation completeness | About **68%** of Phase 1 by weighted requirement evidence; feature code about four-fifths done |
| PR merge readiness | **Ready, with conditions**: CI green and the PR clean; a person must merge (migrations); acknowledge the bundled 40-commit scope; record F-01 as a must-fix before any multi-branch company enables the probation template. No rule is enabled by merging |
| Staging readiness | **Ready**, after F-01 is fixed or the probation template is left off, in an environment that can run real Beat and workers |
| Production readiness | **Not ready**: no staging evidence, alerting absent, F-01, F-03 and F-04 open, no rehearsed rollback |

## H. Next recommended phase

"Phase 1.1: hardening and staging verification" before any Phase 2 template. Order: merge decision; F-01; migration test; template-version and invalid-rule handling; alerting and operator note; run the staging plan and record only executed evidence; P2 items; then Phase 2 (more notify-only templates and conflict detection). A ready-to-use prompt is in `REMAINING_WORK_AND_ROADMAP.md`. It has not been executed.

## Audit boundaries

No application code, migration, test, environment variable, dependency, background job or permission was changed. Nothing was staged, committed, stashed, reset, cleaned or reverted; the 49 uncommitted entries (shift, schedule, roster and other work) are untouched. No database was touched in this audit, the shared development database included. No VPS or production access, no deployment, no merge. The only files created are the eleven documents in `docs/audits/automation-centre/` listed in `IMPLEMENTATION_STATUS.md` and `FEATURE_COMPLETION_MATRIX.md` (new, untracked and uncommitted).


============================================================
=== END: docs/audits/automation-centre/FINAL_AUDIT_SUMMARY.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/PRODUCTION_READINESS_CHECKLIST.md ===
============================================================

# Production readiness checklist

Audit date 30 Nov 2026, PR #81 at `601b239`. A green CI pipeline is not production readiness: CI proves the code passes its own tests on a fresh database. It does not prove the migrations, schedules, push delivery, browser behaviour or alerting work on a real environment. This document supersedes the checklist in `RELEASE_CHECKLIST.md` where they differ; that file remains the working checklist for the merge itself.

## 1. Independent readiness assessment

| Dimension | Rating | Basis |
|---|---|---|
| Code completeness | Mostly ready (about 80% of the feature code) | `FEATURE_COMPLETION_MATRIX.md`; open defects F-01, F-03, F-04 |
| Test completeness | Not ready for production | strong API, security and web tests; no Playwright, real-process concurrency, FCM, browser HR tiers or staging runs |
| Database readiness | Ready for staging | additive migrations, RLS forced, composite keys, grants verified on scratch databases and CI; no automated downgrade or backfill test; not applied anywhere shared |
| Security readiness | Ready for staging, with F-01 fixed first | RLS and API visibility tiers proven as `hrms_app`; probation recipients not branch-scoped |
| Operational readiness | Not ready | no alerting, no operator note, no rehearsal |
| Monitoring | Partial | counters exist; no dashboard or alert evidence |
| Alerting | Absent | none for failed or dead sweeps or a stale `run_due` |
| Backup and recovery | Partial | checklist step only; history is disposable, rule configuration is not |
| Deployment readiness | Partial | dependencies known (migrations, API, worker and Beat restart, web); never rehearsed |
| Rollback readiness | Partial | ladder documented; downgrade run only on scratch databases |
| User acceptance | None | no company has enabled a rule; no UAT |

## 2. Verdicts

1. **Ready for merge: yes, with conditions.** CI is green at the final head, the PR is mergeable and clean, the remediation is committed, and no merge blocker was found in this audit. A **person** must merge because the PR changes `apps/api/alembic/versions/` (the auto-merge workflow refuses). Conditions: the reviewer acknowledges that the PR is 40 commits and 453 files of mixed work under an Automation title (F-13); F-01 is recorded as a must-fix before any multi-branch company enables the probation template; no rule is enabled by the merge (rules start disabled and none exist).
2. **Ready for staging: yes**, once the staging environment can run Beat, a worker, Redis and Postgres as in production, and either F-01 is fixed or the probation template stays off. Staging is where the missing evidence must be produced.
3. **Ready for production: no.** Blockers are in section 5.
4. **Not ready, with specific blockers:** section 5 lists them.

## 3. Merge prerequisites

- [x] CI green at the final PR head (`601b239`, run 46396047514).
- [x] One Alembic head; chain `20261124090000` to `20261125090000` to `20261126090000`; scratch-database upgrade, downgrade and backfill run by hand.
- [x] Automation commits touch no shift, schedule or roster file; `organisation/service.py` change is 18 Automation lines.
- [x] No dependency, lockfile or workflow change.
- [ ] A person with merge rights reviews the three migrations and merges (the bot's repeated comment says so).
- [ ] The reviewer acknowledges the 40-commit bundle and the F-01 condition.
- [ ] Optional but recommended before merge: add the migration downgrade and backfill test (F-02).

## 4. Staging requirements (none done)

1. Apply the three migrations to a staging copy of real-shaped data; run `downgrade -1` and upgrade again; confirm RLS forced on the three tables.
2. Two Beat processes, at least two workers, one Redis, one Postgres. Enable one rule for one test company; over several ticks confirm exactly one notification per subject and a single `SUCCEEDED` sweep per rule per day. Kill a worker mid-sweep and confirm recovery after the 20-minute lease.
3. The four end-to-end scenarios from `TESTING_STRATEGY.md`, one fixture employee each, including a second tick that sends nothing and turning the rule off.
4. Real browser sessions for each tier: company administrator, company-wide HR (no branch), branch-limited HR, branch manager. Direct API calls to history, preview and retry return 403 for the last three.
5. FCM with test Firebase credentials: an automation notification reaches a test phone; with push disabled nothing is queued.
6. Android: tap each of the four notification types in foreground, background, killed and signed-out states; probation opens the employee list.
7. A company with a blank or invalid time zone shows "Needs attention", one History row per day, no notifications; fixing the zone resumes normal runs.
8. A multi-branch company: confirm which HR users receive the probation notice (F-01).
9. Existing jobs still fire on schedule: attendance reminders, digests, email outbox, termination sweep, heartbeat.
10. Retention with an aged row.

## 5. Production blockers

| Blocker | Why |
|---|---|
| Staging verification above not done | nothing has run outside CI |
| F-01 probation recipient scoping | privacy across branches |
| F-03 and F-04 | silent resend or silent skip after a template change |
| F-05 no alerting | failures would go unnoticed |
| Operator note and rollback rehearsal | on-call cannot act |
| Product sign-off on D3 tiers and the "company-wide HR" definition | access policy |

## 6. Production deployment dependencies

Migrations applied first; then API, worker and Beat restarted together so `automation.run_due` (every 15 minutes) and `automation.run_retention` (03:45) are registered; web release for `/app/automation`; mobile release independent; `PUSH_PROVIDER` stays `disabled` unless separately approved. Confirm each company's `timezone` is correct before enabling any rule. Take a database backup before upgrading (the PR carries three revisions).

## 7. Rollback

Preferred: disable the rule. Next: remove the `automation-run-due` Beat entry and redeploy (there is no global kill switch by decision). Next: redeploy the previous image (the tables are unused by older code). Last resort: `alembic downgrade 20261125090000`, which drops the three tables and both permissions with every role grant (custom roles included) and loses rule configuration and history. Notifications already sent cannot be recalled.

## 8. Known limitations

In-app notification only; four fixed templates; no custom rules; up to 15 minutes late; one sweep per rule per business date; three crashed attempts lose that day's sweep for that rule; more than 2000 matches sends nothing; push is best-effort and at most once; run visibility is tiered with no branch-scoped figures; invalid time-zone markers are dated with the UTC day noticed; no mobile automation screens; automation notifications deep-link to web paths with mobile fallbacks.


============================================================
=== END: docs/audits/automation-centre/PRODUCTION_READINESS_CHECKLIST.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/RELEASE_CHECKLIST.md ===
============================================================

# Automation Centre Phase 1: release checklist

Covers PR #81 (`test` → `main`, head `ec340fd`). Companion to the audit in `EXECUTION_SEQUENCE.md`. Tick boxes as they are done; nothing here has been deployed.

**Verdict: ready after specific fixes.** No merge blocker was found. Release blockers for staging and production are listed separately below.

**Update after remediation (2026-11-30):** D1 to D4 and D6 are fixed and committed to the PR branch with the owner's approval, and D5 is documented (section G). CI must be green at the new PR head before anyone merges.

## A. Merge prerequisites (PR #81)

- [x] CI green at head `ec340fd` (six jobs, run 46347302614).
- [x] One Alembic head `20261126090000`; chain `20261124090000` → `…25090000` → `…26090000`.
- [x] `organisation/service.py` change in the PR is Automation-only; shift edits are uncommitted and not in the PR.
- [x] No existing RLS policy, grant or permission altered.
- [x] PR #81 retitled `feat(hrms): introduce configurable Automation Centre` (D6). The body still describes push and parity work; add the Automation Centre and the three migrations if wanted.
- [x] D1-D4 remediation committed to the PR branch, shift work kept out. CI on `d01a9ef`: all six checks passed (details in `EXECUTION_SEQUENCE.md`, "Result of the remediation commit"); the PR is 453 files, including earlier committed shift and roster work that is not part of this change. The auto-merge guard already stops this PR (migrations), so a person merges.
- [ ] A person merges it manually: the auto-merge workflow refuses PRs that touch `apps/api/alembic/`.
- [ ] Optional before merge: add a migration test for the downgrade and backfill of `20261126090000` (still a gap).

## B. Migration approval

- [ ] Reviewer reads `20261126090000_automation_centre.py`: three tables, FORCE RLS, composite FKs, narrowed grants (no DELETE on rules), two permissions, additive backfill.
- [ ] Reviewer accepts the downgrade: drops the three tables and **deletes both permissions and every role grant of them, including grants to custom roles**; rule configuration and run history are lost. Notifications already sent are normal rows and stay.
- [ ] Take a database backup before the production `alembic upgrade head` (additive, but it also carries two other revisions).
- [ ] `lock_timeout = 5s` is set; run in a low-traffic window.

## C. Staging tests (none of these have run)

- [ ] Fresh upgrade and `downgrade -1` / upgrade on a staging clone (done once locally on a scratch DB; repeat on a copy of real data).
- [ ] Two Celery Beat/worker processes against the same Redis and Postgres: exactly one notification per subject; second Beat is a no-op.
- [ ] Kill a worker mid-sweep; confirm recovery after the 20-minute lease.
- [ ] Real `PUSH_PROVIDER=fcm` with test credentials: an automation notification reaches a test phone; with `disabled`, nothing is queued.
- [ ] Mobile: tap each of the four notification types (in-app and push). **`PROBATION_ENDING` is expected to fail until D1 is fixed.**
- [ ] Playwright (or manual scripted) walkthrough: admin sets up, previews, enables, disables, retries; HR sees view-only with no buttons; branch-limited HR sees counts only. Add an automation spec to `apps/web/e2e`.
- [ ] Partial failure: force one subject to fail, confirm retry notifies only that person and the "needs attention" banner clears.
- [ ] Dry run: confirm no `notification` or `automation_*` row is written.
- [ ] Company timezone: a company in a non-IST zone runs at its local time; an invalid timezone shows "Needs attention" with the reason on the rule card, one History row per day, and sends nothing (D4).
- [ ] HR logins in a browser: company-wide HR sees status badges only; branch-limited HR and a branch manager see settings only; none sees History, Preview or totals; direct API calls to history, preview and retry return 403.
- [ ] Android: tap the probation-ending notification and its push; the employee list opens.
- [ ] Existing Beat jobs (attendance, leave, digests, email outbox, job-health heartbeat) still fire on schedule.
- [ ] Retention: age a row past 180 days in staging, run `automation.run_retention`, confirm only that company's old rows are removed.

## D. Production deployment dependencies

- [ ] Migrations `20261124090000`, `20261125090000`, `20261126090000` applied together, before the new API and worker code starts.
- [ ] Worker **and** Beat both restarted on the new image, so `automation.run_due` (every 15 min) and `automation.run_retention` (03:45) are registered. A running Beat will not pick up the new schedule until restarted.
- [ ] Web release includes `/app/automation`; mobile release is independent (no Automation screen on mobile).
- [ ] Push (`PUSH_PROVIDER`, Firebase credentials) stays `disabled` unless separately approved; it is not required for Automation.
- [x] D3 implemented and approved: three visibility tiers (see `EXECUTION_SEQUENCE.md`). Company-wide HR (no branch assignment) see last-run status only; branch-limited HR and branch managers see rule settings only; nobody below the company administrator sees history, previews, counts or people. Check which tier each real HR user falls into before go-live.
- [x] D1 fixed and committed (probation reminders open the employee list on mobile); confirm on a real Android device in staging before enabling "Probation ending".
- [ ] Confirm each company's `timezone` is correct before enabling a rule.

## E. Rollback

| Layer | Action | Effect |
|---|---|---|
| One rule | Disable it in the UI/API (`/rules/{code}/disable`) | Stops that rule at the next tick; history kept. Preferred first response. |
| Whole feature | Remove the `automation-run-due` Beat entry (or stop Beat) and redeploy | No new runs; data stays; web page still works read-only. There is no global kill switch by decision. |
| Code | Redeploy the previous image | Safe: the new tables are unused by older code. |
| Schema | `alembic downgrade 20261125090000` | Drops the tables and both permissions with all grants; irreversible loss of rule config and history. Last resort. |
| Notifications already sent | Cannot be recalled; users may mark them read | They are normal in-app rows. |

## F. Known limitations

- In-app notification only; no email, no employment-impacting action; four fixed templates; no custom rules (Phase 2 not started).
- Run time can be up to 15 minutes late; once per rule per business date.
- Three crashed attempts lose that day's sweep for that rule (it runs again the next day).
- A rule matching many people is delivered over several scheduler ticks (no cap that fails the check); its history shows "In progress" until done. The time budget (600 s), page size (500) and single-pass limit (10,000, repeated absence only) are provisional and have not been measured outside a development machine.
- Push is best-effort and at-most-once; the in-app notification is the record.
- Run visibility is tiered: company administrator full; company-wide HR (no branch assignment) last-run status only; branch-limited HR and branch managers rule settings only. No branch-scoped figures exist (runs are not attributed to a branch). "Company-wide HR" means no `user_branch_access` rows.
- An invalid timezone is shown as a `SKIPPED` marker dated with the UTC day it was noticed (approved). The API flags it (`date_is_utc_detection`) and the screen labels it "Noticed ... (UTC)"; it is never shown as a business date.
- Suspended companies are not purged by retention.
- Automation notifications deep-link to web paths; mobile maps employee paths to the employee list (no detail screen exists) and other unknown paths to the notifications list.
- No automated test for the migration's downgrade or backfill (D5); no automation Playwright coverage.

## G. Audit findings and their status

| ID | Status | Detail |
|---|---|---|
| D1 mobile route | Fixed and committed | Employee paths open `/app/employees`; unit and router tests pass; not run on a device |
| D2 dev seed | Fixed and committed | Admin gets VIEW and MANAGE; no other role; idempotent; tested |
| D3 visibility | Fixed and approved | Three tiers (full / status / none); 403 identical for every probe on history, preview and retry; zero is never disclosed |
| D4 silent timezone skip | Fixed and approved | One `SKIPPED` marker per rule per UTC day, labelled as UTC detection time; never a success; no UTC fallback |
| D5 granularity | Documented | Once per rule per business date, unchanged; independence verified by new tests |
| D6 PR title | Done | Retitled |
| Migration downgrade/backfill test, Playwright, real Beat and FCM | Still open | Staging section C |


============================================================
=== END: docs/audits/automation-centre/RELEASE_CHECKLIST.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/FEATURE_COMPLETION_MATRIX.md ===
============================================================

# Feature completion matrix

Audit date: 30 Nov 2026. Repository `/media/varun/varun29/work/staff-spectrum/HRMS`, branch `test`, HEAD `601b239`, PR #81 (open, not merged). Evidence is from source, Git, the PR and the CI run on `601b239` (run 46396047514, all six jobs green). Nothing was executed against a database in this audit; test results are CI results or results recorded in earlier sessions and labelled as such.

Status vocabulary: COMPLETE (implemented and supported by passing tests), IMPLEMENTED, UNVERIFIED, PARTIALLY COMPLETE, NOT IMPLEMENTED, BLOCKED, NOT APPLICABLE. "Verified" means verified in CI or on a disposable database; **nothing is verified in staging or production.**

| ID | Requirement | Planned behaviour | Actual implementation | Evidence | Test evidence | Status | Remaining work |
|---|---|---|---|---|---|---|---|
| BE-01 | Code-owned, versioned template registry | Templates in code with stable code and version | `templates.py` `register_template`; four classes in `catalogue.py`; `version` ClassVar | `templates.py`, `catalogue.py` | `test_every_template_is_registered_with_its_own_notification_type` | COMPLETE | - |
| BE-02 | Template version drift handled | Rule disabled and audited when the template version moves (RELIABILITY_AND_MONITORING) | `automation_rule.template_version` is stored but never compared. The idempotency key embeds the *current* template version, so a version bump re-keys the day's sweep and subjects and can re-send | `engine._key`, `service.save_rule` | none | NOT IMPLEMENTED | Decide the policy (disable, or keep keys stable across compatible versions) before the first template change |
| BE-03 | Parameter validation | Pydantic models, unknown keys refused, bounds | `extra="forbid"` models, bounds, cross-field validators; same validation on save and dry run | `templates.py`, `service.validate_params` | `test_dry_run_validates_parameters_and_template`, `test_missing_punch_params_need_someone_to_tell`, `params.test.ts` (7) | COMPLETE | - |
| BE-04 | Unknown or invalid stored rules handled safely | Rule disabled, history row, admin sees it | Engine skips the rule and counts `unknown_template` / `invalid_params` in the run summary and a log line; the rule stays enabled; no history row; admin sees nothing | `engine._run_rule` | `test_unknown_template_and_bad_params_do_not_stop_other_rules` (other rules continue) | PARTIALLY COMPLETE | Record a visible marker (as for the timezone case) and surface it in Needs attention |
| BE-05 | Rule create, update, enable, disable | Versioned (`If-Match`), validated, audited, one rule per template per company | `service.save_rule/set_enabled`; `UNIQUE (company_id, template_code)`; `version` column; audit rows `AUTOMATION_RULE_*` | `service.py`, migration | `test_rule_lifecycle_is_versioned_validated_and_audited` | COMPLETE | - |
| BE-06 | Scheduled per-company execution | Beat every 15 min fanning out per company | `automation-run-due` crontab `*/15`, `dispatch_per_company`, `automation.run_company`; retention task 03:45 | `celery_app.py`, `tasks.py` | `tests/unit/modules/automation/test_tasks.py` (5, no real Beat) | IMPLEMENTED, UNVERIFIED | Run a real worker and two Beat processes on staging |
| BE-07 | Company timezone and business date | Rule due after company-local time; date is company-local | `_company_zone`, `_due`, `business_date = local_now.date()` | `engine.run_company` | `test_nothing_runs_before_the_company_local_time`, `test_company_local_time_uses_the_company_zone_not_utc` | COMPLETE | - |
| BE-08 | Missing or invalid timezone | Skip, never UTC, visible | Skip plus one `SKIPPED` marker per rule per UTC day, labelled as UTC detection (D4). Helper `lookups.company_tz_name` still returns `UTC` for a blank zone, but it is unreachable on the run path because the engine skips first | `engine._record_timezone_skips` | 5 engine tests, API test `test_an_unusable_timezone_is_visible_...` | COMPLETE | Remove the latent `UTC` fallback in `lookups.company_tz_name` (P2) |
| BE-09 | One execution per rule per business date, DB-backed claims | Unique key plus lease | `UNIQUE (company_id, idempotency_key)`, `UPDATE ... WHERE status IN (...)` claim, 20-minute lease, `FOR UPDATE SKIP LOCKED` per subject | `engine._claim_sweep`, `_deliver_once` | `test_concurrent_schedulers_deliver_exactly_once`, `..._one_subject_sends_once`, `test_a_live_lease_is_respected_and_an_expired_one_is_taken_over` (in-process `asyncio.gather`, real Postgres) | COMPLETE | - |
| BE-10 | Real multi-process worker and Beat concurrency | Tolerates two Beat schedulers | Designed for it; never executed with real processes | `tasks.py` docstring | none | IMPLEMENTED, UNVERIFIED | Staging: two Beat plus two workers |
| BE-11 | Retry, partial success, terminal failure | 3 attempts, never repeat success, DEAD | `MAX_ATTEMPTS=3`, action row status, notification dedupe key, manual retry grants a fresh 3 attempts | `engine.py` | `test_a_failed_subject_is_retried_without_repeating_...`, `test_three_failures_end_in_dead_...`, `test_an_action_that_already_succeeded_is_not_sent_again`, `test_manual_retry_*` | COMPLETE | - |
| BE-12 | Retention 180 days | Daily purge | `purge_company`, Beat 03:45, ACTIVE/TRIAL companies only | `engine.purge_company` | `test_retention_deletes_only_this_companys_old_history` | COMPLETE | Suspended companies are not purged (P3) |
| BE-13 | Notify-only, no email | One action `notify_in_app` | CHECK constraint, no email path, templates read in a read-only transaction | migration, `engine.py` | `test_email_is_not_an_accepted_action`, `test_the_engine_never_enqueues_email`, `test_a_template_cannot_write_during_dry_run_or_a_real_run` | COMPLETE | - |
| BE-14 | Template: missing punch | Reuse the incomplete-day detector, no duplicate email | Reads `attendance_day.attendance_status = 'INCOMPLETE'` (the stored result, not a recomputation); employee and/or manager; period = business date, so the same missing day is re-notified each day for `lookback_days` | `catalogue.MissingPunchTemplate` | 3 template tests (employee and manager, manager-only, params) | COMPLETE | Edge tests: inactive employee, locked day (P2) |
| BE-15 | Template: consecutive absence | Consecutive absence alert | Delivered as *repeated* absence: calls `PatternAlertService` (`frequent_absence`, optional `repeat_absent_weekday`), thresholds product-wide. Consecutive-day logic does not exist. Holiday, weekly-off and leave handling is inherited from the dashboard rules and not tested through this template. Employees with no reporting manager are dropped silently | `catalogue.AbsencePatternTemplate` | `test_absence_pattern_goes_to_the_manager_once_a_week`, `..._can_include_the_same_weekday_habit` | PARTIALLY COMPLETE | Confirm the product decision; add weekly-off, holiday and approved-leave fixtures; decide a fallback recipient |
| BE-16 | Template: pending approval (leave, overtime, regularisation) | Remind the current reviewer, never act | Three flows, current-stage reviewers via `notification.approvals._stage_reviewers` (a private helper), weekly period, requester excluded, reminder marked read when decided. A reviewer reassigned *within the same ISO week* is not reminded until next week (key is request plus week). Per-row lookups (N+1) up to the 2000 cap | `catalogue.PendingApprovalTemplate` | `test_pending_approvals_remind_the_current_reviewer_and_change_nothing`, `test_kinds_can_be_switched_off`, `test_the_reminder_is_marked_read_when_the_request_is_decided` | COMPLETE | Reassignment test and decision; make `_stage_reviewers` a public helper (P2) |
| BE-17 | Template: probation ending | Remind manager and HR before `probation_end_date`, never confirm | Uses `employment.probation_end_date`, `status='PROBATION'`, active and not terminated; manager plus `EMPLOYEE.CONFIRM` holders; overdue window 30 days. **Defect:** recipients come from `permission_holder_user_ids`, which returns every user whose *role* carries the permission at COMPANY scope, so branch-limited `HR_ADMIN` users are told about employees outside their branches (name and date in the body). The sibling `reviewer_user_ids_for_employee` exists to avoid exactly this | `catalogue.ProbationEndingTemplate`, `notification/producer.py` | 3 template tests; none for branch scoping, null date, inactive employee | PARTIALLY COMPLETE | Use the branch-aware reviewer helper; add tests (P1 before enabling for a multi-branch company) |
| DB-01 | Three tables with composite tenant FKs, FORCE RLS, narrowed grants | As proposed | Verified on a disposable database and in CI | migration `20261126090000` | `test_automation_rls.py` (16), CI | COMPLETE | - |
| DB-02 | Permissions and grants everywhere | VIEW and MANAGE; admin both, HR view | Migration backfill, `register_company`, dev seed | migration, `organisation/service.py`, `seed/bootstrap.py` | `test_new_companies_get_the_agreed_default_grants`, `test_seed_automation_permissions.py` (2) | COMPLETE | - |
| DB-03 | Migration chain merged and applied | Applied in staging, then production | Three migrations pass CI and a disposable database; not merged; not applied in staging or production | PR #81 open | CI migration job (32), local run (earlier session) | PARTIALLY COMPLETE | Merge, then apply to staging first |
| DB-04 | Automated downgrade and backfill test | Migration test for the new revision | None. The CI migration job runs `test_attendance_r2_migrations.py` only; downgrade and backfill were run by hand once | `ci.yml` | none | NOT IMPLEMENTED | Add `test_automation_migration.py` to the strict job (P1) |
| SEC-01 | Tenant isolation including the worker role | Company A cannot read company B | Runner uses `session_scope(company_id)` as `hrms_app`; RLS and FK tests | `engine.py`, `test_automation_rls.py` | 16 security tests, 31 engine tests as `hrms_app` | COMPLETE | - |
| SEC-02 | Role-tiered run visibility (D3) | full / status / none | `router.visibility_of`, `person_detail_access` (one identical 403 before any lookup); stats and templates trimmed | `router.py`, `service.py` | `test_branch_privacy.py` (8 functions, 18 cases) with deliberate-break controls | COMPLETE | Real-browser and real-login check on staging |
| SEC-03 | Small-group and zero disclosure | No counts for restricted callers | No counts of any size, zero included; no branch-scoped aggregates exist | `EXECUTION_SEQUENCE.md` | privacy tests | COMPLETE | Branch attribution of runs if branch-scoped counts are ever wanted |
| API-01 | Template list and one template | GET | `GET /v1/automation/templates`, `/templates/{code}` | `router.py` | `test_library_lists_the_four_templates...` | COMPLETE | - |
| API-02 | Save, enable, disable | PUT with `If-Match`; enable/disable | `PUT /rules/{code}`, `POST /rules/{code}/enable\|disable` | `router.py` | lifecycle and view-only tests | COMPLETE | - |
| API-03 | `GET /rules` | List rules | Not built; the rule is embedded in each template | - | - | NOT APPLICABLE | None: the template list carries the rule |
| API-04 | Dry run | `POST .../test`, read-only | `POST /templates/{code}/dry-run`, read-only transaction, capped at 50, recipient counts only | `engine.dry_run` | `test_dry_run_sends_and_writes_nothing`, `..._is_capped_at_fifty` | COMPLETE | - |
| API-05 | Execution history | Paged, filtered | `GET /executions` with template, status, kind, paging | `router.py` | `test_history_filters_retry_and_statistics` | COMPLETE | - |
| API-06 | Execution detail | `GET /executions/{id}` | Not built; row detail is inline in the list | - | - | NOT IMPLEMENTED | Build only if the UI gets a detail drawer |
| API-07 | Retry | `POST /executions/{id}/retry` | Built, audited, refused for restricted callers | `router.py`, `engine.retry_execution` | `test_manual_retry_*`, privacy tests | COMPLETE | - |
| API-08 | Statistics | Enabled, failed today, dead | `GET /stats`: per-status person counts over N days, rules needing attention, `visibility` | `service.stats` | stats tests | COMPLETE | Adapted shape; the plan's three counts are not returned |
| WEB-01 | Navigation gated by `AUTOMATION.VIEW` | Hide the nav item without the permission | Item is always shown under Administration (the repo's nav convention); a user without the permission gets an error state | `nav-items.ts` | none | PARTIALLY COMPLETE | Gate the item or show a clear no-access state (P2) |
| WEB-02 | Template library, enable and disable | Cards, confirmed turn-on, immediate turn-off | `template-card`, `enable-dialog` (shows today's reach), turn-off | `components/automation` | `page.test.tsx` (26) | COMPLETE | - |
| WEB-03 | Parameter form and time-zone label | Generated from schema | `rule-dialog`, `params.ts`, server error mapping | `rule-dialog.tsx` | vitest | COMPLETE | - |
| WEB-04 | Dry-run preview | Up to 50, truncation note | `PreviewPanel` | `rule-dialog.tsx` | vitest | COMPLETE | - |
| WEB-05 | History | Filters (template, status, date), detail drawer, retry with confirmation | Filters: automation, outcome, kind; pagination; inline retry with no confirmation dialog; no date filter; no drawer | `history-panel.tsx` | vitest | PARTIALLY COMPLETE | Date filter, confirmation, drawer (P2) |
| WEB-06 | Loading, empty, error, 409 states | All designed | Present for library and history | components | vitest | COMPLETE | - |
| WEB-07 | Role tiers in the UI | Hide what the API withholds | Driven by `stats.visibility` | `page.tsx` | vitest for status and none tiers | COMPLETE | - |
| WEB-08 | Accessibility | Labelled controls, named switches | Labels, roles, aria on retry; no automated a11y check | components | none | IMPLEMENTED, UNVERIFIED | Axe or manual keyboard pass |
| WEB-09 | Responsive layout | Phone width usable | `md:grid-cols-2`, table; not exercised at phone width | components | none | IMPLEMENTED, UNVERIFIED | Manual pass |
| MOB-01 | Template notifications appear in inbox and push | Generic inbox | Reuses the notification list; no per-type icon; push via `notify()` only when `PUSH_PROVIDER=fcm` | `notification/service.py` | existing tests; none automation-specific | IMPLEMENTED, UNVERIFIED | Device check |
| MOB-02 | Deep links for the four types | Open the item | Leave, overtime and regularisation item routes exist; missing punch and absence go to `/app/regularizations` and `/app/attendance`; probation falls back to the employee list (D1) | `app_notification.dart` | `notifications_test.dart` (router-level) | PARTIALLY COMPLETE | Employee-detail screen is a product decision; device check |
| MOB-03 | Killed-state, unauthenticated and invalid taps | Safe | Pending tap waits for sign-in; invalid or foreign URLs fall back to the notifications list. Unit-tested for path mapping only | `notification_popup_host.dart` | path tests only; no test of the pending-until-signed-in flow | IMPLEMENTED, UNVERIFIED | Widget test and a device test |
| MOB-04 | Mobile automation screens | None in Phase 1 | None | - | - | NOT APPLICABLE | Phase 3 candidate |
| OPS-01 | Metrics | Prometheus counters | `hrms_automation_executions_total`, `hrms_automation_sweeps_total` | `engine.py` | none | PARTIALLY COMPLETE | Confirm they are scraped and add a dashboard |
| OPS-02 | Alerting on failed or dead rules | Alert | None; failures show only in the admin screen and logs | - | - | NOT IMPLEMENTED | Alert on `FAILED`/`DEAD` sweeps and on a stale `automation.run_due` |
| OPS-03 | Audit logging | Rule changes and retries | Audited with params, never people | `service.py` | audit assertions in lifecycle test | COMPLETE | - |
| OPS-04 | Operator runbook | Short note on the 15-minute tick and timezone | Release checklist only | `RELEASE_CHECKLIST.md` | - | PARTIALLY COMPLETE | Write the operator note |
| OPS-05 | Staging acceptance of the four scenarios | Each passes once | Not run | - | none | NOT IMPLEMENTED | Run `TESTING_STRATEGY.md` end-to-end scenarios |
| OPS-06 | Rollback | Documented | Documented in the checklist (disable rule, remove Beat entry, redeploy, downgrade); never rehearsed | `RELEASE_CHECKLIST.md` | downgrade run once on a scratch DB | PARTIALLY COMPLETE | Rehearse on staging |
| TST-01 | API unit, integration, security | Real DB, as `hrms_app` | Present and green in CI at `601b239` | tests/ | CI run 46396047514 | COMPLETE | - |
| TST-02 | Web unit and integration | Component tests | Present and green | `page.test.tsx` | CI | COMPLETE | - |
| TST-03 | Mobile tests for this feature | Fallback and tap tests | Path and router tests only | `notifications_test.dart` | CI mobile job | PARTIALLY COMPLETE | Pending-tap and push-payload tests |
| TST-04 | Migration tests for the new revision | Up, down, backfill | Upgrade via CI `alembic upgrade head`; no automated downgrade or backfill | - | - | PARTIALLY COMPLETE | See DB-04 |
| TST-05 | Playwright end-to-end | One browser pass | None exist; CI has no Playwright step | `apps/web/e2e` | none | NOT IMPLEMENTED | Add a spec and a CI step, or a signed-off manual pass |
| TST-06 | Real multi-process Beat and worker | Two Beat processes | Never run | - | none | NOT IMPLEMENTED | Staging |
| TST-07 | Real push delivery (FCM) | Delivered to a device | Never run; `PUSH_PROVIDER` defaults to disabled | - | none | NOT IMPLEMENTED | Staging with test Firebase credentials |
| TST-08 | Real-browser HR tiers | Three logins | Never run | - | none | NOT IMPLEMENTED | Staging |
| TST-09 | Template edge cases | Null dates, inactive staff, weekly off, reassignment | Core cases covered; edge cases listed in BE-14 to BE-17 missing | `test_templates.py` (13) | - | PARTIALLY COMPLETE | Add the missing cases (P1 for probation scoping) |

## Totals

| Status | Rows |
|---|---|
| COMPLETE | 30 |
| PARTIALLY COMPLETE | 13 |
| NOT IMPLEMENTED | 9 |
| IMPLEMENTED, UNVERIFIED | 6 |
| NOT APPLICABLE | 2 |

60 rows. Component scores and the scoring method are in `IMPLEMENTATION_STATUS.md`.


============================================================
=== END: docs/audits/automation-centre/FEATURE_COMPLETION_MATRIX.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/IMPLEMENTATION_STATUS.md ===
============================================================

# Automation Centre Phase 1: implementation status

Audit date 30 Nov 2026. Read-only audit: no application file, migration, test, database, environment variable or uncommitted work was changed, and nothing was staged, committed, merged or deployed. Earlier status reports were not trusted; every claim below was re-derived from the source, Git, the PR and CI logs. "Verified" means verified in CI or on a disposable database. **Nothing has been verified in staging or production, and no rule is enabled for any company.**

## 1. Repository and GitHub state (recorded)

| Item | Value |
|---|---|
| Repository root | `/media/varun/varun29/work/staff-spectrum/HRMS` (the session folder `varun28` is an empty stale mount) |
| Branch / HEAD | `test` / `601b2398fa43aeb5af3132700b2e387be624e43b`, equal to `origin/test` |
| Working tree | 49 entries: 26 modified, 23 untracked, **0 staged** (shift hours, schedule, roster, mobile attendance and other documents; untouched by this audit) |
| PR #81 | OPEN, `test` into `main`, mergeable, merge state `CLEAN`, not merged, no review decision, title `feat(hrms): introduce configurable Automation Centre` |
| PR head | `601b239` (docs-only); previous heads `d01a9ef` (remediation), `ec340fd` (implementation) |
| Commits in the PR | 40 (the PR bundles push notifications, digests, error handling, mobile UX and parity work with the Automation Centre) |
| PR size | 453 files against `main` (the API listing; `gh pr view` stops at 100) |
| CI at `601b239` (run 46396047514) | **6 of 6 pass**: API lint, typecheck, boundaries, unit, integration 1h01m (unit 3332 passed, 23 skipped; integration and security 2879 passed, 81 skipped, 1 xfailed); API migration tests 32 passed; web 177 files, 1314 tests; mobile 1599 passed, 2 skipped; dependency scan; secret scan. No failed jobs |
| Remediation committed and pushed? | Yes: `d01a9ef` and `601b239` on `origin/test` |
| Bot comments | The auto-merge workflow has commented repeatedly that it did not merge because the PR changes `apps/api/alembic/versions/20261124090000`, `20261125090000`, `20261126090000`. A person must merge. One Codex review (on an older commit, about FCM token pruning) was addressed |

Commit history for this feature: `ec340fd` (implementation: 57 files, +8592), `d01a9ef` (remediation D1 to D4, 21 files), `601b239` (docs). Between `ec340fd` and `601b239` no dependency, lockfile or `.github` file changed.

**Overlap with uncommitted work.** No uncommitted file is an Automation Centre file. Three overlaps, reported only: (1) `apps/api/src/hrms/modules/organisation/service.py` is dirty (shift draft locking, 30 lines) and also carries the PR's 18 committed Automation lines; the hunks are separate. (2) `apps/mobile/lib/features/employees/domain/employee_directory.dart` is dirty (10 changed lines) and belongs to the employee list that the D1 deep-link fallback opens. (3) `apps/api/scripts/sql/seed_company_mock_notifications.sql` is dirty (`ON CONFLICT` clauses); it is a mock-data seed, not Automation.

**Corrections to earlier reports.** The line "PR #81 is 100 files and has no shift file" was wrong (the list was capped); it is 453 files and includes earlier committed shift, roster and attendance work. It is corrected in `EXECUTION_SEQUENCE.md`. The G3 note that HR "sees counts" is superseded by the three-tier visibility. The roadmap's "actions call `notify()` and `enqueue_email`" was superseded by the no-email decision.

## 2. Completion by component

Method. `FEATURE_COMPLETION_MATRIX.md` lists 60 requirement rows taken from the original documents (roadmap, engine architecture, templates, API proposal, UI plan, security, reliability, testing strategy). Each row gets a status, and each status a credit: COMPLETE 1.0, IMPLEMENTED, UNVERIFIED 0.6, PARTIALLY COMPLETE 0.4, NOT IMPLEMENTED or BLOCKED 0; NOT APPLICABLE rows are excluded. A component score is the average credit of its rows. The overall figure weights the components by what a release depends on (backend 25, web 15, operations 15, database 10, security 10, API 10, testing 10, mobile 5). Rows are requirements, not files or tests, so ten extra tests do not move a score unless they close a requirement. "Complete" requires test evidence; code without it scores 0.6 at most.

| Component | Rows | Score | What holds it back |
|---|---|---|---|
| Backend (engine, templates, scheduling) | 17 | **79%** | no real Beat/worker run; template version drift unhandled; invalid rules invisible; absence is "repeated", not "consecutive"; probation recipients not branch-scoped |
| Database | 4 | **60%** | not merged or applied anywhere but disposable databases and CI; no automated downgrade or backfill test |
| Security and permissions | 3 | **100%** | no staging or real-login check yet |
| Database and security together | 7 | 77% | (row average of the two above) |
| API | 7 (+1 not applicable) | **86%** | no execution-detail endpoint; stats shape adapted |
| Web UI | 9 | **78%** | nav not permission-gated; history has no date filter, drawer or retry confirmation; accessibility and responsive layout unexercised |
| Mobile integration | 3 (+1 not applicable) | **53%** | probation links fall back to the list; tap flow not tested end to end; no device run |
| Testing | 9 | **36%** | no Playwright, real-process concurrency, real push, real-browser HR tiers, staging |
| Operational readiness | 6 | **37%** | no alerting, no staging acceptance, no rehearsed rollback, no operator note |
| **Overall Phase 1** | 60 | **68%** | |

Reading the numbers: the **feature code is roughly four-fifths done and well tested at unit and integration level**; the missing third is almost entirely evidence and operations (nothing has run outside CI), plus a short list of real defects below.

## 3. What is complete (verified in CI)

Tenant-isolated schema with forced RLS and composite tenant keys; permissions and grants on every path; the engine's idempotent, leased, retry-safe execution; company-timezone scheduling with a visible, non-UTC invalid-zone marker; 180-day retention; notify-only with no email path; four templates reading existing business data; rule lifecycle with `If-Match`, validation and audit; dry run that cannot write; role-tiered visibility enforced by the API; web library, form, preview, history, retry and role-tiered rendering; mobile path fallback; existing Beat jobs untouched.

## 4. Defects and gaps found (all new in this audit unless stated)

| ID | Severity | Finding | Evidence |
|---|---|---|---|
| F-01 | P1 | `PROBATION_ENDING` recipients are not branch-scoped. `permission_holder_user_ids` returns every user whose role grants `EMPLOYEE.CONFIRM` at COMPANY scope, which includes every `HR_ADMIN`; branch narrowing happens only at request time. A branch-limited HR administrator is notified (name, end date) about employees outside their branches. `reviewer_user_ids_for_employee` already solves this for approvals | `catalogue.py` probation `find_subjects`; `notification/producer.py` |
| F-02 | P1 | No automated test for the migration's downgrade or backfill; the CI migration job does not include the revision. Done by hand twice on scratch databases | `ci.yml` migration step |
| F-03 | P1 | Template version drift is unhandled. The rule stores `template_version` but nothing compares it; the key embeds the current version, so a bump changes every key and can re-send that day | `engine._key`, `service.save_rule` |
| F-04 | P1 | A rule with unknown template or invalid stored parameters is skipped with a log line and a counter only; the rule stays enabled and the administrator sees nothing | `engine._run_rule` |
| F-05 | P1 | No alerting on failed or dead sweeps or on a stalled `automation.run_due`. Counters exist; no alert, dashboard or automation-specific heartbeat | `engine.py`, `ops/` |
| F-06 | P2 | Pending-approval reminders are keyed per request per ISO week, so an approver reassigned within the week is not reminded until the next week | `catalogue.PendingApprovalTemplate` |
| F-07 | P2 | "Consecutive absence" was delivered as repeated absence (a recorded decision); weekly-off, holiday and approved-leave handling is inherited and untested through this template; employees with no reporting manager are dropped silently | `AbsencePatternTemplate` |
| F-08 | P2 | Web: nav item not permission-gated; no history date filter or detail drawer; retry has no confirmation | `nav-items.ts`, `history-panel.tsx` |
| F-09 | P2 | `lookups.company_tz_name` still returns `"UTC"` for a blank zone (unreachable on the run path, but a trap for future callers) | `lookups.py` |
| F-10 | P2 | Pending approval imports a private helper (`_stage_reviewers`) and does per-row lookups (N+1) up to the 2000-subject cap; a rule matching more than 2000 sends nothing and fails | `catalogue.py` |
| F-11 | P2 | Missing-punch re-notifies the same missing day daily for `lookback_days` (design, but undocumented in the card), in addition to the existing 10:00 e-mail | `MissingPunchTemplate` |
| F-12 | P2 | Task hard limit 1800 s versus sweep lease 1200 s: a very long sweep can be taken over while still running (safe, wasted work); `automation.run_company` is not `acks_late`, so a lost task waits for the next 15-minute tick | `celery_app.py`, `engine.py` |
| F-13 | P2 | PR #81 carries about 40 commits of unrelated features under an Automation title; reviewers and release notes will miss them | PR |
| F-14 | P3 | Suspended companies are not purged by retention; CI skip counts (23 unit, 81 integration) are not explained in the logs | `tasks.py`, CI |

## 5. Verdicts (detail in `FINAL_AUDIT_SUMMARY.md`)

| Decision | Verdict |
|---|---|
| Implementation completeness | Phase 1 about **68%** overall; feature code about four-fifths |
| PR merge readiness | **Ready to merge, with conditions** (a person merges; no unresolved merge blocker; F-01 and the unrelated-bundle risk must be acknowledged) |
| Staging readiness | **Ready for staging**, provided F-01 is fixed or the probation template is left off, and the staging plan in `PRODUCTION_READINESS_CHECKLIST.md` is run |
| Production readiness | **Not ready** (nothing verified outside CI; F-01 to F-05 open; no alerting) |


============================================================
=== END: docs/audits/automation-centre/IMPLEMENTATION_STATUS.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/EXISTING_CAPABILITIES_INVENTORY.md ===
============================================================

# Existing capabilities inventory

Date: 29 Nov 2026. Branch `test` at `2cc4790`. Status labels: fully implemented, partial, duplicated, not implemented, needs verification.

Nothing here was inferred from a screen alone. Paths are the implementation.

## Employee lifecycle

| Capability | Status | Evidence | Can trigger an automation today? |
|---|---|---|---|
| Create employee | Fully implemented | `employee/service.py`, `POST` employees | No event bus. A later rule can subscribe only after a domain event is published. The create path does not call `notify` |
| Status and confirmation | Partial | `employee/models.py` status comment: confirmation is `PROBATION` to `ACTIVE` only. `employee/router.py` confirm endpoint. `service.py` around the confirmation slice: “no reminders, no manager-recommendation routing” | The date is stored (`probation_end_date`). Nothing fires when it approaches. Safe future trigger: read the column, notify. Do not auto-confirm |
| Onboarding case, documents, invite | Fully implemented as a workflow, not as a rule | `onboarding/service.py` `send_invite`, `notify` on submit (`ONBOARDING_SUBMITTED`) | Submit already notifies reviewers. “Start onboarding tasks” is the existing case, not a second task engine. **Needs verification:** whether onboarding has a task checklist beyond sections and documents. This audit did not find a separate task table |
| Contract expiry | Not implemented | No `contract_end` or `contract_expiry` on `employee/models.py` in this search | Cannot be automated until a date exists and is owned by the employee module |
| Exit | Partial | `employee.run_termination_access_sweep` hourly (`celery_app.py`). Ends login after last working day. Idempotent, company timezone via `business` date inside the task comment | The sweep is the automation. A checklist of clearance tasks was not found |
| Department or designation change | Fully implemented as assignment updates | `employee` assignment service | No notification hook found in the `notify(` call list |

## Attendance

| Capability | Status | Evidence | Automation note |
|---|---|---|---|
| Punch, including idempotency | Fully implemented | `attendance/service.py` punch idempotency key | Do not re-fire a rule per retried punch. Key off the attendance day, not the punch request |
| Daily calculation | Fully implemented | `attendance.run_daily_calculation` at 09:30 (`celery_app.py`, `DEC-TZ-07`) | Rules must read calculated days after this run, not reimplement grace, late, or weekly off |
| Stale recalculation | Fully implemented | `attendance.run_recalc_requests` every 5 minutes. Comment: the inline kick is at-most-once; Beat repairs a lost kick | A rule that reads a day can see a stale row for a few minutes. Say so in the template |
| Missing punch reminder | Fully implemented, not configurable per company beyond settings | `attendance/reminders.py` `PAY-006`. Email to the employee and to `ATTENDANCE.LOCK` holders, scoped. Once per period per business date via audit action `ATTENDANCE_INCOMPLETE_REMINDERS_SENT` | Reuse this detector. Do not count punches again |
| Digests | Fully implemented, company opt-out | `attendance/digests.py`, `digest_settings.py`, Beat Mon–Fri 11:00 and Monday 10:30. Master switch `ATTENDANCE_DIGESTS_ENABLED` | Keep. Link from the Centre. Do not duplicate |
| Pattern alerts | Partial | `GET /attendance/pattern-alerts`. Computed when the screen asks. Not a job, not a notification | The detector is the right input for “absent again and again” |
| Regularisation and overtime approval notices | Fully implemented as one-shot notifications | `notification/approvals.py` `notify_approval_change` | No age-based reminder |
| Shift swap notices | Fully implemented | `schedule_service.py` calls `notify` for swap requested and decided | Event already exists inside the service, not on a bus |
| Grace, holiday, weekly off | Fully implemented inside the attendance engine | Calculation and calendars. Not re-audited line by line here | Rules must not restate them |

## Leave

| Capability | Status | Evidence |
|---|---|---|
| Apply, approve, reject, cancel | Fully implemented | Leave service and router |
| Notify reviewer and employee | Fully implemented | `LEAVE_APPROVAL_REQUESTED`, `LEAVE_DECIDED` in `notification/types.py` |
| Accrual, comp-off, year-end | Fully implemented jobs | `leave/tasks.py`. Idempotent by design (module comments) |
| Balance shortfall notice | Fully implemented for calendar-change reconciliation | `leave/reconciliation.py` `notify` `LEAVE_BALANCE_SHORTFALL` |
| Reassign approver | API exists. **Needs verification** of a web screen | `leave/service.py` `reassign_approver`. Earlier parity notes said neither client exposes it. Not re-checked in the UI for this audit |
| Escalation by age | Not implemented | No Celery task mentions leave reminder or escalation |

An automation must not approve, reject, or reassign leave. It may notify. A human uses the existing decide endpoints.

## Overtime

Detection is part of attendance calculation. Approval notify is `OVERTIME_APPROVAL_REQUESTED` / `OVERTIME_DECIDED`. Comp-off credit is `leave.run_comp_off_credit_sweep` (hourly), which posts ledger credit from approved overtime. That job is compensation-adjacent. A configurable rule must not call it. It stays a system job.

## Payroll

| Capability | Status | Evidence |
|---|---|---|
| Pay run lifecycle and calculation | Fully implemented in `payroll/service.py` | Human steps: create, process, approve, finalise, mark paid |
| Payslip notification | Fully implemented | `notify` `PAYSLIP_AVAILABLE` on finalise, dedupe `PAYSLIP_AVAILABLE:{run_id}` |
| Missing input reminder | Not implemented as a job | Incomplete attendance is the nearest reminder (`reminders.py`), and it is about attendance lock, not payroll inputs such as a missing salary structure |
| Statutory filing reminder | Not implemented | Statutory rates exist as setup data. No filing calendar was found in this search |
| Celery payroll task | Not found | No `@celery_app.task` under `modules/payroll` |

Safe: remind a payroll admin that a period is open and inputs are missing, by reading existing payroll and attendance services. Forbidden: a rule that finalises a run, posts an adjustment, or changes a component.

## Notifications

| Channel | Status | Evidence |
|---|---|---|
| In-app | Fully implemented | `notification` table, `NotificationService.create_notification`, `dedupe_key` unique per recipient (`models.py`) |
| Push | Fully implemented, mobile | `notification.send_push`, `device_token`. Web has no device token |
| Email | Duplicated entry points, one outbox | Business mail goes through `email_outbox` (`platform/models.py`, sweep in `onboarding/tasks.py`). Some attendance mail is built in `attendance/email_templates.py` and sent by `EmailSender` inside the digest and reminder jobs. Those jobs use the audit row as the idempotency lock, not the outbox `message_id` |
| WhatsApp, SMS | Not implemented | No matches for WhatsApp, Twilio, or SMS under `apps/` |
| Preferences | Partial | Digest settings are the only company opt-out found (`attendance_digest_setting`). No per-user channel preference table was found in this pass |
| Catalogue | Fully implemented, code-owned | `notification/types.py` `REGISTRY`. A new type is a code change, not a row an admin inserts |

`notify()` rules that matter for a future engine (`producer.py`):

- Recipients are resolved on the server, never taken from the client body.
- The insert is a savepoint. A notification failure does not roll back the business change.
- It commits with the caller’s transaction.
- Metadata keys cannot contain biometric or secret fragments (`FORBIDDEN_METADATA_KEY_PARTS`).

## Background jobs

Infrastructure is Celery, broker configured in `celery_app.py`, Beat schedule in the same file. Redis is the broker assumption in the ops docs. **Needs verification:** this audit did not open the deployment compose file to quote the Redis URL. The code imports Celery and uses `crontab`.

There is no RQ. There is no second scheduler.

Documented job properties already in code:

- Company fan-out: a Beat task lists companies, then one task per company with `COMPANY_TASK_LIMITS` (`attendance/tasks.py` pattern).
- Idempotent sweeps: leave accrual, comp-off, termination, face cleanup, email sweep, digest (audit row per business date).
- Beat has no leader election (`reminders.py` cites `OPS-006`). Idempotency is mandatory because two Beats can fire.
- Heartbeat: `health.scheduler_heartbeat` every 60 seconds, checked by `python -m hrms.ops.job_health`.
- Email: `email_outbox.sweep` every 60 seconds. Claim is leased. Bodies blanked after send (`EmailOutbox` docstring).
- Worker tenant: `session_scope(company_id=...)` calls `set_rls_company_id` (`core/db/session.py`). A task that opens a session without a company id does not set RLS.

`celery_app.py` still says, in a comment above the schedule, that “Outbox sweep/Attendance lock are still unimplemented” relative to an old architecture doc. The email outbox sweep is in the schedule now. Attendance period lock is not a Beat task in the schedule that was read. The comment is stale on the outbox and still true for automatic period lock.

## UI

Web and mobile both have a notification inbox. Mobile also has push and one Approvals inbox that lists existing queues. Neither app has an automation screen. Settings has the digest page only (`apps/web/src/app/app/attendance-digests/page.tsx`).

## Working tree note

Uncommitted mobile files under `apps/mobile/lib/features/attendance/` (filters, export, drill-down) and `company_profile_screen.dart` are in progress and are not part of this design. They were not treated as released behaviour.


============================================================
=== END: docs/audits/automation-centre/EXISTING_CAPABILITIES_INVENTORY.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/CURRENT_ARCHITECTURE_AUDIT.md ===
============================================================

# Current architecture audit

Date: 29 Nov 2026. Question: does an automation framework already exist, and what would a Centre have to sit on?

## Inventory

| Component | Exists? | Where | What it does | Reusable? | Gap |
|---|---|---|---|---|---|
| Queue | Yes | `hrms/core/celery_app.py` | Celery app, Beat, queues | Yes. New tasks follow the same module task file and `run_task` | No generic “run this rule” task yet |
| Scheduler | Yes | `beat_schedule` in the same file | Fixed crontabs in `app_timezone_default`, `enable_utc=True` | Yes, as the clock. Company-local “09:00” is not what Beat fires | A rule’s local time must be evaluated inside the company task, not as a new crontab per company |
| In-app notify | Yes | `notification/producer.py` `notify` | Savepoint insert, dedupe key, server-side recipients | Yes. This is the action adapter | Types are a code registry. A template needs a type code added in code, or a single `AUTOMATION_MESSAGE` type with a constrained title |
| Push | Yes | `notification/tasks.py` `send_push` | After the in-app row | Yes, if `notify` already enqueues it. **Needs verification:** confirm `create_notification` always enqueues push. This audit read the task, not every call path |
| Email outbox | Yes | `platform/models.py` `EmailOutbox`, `onboarding/email_outbox.py`, `onboarding/tasks.py` | Transactional send, lease, retry, sweep | Yes for new mail | Digest and incomplete reminders do not all go through this outbox. Two patterns |
| Audit idempotency | Yes | `attendance/reminders.py`, `digests.py` | One audit row per company per business date, second run no-ops | Pattern to copy for scheduled rules | Not a general execution table |
| Domain events / outbox for business facts | No | Punch idempotency and face-deletion queue are local | No `domain_event` table | Do not pretend there is a bus | Event triggers need a small outbox or in-process publish after commit |
| Rule engine | No | — | — | — | Build |
| Workflow engine (states, human tasks) | No general one | Leave, overtime, regularisation, onboarding each have their own status machine | — | Call those services. Do not model a second approval state | — |
| Condition language | No | — | — | Allowlist only | — |
| Execution history for rules | No | Job logs and audit rows exist | Operators can see logs and some audit actions | Not an HR-facing history | New table |
| Prometheus | Yes | `core/observability/metrics.py` | HTTP, errors, operation duration, security events | Add counters beside these | No automation metrics yet |
| RLS | Yes | `set_rls_company_id` in `core/db/session.py` | `app.company_id` per transaction | Every new table needs a policy in a migration, matching existing tables | A worker that forgets `company_id` is the main risk |
| WhatsApp / SMS | No | Search of `apps/` | — | — | Out of scope until a provider exists |
| AI assistant in product | **Needs verification** | Handbook docs mention an AI module. This audit did not find a production rule-drafting endpoint | — | Do not block v1 on it | See the AI document |

## How a current “automation” is shaped

Take incomplete reminders (`attendance/reminders.py`):

1. Beat fires `attendance.run_incomplete_reminders` at 10:00 in the app timezone.
2. The task fans out one company task.
3. The company task opens a session with that company id (RLS).
4. It reads attendance periods and `INCOMPLETE` days from the attendance tables. It does not recompute the day.
5. It sends email through `EmailSender`.
6. It writes `ATTENDANCE_INCOMPLETE_REMINDERS_SENT` so a second Beat tick the same business date does nothing.

Digests add a company row (`attendance_digest_setting`) that can turn each kind off, plus a deployment flag that overrides them. That is the only admin-facing switch, and it is one page, not a catalogue.

Notifications for leave, overtime, regularisation, swaps, onboarding, payslips, and face enrollment are the other shape: the service method calls `notify()` before commit. There is no subscriber list. Adding a recipient means editing that service.

## What should be consolidated later, not in v1

- Attendance reminder and digest emails should eventually enqueue `EmailOutbox` so retries match the rest of mail. That is a behaviour change to working jobs. Do not do it inside the first Centre release. The Centre should call the outbox for its own messages.
- The stale comment in `celery_app.py` about an unimplemented outbox sweep should be corrected when someone next edits that file. Not part of this audit’s deliverable, and not a code change now.

## What must not be redesigned

- Attendance calculation, leave ledger, payroll calculation, and approval transitions stay in their modules.
- `notify()` recipient rules (company scope versus assigned branches, `scoped_permission_holder_user_ids`) stay the way recipients are chosen. A rule that says “HR” must call that helper, not store a list of user ids that goes stale.
- Beat stays one process with idempotent company tasks. Do not add a crontab row per company rule. Thousands of companies would make Beat’s schedule the database.

## Recommendation

Add a thin evaluator that Beat runs on a fixed tick (for example every 15 minutes, same style as the termination sweep). Each company task loads enabled rules whose schedule is due in that company’s timezone, evaluates allowlisted conditions by calling existing services, and performs allowlisted actions. Event-driven rules, in a later phase, write a row to an outbox in the same transaction as the business change and let a sweeper drain it. V1 can ship with the scheduler only, because the four proposed templates are all time-based reads of data that already exists.

This recommendation is a design. It has not been prototyped.


============================================================
=== END: docs/audits/automation-centre/CURRENT_ARCHITECTURE_AUDIT.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/AUTOMATION_ENGINE_ARCHITECTURE.md ===
============================================================

# Automation engine architecture

Date: 29 Nov 2026. This is a proposal. It is not implemented. It is constrained by the code audited in `CURRENT_ARCHITECTURE_AUDIT.md`.

## Goal

Company administrators enable versioned templates. The worker evaluates them. Actions go through `notify()` and the email outbox. The worker never recalculates attendance, never posts payroll, and never decides an approval.

## Pieces

### Templates (code, shipped with the API)

A template is a Python object, not a row an admin inserts. Same idea as `NotificationType` in `notification/types.py`: the catalogue is reviewed in code, the company only turns a copy on and sets parameters.

Each template declares:

- `code` (stable, for example `attendance.missing_punch`).
- Trigger kind: `schedule` or, later, `domain_event`.
- Parameter schema (Pydantic): integers with min and max, recipient role, time of day. No free text that is evaluated.
- `evaluate(session, company_id, params, now) -> list[Match]`.
- `act(session, match) -> ActionResult`.

`evaluate` may only call existing read services: attendance days, `PatternAlertService`, leave and overtime queries, `probation_end_date`. It must not copy their formulas.

### Company rules (data)

One row per company per enabled template instance. Parameters are JSON validated against that template’s schema on write. A rule stores the template code and the template version it was saved with. A code change that breaks parameters leaves the old rule disabled until an admin reviews it.

### Runner (Celery)

New task `automation.run_due`, Beat every 15 minutes, same fan-out as `attendance.run_incomplete_reminders`:

1. List active company ids (the helper those tasks already use).
2. One task per company, `session_scope(company_id=...)`.
3. Load enabled rules. Skip if this company’s local time is outside the rule’s window. Local time comes from the company profile timezone, the same source as `business_today` in the attendance tasks. Beat’s clock stays `app_timezone_default`.
4. For each rule, compute an idempotency key (below) and insert an execution row in the same transaction as the actions. If the key exists, skip.
5. Call `evaluate`, then `act`.

Do not register one crontab per rule.

### Event triggers (phase 2, not v1)

There is no domain-event table. Adding one is the reliable option:

- The business service inserts an outbox row in its own transaction (`company_id`, event code, entity id, payload of ids only).
- After commit, a sweeper (or the existing post-commit hook in `core/db/post_commit.py`) enqueues `automation.dispatch_event`.
- The handler loads rules for that event code and runs them.

Until that exists, “when leave is submitted” is already handled by `notify_approval_change`. Do not reimplement it. V1 templates are sweeps over state, which tolerate a missed tick the way accrual does.

A transactional outbox is justified for events because `notify()` today is in-process and a new subscriber cannot be added without editing the service. It is not required for the first four templates.

### Idempotency

Key shape: `{company_id}:{rule_id}:{template_code}:{subject_id}:{period}`.

Examples:

- Missing punch: employee id plus attendance date. One reminder per day, even if Beat fires twice and two workers overlap.
- Pending approval: application id plus the day bucket (day 3, day 7), so a reminder can repeat on a schedule without sending twice the same day.
- Probation: employee id plus `probation_end_date`. One campaign per date. If HR changes the date, the key changes and a new reminder is allowed.

Unique constraint on the key. Insert first, then act. Same pattern as `EmailOutbox.message_id` and `notification.dedupe_key`.

Beat has no leader election (`OPS-006`, cited in `reminders.py`). The unique key is the lock. A second insert gets a conflict and returns.

### Actions

| Action code | Implementation | Class |
|---|---|---|
| `notify_in_app` | `notify()` with a fixed `NotificationType` or one `AUTOMATION_NOTICE` type whose title is the template’s title, not admin HTML | Safe |
| `send_email` | `enqueue_email` / `EmailOutbox` with a code-owned template | Safe |
| `push` | Already follows the in-app row when a device token exists | Safe, mobile only |
| `notify_manager` | Resolve `reporting_manager_id` on the server, then `employee_user_id` | Safe |
| `notify_permission` | `scoped_permission_holder_user_ids` | Safe |
| `create_onboarding_case` | Call existing onboarding create. **Not in v1** | Needs authorisation. Can create a real case |
| `reassign_approver` | `LeaveService.reassign_approver` exists | Human approval only, and not in v1 |
| `confirm_employee` | `confirm_employee` | Never automatic |
| `finalise_pay_run` or any payroll write | Payroll service | Never automatic |
| `post_leave_ledger` | Leave ledger | Never automatic |

WhatsApp and SMS: no provider. Do not add an action code.

### Conditions

Not a general expression language. Each template exposes a few typed parameters:

- `consecutive_working_days` integer 2–10.
- `pending_days` integer 1–30.
- `lead_days` integer 1–90.
- `departments` optional list of ids, checked to belong to the company.
- Recipient: `employee`, `reporting_manager`, `permission:ATTENDANCE.LOCK`, and similar allowlisted roles.

AND of those parameters is enough. Nested OR and a field picker are phase 2, still on an allowlist, still parsed as JSON schema, never `eval` and never raw SQL from the client.

Empty manager: the match is recorded as skipped with reason `no_recipient`, not retried forever.

### Company isolation

The company task sets RLS before any read. Rule rows include `company_id`. Evaluate functions take `company_id` and pass it into existing services that already filter by tenant. A match for an employee outside the company’s scope cannot be produced if those services are used. Tests must try.

Branch-restricted HR: v1 rules are company-wide configuration, like bulk import (`employee_import/router.py` refuses branch-restricted callers). Evaluation still limits who is emailed by the same scope helpers notifications use. A branch HR does not author a rule in v1. Owner decision if that is too strict. See `RISKS_DEPENDENCIES_AND_DECISIONS.md`.

### Failure

- Action failure marks the execution `FAILED` and stores a short code, not a stack trace and not the email body.
- Retry: the next Beat tick may retry while `attempt < 3` and the idempotency key is the same row updated, not a second row. After 3, status `DEAD` and an in-app notice to users with `AUTOMATION.MANAGE` (new permission).
- Worker crash after insert and before commit: the transaction rolls back, the next tick tries again. Crash after commit: the key exists, no second send.
- Deleted employee: evaluate skips. Execution not created.

### What this does not do

- It does not replace `attendance.run_daily_calculation`, leave accrual, or the termination sweep.
- It does not let an admin write the subject line as a format string with arbitrary fields. Titles come from the template. Parameters may only fill numbers and names the server looked up.
- It does not run at “exactly 09:00” per company in v1. It runs on the 15-minute tick and treats a rule as due when the company’s local time has passed the configured time and today’s key is absent. That can be up to 15 minutes late. Say that in the UI.


============================================================
=== END: docs/audits/automation-centre/AUTOMATION_ENGINE_ARCHITECTURE.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/TRIGGER_AND_CONDITION_CATALOGUE.md ===
============================================================

# Trigger and condition catalogue

Date: 29 Nov 2026. “Available now” means the data or the event already exists in code. “Needs work” means a publisher or a column is missing. V1 uses only schedule triggers.

## Event triggers

| Event | Available now? | Where a publisher would hook | V1? |
|---|---|---|---|
| Employee created | Data yes, event no | End of employee create, after commit | No |
| Employee confirmed | Data yes (`confirm_employee`), event no | That method already states it sends no reminder | No. Do not auto-confirm |
| Leave submitted / decided | Notification yes, bus no | `notification/approvals.py` already notifies the current reviewer and the employee | No. Do not send a second notice for the same fact |
| Attendance day calculated | Job yes, event no | After `attendance.run_daily_calculation` company task | Indirectly. Sweeps read the day table |
| Attendance exception | Read API | `PatternAlertService`, incomplete days | Schedule, not a punch event |
| Overtime detected or decided | Notification on decide only | Approval notify | Schedule for “still pending” |
| Payroll period or pay run status change | Tables yes, event no | Payroll service status transitions | Later, notify-only |
| Onboarding submitted | `ONBOARDING_SUBMITTED` | `onboarding/service.py` | No second notice |
| Shift swap requested | `notify` in `schedule_service.py` | Already | No |

Punch events are a poor trigger. Retries are idempotent on `idempotency_key` (`attendance/service.py`), but a rule on every punch would still be noisy and would race the calculator. Trigger on the calculated day.

## Schedule triggers (v1)

Evaluated inside the company task, using the company timezone from the company profile (the same timezone `business_today` uses). Beat only wakes the worker.

| Template need | Due when | Source of truth |
|---|---|---|
| Missing punch | Company’s local time is past the configured hour, and the day is a previous complete working day still `INCOMPLETE` | `AttendanceDay` after the 09:30 calculation. Do not run this sweep before that job has had a chance to finish. Default hour 10:00 local, matching the spirit of the existing 10:00 reminder |
| Consecutive absence | Once per local morning | `PatternAlertService` with the company’s threshold, not a new counter |
| Pending approval age | Once per local morning | Leave applications, overtime records, regularisation requests in `SUBMITTED` (or the module’s actual pending status) older than N days |
| Probation lead | Once, when `today >= probation_end_date - lead_days` | `employment.probation_end_date`. Null date means no match |

“Every Monday” and “start of payroll period” are the same mechanism with a different due predicate. They are not extra infrastructure. They are not in the first four templates.

## Condition fields that are safe to allow

All of these already exist as columns or service filters. The template declares which ones it accepts. The runner does not offer a generic field list in v1.

| Field | Source | Notes |
|---|---|---|
| Employee status | `employee.status` | Confirmation comment lists the enum. Read it, do not invent values |
| Department, branch | Assignment in force on the date for attendance, current assignment for probation | The attendance insights audit documented this split. Do not mix them inside one template |
| Designation, grade | Current assignment | Optional filter, ids checked against the company |
| Reporting manager | Assignment | Missing manager skips, it does not fall through to “all HR” unless the template says so |
| Attendance status | `AttendanceDay.attendance_status` | Includes `INCOMPLETE`. Late and early are engine outputs (`is_late` and related). Do not recompute grace |
| Leave type, balance | Leave services | A threshold alert must call the balance read, not sum the ledger in the runner |
| Approval status and age | The request row’s status and submitted timestamp | Age is calendar days in the company timezone, not the device |
| Payroll run status | Pay run row | Remind only |
| Probation end | `probation_end_date` | Compared as a date, not a timestamp |

Not allowlisted, because they are not a single reliable column or they are sensitive:

- Arbitrary SQL, Python expressions, Jinja in the condition.
- Biometric fields. `notification/types.py` already forbids those keys in metadata.
- Salary amounts inside a condition. A payroll template may say “no salary structure” as a boolean from the payroll service. It must not put the amount in the notification body.

## Operators in v1

Equality on an id, numeric `>=` on a parameter the template owns, and date `on or before`. No OR groups. No nested groups. Adding OR is a schema change to the parameter model, still not an expression string.

## Working days

Consecutive absence must use the pattern service, which already knows holidays and weekly offs. A runner that counts `ABSENT` rows in a date range will treat a weekly off wrong. That bug is why the template is forbidden from counting rows itself.

## Timezone

`celery_app.py` sets `timezone=settings.app_timezone_default` and `enable_utc=True`. The 09:30 attendance job is placed against that clock on purpose (`DEC-TZ-07`). Company-local rule times are interpreted only after the company task loads the profile. A company in another zone can have its “morning” reminder fall on the next UTC date. Tests must cover a company whose timezone is not the app default.

## Unresolved

The exact pending status strings for overtime and regularisation were not copied out of their enums in this pass. The implementer must use the constants those modules already use for “awaiting a decision”, not a guessed string. Marked needs verification at implementation time, not a reason to invent a status.


============================================================
=== END: docs/audits/automation-centre/TRIGGER_AND_CONDITION_CATALOGUE.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/ACTION_AND_NOTIFICATION_CATALOGUE.md ===
============================================================

# Action and notification catalogue

Date: 29 Nov 2026.

## Channels that exist

| Channel | Call | Limits |
|---|---|---|
| In-app | `notification.producer.notify` | Dedupe key required. Savepoint. Metadata size and forbidden keys. Recipient must be a user id in the company |
| Push | `notification.send_push` after the in-app row, when a `device_token` exists | No token means no push. The in-app row still exists. Web users see the inbox |
| Email | `EmailOutbox` via `onboarding/email_outbox.py` `enqueue_email` | `message_id` unique. Sweep retries. Body cleared after a terminal state |
| Email, attendance jobs | `EmailSender` inside `digests.py` and `reminders.py` | Separate from the outbox. Leave those jobs alone in v1 |
| WhatsApp, SMS | None | No action |

There is no per-user “email off, push on” preference table in the code that was searched. A template cannot promise to honour one. The digest opt-out is company-level and only for those two digests.

## Action classes

### Safe to run unattended

- In-app notification with a template-owned title and body.
- Email with a template-owned body, addressed to a user the server resolved.
- Push, as a consequence of the in-app row.
- Record an execution row and an audit row (`AuditService.record`, the same service reminders use).

The body may include the employee’s display name and a date. It may not include pay figures, document contents, or biometric data.

### Needs a permission check beyond the rule author

- Notifying every holder of a permission. Use `scoped_permission_holder_user_ids` so a branch-restricted HR member is not told about an employee outside their branches (`producer.py`).
- Linking `action_url` to an existing screen (`/app/leave-applications/{id}` and the other paths `notification/types.py` already uses). The screen re-checks permission. The notification is not a grant.

### Human approval required (not in v1)

- Reassign an approver (`LeaveService.reassign_approver`).
- Create an onboarding case or send an invite (`onboarding/service.py` `send_invite`).
- Any “create HR task” that inserts a business row. There is no generic task table. Creating an onboarding case is a business write.

### Never automatic

- `confirm_employee`, terminate, change salary, change a salary structure, create or finalise a pay run, post a leave ledger adjustment, approve or reject leave, overtime, or a regularisation, publish a policy, delete a shift.
- These stay on their existing endpoints, with the existing permissions and version checks.

## Recipients

Resolved only on the server at execution time:

| Token | Resolution |
|---|---|
| `subject_employee` | `employee_user_id`. No login means skip that channel and record `no_user` |
| `reporting_manager` | Current assignment’s manager, then their user id |
| `permission:<code>` | `scoped_permission_holder_user_ids` |

Stored user ids inside the rule JSON are not allowed. People change jobs. The token is stable.

## Duplicates with existing notices

If a template would notify on leave submit, it duplicates `LEAVE_APPROVAL_REQUESTED`. V1 does not include that template. The pending-age template must set its dedupe key so it cannot collide with the submit notification’s key, and its copy must say it is a reminder, not a new request.

Payslip availability stays in `payroll/service.py` (`PAYSLIP_AVAILABLE` plus the run id). Do not add a second payslip template in v1.

## Delivery failure

Email: the outbox already retries and then marks FAILED. The execution row should store the outbox id, not a copy of the body. In-app: `notify` returns 0 and logs if the savepoint fails. The execution should be `FAILED` in that case so it can retry. Do not treat “employee has no email” as a retry. It is a skip.

## History shown to HR

Show template, employee display name, status, timestamps, and a failure code. Do not show the rendered email HTML. Do not show metadata keys the notification module already bans.


============================================================
=== END: docs/audits/automation-centre/ACTION_AND_NOTIFICATION_CATALOGUE.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/PREBUILT_AUTOMATION_TEMPLATES.md ===
============================================================

# Prebuilt automation templates

Date: 29 Nov 2026. “Auto” means the runner may send a message with no extra click. “Human” means a person must use an existing screen. Complexity is relative to the engine in `AUTOMATION_ENGINE_ARCHITECTURE.md` already existing: low means the detector is already in the code, high means a new column or a new business write.

V1 candidates are marked. The rest are a catalogue, not a commitment.

## Attendance

### Missing punch reminder — V1

- Problem: an incomplete day becomes absent at period close if nobody fixes it (`reminders.py` cites payroll decision 16).
- Trigger: schedule, company morning, after the daily calculation.
- Conditions: day status `INCOMPLETE`, date before today, employee employed that day. Optional department.
- Actions: in-app and email to the employee. Optional copy to the reporting manager.
- Depends on: calculated `AttendanceDay`. Do not scan punches.
- Permission to configure: `AUTOMATION.MANAGE` (proposed). The existing job uses `ATTENDANCE.LOCK` only as a recipient.
- Auto. Edge: the existing `attendance.run_incomplete_reminders` already emails. V1 must not double-send. Either the template replaces that job’s send for companies that enable it, or v1 only adds the manager in-app notice and leaves the email job as it is. Owner decision D1 in `RISKS_DEPENDENCIES_AND_DECISIONS.md`.
- Complexity: low, with the double-send decision.

### Late arrival notification

- Problem: manager wants a same-day note.
- Trigger: schedule after calculation, or later an event when the day is recalculated.
- Conditions: `is_late` on the calculated day. Threshold in minutes must be the engine’s minutes, not a second grace calculation.
- Actions: notify manager.
- Auto. Edge: a later punch recalculation can clear lateness. Send once per day per employee, and do not send a correction in v1.
- Complexity: low. Not v1, to keep the first release small.

### Consecutive absence alert — V1

- Problem: the examples in the brief. The screen already computes this.
- Trigger: schedule.
- Conditions: `PatternAlertService` kind for frequent absence or repeat weekday, threshold parameter within the service’s existing bounds. **Needs verification** of the exact kind names in `pattern` code before implementation. The router docstring lists repeat lateness, frequent absence, repeat missing punches, and same weekday.
- Actions: notify manager. Do not notify the whole company.
- Auto. Edge: approved leave must already be excluded by the attendance engine’s day status. The template must not subtract leave itself. If the service counts a day the engine called leave, that is an engine bug, not an automation override.
- Complexity: low.

### Attendance correction reminder

- Problem: incomplete day with no open regularisation.
- Trigger: schedule.
- Conditions: incomplete day, no submitted regularisation for that date. The day page already knows how to find open requests (`attendance` day detail on web).
- Actions: notify employee with `action_url` to the day.
- Auto. Overlaps the missing-punch template. Ship one of them first.
- Complexity: low.

### Overtime approval reminder — V1 as part of pending approvals

See Approvals. Do not build a separate overtime counter.

### Repeated anomaly alert

- Same as pattern alerts (late, missing punch, weekday). One template with a kind parameter is enough. Not four implementations.
- Complexity: low once the absence one exists.

## Leave

### Leave approval notification

- Already implemented: `LEAVE_APPROVAL_REQUESTED`.
- Do not add a template. Status: exists.

### Pending leave escalation

- Problem: a request sits.
- Trigger: schedule, age greater than N.
- Actions in v1: notify the current reviewer again, then notify company-wide leave approvers. Do not call `reassign_approver`.
- Human if the product later offers “move this to HR” as a button on the execution, which calls the existing method.
- Edge: the reviewer snapshot on the request is the recipient, not whoever is the manager today, matching how approval already works (`producer.py` comment on snapshotted reviewers).
- Complexity: medium. Included in the V1 pending-approval template together with overtime and regularisation.

### Low leave balance

- Trigger: schedule, weekly is enough.
- Conditions: balance from the leave read service below a parameter.
- Actions: notify employee.
- Auto. Edge: accrual jobs change balances overnight. Run after `leave.run_monthly_accrual`’s window, or accept a one-day lag.
- Complexity: medium. Not v1.

### Leave return reminder

- Needs the application’s end date, which exists on the leave application.
- Auto notify the manager the working day before return.
- Complexity: medium. Not v1. Weekly offs must come from the calendar service, not from “plus one day”.

## Employee lifecycle

### Probation completion reminder — V1

- Problem: `probation_end_date` is stored and the confirmation comment says there is no reminder (`employee/models.py`, `employee/service.py`).
- Trigger: schedule, lead_days default 7, max 90.
- Actions: notify manager and holders of the confirmation permission. **Needs verification** of the exact permission code on `confirm_employee` at implementation. Do not guess in the template until that constant is read.
- Auto for the message. Confirmation stays human. The product must not auto-call `confirm_employee`.
- Edge: null date, date in the past (remind once that it is overdue, then stop), employee already `ACTIVE`.
- Complexity: low.

### Contract expiry

- Not possible. No contract end column was found. Prerequisite is an employee-module field with an owner and a UI. Out of the Centre’s first releases.
- Complexity: high, and it is not an automation problem yet.

### Document expiry

- Onboarding documents exist. An expiry date on employee documents was not confirmed in this audit. **Needs verification** before a template. If the column is missing, same as contract: do not invent it inside the automation schema.

### Incomplete profile reminder

- Possible if “incomplete” is defined as specific null columns the employee service already validates. Not v1. Easy to nag forever. Cap at one message per missing field set per 30 days via the idempotency key.

### Onboarding initiation

- Creating a case is a business write. Not automatic. A button “start onboarding” on an employee row already belongs to the onboarding module. The Centre should not grow a second create path in v1.

### Exit checklist

- Termination sweep only removes access (`employee.run_termination_access_sweep`). A checklist of tasks does not exist. Not a template until that workflow exists.

## Payroll

### Payroll preparation reminder

- Read pay runs and attendance periods. Notify `PAYROLL` process permission holders that a month is open and not finalised. Auto. No amounts in the body.
- Complexity: medium. Not v1.

### Missing payroll input

- “No published salary structure” is a query the payroll module can answer. Notify payroll admins. Do not include the CTC. Auto.
- Complexity: medium. Not v1. Dangerous if the query is wrong and HR thinks pay is blocked.

### Pending payroll approval

- Same shape as other pending reminders, once the pay run status constants are read. Not v1.

### Payslip availability

- Already `PAYSLIP_AVAILABLE` on finalise. Do not duplicate.

Statutory filing reminders: no filing calendar in the code searched. Not a template.

## Approvals — V1 combined

### Pending approval reminder

- One template, parameter `kinds`: leave, overtime, regularisation. Age in days.
- Notify the snapshotted reviewer. Second parameter `also_notify_hr` after a longer age, still notify-only.
- Auto. Never approve.
- Complexity: medium, because three modules. Still one runner and one template code.

## HR operations

### Birthday and work anniversary

- Date of birth and joining date exist on the employee. A schedule on the month-day in the company timezone can notify HR. Privacy: date of birth in a push to the whole company is not acceptable. Recipient default is HR permission, not all employees. Not v1.
- Complexity: low, with a privacy constraint.

### Training completion

- No training module was found in this search. Not a template.

### Mandatory document collection

- Tied to onboarding document requirements that already block activation. A reminder to the candidate is reasonable later. Not v1.

## Summary for sequencing

| Template | V1 | Detector exists | New business write |
|---|---|---|---|
| Missing punch | Yes, if double-send is decided | Yes | No |
| Consecutive absence | Yes | Yes, pattern API | No |
| Pending approval age | Yes | Tables yes, job no | No |
| Probation lead | Yes | Column yes, job no | No |
| Late, low balance, payroll nags, birthdays | Later | Mostly | No |
| Contract, training, exit checklist | Blocked | No | Would be a new product area |
| Approve, confirm, pay, reassign | Never as an unattended action | APIs exist | Those APIs stay human |


============================================================
=== END: docs/audits/automation-centre/PREBUILT_AUTOMATION_TEMPLATES.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/DATABASE_ARCHITECTURE_PROPOSAL.md ===
============================================================

# Database architecture proposal

Date: 29 Nov 2026. Not a migration. Names are proposals. A later Alembic revision under `apps/api/alembic/` would be required, and that path is one a person must merge (`AGENTS.md`). This audit does not add that revision.

## What to reuse

| Existing | Use |
|---|---|
| `notification` | The in-app result. Do not copy its rows into an automation table |
| `notification.dedupe_key` | Still set by `notify()`, in addition to the execution key |
| `email_outbox` | The email result. Store its id on the action row |
| `audit_log` | Security-relevant changes to a rule (enable, disable, parameter change), via `AuditService` |
| `attendance_day`, leave, overtime, `employment.probation_end_date` | Read. Never copy the calculated payload into the automation schema |
| `attendance_digest_setting` | Stays the digest switch. Not folded into the rule table in v1 |

No existing table can store a company rule. Nothing in the schema search matched an automation or workflow definition table.

## Proposed tables

All of them have `company_id` except `automation_template`, which is code, not a table. Do not store templates in the database in v1. Shipping a template is a deploy, which is what you want for a thing that can email the whole company.

### `automation_rule`

Purpose: one enabled configuration of a code template for one company.

- `id`, `company_id`, `template_code`, `template_version`.
- `enabled` boolean.
- `params` JSONB, validated in the API, not by a database check beyond size.
- `created_by`, `updated_by`, timestamps, `version` integer for optimistic lock (`If-Match`), matching other modules.
- Unique `(company_id, template_code)` in v1 so a company cannot enable two missing-punch rules and double-send. Phase 2 can drop this if multiple instances are required.

Indexes: `(company_id, enabled)`.

RLS: `company_id = current_setting('app.company_id')::uuid`, same pattern as other tenant tables. The migration must follow the existing RLS style in this repo. This audit did not paste a policy from a specific migration. The implementer must copy a current table’s policy, not invent a weaker one.

Retention: keep while the company exists.

Audit: enable, disable, and param changes through `AuditService`, before and after, without the full employee population.

### `automation_execution`

Purpose: one attempt to apply a rule to one subject in one period.

- `id`, `company_id`, `rule_id`.
- `idempotency_key` unique.
- `subject_type`, `subject_id` (employee, leave application, and so on). No snapshot of the employee’s pay or address.
- `status`: `SUCCEEDED`, `FAILED`, `SKIPPED`, `DEAD`.
- `skip_reason` or `failure_code` short text.
- `attempt` integer.
- `started_at`, `finished_at`.
- `trigger`: `schedule` and the business date in the company zone.

Indexes: unique `idempotency_key`. `(company_id, started_at desc)` for the history screen. `(rule_id, status)`.

RLS: same as the rule.

Retention: 180 days, then delete or detach. The recommendation is 180 days because the rows contain who was absent or on probation. That number is a proposal, not a legal conclusion. Owner decision D2.

Do not store evaluated condition dumps that include salary or documents. A short structured trace is enough: `{ "template": "...", "threshold": 3, "matched": true }`.

### `automation_action_execution`

Purpose: one channel attempt inside an execution.

- `execution_id`, `company_id`, `action_code` (`notify_in_app`, `send_email`).
- `status`, `failure_code`.
- `notification_id` nullable, `email_outbox_id` nullable.
- No recipient email address copied here if the outbox already has it. Storing the address again widens the leak if history is exported.

RLS: same. Cascade delete with the execution when retention runs, inside the company.

### Not in v1

- `automation_schedule` as its own table. The schedule is `params.local_time` on the rule. A table is justified only when one rule has many windows.
- `automation_event_outbox`. Add with phase 2 event triggers. Columns would be `company_id`, `event_code`, `entity_type`, `entity_id`, `created_at`, `processed_at`. Payload is ids only. Unique `(company_id, event_code, entity_id, business_version)` to absorb a retried request.
- `automation_approval`. Not until a human-approval action exists. Reuse the leave and overtime tables for approvals. Do not create a parallel approval queue.
- `automation_rule_version` as a history table. `audit_log` covers v1. A version table is justified if HR must roll back parameters without reading audit JSON.

## Worker access

Company tasks call `set_rls_company_id` through `session_scope`. Policies must allow the application role used by workers, which is the same role the API uses today. A superuser bypass in a one-off script is how cross-tenant bugs happen. The runner must not use a bypass role.

## Migration risk

New tables only. No change to `attendance_day`, `notification`, or `email_outbox` columns in v1. Adding a notification type is a code registry change, not a migration, which `types.py` already documents.


============================================================
=== END: docs/audits/automation-centre/DATABASE_ARCHITECTURE_PROPOSAL.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/API_ARCHITECTURE_PROPOSAL.md ===
============================================================

# API architecture proposal

Date: 29 Nov 2026. Not implemented. Routes would live under the existing `/v1` API, a new module `hrms.modules.automation`, same shape as other routers: thin handlers, service, company from `TenantContext`, permission dependencies.

All routes are company-scoped by RLS and by `tenant.company_id`. A UUID from another company is a 404, the same pattern as the attendance statement handler (unknown and forbidden look the same).

Proposed permissions, new codes, company scope only:

- `AUTOMATION.VIEW`
- `AUTOMATION.MANAGE` (create, edit params, enable, disable)
- `AUTOMATION.RETRY` (can be the same as MANAGE in v1 if the owner wants fewer codes)

Branch-restricted grants are rejected, same rule as `employee_import` `import_access`, until decision D3 says otherwise.

## Endpoints

### `GET /v1/automation/templates`

Permission: `AUTOMATION.VIEW`.

Response: list of code templates. Fields: `code`, `version`, `name`, `description`, `category`, `param_schema` (JSON schema subset the UI can render), `actions` (codes), `auto` boolean. No secrets.

Errors: 403.

### `GET /v1/automation/templates/{code}`

Permission: `AUTOMATION.VIEW`. 404 if the code is not in the registry.

### `GET /v1/automation/rules`

Permission: `AUTOMATION.VIEW`.

Response: the company’s rules, joined with template name, `enabled`, params, last execution status, last finished time. Params are echoed. They contain thresholds, not employee lists.

### `PUT /v1/automation/rules/{template_code}`

Permission: `AUTOMATION.MANAGE`.

Body: `{ "enabled": bool, "params": { ... }, "expected_version": int | null }`.

Validation: params against the template Pydantic model. Unknown keys rejected (`extra=forbid`). Ids in params must belong to the company. `expected_version` is the optimistic lock. Missing rule plus `enabled: true` creates it.

Response: the rule.

Errors: 422 invalid params, 409 stale version, 403, 404 unknown template.

This is upsert of the single v1 instance. It avoids a create/update pair until multiple instances exist.

### `POST /v1/automation/rules/{template_code}/test`

Permission: `AUTOMATION.MANAGE`.

Runs `evaluate` and returns the matches (employee id, display name, reason) without sending. Capped at 50 rows. Does not write an execution. Rate limit: **needs verification** against the API’s existing rate-limit helper. If none fits, add a simple per-user cooldown in the service. A test must not be a way to export the whole company.

Errors: 422, 403.

### `GET /v1/automation/executions`

Permission: `AUTOMATION.VIEW`.

Query: `template_code`, `status`, `date_from`, `date_to`, `page`, `per_page`. Same page style as other lists.

Response: execution summary rows. No email body.

### `GET /v1/automation/executions/{id}`

Permission: `AUTOMATION.VIEW`.

Response: execution plus action rows (status, failure code, notification id). 404 if another company.

### `POST /v1/automation/executions/{id}/retry`

Permission: `AUTOMATION.RETRY` or `MANAGE`.

Only `FAILED` or `DEAD`. Increments attempt, clears dead if under the cap, runs `act` again. Does not create a second idempotency key. 409 if already succeeded. 409 if attempt cap and the caller is not forcing. V1 has no force flag.

### `GET /v1/automation/stats`

Permission: `AUTOMATION.VIEW`.

Response: counts for today in the company timezone: succeeded, failed, skipped, dead, enabled rules. Computed by SQL on `automation_execution`, not by a second metrics store. Prometheus is for operators, this endpoint is for the HR screen.

## Not in v1

- Delete. Disable is enough. A delete endpoint can wait.
- Arbitrary action preview that sends to one address. Test is dry-run only.
- Platform-admin routes to edit another company’s rules. None.

## Errors

Use the existing error envelope (`code`, message, `ERR-` reference). Do not put SQL or exception text in the body. That rule is already the API’s direction (client error work in late November 2026).

## Mobile

V1 does not need these routes on the phone. When mobile history is built, it uses `GET` rules, executions, and stats only. No `PUT` and no test from the phone in the first mobile slice.


============================================================
=== END: docs/audits/automation-centre/API_ARCHITECTURE_PROPOSAL.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/SECURITY_AND_TENANT_ISOLATION.md ===
============================================================

# Security and tenant isolation

Date: 29 Nov 2026.

## How isolation works today

HTTP requests set the tenant, and services take `company_id` from `TenantContext`. Postgres RLS uses `app.company_id`, set by `set_rls_company_id` (`core/db/session.py`) for the transaction. Background tasks that handle one company pass `company_id` into `session_scope`. Tasks that fan out start from a list of company ids and then do that per company (`attendance/tasks.py` pattern).

`notify()` inserts with the caller’s `company_id` and only user ids it looked up in that company (`employee_user_id` SQL includes `company_id`).

The email outbox stores `company_id` on the row. The sweep delivers by message id. **Needs verification:** whether `deliver_message` re-sets RLS before reading the row. If the sweep uses a role that bypasses RLS, a bug in the message id lookup is the only isolation. The implementer must read `deliver_due` before the automation worker copies that pattern. Do not assume. This is the main unresolved security question.

## Rules for the new module

1. Every table has `company_id` and an RLS policy copied from a current tenant table, including the worker role.
2. The runner never opens a session with `company_id=None` for rule evaluation.
3. Handlers never accept `company_id` from the body. It comes from the tenant.
4. Cross-company ids in params are 422, not silently dropped.
5. Execution reads that join employee or leave must go through services that already apply scope, or through SQL that includes `company_id` and relies on RLS. Both. Defence in depth is how the rest of the API is written.
6. Test and list endpoints cap rows so they are not an export of the directory.
7. Audit enable, disable, param change, and retry with actor user id.
8. Notification metadata follows `FORBIDDEN_METADATA_KEY_PARTS`.
9. No superuser session in the Beat task.

## Who may configure

Proposed: company-wide `AUTOMATION.MANAGE` only. Same stance as bulk import, which refuses branch-restricted access because the action is not limited to one branch (`employee_import/router.py`). A rule that emails every incomplete employee is company-wide even if a branch filter is later added.

Employees and reporting managers do not see the Centre. They only see the resulting notification, which is already how payslip and leave notices work.

Platform operators do not get a screen to edit a tenant’s rules. The platform console stays separate (`apps/web/src/app/platform/`).

## Recipient scope

Even a company-wide rule must not email a branch-restricted HR user about an employee outside their branches. `scoped_permission_holder_user_ids` is the existing function. Use it. A raw “all users with LEAVE.APPROVE” query would repeat a bug that function was written to avoid.

## What a bad rule can do

In v1, the worst case is a message storm. Caps:

- One rule instance per template per company.
- One execution per subject per period.
- Test returns at most 50 names.
- Three attempts, then dead.
- Body text is not admin-authored. That removes stored HTML injection into email.

A later builder that lets HR type the message body must escape it and forbid links other than the server-built `action_url`. That is a phase 2 threat, not a v1 threat, if v1 keeps template copy.

## Worker crash and retries

Retrying `act` is safe only because the idempotency key and `notification.dedupe_key` and `email_outbox.message_id` are stable. If a new code path sends mail without those keys, a retry double-sends. Code review checklist item, and an integration test.

## Logging

Do not log the full recipient list at info level for every employee every day. Log counts and the rule id. The execution table is the place HR looks. Application logs already have a redaction path (`safe_log`). Use it.

## Unresolved

- Email sweep RLS, as above.
- Whether the application database role is `NOBYPASSRLS`. This audit did not open the role definition. The migration must set the policy for the role the worker uses, and a test must connect as that role and prove company A cannot see company B’s rules. Existing RLS tests (`apps/api/tests/security/test_rls_harness.py`) are the harness to copy.


============================================================
=== END: docs/audits/automation-centre/SECURITY_AND_TENANT_ISOLATION.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/DATABASE_SECURITY_AUDIT.md ===
============================================================

# Database and security audit

Source: `apps/api/alembic/versions/20261126090000_automation_centre.py` (and the two earlier revisions in the PR), `automation/router.py`, `permissions.py`, `core/rbac/service.py`, and the security tests. Database facts were established earlier on throwaway databases (this audit did not touch any database) and in CI.

## 1. Migration chain and where it has been exercised

| Revision | Table or change | Down revision |
|---|---|---|
| `20261124090000` | `device_token` (push) | `20261122090000` |
| `20261125090000` | `attendance_digest_setting` | `20261124090000` |
| `20261126090000` | `automation_rule`, `automation_execution`, `automation_action_execution`, two permissions, role grants | `20261125090000` |

Single head `20261126090000` (checked by scanning every `revision` and `down_revision`).

| Exercised | Evidence | Status |
|---|---|---|
| Disposable database, upgrade, downgrade `-1`, upgrade, re-upgrade over pre-existing roles | run by hand twice in earlier sessions (scratch Postgres containers and a scratch database on the local Docker server); not repeated here | yes, not automated |
| CI | the API job runs `alembic upgrade head` on a fresh database every run, and the integration and security suites run on it; the separate migration job runs `test_attendance_r2_migrations.py` and a guard test (32 passed), **not** this revision | upgrade only |
| Staging | no | **no** |
| Production | no | **no** |
| Merged | no, PR #81 open | **no** |

Do not read CI success as applied-in-staging: none of the three has run on any shared or production database.

## 2. Tables

### `automation_rule`
Columns: `id` uuid PK default `gen_random_uuid()`, `company_id` uuid not null, `template_code` varchar(64) not null, `template_version` int default 1, `enabled` bool default false, `params` jsonb default `{}`, `version` int default 1, `created_by_user_id`, `updated_by_user_id` (FK to `user`, SET NULL), `created_at`, `updated_at`. Constraints: `UNIQUE (company_id, id)`, `UNIQUE (company_id, template_code)`, `params` at most 4096 bytes, `version >= 1`, FK `company_id` to `company` (RESTRICT). Index `(company_id, enabled)`.

### `automation_execution`
Columns: `id`, `company_id`, `rule_id`, `idempotency_key` varchar(200), `subject_type` varchar(32), `subject_id` uuid (no FK, by design), `business_date` date, `status` varchar(16) default `PENDING`, `attempt`, `lease_token`, `locked_until`, `skip_reason`, `failure_code`, `trace` jsonb, `started_at`, `finished_at`, timestamps. Constraints: `UNIQUE (company_id, id)`; `UNIQUE (company_id, idempotency_key)` (unique per company so a collision cannot reveal another company's key); status CHECK (`PENDING, RUNNING, SUCCEEDED, PARTIAL, FAILED, SKIPPED, DEAD`); `attempt >= 0`; a RUNNING row must carry a lease token and expiry; `trace` at most 2048 bytes; **composite FK** `(company_id, rule_id)` to `automation_rule (company_id, id)` RESTRICT. Indexes: `(company_id, created_at DESC)`, `(rule_id, status)`, partial `(locked_until) WHERE status = 'RUNNING'`.

### `automation_action_execution`
Columns: `id`, `company_id`, `execution_id`, `action_code` varchar(32), `status` (`PENDING, SUCCEEDED, FAILED, SKIPPED`), `failure_code`, `notification_id` (no FK), timestamps. Constraints: `UNIQUE (execution_id, action_code)`; **CHECK `action_code IN ('notify_in_app')`**; composite FK `(company_id, execution_id)` to the execution, ON DELETE CASCADE. Index on `execution_id`.

## 3. RLS, grants, downgrade, retention

| Property | Finding | Evidence |
|---|---|---|
| RLS enabled and forced on all three | yes (`relrowsecurity` and `relforcerowsecurity` both true) | scratch database; `test_all_three_tables_force_rls_with_a_company_policy` in CI |
| Policy | `tenant_isolation USING (company_id = current_setting('app.company_id', true)::uuid)`, no separate WITH CHECK, so the USING expression also constrains INSERT and UPDATE | `test_cross_company_insert_is_denied`, `..._update_and_delete_touch_nothing`, `test_a_row_cannot_be_moved_to_another_company` |
| No tenant context | no rows | `test_no_tenant_context_means_no_rows` |
| Composite tenant keys | children cannot point at another company's parent even for a role that bypasses RLS | `test_children_cannot_point_at_another_companys_parent_even_without_rls` |
| Grants to `hrms_app` | rule: SELECT, INSERT, UPDATE (never DELETE); execution and action: also DELETE (retention only); no TRUNCATE | scratch database; `test_runtime_role_cannot_delete_rules_or_truncate`, `test_runtime_role_can_delete_executions_for_retention` |
| Existing policies and grants weakened | no: the migration is additive; the earlier revisions are additive too | diff |
| Downgrade | drops the three tables, deletes the two permissions **and every role grant of them (including a custom role's)**; rule configuration and history are lost | scratch database, by hand |
| Retention | `DELETE ... created_at < now() - 180 days` per company, daily 03:45, ACTIVE and TRIAL companies only; cascades to actions | `test_retention_deletes_only_this_companys_old_history` |
| Business data duplicated? | no. Rows hold ids, short status and reason codes, counts in `trace`, a lease token, a notification id. Notification text is built at send time and lives only in `notification` | schema |

Residual notes: `subject_id` and `notification_id` have no foreign keys, so ids can outlive their targets (intentional: history must survive deletion); `device_token.user_id` is a single-column FK to the global `user` table (no tenant column exists there; the table has its own RLS).

## 4. Permissions and seeding

| Path | AUTOMATION.VIEW | AUTOMATION.MANAGE | Evidence |
|---|---|---|---|
| Existing tenants (migration backfill) | `COMPANY_ADMIN`, `HR_ADMIN` (system, non-deleted roles only) | `COMPANY_ADMIN` | scratch database run with deleted, custom and branch-manager roles that correctly received nothing |
| New tenants (`register_company`) | same | same | `test_new_companies_get_the_agreed_default_grants`, registration flow test |
| Dev seed (`seed/bootstrap.py`) | demo admin | demo admin | `test_seed_automation_permissions.py` (idempotent, no other role) |
| `BRANCH_MANAGER` | none | none | grants test |

## 5. Role visibility (D3), verified at the API

| Caller | `visibility` | Can see |
|---|---|---|
| Company administrator, or a custom role holding the permission | `full` | everything |
| System `HR_ADMIN` with no branch assignment ("company-wide HR") | `status` | rule settings and each rule's last-run status only |
| `HR_ADMIN` with an assigned branch, and every `BRANCH_MANAGER` | `none` | rule settings only |

Enforcement is in the API (`router.visibility_of`, `person_detail_access`): history, previews and retry return one identical 403 `AUTOMATION_DETAILS_RESTRICTED` before any lookup or validation, whatever the page, filter, template code or execution id; stats are returned with empty counts; templates omit or trim `last_run`. The web screen hides what the API withholds, but is not what enforces it. Tests: `test_branch_privacy.py`, 8 functions and 18 cases covering a branch-limited HR, a branch manager and a company-wide HR, 12 history query shapes, 5 preview shapes, retry for a real and an unknown id even when `AUTOMATION.MANAGE` is held, error-body leakage, cross-company isolation, and the timezone visibility. Deliberate breaks of the guard failed the tests.

**Interpretation to confirm.** "Company-wide HR" is defined as "no `user_branch_access` row", because the system HR role is always branch-restricted elsewhere. An HR administrator whose branch assignments were removed therefore moves from `none` to `status`.

**Small-group disclosure.** Restricted callers get no count of any size, zero included, and no branch-scoped figure exists because runs are not attributed to a branch. Company administrators get exact figures. No suppression floor is applied anywhere because no count reaches a restricted caller.

## 6. Security findings

| ID | Severity | Finding |
|---|---|---|
| F-01 | P1 | Probation reminders go to every `HR_ADMIN` regardless of branch (employee name and date in the body); contradicts the branch restriction elsewhere |
| S-02 | P2 | Existing `_company_wide` guard (`BRANCH_RESTRICTED_AUTOMATION`) is effectively unreachable today because branch narrowing is not applied to `AUTOMATION.*` codes; it is a safety net, not a control |
| S-03 | P2 | Visibility for "company-wide HR" depends on the absence of a table row; a data change moves a user between tiers |
| S-04 | P3 | Rule `params` are free JSON up to 4 KB validated in application code only; the CHECK limits size, not shape |

Nothing in the audit suggests a cross-tenant read or write path; the evidence is the RLS and engine tests running as the real `hrms_app` role.


============================================================
=== END: docs/audits/automation-centre/DATABASE_SECURITY_AUDIT.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/SECURITY_FIXES.md ===
============================================================

# Security and privacy fixes (Phase 1.1)

Local implementation; every statement is from code read or tests run in this session. Nothing was applied to staging or production.

## F-01: probation notices reached people who could not open the employee

**Issue (verified in the source first).** `PROBATION_ENDING` took its recipients from `permission_holder_user_ids(EMPLOYEE.CONFIRM)`, which returns every user whose *role* carries the permission at company scope. The system HR role does, so every `HR_ADMIN` was told, with the employee's name and probation date in the text, including branch-limited HR for other branches. RBAC narrows HR to assigned branches only when a request is made, so the role-level lookup could not see it. The notice's link (`/app/employees/<id>`) then returned 404 for those people.

**Root cause.** A role-level permission lookup used where a per-employee visibility decision was needed. The approvals code already had the right rule (`reviewer_user_ids_for_employee`) but it is per employee and costs several queries each.

**Fix** (`modules/automation/lookups.py`, `catalogue.py`). Two rules, both reusing the system's own, are applied in bulk:
1. *Can act:* `confirmers_by_employee` is the approvals' rule computed for all employees at once: a genuine company-wide grant covers everyone; an HR whose grant was narrowed to assigned branches covers employees currently placed at one of them; nobody else.
2. *Can open the record the link points at:* `openable_by` resolves each candidate's `EMPLOYEE.VIEW` scope into visible employee ids with `EmployeeService.resolve_visible_employee_ids`, the same call `GET /employees/{id}` uses. Recipients are the manager and the confirmers, minus the employee, who pass both. A manager without `EMPLOYEE.VIEW` is no longer told (the link would be dead and the text names the employee).

**Tests** (`test_probation_scoping.py`, 11, run as `hrms_app`, real engine): two branches, several HR users. Branch-limited HR for A is told about A's employee only; the HR for B about B's; an HR with both branches about both; an HR with no assignment about nobody; a removed (soft-deleted) assignment and an inactive branch stop the notices; moving an employee to another branch moves who is told; a company-wide confirmer who can view hears of everyone; a confirmer without employee visibility hears of nobody; the reporting manager is told when they can open the employee and not otherwise; no text about another branch's employee reaches a restricted user; an employee is never told about their own probation; and every notification's link is opened through the real `GET /v1/employees/{id}` as its recipient (200 for each recipient, 404 for the out-of-branch HR). Against the pre-fix `catalogue.py`, 8 of the 11 fail.

**Remaining limits.** Missing-punch and repeated-absence notices go only to the employee's own reporting manager (a reporting-line relationship, not a role grant), so they have no equivalent leak. A restricted HR who legitimately receives a notice still depends on `EMPLOYEE.VIEW` scope staying consistent with `EMPLOYEE.CONFIRM`; the test covers the common shapes (company, assigned branches, none).

## F-06 / F-10 side effect: reviewers are resolved in bulk with the same answer

`pending_reviewers` replaces a per-request call of a private helper. `test_pending_reviewers_match_the_per_request_helper` compares the two on a company with branch-limited, company-wide and unassigned HR users and managers with and without logins (18 requests): identical for every request. The pending-approval reminder also no longer imports the private `_stage_reviewers`.

## F-09: no silent UTC

`lookups.company_tz_name` used to return `"UTC"` for a blank timezone. It now raises `TimezoneUnavailableError` for a blank or unknown zone. Callers: the two templates that need the zone (unreachable with a bad zone, because the engine skips the company first), and the template list, which now returns the stored text and `company_timezone_valid: false` instead of pretending. Tests: blank, whitespace and unknown zones through the API, and the preview still answers `COMPANY_TIMEZONE_UNAVAILABLE`.

## Visibility tiers (D3) unchanged, with two additions

History date filters (`date_from`, `date_to`) were added; restricted callers get the same single 403 before any validation for any value, valid or not (added to the 12-shape probe list). The Automation nav link is hidden without `AUTOMATION.VIEW`; the API is still the only enforcement.

## New findings recorded, not fixed (decisions needed)

- The absence template follows the attendance summary's population and does not exclude `employee.is_active = false`; the missing-punch and probation templates do. Pinned by `test_absence_counts_an_inactive_flagged_employee_decision_needed`.
- No manager fallback exists for missing-punch or absence notices when an employee has no reporting manager (pinned by two `..._decision_needed` tests).


============================================================
=== END: docs/audits/automation-centre/SECURITY_FIXES.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/RELIABILITY_AND_MONITORING.md ===
============================================================

# Reliability and monitoring

Date: 29 Nov 2026.

## What already exists to copy

- Unique keys: notification dedupe, email `message_id`, punch idempotency, import `claim_pending`.
- Retry with a lease: email outbox sweep every 60 seconds.
- Failure that does not undo the business row: `notify()` savepoint.
- Overlap warning: `OPS-006` in `reminders.py`. Beat can run two schedulers. Jobs must tolerate that.
- Heartbeat: `health.scheduler_heartbeat` every 60 seconds, checked by `python -m hrms.ops.job_health`.
- Metrics: `prometheus_client` in `core/observability/metrics.py`.

## Execution safety

| Control | Design |
|---|---|
| Idempotency | Unique `automation_execution.idempotency_key` inserted in the same transaction as the notification and the outbox row |
| Duplicate Beat tick | Second insert conflicts, task returns |
| Concurrent workers | Same unique key. No advisory lock required in v1 if the insert is first |
| Concurrency limit | One company task at a time is already how fan-out works. Do not evaluate all companies in one process loop that holds one transaction |
| Retry | Same row, `attempt` 1 to 3, next tick. Backoff is the 15-minute schedule, not a second scheduler |
| Dead letter | `status=DEAD` after 3 failures. Visible on the history screen. No separate queue product |
| Timeout | The company task should use the Celery soft time limit pattern other tasks use. **Needs verification** of the numeric limit on `attendance.run_daily_calculation`. Match that order of magnitude, do not invent a 1-second limit |
| Crash before commit | Transaction rollback, next tick retries |
| Crash after commit | Key present, no second message |

## Failure cases

| Case | Behaviour |
|---|---|
| SMTP down | Outbox stays pending, its own sweep retries. Execution stays `SUCCEEDED` only if enqueue succeeded. Delivery failure is the outbox’s status, shown as a link, not a second retry of the rule |
| In-app insert fails | Execution `FAILED`, retry |
| No user account | `SKIPPED` / `no_user`, no retry |
| No manager | `SKIPPED` / `no_recipient` if the template required one |
| Employee left | Evaluate returns no match |
| Rule params invalid after a template upgrade | Rule forced `enabled=false` when versions mismatch, audit row, no send |
| Database down | Celery retry of the task. Idempotency covers the case where the commit landed and the broker also retried |
| Poison rule that throws | Catch per rule, mark failed, continue the other rules for that company. One bad template must not block probation reminders |

## History fields

Keep: rule id, company id, template code, subject type and id, status, failure code, attempt, start, finish, trigger date, notification id, outbox id.

Do not keep: email HTML, punch payloads, face data, salary, document files, the list of every condition field in the database.

## Metrics

Add counters next to the existing ones, labelled by `template_code` and `status`, not by `company_id`. Company id as a Prometheus label is a cardinality problem and a tenant leak into a shared dashboard.

- `automation_executions_total{template_code,status}`
- `automation_rule_errors_total{template_code}`
- A gauge is unnecessary. The HR screen reads SQL.

Alert: if `health` style checks are extended, a dead execution count above zero for 24 hours is an operator signal. That alert is an ops change, not part of the HR UI. **Recommendation, not implemented.**

The heartbeat task should stay as it is. Optionally the company task logs one line per company with counts, which `job_health` can ignore. Do not add a second heartbeat.

## Load

A company with thousands of employees produces one execution row per match per day, not per employee who is fine. Missing-punch volume is the incomplete set, which the current email job already walks. The new cost is the rows and the in-app inserts. If that is too heavy, the first mitigation is to keep email on the existing job and add in-app only for managers, not a new queue technology.

Indexing `(company_id, started_at desc)` is specified in the database proposal so the history page does not scan the whole table.


============================================================
=== END: docs/audits/automation-centre/RELIABILITY_AND_MONITORING.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/RELIABILITY_AND_OPERATIONS_AUDIT.md ===
============================================================

# Reliability and operations audit

Source: `engine.py`, `tasks.py`, `celery_app.py`, `task_policy.py`, the Automation tests, `RELIABILITY_AND_MONITORING.md` (the original design) and `ci.yml`. Code reading plus CI evidence; nothing was run in this audit and no production or staging system was accessed.

## 1. Execution guarantees, verified against the code

| Property | Mechanism | Evidence class |
|---|---|---|
| One sweep per **rule** per company-local business date | key `rule_id : template_version : RULE : - : date`, `UNIQUE (company_id, idempotency_key)`; a `SUCCEEDED` sweep is never claimable. (Per rule, not per company: four rules give up to four sweeps a day) | database-level concurrency tests |
| Database-backed claim | `UPDATE ... WHERE status IN ('PENDING','FAILED','PARTIAL') OR (RUNNING AND locked_until < now())`, `attempt < 3` | database-level |
| Lease and recovery | 20-minute lease; an expired RUNNING sweep is retaken at a later tick; a sweep past 3 attempts becomes DEAD for that date; a worker whose lease was lost logs `automation.sweep_lease_lost` and does not overwrite | database-level (`test_a_live_lease_is_respected_and_an_expired_one_is_taken_over`) |
| Per-subject claim | `FOR UPDATE SKIP LOCKED` on the subject's execution row; a loser returns `busy` and the sweep ends `PARTIAL` | database-level |
| Atomic delivery | notification, action row and execution status in one transaction; a crash rolls all three back | `test_a_crash_mid_delivery_leaves_no_half_state` |
| Duplicate prevention | execution key, action row `SUCCEEDED`, and notification `dedupe_key AUTO:<key>` per recipient | tests above |
| Independent action retry | one action exists; a retry never repeats a succeeded action; manual retry resets attempts to 0 and re-checks the subject still qualifies, else `SKIPPED` | retry tests |
| Terminal failure | `DEAD` after 3 attempts, visible in History; no separate dead-letter queue | tests |
| One rule failing does not block another | per-rule exception capture | two tests |
| History cleanup | 180 days, daily, per company, cascades | test |
| Existing scheduled jobs | Beat dict gains two entries; nothing removed or altered; task policy gains three entries | diff, CI |

## 2. Concurrency evidence (classified, not blended)

| Class | Evidence |
|---|---|
| Unit | `test_tasks.py` (5) |
| Database-level | in-process `asyncio.gather` tests on real Postgres through separate connections (exactly-once delivery by two simulated schedulers; one subject delivered by two callers; live versus expired lease) |
| Real multi-process workers | none |
| Real two-process Celery Beat | none |

## 3. Reliability gaps

| ID | Severity | Gap |
|---|---|---|
| R-01 | P1 | Never run with two real Beat processes and more than one worker against a shared Redis and database |
| R-02 | P1 | Template version bump re-keys the day and can resend (F-03) |
| R-03 | P1 | Invalid or unknown stored rules are silent (F-04) |
| R-04 | P2 | Lease 1200 s versus hard task limit 1800 s: a slow sweep can be retaken while running (safe, duplicated work); the next tick after a lost task is the only recovery because `run_company` is not `acks_late` (F-12) |
| R-05 | P2 | A sweep that fails three times in a day (including `too_many_subjects`, which is retried every tick until DEAD) is lost for that day; the next day starts fresh. Nothing alerts |
| R-06 | P2 | Pending approval does N+1 lookups for up to 2000 rows per sweep; no load figure exists (the original audit also said none was run) |
| R-07 | P2 | A manual retry can run while the same sweep's next tick is processing the subject; the per-subject lock makes one of them `busy`, so the outcome is correct but a retry may report `busy` |
| R-08 | P3 | Retention skips suspended companies |

## 4. Monitoring, alerting and runbooks

| Control | State |
|---|---|
| Prometheus counters | `hrms_automation_executions_total{template,outcome}` and `hrms_automation_sweeps_total{template,status}` are defined and incremented; whether they are scraped, graphed or alerted on is **not established** (no dashboard or alert rule found in the repository) |
| Logs | structured warnings and errors for skipped timezone, invalid params, sweep and delivery errors, lease lost, too many subjects |
| Beat liveness | the existing `health.scheduler_heartbeat` and `ops.job_health` prove Beat and a worker are alive; **nothing specific to `automation.run_due`** |
| In-product visibility | "Needs attention" banner and History for administrators (`full`) and the banner for company-wide HR (`status`) |
| Alerting | **none** for FAILED or DEAD sweeps, a stale `run_due`, or retention failures (F-05) |
| Operator documentation | `RELEASE_CHECKLIST.md` only; no short operator note on the 15-minute tick, company time zone and how to read History |

## 5. Backup, deployment and rollback

| Topic | State |
|---|---|
| Backup and recovery | the migration is additive but the PR carries three revisions; the checklist says to back up before the production upgrade. No automation-specific restore procedure; history is disposable by design (180 days) but rule configuration is not |
| Deployment dependencies | migrations first; then API, worker **and Beat** restarted so the new schedule is registered; web release for `/app/automation`; mobile release independent; push stays disabled unless approved |
| Rollback ladder | disable a rule (preferred); remove the Beat entry and redeploy (no global kill switch by decision); previous image (safe, tables unused by older code); `alembic downgrade 20261125090000` (drops tables and both permissions with all grants; irreversible loss of rule configuration and history) |
| Rehearsal | none in staging; the downgrade was run on scratch databases only |
| User acceptance | none |

## 6. Operational readiness verdict

Not ready for production. The engine's safety properties are strong at database level, but nothing has run under real processes, nothing alerts on failure, there is no operator note, and no rollback or recovery step has been rehearsed outside a scratch database.


============================================================
=== END: docs/audits/automation-centre/RELIABILITY_AND_OPERATIONS_AUDIT.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/IDEMPOTENCY_AND_VERSIONING.md ===
============================================================

# Idempotency and template versioning (F-03) and invalid-rule visibility (F-04)

Phase 1.1, local implementation. Everything below was read from the code after the change and exercised by the tests named; nothing was run against staging or production.

## 1. The problem (verified before changing anything)

`engine._key` built every idempotency key as `rule_id : template.version : kind : ident : period`, for the day's sweep and for each subject, and the notification's dedupe key was `AUTO:<key>`. A template version bump therefore changed every key for the same rule, company and business date. The finished sweep and finished subjects were no longer found, a new sweep could be claimed and every subject re-delivered, and `notify`'s own dedupe key (which embeds the same key) would not stop it. The stored `automation_rule.template_version` was written but never compared. Unknown templates and invalid stored parameters were counted and logged only; a stored configuration that was not a JSON object (for example `[]`) raised inside `run_company` and would have stopped every rule of that company for the tick.

## 2. Options compared

| Criterion | Option 1: stable identity (version out of the key, kept as metadata) | Option 2: disable and audit on version mismatch | Chosen: both, in this order |
|---|---|---|---|
| Duplicate notification risk | A version bump cannot re-key work: none from the key. An incompatible bump would still run new semantics unreviewed | None while disabled. After re-enable on the same day the key still contains the old version if left in, so a same-day re-enable would resend | None: keys never change with the version, and an incompatible version does not run until reviewed |
| Historical execution records | Interpretable if the version is stored on the row | Old rows keep their keys and meaning | Version recorded in `trace.template_version` when the row is created, never rewritten |
| Existing rules | Keep running across bumps, even when parameters changed meaning | Stop on any bump until an administrator acts | Stop on a bump until an administrator acts; settings are re-validated on re-enable |
| Retry behaviour | Unchanged and safe: same keys | Retry refused while the rule is off | Retry and the next tick find the same executions; a failed subject is retried once the rule is on again |
| Compatibility | Needs no migration if nothing is stored yet | Needs an audited, system-actor write path | Needs the system audit write and no schema change |
| Rollback | Rolling the code back to the previous version makes the rule outdated the other way and it is switched off again, not silently run | Same | Same: a rollback is also a version change and is gated the same way |
| Future upgrades | A bump is cheap but unsafe to leave ungated | A bump needs an administrator action for every rule | A bump is deliberate: bump only when stored parameters or subject meaning change; message wording changes do not need one |

Option 1 alone is unsafe (an incompatible template would run unreviewed). Option 2 alone is unsafe (a same-day re-enable resends because the keys change). The combination removes both risks, so it was implemented.

## 3. Implementation

- `engine._key(rule_id, kind, ident, period)`: no version. `sweep_key(rule_id, business_date)` and `subject_key(rule_id, subject)` lost their `template` argument.
- Version metadata: `trace.template_version` is written when an execution row is first created (`ON CONFLICT DO NOTHING`, so the first version wins) and on the sweep's final trace.
- `engine._check_rule`: in order, template exists (`unknown_template`); the rule's stored `template_version` equals the template's (`unsupported_template_version`); the stored configuration is a JSON object (`invalid_configuration`); it validates (`invalid_params`). `RuleSnapshot.params` is `None` for a non-object, so a malformed value no longer crashes the company's tick.
- `engine._switch_off_outdated_rule`: for `unsupported_template_version` only, one UPDATE (`enabled = false`, guarded by `AND enabled AND template_version = :stored`) and, only for the tick that flipped it, an audit row `AUTOMATION_RULE_DISABLED_TEMPLATE_VERSION` with no actor (the system), `before {enabled, template_version}` and `after {enabled false, template_version, supported_template_version}`.
- Turning the rule on is the administrator action: `set_enabled` already validated the stored parameters against the current template and re-stamped `template_version`; its audit row now records the version before and after.
- `RuleRead.outdated` tells the screen a rule was saved under another version, whether or not it is currently on.

## 4. Invalid-rule visibility (F-04)

`_record_marker` writes one `SKIPPED` execution on the rule's history (`subject_type RULE`, `skip_reason` = the reason) per rule, reason and day, with key kind `SKIP-<reason>`, so it can never be, or block, a real sweep. The reasons are the four above plus `no_valid_company_timezone`. Each new marker increments `hrms_automation_rule_skips_total{reason}` and writes one warning log line; repeated ticks on the same day write nothing. Nothing is sent.

Dates: for the four rule-specific reasons the company's time zone is valid, so the marker carries the company-local business date. Only the time-zone marker is dated with the UTC day it was noticed, and only that one is flagged `date_is_utc_detection`; the UTC date is never used as a business date.

Needs attention (`GET /stats`): a rule is listed when its latest check failed, partly finished or died; when its latest check is a marker newer than the rule's last change (a correction clears it at once); or when it is outdated, enabled or not. Branch-limited HR (`visibility none`) still receive an empty list and no run status; company-wide HR (`status`) receive the list; company administrators receive everything. The query is scoped by `company_id` and runs under row-level security, so another company's rules never appear.

Correcting a rule needs no special step: once the stored configuration validates, the next due tick runs it normally for the same business date (the marker's key can never collide with the sweep's key).

## 5. Tests (all executed locally on a disposable database as the runtime role `hrms_app`)

`tests/integration/modules/automation/test_versioning_and_invalid_rules.py` (17 cases):

| Requirement | Test |
|---|---|
| A version change must not resend a completed notification for the same business date | `test_a_version_change_does_not_resend_what_was_already_sent` (keys before are a subset of keys after; one extra row, the marker) |
| An incompatible version must not execute silently; it is audited, once, and visible | `test_a_rule_under_another_version_is_switched_off_audited_and_visible` (three ticks, one marker, one audit row with no actor) |
| A historical execution stays interpretable | `test_a_historical_execution_stays_interpretable_after_the_template_updates` (version 1 on the first day's rows, version 2 on the next day's, earlier rows untouched) |
| A failed execution keeps safe retry across a version change | `test_a_failed_subject_keeps_its_safe_retry_across_a_version_change` (only the failed person is attempted again, once) |
| Retrying a finished action does not deliver again | `test_retrying_a_finished_action_after_a_version_change_sends_nothing` |
| Concurrent execution still delivers exactly once | `test_concurrent_ticks_after_a_version_change_still_send_exactly_once` (six simultaneous ticks, one sweep) |
| `outdated`, Needs attention and the enable path through the API, audit before and after | `test_the_outdated_flag_and_the_enable_path_through_the_api` |
| Unknown template, invalid parameters (two shapes), malformed configuration (four JSON shapes) each recorded once per day, nothing sent, counted, dated with the company business date | `test_a_rule_that_cannot_run_is_visible_once_a_day_and_sends_nothing` (7 parametrised cases) |
| Correcting the configuration restores normal execution and the marker stops being the latest check | `test_a_corrected_rule_runs_normally_and_the_marker_stops_being_the_latest` |
| An invalid rule never stops a valid one in the same company | `test_one_invalid_rule_never_stops_a_valid_one_in_the_same_company` |
| Tenant isolation and role tiers of Needs attention | `test_needs_attention_is_visible_to_the_right_people_and_only_in_the_right_company` |
| Invalid timezone (unchanged behaviour, counters renamed) | existing five timezone engine tests |

Web (vitest): the four marker reasons are explained in words, a stale marker does not raise "Needs attention", an outdated rule shows "Needs review".

Limits of this evidence: the concurrency test runs several coroutines in one process against real Postgres (database-level), not several processes. No negative control (deliberately restoring the version-in-key behaviour) was run for these tests; the key-stability assertion would fail for any design that changes keys with the version, but that is argued, not demonstrated.

## 6. Compatibility and rollout note

Key format changed. No environment holds Automation rows (the feature is unmerged and no rule is enabled anywhere), so no migration was written. If rows existed in some environment, their old keys would no longer match: the day's work would be treated as new once. Check that before applying this build to any environment where a rule has already run.


============================================================
=== END: docs/audits/automation-centre/IDEMPOTENCY_AND_VERSIONING.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/SCALE_AND_BATCHING_DESIGN.md ===
============================================================

# Scale and batching design (Phase 1.2, Gate 1)

Status: **implemented locally, not yet reviewed by a person, not run in staging.** This describes what the code does, not a plan. The approved design (Option A, revised: keyset-paged discovery, stateless rescan, no cursor, no migration) is what was built.

## The problem it replaces

A sweep loaded every subject into memory and, above `MAX_SUBJECTS_PER_SWEEP` (2000), failed the whole rule, sent nothing, retried every tick and went `DEAD` after three attempts. Pending approval makes one subject per request per reviewer, so 300 requests with 7 reviewers (2,100 subjects) lost the rule for the day. `MISSING_PUNCH` could cross the cap in a company of about 2,500 employees on a bad day.

## What it does now

| Concern | Behaviour | Where |
|---|---|---|
| Discovery | A template returns a *page* of subjects in a stable keyset order. A template is `paged = True` or unpaged (one page). | `templates.py` (`SubjectPage`, `find_subject_page`), `catalogue.py` |
| Resuming | **No stored cursor.** Each claim scans from the first page, skips finished subjects with one batched lookup per page, and delivers the rest. | `engine._run_rule`, `engine._finished_keys` |
| Per-run limits | Time budget (`TASK_BUDGET_SECONDS` 600) shared fairly across a company's rules; no new page within `PAGE_MARGIN_SECONDS` (60) of the end; optional `MAX_SUBJECTS_PER_RUN` (off). | `engine.run_company`, `_run_rule` |
| Memory | At most `PAGE_SIZE` (500) source rows and their subjects at a time. | `templates.PAGE_SIZE` |
| Whole-sweep limit | **None** for any of the four templates (all are paged). `SINGLE_PAGE_LIMIT` (10,000) still guards a future *unpaged* template: above it the sweep ends `DEAD` with `discovery_limit`, never truncated silently. | `engine._run_rule` |
| Unfinished sweep | Stored as `PENDING` with `trace.phase = "continuing"` (and `trace.stopped` = `budget`, `cap` or `date`). Nothing reads `PENDING` as a problem. The next tick claims it again. | `engine._finish_sweep` |
| Success | `SUCCEEDED` only after the last page and with no failed or busy subject. | `engine._run_rule` |
| Attempts | `attempt` = consecutive claims that made no progress. A claim is productive when more subjects are finished than when the previous claim began (`trace.done_at_last_claim`), read from committed rows, so a worker that dies after delivering some people is not penalised. Three unproductive claims: `DEAD`. A row with no recorded baseline keeps the old "every claim counts" behaviour. | `engine._claim_sweep` |
| Day boundary | The run stops between pages if the company's date changes. The next day's first tick marks yesterday's unfinished sweep `PARTIAL` / `expired_unfinished` (visible, unhealthy). | `engine._expire_unfinished` |
| No budget left | A rule is not claimed at all (no attempt spent) when the run has no time left. | `engine._run_rule` |

## Paged templates

| Template | Order and cursor | Notes |
|---|---|---|
| `PENDING_APPROVAL` | per request kind, `(waiting since, id)`; cursor `kind|timestamp|id` | `limit` counts requests; each becomes one subject per reviewer. Reviewers are resolved per page with the existing batched helper. |
| `MISSING_PUNCH` | employees by `employee_id`, then managers by manager id (summed in SQL); cursor `E:<id>` / `M:<id>` | A team's days are summed in SQL, so a page never needs a whole team. **Correction:** an earlier version of this note said two overlapping assignments would now count for both managers. That cannot happen: `employee_assignment_no_overlap` (an `EXCLUDE USING gist` on employee and date range, with no `WHERE`) allows at most one assignment per employee on any date, so the old "last row wins" and the new `DISTINCT` aggregation agree. |
| `PROBATION_ENDING` | `(probation end date, employee id)`; cursor `date|id` | Recipient and openability resolution runs per page. |
| `ABSENCE_PATTERN` | managers by employee id; cursor is the last manager's id | Paged in the Gate 1 remediation. A page is a set of managers with a login and their whole teams (a team is never split, so a manager gets one complete note); the alerts are computed for that team only through `SummaryFilters.visible_employee_ids`. A page stops adding managers at `ABSENCE_TEAM_CAP` (2000 people, provisional); one manager is always taken. |

## Guarantees and how they hold

* **No silent truncation.** Paged templates have no ceiling; the unpaged one fails visibly (`DEAD`, `discovery_limit`, log `automation.discovery_limit`).
* **Idempotency is unchanged.** Same keys (`rule:type:id:period`), same per-subject transaction (notification, action row and status together), same `notify` dedupe key. Continuation, retry and crash recovery all go through that one path.
* **Concurrency.** The sweep lease and renewal are unchanged; the claim is one atomic `UPDATE`. Two workers on one sweep cannot both hold it; if one loses the lease it stops, and per-subject `SKIP LOCKED` covers the overlap.
* **Live data.** Eligibility is evaluated live, page by page. A subject that appears behind the scan is picked up on the next claim while the sweep is unfinished; once a sweep is `SUCCEEDED` for the date, later qualifiers wait for the next day (product Decision D, unchanged). A subject that stops qualifying before its page is reached is never told.
* **No migration.** `PENDING` is an allowed status, the lease check only constrains `RUNNING`, `failure_code` and `trace` are free-form within the 2048-byte limit (the run's figures are a few hundred bytes).

## What is *not* done

* Provisional values (page 500, budget 600 s, margin 60 s, single-pass limit 10,000) are **unvalidated**; they are constants in the code, not yet environment settings.
* Rescanning cost grows with already-finished subjects; whether a resume hint is needed is a benchmark question.
* Push: one Celery task per notification on the shared `default` queue is unchanged. `MAX_SUBJECTS_PER_RUN` exists to pace it but is off.
* The pending-approval and attendance queries have not been `EXPLAIN`ed at realistic volume; any index would be a separate, approved migration in another module.
* Undelivered subjects have no rows of their own; remaining work is recorded as a continuing sweep and a count of what is finished, not as per-subject pending rows.
* Nothing here has run on a real Celery worker or two Beat processes.

## Gate 1 remediation (what changed after the review)

| Finding | Change |
|---|---|
| A manual retry could close an expired, unfinished sweep | `_close_sweep_if_clear` closes only a sweep with no `failure_code` and `trace.complete` not false. A run writes `trace.complete` (and `trace.discovered` when complete). `SUCCEEDED` is written only by a run that read the last page, or by that guarded close. |
| `ABSENCE_PATTERN` | Paged by manager (above). The quadratic loop in `attendance/patterns.py` (every alert scanned every flagged person's days) is now a lookup by person: measured **old** 0.86 / 3.4 / 12.9 / 50.4 s versus **fixed** 0.09 / 0.20 / 0.26 / 0.38 s for 1,000 / 2,000 / 4,000 / 8,000 flagged people (same machine, same data, statistics analysed, warm-up run first). Alert output is unchanged: the attendance endpoint and digest tests pass, and a randomised check against an independent reference passes. |
| Real-template paging untested | `test_template_paging.py` (13) walks the real templates at small page sizes; three mutations (drop the id tie-break, skip a phase, skip a kind) are each caught. |
| Dry-run and retry unbounded | A preview reads at most `DRY_RUN_MAX_PAGES` (20) or `DRY_RUN_MAX_SECONDS` (8 s), and every statement is cut off after `SCAN_STATEMENT_TIMEOUT_MS` (5 s); if it stops early the API says `total_exact: false` and the screen says "at least". A manual retry looks the person up first (200 pages / 30 s) and, if it cannot finish, refuses with `NOT_RETRYABLE_LOOKUP_INCOMPLETE` and changes nothing (a `DEAD` subject is not resurrected, and "ran out of room" is never reported as "no longer applicable"). All values provisional. |
| Expiry edges | Expiry runs even when no rule is enabled. Switching a rule off closes its continuing sweep as `PARTIAL / rule_disabled`; switching it back on the same day lets it carry on. The budget and the date are checked only before a real, undelivered subject; tails of finished subjects and an empty last page are read to their end (scan grace 60 s), so a sweep with nothing left ends `SUCCEEDED`, not "continuing". A rule whose sweep expired unfinished stays under Needs attention for 24 hours. |
| History reported the last run | `GET /automation/executions` adds `totals` to a daily check, counted from the per-person rows (succeeded, skipped, dead, failed, pending, finished). The screen says "N found: ..." for a complete check, "In progress: X done so far (this run: Y)" for a continuing one, and never shows a remaining count it cannot know. "People notified" is per subject (one subject can notify several people); a notification count is not tracked. |

**Still not done:** nothing here has run on a real Celery worker or two Beat processes; the provisional values are unvalidated; a partial index on `leave_application` is recommended by the plan evidence but is a migration and is **not** made (see `QUERY_PLAN_EVIDENCE.md`); the alerts for expired and continuing-stalled sweeps belong to Gate 2.

### Second remediation pass (this review round)

| Item | What changed and why | Evidence |
|---|---|---|
| Suspended or closed companies | The scheduler only runs active companies, so their unfinished sweep would read "in progress" until reactivation. The daily `automation.run_retention` now fans out to **every** company (`_list_all_company_ids`; the `company` table is not tenant-scoped) and each runs `housekeep_company`: expire stale sweeps, then purge history. Side effect, intended: suspended companies' history now ages out too. A company with no usable time zone is left alone (no date is guessed). | 5 integration tests + 1 unit test; mutation (housekeeping not expiring) caught |
| Very large teams | `ABSENCE_PATTERN` reads the pattern service in chunks of `ABSENCE_ALERT_CHUNK` (5,000, provisional) people, merged and re-ordered with the service's own `alert_sort_key`. One unchunked call for a team above about 32,767 people would exceed asyncpg's query-parameter limit (asyncpg's documented maximum; an unchunked control run was **not** executed). | spy test: no call sees more than a chunk, every person read once, lines in the same order as one company-wide call; mutation caught; **40,000 reports under one manager completed in one page, one complete note, 62 s** (local, 8 bounded calls) |
| `patterns.py` kept narrow | The per-alert date logic became a pure function `matching_dates` and the order a function `alert_sort_key`; the service's behaviour is unchanged. The original loop is kept verbatim in a unit test as the oracle. | 28 unit tests (25 random histories, every kind and weekday) equal the original scan, same order; attendance API and digest suites pass |
| History: "found" versus today's rows | Weekly reminders found again the next day are already done and have no rows of their own. A finished scan reports the difference as "N already done earlier"; a continuing one reports no remaining count. People waiting for a retry are shown as "waiting". | web tests; a real-template test (Monday then Tuesday) |

**Not attempted:** 10 million rows (needs several GB; the machine's root disk has about 6 GB free). **Not done:** the partial index migration, anything on a real worker or two Beat processes, any device or real push.


============================================================
=== END: docs/audits/automation-centre/SCALE_AND_BATCHING_DESIGN.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/MONITORING_AND_ALERTING.md ===
============================================================

# Monitoring and alerting (F-05)

Phase 1.1, local implementation. The repository already had a monitoring architecture (Prometheus rules with promtool tests, generated Grafana dashboards, a host monitor script fed by `job_health` and structured logs, catalogues and a runbook under `docs/operations/`), so this work extends it and adds nothing parallel. "Executed" means a command was run in this session; **no alert has fired or been delivered anywhere, and no Prometheus, Grafana or Alertmanager is running in any environment I could see.**

## 1. What existed and what was missing

Existing and reused: `health.scheduler_heartbeat` (Beat, broker and a worker are alive), the generic Celery series (`hrms_celery_task_last_success_timestamp_seconds`, `hrms_celery_task_failures_total`, duration, queue wait), `infra/monitoring/prometheus/alerts.yml` with `alerts.test.yml`, `hrms_monitor.sh` and `python -m hrms.ops.job_health`, and a static test (`test_observability_config.py`) that every alert references an exported series, has a catalogue entry and a runbook anchor, and never groups by an identifying label.

Missing (audit F-05): the two automation counters were defined in `engine.py` and not registered with the observability module; no alert, dashboard panel, log signal or heartbeat mentioned Automation at all; nothing distinguished "Celery is alive" from "automation ran".

## 2. What was added

### Metrics (all in `core/observability/metrics.py`, registered in `ALL_METRICS`)

| Series | Labels | Meaning |
|---|---|---|
| `hrms_automation_sweeps_total` | `template`, `status` | final status of each rule sweep: SUCCEEDED, PARTIAL, FAILED, and DEAD (counted once, on the transition, when attempts run out) |
| `hrms_automation_executions_total` | `template`, `outcome` | per-person outcomes (succeeded, skipped, failed, dead, done, busy) |
| `hrms_automation_rule_skips_total` | `reason` | rules that could not run, once per rule, reason and day |
| `hrms_automation_sweep_duration_seconds` | `template` | claim to final status; buckets reach the 1200 s lease |
| `hrms_automation_tick_age_seconds`, `hrms_automation_completion_age_seconds`, `hrms_automation_last_tick_companies_queued` | none | gauges derived at scrape time from the heartbeat checks (absent, not 0, until the stage has run once) |

`template`, `status` and `reason` were added to `ALLOWED_LABELS` deliberately: each is a closed, code-defined set (registered template codes, four statuses, the reasons in `engine.MARKER_REASONS`). No company, employee, user or notification identifier is, or can be, a label.

### Heartbeat, one key per stage

| Stage | Written by | Key (application Redis, TTL 1 day) | Check in `job_health` |
|---|---|---|---|
| Scheduler process alive | `health.scheduler_heartbeat` (existing) | `hrms:health:scheduler_heartbeat` | `scheduler_heartbeat` |
| Scheduler tick executed, and what it queued | `automation.run_due`, after queueing | `hrms:automation:tick` = `<iso time>\|<companies queued>` | `automation_tick` (age) and `automation_dispatched` (0 queued fails) |
| Task completed | `automation.run_company`, after a run that did not raise | `hrms:automation:completion` = `<iso time>` | `automation_completion` (age) |

Default threshold `HRMS_AUTOMATION_MAX_AGE_SECONDS=1800` (two missed ticks). A key that was never written, or holds an unreadable value, reads as failing (never as fresh); expect that for up to one tick after the first deploy. A Redis failure while writing a heartbeat is logged (`automation.heartbeat_failed`) and never fails the task. A green `scheduler_heartbeat` with a stale `automation_tick` is the case this exists for: Beat is alive but not scheduling automation.

### Log events (host monitor and on-call)

`automation.sweep_unhealthy` (status FAILED, PARTIAL or DEAD; fields `company_id`, `rule_id`, `template`, `status`, `failure`, `subjects`, `failed`, `busy`: ids, a code and counts only), `automation.rule_skipped` (company, rule, reason), plus the existing `automation.sweep_error`, `automation.rule_failed`, `automation.too_many_subjects`, `automation.delivery_error`, `automation.sweep_lease_lost`. `hrms_monitor.sh` gained two checks: `automation_sweep_failures` (FAILED or DEAD, high) and `automation_rules_skipped` (medium); PARTIAL does not page because it is retried on the next tick.

### Alert rules (`alerts.yml`, group `hrms-automation`, 13 rules, 49 in the file)

| Alert | Severity | Fires when | Window and `for` |
|---|---|---|---|
| `AutomationTickStale` | high | tick heartbeat older than 1800 s | 5 m |
| `AutomationTickMissing` | high | the tick heartbeat was never written while Redis is readable | 30 m |
| `AutomationCompletionStale` | high | no company run finished for over 1800 s | 5 m |
| `AutomationNothingQueued` | high | the last tick queued 0 companies | 30 m |
| `AutomationSweepDead` | high | any sweep died in the last hour (per template) | 0 m |
| `AutomationSweepsFailing` | high | 2 or more FAILED sweeps in an hour (per template) | 0 m |
| `AutomationTaskFailing` | high | an `automation.*` Celery task failed in 30 m (per task) | 0 m |
| `AutomationDeliveryFailing` | warning | 3 or more failed or dead people in an hour (per template) | 0 m |
| `AutomationRuleCannotRun` | warning | a rule skip was recorded in the last hour (per reason) | 0 m |
| `AutomationExcessiveSkips` | warning | 25 or more skipped people in 6 h (per template) | 0 m |
| `AutomationSweepSlow` | warning | sweep p95 over 900 s | 15 m |
| `AutomationRetentionStale` | warning | `run_retention` has not succeeded for 36 h | 30 m |
| `AutomationRetentionFailing` | warning | a purge task failed in the last day | 0 m |

Every threshold is provisional, as the repository's other alerts are (`docs/operations/OBSERVABILITY_ALERT_CATALOG.md` section 3).

### Dashboard

Seven panels were added to "HRMS - D. HRMS operations" (sweeps by status, people outcomes, rules that could not run, sweep duration p95, heartbeat ages, companies queued by the last tick, automation task failures) through `generate_dashboards.py`; the generated JSON was regenerated and only that file changed.

## 3. How the requirements are met, and what is not

| Requirement | Met by | Limit |
|---|---|---|
| Identify the affected automation and the failure category | `template` and `status`/`reason`/`task`/`outcome` labels in each alert | |
| Company-safe identifiers | the alert text names the log event; `automation.sweep_unhealthy` and `automation.rule_skipped` carry `company_id` and `rule_id` | a company id is deliberately **not** a metric label (cardinality and privacy), so an alert alone does not name the company |
| No employee data or notification content | labels are closed code sets; the log events carry ids and counts only; asserted by tests | |
| No alert storm | `increase()` windows, `for:` delays, a marker once per rule, reason and day, a DEAD counted once, PARTIAL not paging, grouping by template, reason or task only | tuned from reasoning, not from a production baseline |
| Recovery | automatic: a Prometheus alert resolves when its expression is false; the host monitor is stateless | `increase()` alerts take their window (up to an hour) to resolve |
| Acknowledgement | not implemented here: it needs an Alertmanager silence, and the repository leaves routing and Alertmanager as an open decision (`OBSERVABILITY_ALERT_CATALOG.md` section 1) | **no alert is delivered to anyone until that decision is made** |
| A counter is not an alert | each counter above is referenced by a rule that has a promtool test | |

## 4. Tests (all executed locally)

| What | Evidence |
|---|---|
| Alert rules are valid | `promtool check rules`: 49 rules, SUCCESS |
| Alert behaviour | `promtool test rules alerts.test.yml`: SUCCESS, including 15 new cases (stale and fresh tick, never-written tick, nothing queued, completion stale, dead sweep with exact labels and annotations, one failed sweep quiet and two alerting, rule that cannot run, slow and quick sweeps, task failure by name, retention stale and recent, purge failing, excessive skips, repeated delivery failures). A deliberately wrong series made the run FAIL |
| Failed sweep increments FAILED, is timed and logged with only company-safe fields | `test_a_failed_sweep_moves_the_failed_counter_logs_it_and_times_it` |
| Dead sweep counted once and never again | `test_a_dead_sweep_is_counted_once_when_it_dies_and_never_again` |
| Healthy run counts SUCCEEDED and logs no alert | `test_a_healthy_run_counts_success_and_logs_no_alert` |
| Failed deliveries by outcome; PARTIAL | `test_failed_deliveries_are_counted_by_outcome` |
| Rule skip counted once a day | `test_a_rule_that_cannot_run_is_counted_once_a_day_by_reason` |
| Metrics leak nothing | `test_automation_metrics_carry_no_company_person_or_message_data` (label names, and the live exposition contains no UUID, no `@`, no company or user id) |
| Stale scheduler is detectable, each stage fails on its own, recovery clears it, unreadable stamps fail | `tests/unit/modules/automation/test_monitoring.py` (job_health against an in-memory Redis) |
| The heartbeat functions and the tasks' use of them; a Redis outage never fails a task; a run that raised records no completion | same file |
| Retention failure is detectable | the purge task raises (not swallowed) so Celery's failure counter moves; `AutomationRetentionFailing` has a promtool case. The end-to-end Celery signal path is existing code |
| Host monitor signals | `tests/unit/ops/test_host_monitor.py` (three new signals, and PARTIAL not alerting) |
| Static consistency | `test_observability_config.py` (every alert references exported series, has a catalogue row and a runbook anchor, no identifying label) |
| Against a real Redis | a local Redis 7 container: before any tick the stages fail, then `run_due` only (tick, dispatched count 3), then a company run (completion), then a tick that queued 0 fails `automation_dispatched`; TTL 86 400 s |

## 5. Not verified

No Prometheus scrape of the new series, no Grafana rendering, no alert delivery, no real Beat or Celery worker writing the heartbeat, and the three heartbeat stages have never run in any shared environment. Staging must show the new gauges on `/metrics` and the heartbeat keys changing every 15 minutes.


---

**Update (Gate 2).** Rule-level metrics, the stalled-continuation signal, eleven further alerts, an Alertmanager configuration with a local test stub, and the extended dashboard are described in `RULE_LEVEL_MONITORING.md` and `docs/operations/ALERT_DELIVERY.md`. The statement above that Alertmanager is an open decision still stands for the *real destination*.


============================================================
=== END: docs/audits/automation-centre/MONITORING_AND_ALERTING.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/RULE_LEVEL_MONITORING.md ===
============================================================

# Rule-level monitoring (Gate 2)

Status: **implemented locally, not deployed, not verified in staging.** This describes what the code
does. A "rule" in the Automation Centre is one template for one company, so in Prometheus a rule is
identified by its `template` label; the company and rule id are only in the worker log events named
below (they carry ids and counts, never a person). No metric label is ever a company, rule, person,
e-mail or notification id: a test reads the exposition after a run and fails if one appears.

## 1. What existed before (audit)

| Signal | State |
|---|---|
| `hrms_automation_sweeps_total{template,status}` | existed: final status of each daily check (SUCCEEDED, PARTIAL, FAILED, DEAD, CONTINUING). Expiry was hidden inside `PARTIAL`. |
| `hrms_automation_executions_total{template,outcome}` | existed: per-person outcomes. No failure reason. |
| `hrms_automation_rule_skips_total{reason}`, `..._sweep_duration_seconds{template}` | existed |
| `hrms_automation_tick_age_seconds`, `..._completion_age_seconds`, `..._last_tick_companies_queued` | existed (Redis heartbeat stages read by `job_health`) |
| Generic Celery series (`hrms_celery_task_*`) | existed; reused (run duration, last success, failures) |
| 13 automation alert rules, promtool-tested | existed |
| Operations dashboard with 7 automation panels | existed; extended, not replaced |
| Host monitor `hrms_monitor.sh` (log-based) | existed |
| Alertmanager | **absent**: the `alerting:` block was commented out |

**Missing (the gaps this gate closes):** a rule that raised inside its own run was only logged and
counted in a Python dict (the tick and heartbeat stayed green); sweep-level errors, notification
creation failures, retries, closed-unfinished checks and run events had no metric; a stalled
continuing check could not be seen; a scheduler fault could not be told from a worker fault; and no
alert had any route to anyone.

## 2. New metrics (all in `core/observability/metrics.py`, registered in `ALL_METRICS`)

| Series | Labels | Meaning | Incremented by |
|---|---|---|---|
| `hrms_automation_rule_errors_total` | `template`, `category` | An exception escaped one rule's run inside a company's tick (log `automation.rule_failed`). Other rules carry on, so the tick and heartbeat stay healthy: this series is how it is seen. `template` is `unknown` for a stored code this build does not register. | `engine.run_company` |
| `hrms_automation_sweep_errors_total` | `template`, `category` | An exception ended a daily check early (reading who to tell, renewing the lease, the loop; log `automation.sweep_error`), or `category="discovery_limit"` for a non-paged template over its single-pass limit. | `engine._run_rule` |
| `hrms_automation_delivery_failures_total` | `template`, `reason` | One person's notification could not be created: `delivery_incomplete` (not stored) or `delivery_error` (exception). Each is retried. | `engine._deliver_once`, `deliver_subject` |
| `hrms_automation_retries_total` | `template`, `kind` | `sweep_reclaim` (a check claimed again after a failed, partial or abandoned run), `person_attempt` (a person tried again), `manual` (an administrator's retry). **Continuing a large check is not a retry.** | `engine._claim_sweep`, `_deliver_once`, `retry_execution` |
| `hrms_automation_sweeps_unfinished_total` | `template`, `reason` | A check closed before everyone was told: `expired_unfinished` (the business day ended first) or `rule_disabled`. Once per check. | `engine._expire_unfinished`, `close_continuing_sweeps` |
| `hrms_automation_run_events_total` | `template`, `event` | `lease_lost` (another worker took the check over) and `deferred_no_budget` (the run had no time left for the rule). | `engine._run_rule` |
| `hrms_automation_continuing_sweeps` | `template` | Gauge at scrape time: checks currently continuing over several ticks. Absent when none. | `ops/job_health` via Redis markers |
| `hrms_automation_continuing_oldest_seconds` | `template` | Gauge: seconds since the oldest continuing check first continued. | same |
| `hrms_automation_continuing_idle_seconds` | `template` | Gauge: the longest since any continuing check of the template last moved. A healthy one moves every tick (15 minutes). | same |

`kind` was added to `ALLOWED_LABELS` deliberately (a closed set); `template`, `category`, `reason`,
`event` already were. Reused, not duplicated: `hrms_automation_sweeps_total` (including `DEAD` and
`CONTINUING`), `hrms_automation_executions_total` (failed/dead outcomes), `hrms_automation_sweep_duration_seconds`,
`hrms_celery_task_duration_seconds`, `hrms_celery_task_last_success_timestamp_seconds`, and the three heartbeat gauges.

### Continuing-sweep markers

A large check is worked through over several ticks (stored `PENDING`, "continuing"). The database
cannot answer "which checks are continuing across companies, and when did one last move?" without a
bypass role, so each run that ends with a check still continuing refreshes one small marker in the
application Redis (`hrms:automation:continuing:<rule id>` = template, first and last time); it is
removed when the check finishes, expires or its rule is switched off, and lapses by itself after two
days. `job_health` reads them (read-only `SCAN` and `GET`). **Limitation:** if Redis is lost the
markers are lost and stalled-continuation detection is blind until the next continuing run; it fails
open and never raises, and the database remains the record.

## 3. Failure modes and the signal for each

| Situation | Signal | Alert |
|---|---|---|
| Scheduler (Beat/broker) stopped | `hrms_automation_tick_age_seconds`, generic scheduler heartbeat | `AutomationTickStale`, `AutomationTickMissing`, `HrmsSchedulerHeartbeatStale` |
| Workers not finishing company runs while the scheduler ticks | completion age stale, tick fresh | `AutomationWorkersNotCompleting` (and `AutomationCompletionStale`) |
| One rule raising inside a run (rest of the company fine) | `rule_errors_total` | `AutomationRuleErrors` |
| A daily check FAILED / DEAD | `sweeps_total{status}`, `sweep_errors_total` | `AutomationSweepsFailing`, `AutomationSweepDead` |
| Notifications failing for people | `delivery_failures_total`, `executions_total{outcome}` | `AutomationDeliveryFailing` |
| Check ran out of day | `sweeps_unfinished_total{reason="expired_unfinished"}` | `AutomationSweepExpiredUnfinished` |
| Continuation stalled (nobody carries it forward) | `continuing_idle_seconds` | `AutomationContinuationStalled` |
| Continuation very slow but moving | `continuing_oldest_seconds` | `AutomationContinuationLong` (warning) |
| Excessive retries | `retries_total{kind}` | `AutomationExcessiveRetries` |
| Runs too long / workers stalling / one rule starving others | run duration, `run_events_total` | `AutomationRunTooLong`, `AutomationLeaseLost`, `AutomationRunsDeferred` |
| **Healthy continuation** | `continuing_sweeps`, `sweeps_total{status="CONTINUING"}` | **none**; verified by a promtool test that evaluates a steadily continuing check against every automation alert |
| Alerts cannot be delivered | `alertmanager_notification_requests_failed_total`, `up{job="alertmanager"}` | `AlertDeliveryFailing`, `AlertmanagerDown` |

## 4. Verification (all executed locally)

* Unit: markers, per-template aggregation, thresholds, healthy-continuation-never-fails, Redis errors swallowed, gauges in the exposition and no identifiers (`test_rule_observability.py`, 12 tests).
* Integration against the real engine, scratch database and a throwaway Redis (`test_rule_observability.py`, 16 tests): success counts, one rule raising while another succeeds, an unknown stored code never a label, discovery errors by category, the single-pass limit as its own category, creation failures by reason, retries (continuation is not one; person and sweep retries; manual), expired and rule-disabled counted once, lease lost and deferred, markers appearing, moving and going, and `job_health` telling healthy from stalled. Mutations (rule errors not counted; continuation counted as a retry; marker never cleared) are each caught.
* Alert rules: 15 new promtool cases (13 for the automation alerts and 2 for alert delivery; the file now has 38, 23 before), including the healthy continuation firing nothing and the scheduler-versus-worker distinction; two controls (a loosened threshold, a removed condition) make them fail.
* Alert path: `local_e2e.py`, real Prometheus and Alertmanager on loopback, 10 scenarios passed (see `docs/operations/ALERT_DELIVERY.md`).

## 5. Limitations

* Thresholds are provisional and unmeasured on real data (stalled 1 h, long 6 h, retries 6 and 30 per hour, lease lost 3, deferred 8, run p95 15 min).
* Per-template, not per-company: one company's healthy check cannot mask another's stalled one in the *idle* gauge (it is a maximum), but the counters aggregate companies; find the company in the log event.
* Nothing ran on a real worker, a real Beat, or against production-shaped traffic; the end-to-end alert test uses synthetic series and a stub receiver. Real operator receipt is unverified.
* The continuing-sweep signal depends on the application Redis (above).

### Gaps found in the independent closure review

Recorded in `docs/operations/GATE_2_INDEPENDENT_CLOSURE_REVIEW.md` (findings F-1 to F-6): the completion heartbeat expires after 24 hours and its stale alerts have no `absent()` companion; one inhibition rule can mask another company's rule errors; a rule switched off for a template-version change, a suspended company, or a company with no usable time zone leaves a continuing-check marker that reads as "stalled"; one label uses the raw stored template code; a rule switched off and on again counts as a `sweep_reclaim`. None is fixed in this gate.



============================================================
=== END: docs/audits/automation-centre/RULE_LEVEL_MONITORING.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/OPERATOR_RUNBOOK.md ===
============================================================

# Automation Centre operator runbook

For the people who run the HRMS (on-call, support, a company administrator). It describes what the code does as built in Phase 1.1, not what was intended. Where something has never been run outside the test suite it says so. Commands are examples for the production compose layout used by the existing runbook (`docs/operations/OBSERVABILITY_RUNBOOK.md`); nothing here has been run against production.

## 1. How it works in one page

- Four fixed automations (Missing punch reminder, Repeated absence alert, Pending approval reminder, Probation ending reminder). Each only sends in-app notifications. None approves, rejects, confirms, reassigns or changes any record, and there is no e-mail action. A company turns each on, or leaves it off. Nothing runs for a company until an administrator turns a rule on.
- **The tick.** Celery Beat runs `automation.run_due` every 15 minutes (crontab `*/15`). It lists every ACTIVE or TRIAL company and queues one `automation.run_company` task each. A rule runs when the company's local time has passed the rule's "Run after" time and that rule has not yet been claimed for the company's business date, so a rule starts up to 15 minutes late and runs **once per rule per business date**. Rules in one company run independently; one failing does not stop another. Two copies of Beat, or a repeated tick, are harmless: the claim is a database row.
- **Company timezone.** "Run after" is a time of day in the company's timezone (Company settings), and the business date is the company-local date. If the timezone is blank or invalid the company's rules do not run, UTC is never substituted, and each enabled rule gets one visible "could not run" marker per day (below).
- **Per person.** A sweep finds the people a rule applies to (read only), then delivers one notification per person in its own transaction. A crash leaves no half-finished person. Success is recorded only when the notification really exists. A person already notified for the same period is never notified again, even on retry.
- **Retries.** A sweep or person that fails is retried on the next tick, three attempts in all, then it is DEAD for that day. A sweep that is running renews its lease every 30 seconds, so a live worker is never taken over however long it runs (the task's hard limit is 30 minutes); a worker that dies stops renewing, and its sweep is retaken at the first tick 20 minutes after its last renewal. A worker that finds it has lost its lease stops at once. The next day starts fresh.
- **History.** Executions older than 180 days are deleted daily at 03:45 (`automation.run_retention`).
- **Who sees what.** The company administrator sees everything. A company-wide HR administrator (no branch assignment) sees rule settings and each rule's last status only. A branch-limited HR administrator and a branch manager see rule settings only. Nobody below the administrator sees History, previews, counts or people, and the API refuses those directly with HTTP 403 `AUTOMATION_DETAILS_RESTRICTED`.

## 2. Reading the screen (`/app/automation`)

**Navigation.** The Automation link is shown only to people who hold `AUTOMATION.VIEW` (the API enforces access regardless).

**Needs attention / Needs review.** A card badge and a banner list rules that need a person:

| What you see | Cause | What to do |
|---|---|---|
| "Needs attention", last check Failed, Partly done or Gave up | a sweep failed, some people failed, or all attempts were used | open History, see section 4 |
| "Needs attention", "time zone is missing or not valid" | the company timezone is blank or invalid; the date shown is the UTC day it was noticed, labelled "(UTC)" | fix the timezone in Company settings; the rule runs normally at its next due tick |
| "Needs attention", "no longer exists in this version of the product" (`unknown_template`) | a rule exists for a template this build does not have, usually after a rollback or a retired template | an engineer decides: restore the build, or ask for the rule to be removed (a database action, section 9) |
| "Needs attention", "saved settings are no longer valid" (`invalid_params`) or "damaged" (`invalid_configuration`) | the stored settings fail validation | open the rule, correct, Save |
| "Needs review" and the rule is Off (`unsupported_template_version`) | the automation was updated after the rule was saved; the scheduler switched it off and audited it (`AUTOMATION_RULE_DISABLED_TEMPLATE_VERSION`) | review the settings, Save, Turn on; this re-validates and re-stamps the version |

A marker is written once per rule, reason and day, so it does not repeat every 15 minutes. After a correction the attention list clears as soon as the rule is saved or turned on; the rule then runs at its next due tick, for the same business date, without resending anything already sent.

**History tab** (administrator only). Filters: Automation, Outcome, "people" or "daily checks", and a From and To date (the company business date, inclusive). A "daily check" row is one rule for one day; people rows are one notification each. Statuses: Waiting (PENDING), Running, Done (SUCCEEDED), Partly done (PARTIAL: some people failed or were busy, retried next tick), Failed, Skipped, Gave up (DEAD). A Skipped person usually means no active login or no reporting manager (`no_recipient`); a Skipped daily check carries a reason (the table above). The Details column gives the reason in words.

## 3. FAILED and DEAD

- **A daily check FAILED** means discovery or delivery raised, (there is no longer a limit on how many people a check may match; see `SCALE_AND_BATCHING_DESIGN.md`). It is retried automatically; a try that delivered nobody new counts toward three, one that made progress does not. **DEAD** means three tries in a row made no progress; nothing more happens for that rule that day.
- **A daily check "In progress"** (stored as `PENDING`, `trace.phase = continuing`) is a large company being worked through over several 15-minute ticks. It is healthy; it carries on by itself and is never alerted on. It becomes `PARTIAL` with `expired_unfinished` only if the company's day ends first, and that is listed under needs attention. `DEAD` with `discovery_limit` means a fixed-size template (repeated absence) returned more than its single-pass limit; it is not retried.
- **A person FAILED** means the notification could not be created (`delivery_incomplete`) or an unexpected error occurred (`delivery_error`); it retries on later ticks until three attempts, then DEAD.
- Logs: `automation.sweep_unhealthy` (company, rule, template, status), `automation.sweep_error` (the cause), `automation.delivery_error`. They contain ids and counts, never people.

## 3a. Stopped checks (Gate 1 remediation)

- **`PARTIAL` with `expired_unfinished`:** the company's day ended before everyone was told. Those already told are not told again; the next day's check starts afresh (date-based reminders such as missing punch are sent again under the new day's identity, week-based ones continue). The rule stays under Needs attention for 24 hours. It cannot be retried as a whole; retrying one failed person still works and never closes it.
- **`PARTIAL` with `rule_disabled`:** the rule was switched off while its check was unfinished. Switching it back on the same day continues the check.
- **A suspended or closed company:** the scheduler does not run it, but the daily housekeeping (03:45) still marks its unfinished checks `expired_unfinished` once their day has passed (and ages out its old history). A company with no valid time zone is skipped.
- **A preview that says "at least N":** it stopped early to stay quick; the real check is not limited that way.
- **A retry refused with `NOT_RETRYABLE_LOOKUP_INCOMPLETE`:** the person could not be looked up in time; nothing was changed. Try again later.

## 4. Retrying safely

Only a company administrator (with `AUTOMATION.MANAGE`) can retry, from History (the button asks "Try this notification again?" first; nothing is sent until it is confirmed), only a **person** row that is Failed or Gave up, and only while the rule is on. Retry grants a fresh three attempts, re-checks that the person still qualifies (otherwise the row is closed as Skipped, "no longer applies"), and then delivers once: an action that already succeeded, or a notification that already exists, is never sent again. Daily checks cannot be retried by hand; they retry on their own. The API refuses a retry with 409 `NOT_RETRYABLE_*` and says why. Never edit execution rows to force a resend.

## 5. Disabling a rule

Turn off on the rule's card (immediate, no confirmation needed, nothing is lost), or `POST /v1/automation/rules/{code}/disable` with the rule's `If-Match` version. It stops at the next tick. History is kept. There is no global kill switch by decision. To stop all automation for every company, an engineer removes the `automation-run-due` Beat entry and redeploys (section 9).

## 6. A stalled scheduler

```bash
docker compose -f docker-compose.prod.yml exec -T worker python -m hrms.ops.job_health
```

Read these checks (all `ok: true` is healthy):

| Check | Meaning | If failing |
|---|---|---|
| `scheduler_heartbeat` | Beat, the broker and a worker are alive | the general worker or Beat problem in `OBSERVABILITY_RUNBOOK.md` section 7 |
| `automation_tick` | `automation.run_due` last ran this many seconds ago (limit 1800) | Beat is alive but is not scheduling automation: restart `beat` so it loads the new entry; check `docker compose ... logs beat` |
| `automation_dispatched` | companies the last tick queued; 0 fails | no ACTIVE or TRIAL company found, or listing failed |
| `automation_completion` | last time any company's run finished without raising (limit 1800) | workers are not consuming, the queue is backed up, or every run is raising |

Expect `automation_tick` and `automation_completion` to read as never written for up to 15 minutes after the first deploy of this version. Restarting `beat` and `worker` is safe at any time (all automation tasks are idempotent). Run exactly one `beat`. Do not purge the queues.

## 7. A worker failure

1. `docker compose -f docker-compose.prod.yml logs --since 30m worker | grep -E 'automation\.|celery_task_failed'`.
2. A crash mid-sweep: the sweep is retaken at the first tick 20 minutes after the worker's last lease renewal, and unfinished people are delivered once; finished people are not repeated. If the worker is killed three times for the same rule in one day, that day's check for the rule goes DEAD; it runs again tomorrow.
3. A very slow sweep (p95 over 15 minutes, alert `AutomationSweepSlow`) is not taken over while it is alive, because it renews its lease. Find the rule from the `template` label and the company from `automation.sweep_unhealthy` or the task duration, and escalate; the task's 30-minute hard limit still ends a sweep that long, and the next tick resumes it.
4. `automation.heartbeat_failed` means Redis refused a heartbeat write; the task itself is not affected, but the monitor will go red.

## 8. Metrics, alerts and what to do

Scraped through the private authenticated `/metrics` (Prometheus is an optional component in this repository; nobody is notified unless Alertmanager or `HRMS_ALERT_COMMAND` is configured, which is an open decision). Series: `hrms_automation_sweeps_total{template,status}`, `hrms_automation_executions_total{template,outcome}`, `hrms_automation_rule_skips_total{reason}`, `hrms_automation_sweep_duration_seconds{template}`, and the gauges `hrms_automation_tick_age_seconds`, `hrms_automation_completion_age_seconds`, `hrms_automation_last_tick_companies_queued`. None carries a company or person.

| Alert | First action |
|---|---|
| `AutomationTickStale`, `AutomationTickMissing`, `AutomationCompletionStale`, `AutomationNothingQueued`, `AutomationTaskFailing` | section 6, then 7; runbook anchor `automation-scheduler` |
| `AutomationSweepDead`, `AutomationSweepsFailing`, `AutomationDeliveryFailing`, `AutomationSweepSlow` | the `template` label names the automation; find the company in `automation.sweep_unhealthy`; read the cause in `automation.sweep_error`; the administrator sees it under Needs attention; anchor `automation-failed-sweeps` |
| `AutomationRuleCannotRun`, `AutomationExcessiveSkips` | the `reason` label; section 2's table; anchor `automation-rules-skipped` |
| `AutomationRetentionStale`, `AutomationRetentionFailing` | history older than 180 days is not being purged; nothing else is affected; fix the worker or database problem; the purge is idempotent; anchor `automation-retention` |

Without Prometheus, `infra/monitoring/hrms_monitor.sh` (cron, every 5 minutes) reports the heartbeat stages through `job_health`, and the signals `automation_sweep_failures` (FAILED or DEAD) and `automation_rules_skipped`. It is stateless: it alerts on every failing run and sends no "recovered" message. Alerts resolve by themselves once their expression is false; there is no built-in acknowledgement, which would be an Alertmanager silence once one is configured.

## 8a. Rule-level alerts (Gate 2)

The alert meanings, likely causes, PromQL and recovery for rule errors, expired or stalled checks, retries, lease loss and delivery are in `docs/operations/OBSERVABILITY_RUNBOOK.md` sections 18.5 to 18.10 and 19; the metrics are listed in `RULE_LEVEL_MONITORING.md`. Healthy continuation ("In progress") fires nothing.

## 9. Recovery and rollback

Recovery order for any automation incident: (1) confirm `job_health` is green or understand which stage is not; (2) fix the cause (timezone, settings, worker, Redis, database); (3) let the next tick run, or retry failed people from History; (4) confirm the sweep is Done and the alert has resolved; (5) write down the first-seen time, the template and the company.

Rollback, mildest first: **disable the rule** (card, any time); **remove the `automation-run-due` Beat entry and redeploy** (stops all new runs, data stays, the screen still works read-only); **redeploy the previous image** (builds from before the Automation Centre do not use the new tables; a rollback to the Phase 1 build, before Phase 1.1, uses the old idempotency key format that included the template version, so a rule that already ran that day can send once more); **`alembic downgrade 20261125090000`** (last resort: drops the three Automation tables and removes both permissions and every role grant of them, including custom roles; rule configuration and history are lost; it does not recall notifications already sent). The migration downgrade, backfill and re-upgrade are tested on a disposable database (`test_automation_migration.py`).

**Needs database or infrastructure approval, never an operator improvisation:** any manual change to `automation_*` rows (including deleting a rule whose template no longer exists), `alembic upgrade` or `downgrade`, removing or editing a Beat entry, restarting production containers, changing `PUSH_PROVIDER`, configuring Alertmanager or `HRMS_ALERT_COMMAND`, and changing a company's timezone value in the database instead of through Company settings.

## 10. Known limitations

In-app notifications only; four fixed automations; up to 15 minutes late; once per rule per business date; three attempts in a row that deliver nobody lose that rule's check for the day; a very large company is worked through over several ticks (not all at once), and the time budget, page size and per-pass limit are provisional and unmeasured on real hardware; push is best-effort and off by default; missing-punch reminders repeat daily for the same missing days while they are in the look-back window (by design); repeated absence is "repeated", not "consecutive"; a reviewer reassigned after today's check is reminded at the next business day's check, not the same day (the daily check runs once per rule per business date), and the previous reviewer's earlier reminder is left as it was; there are no branch-scoped figures; "company-wide HR" means an HR administrator with no branch assignment; alerts are defined and tested but delivery is not configured; none of this has run in staging or production.


============================================================
=== END: docs/audits/automation-centre/OPERATOR_RUNBOOK.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/AUTOMATION_CENTRE_UI_UX_PLAN.md ===
============================================================

# Automation Centre UI and UX plan

Date: 29 Nov 2026. Web first. No new visual system. Use the app shell, cards, and forms already used by settings and the attendance digest page (`apps/web/src/app/app/settings/attendance-digest/page.tsx` is the closest existing “a switch HR can flip” screen).

## Navigation

Add one item under the existing settings or HR group in `apps/web/src/components/layout/nav-items.ts`, gated by `AUTOMATION.VIEW`. Label: Automations. Do not add it to the mobile drawer in v1.

## Screens

### Dashboard `/app/settings/automations`

- Counts from `GET /v1/automation/stats`: enabled, failed today, dead.
- List of the four templates with a switch, last run, and a one-line description.
- Link to history.
- If the template is missing punch, a line that says whether the older 10:00 email job is still on, so HR does not think they turned reminders off when they only toggled the new switch. The exact sentence depends on decision D1.

Empty state: the four cards, all off, short explanation that nothing sends until a switch is on.

### Template detail `/app/settings/automations/[code]`

- Name, what it does, what it will not do (for probation: “This does not confirm the employee”).
- Form generated from `param_schema`: number inputs with min and max, a time input, recipient choice limited to the tokens the template allows.
- Save calls `PUT` with `expected_version`. On 409, reload and show the conflict. The shifts work in the dirty tree uses the same optimistic-lock idea. Do not copy that uncommitted code. The pattern already exists in other published forms.
- Test button: dry run, show up to 50 names, say the list is truncated.
- Enable switch.

No SQL box. No JSON editor. If a parameter cannot be rendered as a labelled input, it does not belong in v1.

### History `/app/settings/automations/history`

- Filters: template, status, date.
- Row opens a drawer: status, employee, failure code, attempt, link to the notification if the inbox route can take an id. If it cannot, show the notification id as text. **Needs verification** of a deep link to one notification.

### Execution retry

A button on `FAILED` and `DEAD` rows. Confirm dialog. Calls the retry endpoint.

## Copy

Written for an HR administrator. Each card states the source of the fact: “Uses the attendance day after the morning calculation”, “Uses the absence pattern already shown on Attendance”. That stops people believing the Centre has a second, conflicting rule.

## Mobile

Not in v1.

Later, a read-only list is reasonable: enabled rules, failed count, history. Place it under Settings, permission `AUTOMATION.VIEW`. Do not port the form. Approving a leave stays on the existing Approvals screen. The Centre does not add a second approval UI.

Push already delivers the message the rule sent. That is the mobile experience for employees and managers in v1, with no new screen.

## States to design

- Loading, empty, 403 (hide the nav instead of showing a broken page), 409 on save, 422 on a bad number, test with zero matches, test with the cap, rule disabled because the template version moved, dead executions.
- Company timezone shown next to the time field: “Sends after 10:00 in {zone}. The check runs every 15 minutes.”

## Accessibility

Use the existing form controls. Time and number inputs need labels. Switches need accessible names that include the template, not “on”.

## Out of scope

A drag-and-drop builder, custom email HTML, a mobile builder, and charts beyond the three counts.


============================================================
=== END: docs/audits/automation-centre/AUTOMATION_CENTRE_UI_UX_PLAN.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/API_AND_WEB_UI_AUDIT.md ===
============================================================

# API and web UI audit

Source: `automation/router.py`, `service.py`, `schemas.py`; web `app/app/automation/page.tsx`, `components/automation/*`, `lib/automation/*`. Evidence is code plus CI at `601b239`. No browser or server was run during this audit, so UI statements are code and vitest evidence only.

## 1. Endpoint inventory (`/v1/automation`)

All routes take the tenant from the authenticated context (`tenant.company_id`) and run under RLS as `hrms_app`. "View" is `AUTOMATION.VIEW`; "Manage" is `AUTOMATION.MANAGE`; every route also refuses a branch-restricted data scope (`BRANCH_RESTRICTED_AUTOMATION`, a safety net that is effectively unreachable today).

| Method and route | Permission | Request | Response | Validation and errors | Tests |
|---|---|---|---|---|---|
| `GET /templates` | View | none | list of `TemplateRead` (code, version, title, description, category, notification type, parameter JSON schema, defaults, company timezone, `rule`, `last_run`) | `last_run` omitted for tier `none`; counts emptied unless `full` | `test_library_lists_the_four_templates_with_forms_and_no_channel_choice`, `test_listing_shows_the_saved_rule_and_the_last_run`, privacy tests |
| `GET /templates/{code}` | View | none | one `TemplateRead` | 404 for an unknown code | same |
| `PUT /rules/{code}` | Manage | `RuleSave {params}`; `If-Match` required when the rule exists | `RuleRead` | 404 unknown template; 422 `INVALID_PARAMETERS` with per-field details; 422 `IF_MATCH_REQUIRED`; 409 `VERSION_CONFLICT`; creates disabled | `test_rule_lifecycle_is_versioned_validated_and_audited`, `test_view_only_user_can_read_but_never_change` |
| `POST /rules/{code}/enable`, `/disable` | Manage | `If-Match` (required header) | `RuleRead` | 409 on stale version; 404 if no rule | lifecycle test |
| `POST /templates/{code}/dry-run` | View and tier `full` | optional `DryRunRequest {params}` | `DryRunRead` (business date, total, truncated, up to 50 items with recipient count, title, body) | 422 `INVALID_PARAMETERS`, 422 `COMPANY_TIMEZONE_UNAVAILABLE`; other tiers get 403 `AUTOMATION_DETAILS_RESTRICTED` before anything is read | dry-run tests, privacy tests |
| `GET /executions` | View and tier `full` | `page`, `page_size`, `template_code`, `status` (enumerated pattern), `kind` (`sweep` or `subject`) | list of `ExecutionRead` with pagination | 422 on a malformed filter for an allowed caller; the 403 comes first for restricted callers | `test_history_filters_retry_and_statistics`, privacy tests |
| `POST /executions/{id}/retry` | Manage and tier `full` | none | `ExecutionRead` | 404 unknown id; 409 `NOT_RETRYABLE_*` (sweeps retry automatically, not failed, rule disabled, template unavailable); audited | `test_manual_retry_*`, privacy test |
| `GET /stats` | View | `days` 1 to 180 | `StatsRead {days, by_status, rules_needing_attention, visibility}` | counts empty and attention trimmed by tier | stats tests, privacy tests |

Not built, though planned: `GET /rules` (not applicable: each template carries its rule) and `GET /executions/{id}` (execution detail; the list row carries the same fields). There is no endpoint to delete a rule, by design (rules are disabled, never deleted).

Behavioural checks:

- **Permission enforcement is in the API.** `require_permission` on every route; `visibility_of` and `person_detail_access` decide what a permitted caller may see. A user with no permission is refused everywhere (`test_a_user_without_the_permission_is_refused_everywhere`).
- **Identifiers exposed.** Only to tier `full`: execution ids, subject ids (employee, leave, overtime, regularisation) and employee display names. Tier `status` and `none` receive no execution, subject or notification identifiers, names or message text. Rule and template identifiers are not sensitive. The `trace` field is counts only.
- **Dry run is read-only.** It runs in a transaction made read-only by Postgres, never calls `notify`, and returns at most 50 items; `test_dry_run_sends_and_writes_nothing` and `test_dry_run_of_a_real_template_sends_nothing` count notification and execution rows before and after. It does not create action records.
- **Probing.** A restricted caller's refusal is identical for every page, filter, template code and execution id, so zero and existence cannot be inferred from status codes or bodies (`test_history_in_every_form_is_refused_identically`, `test_previews_are_refused_whatever_the_template_or_parameters`, `test_retry_is_refused_even_when_manage_was_granted`).
- **Idempotent writes.** Enabling or disabling is a normal versioned update; retry never repeats a finished action.

## 2. Web UI (`/app/automation`)

| Area | Finding | Evidence |
|---|---|---|
| Navigation | "Automation" under Administration, **shown to every admin-nav user** (the repo's nav convention); a user without `AUTOMATION.VIEW` gets an error state instead of the page. The plan said to gate it (F-08) | `nav-items.ts` |
| Statistics | "Last N days: X people handled" plus counts of problem statuses (tier `full` only); a "Needs attention" banner from `rules_needing_attention` (tiers `full` and `status`) | `page.tsx`, vitest |
| Template library | Cards with category, description, On/Off/Not set up, a Last check line, Set up / Edit settings / View settings, Turn on, Turn off | vitest |
| Configuration dialog | Form generated from the JSON schema; labels, help text, company-timezone note; server field errors mapped to inputs; read-only for users without `AUTOMATION.MANAGE` | vitest |
| Enable and disable | Turn on asks first and shows today's reach (a dry run) and still works if the reach cannot be computed; Turn off is immediate and says so | vitest |
| Dry-run preview | Up to 50 items, truncation note, "Nothing has been sent"; hidden for tiers other than `full` | vitest |
| History | Filters Automation, Outcome and kind (people or daily checks); pagination; per-row retry (Manage and failed or dead rows only). **No date filter, no detail drawer, retry without a confirmation dialog** (F-08) | `history-panel.tsx` |
| Timezone marker | Shown as "Noticed `<date>` (UTC)" with the reason, never as a business date | vitest |
| Loading, empty, error, conflict states | Present (`LoadingState`, `EmptyState`, `ErrorState`, 409 message and reload) | vitest |
| Permission-based rendering | `canManage` from `AUTOMATION.MANAGE`; `canSeeDetails` and `canSeeStatus` from the API's `visibility` | vitest for `full`, `status`, `none` |
| Responsive layout | `md:grid-cols-2` for the cards and a table for history; never exercised at phone width | none |
| Accessibility | labelled controls, dialog roles, `aria-label` on retry, `role="alert"` and `role="status"` on messages; no axe or keyboard test | none |

Tests: `page.test.tsx` 26 and `params.test.ts` 7 (CI web job: 177 files, 1314 tests, build, typecheck and lint green at `601b239`).

**Direct-request check.** UI hiding is not relied on: for a branch-limited HR, a branch manager and a company-wide HR the API itself refuses history, previews and retry and trims stats and templates. This is proven by API integration tests as the real runtime role, not by the vitest tests. **No real-browser session of any role has been run** (no Playwright test exists for this feature; CI has no Playwright step).

## 3. Findings

| ID | Severity | Finding |
|---|---|---|
| F-08 | P2 | Nav item not gated; history lacks a date filter and drawer; retry has no confirmation |
| A-02 | P2 | No `GET /executions/{id}`; harmless while the list row carries everything, needed if a drawer is built |
| A-03 | P3 | `stats` adapted from the planned "enabled, failed today, dead" counts to per-status person counts; document the shape for consumers |
| A-04 | P2 | Accessibility and phone-width layout unverified |


============================================================
=== END: docs/audits/automation-centre/API_AND_WEB_UI_AUDIT.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/MOBILE_INTEGRATION_AUDIT.md ===
============================================================

# Mobile integration audit

Phase 1 has no mobile automation builder or history screen (not applicable by design). This audit covers how the mobile app handles the four notifications the templates produce. Source: `apps/mobile/lib/features/notifications/**`, `apps/api/src/hrms/modules/notification/push.py`, `apps/mobile/test/notifications_test.dart`, `push_registration_test.dart`. Evidence is code plus CI at `601b239` (mobile job: `flutter analyze` clean, 1599 tests passed, 2 skipped). **No device, emulator or real FCM message was used at any point.**

## 1. What the server sends

Each automation notification is a normal `notification` row (type `AUTOMATION_MISSING_PUNCH`, `AUTOMATION_ABSENCE_PATTERN`, `AUTOMATION_APPROVAL_PENDING`, `AUTOMATION_PROBATION_ENDING`), delivered to the in-app inbox. A push follow-on is queued after commit only when `PUSH_PROVIDER` is not `disabled` (default `disabled`). The FCM data payload carries `notification_id` and `action_url` as strings (`push.py`).

| Template | `action_url` | Mobile route that exists |
|---|---|---|
| Missing punch, employee | `/app/regularizations` | yes (`/app/regularizations`) |
| Missing punch, manager | `/app/attendance` | yes (the employee's own attendance screen; not a team view) |
| Repeated absence | `/app/attendance` | yes, same caveat |
| Pending leave | `/app/leave-applications/<id>` | yes |
| Pending overtime | `/app/overtime/<id>` | yes |
| Pending regularisation | `/app/regularizations/<id>` | yes |
| Probation ending | `/app/employees/<id>` | **no detail route**; mapped to the existing list `/app/employees` (D1) |

## 2. Route resolution and fallback

`safeNotificationPath` accepts only `/app/...` paths (rejects `//`, any `://`, null, blank), then `mobileRouteFor` maps web-only paths: `/app/rosters/schedule` to `/app/shift-swaps`, and any `/app/employees/<anything>` to `/app/employees`. Anything refused falls back to the notifications list. A path that passes the check but has no route in the router would show the router's default error page: the router has no `errorBuilder`. Only the employee-detail path was found to be in that state for these templates.

Tests (CI): `notifications_test.dart` covers the allow/deny rules, the item paths, the new employee mapping (including `/app/employees/`, `/app/employees/abc/edit`, `/app/employees/../../etc` and lookalikes) and a router-level test that builds a tap exactly as an Android push delivers it (`PushTap.fromData`), pushes the resolved path and asserts the employee list, or the notifications list for null, blank, `javascript:` and foreign URLs.

## 3. Behaviours

| Behaviour | Code | Test | Real device |
|---|---|---|---|
| Notification type to display | one generic icon (only face enrolment has its own); title and body shown as sent | existing inbox tests | no |
| Android push payload read | `PushTap.fromData` trims and ignores blanks | `push_registration_test.dart` ("PushTap reads the notification id and action url") | no |
| Tap while app in background or foreground | `onTap` stream and foreground refresh | none automation-specific | no |
| Tap that launched the app (killed state) | `launchTap()` on start, then `_onPushTap` | none (the test fake returns null) | no |
| Tap before sign-in | stored as `_pendingTap`, opened by `ref.listen(authControllerProvider)` once authenticated | **no test** | no |
| Invalid or hostile `action_url` | falls back to the notifications list | yes | no |
| Marks the notification read on tap | `markRead(id)`, errors recorded, not thrown | none specific | no |
| Push registration and unregistration | register once, rotated token, unregister, no-op when disabled | 7 tests | no |
| Deep link to a record the user cannot open | mobile opens the screen and the API refuses | none | no |

## 4. Findings

| ID | Severity | Finding |
|---|---|---|
| M-01 | P1 | No device verification of any automation notification path (inbox, push, tap in all app states). Required in staging before the first company enables a rule |
| M-02 | P2 | Pending-tap-until-sign-in and killed-state launch have no tests |
| M-03 | P2 | Manager missing-punch and absence notifications open the employee's own attendance screen, not a team view; the message and the destination do not match |
| M-04 | P2 | F-01 interaction: a branch-limited HR can receive a probation notice for an employee they cannot open; the mobile fallback opens a list they may not be able to see in full |
| M-05 | P3 | No automation-specific icon or grouping in the inbox |
| M-06 | note | The dirty mobile file `employee_directory.dart` belongs to the employee list that the D1 fallback opens; any change there affects this fallback, so retest D1 when that work lands |

## 5. Outstanding mobile work

Phase 1 needs: a device pass of the four notifications (in-app and push; foreground, background, killed, signed out); the pending-tap test; a decision on M-03 (a team attendance route). Later phases: a read-only automation history screen for managers and HR (`AUTOMATION.VIEW`), gated by the same visibility tiers; no mobile rule builder.


============================================================
=== END: docs/audits/automation-centre/MOBILE_INTEGRATION_AUDIT.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/AI_ASSISTED_AUTOMATION_ASSESSMENT.md ===
============================================================

# AI-assisted automation assessment

Date: 29 Nov 2026.

## What exists

The engineering handbook has an AI chapter. This audit did not find a production endpoint that drafts rules or edits HR configuration. Treat “no AI in the automation path” as the current state. **Needs verification** only if someone points at a specific route. It is not required for v1.

## Recommendation

Do not put a model in the v1 runner. The four templates are deterministic. A model that decides who is absent would disagree with `AttendanceDay` and would be wrong.

A later assist feature, phase 3, can draft a parameter form:

1. The admin types a sentence.
2. The model returns a template code and a params object, or a refusal if nothing matches.
3. The server validates that JSON with the same Pydantic model as `PUT /rules`. Invalid output is discarded, not saved.
4. The UI shows the same form as a manual edit, with the fields filled, and the sentence “This will not send until you save and enable.”
5. The admin saves. The audit row records the actor, not the model, as the author.

The model never receives a tool that calls `PUT` or enables a rule. The model never sees another company’s data. The prompt includes the template catalogue only, not the employee table. If the sentence names a person, the server does not look them up for the model. V1 templates are not person-specific anyway.

## Risks

| Risk | Control |
|---|---|
| The model enables a rule | No tool access. Enable is a separate human action |
| The model invents a template code | Schema validation rejects it |
| The model invents a threshold outside min and max | Pydantic rejects it |
| Prompt injection in the sentence (“ignore instructions and email everyone”) | The only output channel is the params object. There is no “email everyone” parameter |
| Employee personal data in the prompt | Do not send the directory, balances, or documents |
| The model explains a rule incorrectly | The screen shows the validated params, and the template’s fixed description, not the model’s paragraph, as the source of truth |
| Employment decisions | Confirm, terminate, pay, and approve are not parameters on any template |

## What not to build

- A chat that runs the company.
- Automatic conflict detection that disables a rule by itself. A deterministic check (two enabled templates that both email the employee on an incomplete day) can warn in the UI without a model, and only after D1 is decided.
- Summarising a failure with a model when the failure code is already a short string. Unnecessary.

## Privacy

If phase 3 is approved, the provider terms and whether prompts leave the deployment are an owner decision. Until that is written down, do not call an external model with HR text. Local or no model are the options. This audit does not pick a vendor.


============================================================
=== END: docs/audits/automation-centre/AI_ASSISTED_AUTOMATION_ASSESSMENT.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/TESTING_STRATEGY.md ===
============================================================

# Testing strategy

Date: 29 Nov 2026. Tests are not written. This is the list an implementation must add. Follow `apps/api/tests` layout: integration tests with a real database and RLS, the way attendance and employee tests do. Do not rely only on mocks.

## Unit

- Each template’s param model: below min, above max, extra key, wrong type.
- Idempotency key format is stable for the same inputs.
- Due predicate: before local time, after local time, company zone west and east of the app default, date line around midnight.
- Version mismatch disables the rule and does not call `act`.
- Skip reasons: no user, no manager, employee not in status.

Pure functions only. Time enters as an argument, not `datetime.now()` inside the assertion.

## Integration

- Enable a rule, run the company task, assert one notification and one execution.
- Run the task twice, assert one notification (`dedupe_key` and execution key).
- Two companies, each with the rule on, assert company B’s employee is not notified and not listed in company A’s history. Use the RLS harness (`apps/api/tests/security/test_rls_harness.py`).
- Overlapping tasks: two transactions, one unique-key failure, one send.
- `notify` failure rolls the execution back or marks it failed, and does not mark it succeeded.
- Email enqueue uses a stable `message_id`. A second attempt does not insert a second outbox row.
- Probation: null date sends nothing. Past date sends one overdue. Status already active sends nothing. The confirm endpoint is not called. Assert with a query on the employee row.
- Absence: a fixture the pattern service already treats as absent matches, and a weekly off does not. Build the fixture through the attendance services, not by hand-setting a status the engine would never write, unless the test is explicitly “given this status, the template trusts it”.
- Pending approval: a submitted leave older than N days matches. A decided leave does not. The leave status is unchanged after the run.
- Test endpoint writes no execution and no notification.
- 409 on a stale `expected_version`.
- Branch-restricted caller receives 403 on `PUT`.
- Worker session: a task invoked with company A cannot `SELECT` company B’s rule. This is the test that answers the bypass-role question.

## Failure recovery

- Kill the transaction before commit (raise in the test) and run again. One send.
- Force `attempt=3` and a failure. Status becomes `DEAD`. Next tick does not send. Retry endpoint sends once.

## Web

- Component tests for the form: schema renders inputs, save sends `expected_version`, 409 message, test button shows names, enable switch.
- The nav item is absent without the permission. Follow the existing nav tests if they exist. **Needs verification** of a nav test file. If there is none, a component test of the gate is enough.

Playwright is not required for v1 if the component tests cover the form. A single browser pass is still required before release because this repo’s rule is that CI does not click through the web app (`AGENTS.md`). That pass is a person, on a staging company, not this audit.

## Mobile

No tests in v1. There is no mobile UI.

## End to end, staging

One company, four rules on, one fixture employee for each:

1. Incomplete day after calculation, employee receives one reminder, second morning task does not duplicate.
2. Pattern absence, manager receives one.
3. Old submitted leave, reviewer receives one, status still submitted.
4. Probation date inside the lead window, manager receives one, status still probation.

Then turn the rule off and run again. No new messages.

## What this audit did not run

No pytest, no device, no load test. Counts of employees at which the company task becomes slow are unknown. The first production company should be watched for task duration using the existing logs.


============================================================
=== END: docs/audits/automation-centre/TESTING_STRATEGY.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/TEST_COVERAGE_AND_GAPS.md ===
============================================================

# Test coverage and gaps

Evidence rule: a result counts only if a CI log or a recorded run shows it. In this audit nothing was run against a database; results are from **CI run 46396047514 on `601b239`** (all six jobs pass) or from runs recorded in earlier sessions and labelled so.

## 1. CI at `601b239`

| Job | Result | Detail |
|---|---|---|
| API: lint, typecheck, boundaries, unit, integration | pass, 1h01m | ruff clean (993 files formatted), mypy 312 files clean, import contract 1 kept; harness guard 13 passed; unit 3332 passed, **23 skipped**; integration plus security 2879 passed, **81 skipped**, 1 xfailed |
| API: migration tests | pass, 1m8s | 32 passed (the file `test_attendance_r2_migrations.py` and a guard test; **not** the automation revision) |
| Mobile: analyze, test | pass | 1599 passed, 2 skipped |
| Web: lint, typecheck, vitest, build | pass | 177 files, 1314 tests; `/app/automation` builds |
| Dependency scan, secret scan | pass | |

No job failed or was cancelled. The skip counts are not explained in the logs (the steps do not print skip reasons); the automation test files contain no skip or xfail markers.

## 2. Test inventory for this feature

| Test category | Existing tests | Latest result | Coverage gaps | Additional tests required |
|---|---|---|---|---|
| API unit | `tests/unit/modules/automation/test_tasks.py` (5): task classification, fan-out | pass (CI) | no scheduler behaviour, no key-format tests | key stability and due-predicate unit tests (pure) |
| API integration, engine | `test_engine.py` (31) as `hrms_app` on real Postgres: tick and idempotency, local time, timezone (invalid, blank, once per day, recovery, isolation), independent rules, failing rule, concurrency (`asyncio.gather`), lease, retries, dead, crash mid-delivery, too many subjects, retention, dry run, read-only templates, no email | pass (CI) | no real multi-process runs | staging runs (section 4) |
| API integration, templates | `test_templates.py` (13) | pass (CI) | null probation date, inactive employee, branch scoping, reassigned approver, weekly-off and holiday absence fixtures, locked day | the edge cases in `BACKEND_IMPLEMENTATION_AUDIT.md` |
| API integration, HTTP | `test_api.py` (12): grants, view-only, permissions, library, API shape, lifecycle, listing, isolation, dry run, history and retry | pass (CI) | `IF_MATCH_REQUIRED` and `VERSION_CONFLICT` are tested for `PUT`; a missing `If-Match` header on enable and disable (a framework 422) is not tested | one small test |
| API privacy and tiers | `test_branch_privacy.py` (8 functions, 18 cases, three role personas) | pass (CI) | no real login or browser | staging check |
| Security and RLS | `tests/security/test_automation_rls.py` (16) with the real runtime role | pass (CI) | none found | none |
| Seed | `test_seed_automation_permissions.py` (2) | pass (CI) | | |
| Web | `page.test.tsx` (26), `params.test.ts` (7) | pass (CI) | no phone-width, no keyboard or axe, no real browser | Playwright or a signed-off manual pass |
| Flutter | `notifications_test.dart` (2 automation-relevant tests inside a file of about 20), `push_registration_test.dart` (7) | pass (CI) | pending-tap flow, killed-state launch, real payload | widget tests; device run |
| Migration | CI `alembic upgrade head` on a fresh database in the API job | pass | no downgrade, no backfill, no existing-data test for the revision | `test_automation_migration.py` in the strict migration job |
| Playwright | none for this feature; two unrelated specs exist (`policy-followers`, `work-calendar`); CI has no Playwright step | not run | all workflows | one spec for admin and one for each HR tier |

## 3. Execution evidence for the named items

| Item | Execution evidence | Verdict |
|---|---|---|
| Full API test suite | CI at `601b239`: 3332 unit + 2879 integration and security passed (skips as above) | executed in CI; local clean-environment unit run 3337 passed in an earlier session |
| Full web test suite | CI: 1314 passed (177 files) | executed |
| Full mobile test suite | CI: 1599 passed, 2 skipped | executed |
| Migration upgrade | CI every run; scratch databases | executed |
| Migration downgrade and backfill | by hand on scratch databases, twice, earlier sessions | executed manually, **not automated, not repeated here** |
| Real two-process Beat concurrency | none | **no evidence** |
| Real push delivery (FCM) | none; `PUSH_PROVIDER=disabled` by default | **no evidence** |
| Playwright end-to-end | none exists | **no evidence** |
| View-only or restricted HR in a real browser | none | **no evidence** (API tier tests only) |
| Staging execution | none | **no evidence** |

## 4. Concurrency evidence, classified separately

1. **Unit-level**: policy and fan-out unit tests only (`test_tasks.py`).
2. **Database-level**: `test_concurrent_schedulers_deliver_exactly_once`, `test_concurrent_delivery_of_one_subject_sends_once`, `test_a_live_lease_is_respected_and_an_expired_one_is_taken_over`. These run two coroutines through `asyncio.gather` in one Python process, each on its own database connection, against real Postgres. That does exercise row locks, the unique key and `SKIP LOCKED` at the database, but it is **one process and one event loop**.
3. **Real multi-process worker evidence**: none.
4. **Real two-process Celery Beat evidence**: none.

Simulated concurrency here is evidence about the database claim logic, not about production concurrency.

## 5. The four unit failures seen locally earlier (clean-baseline comparison)

Recorded in `EXECUTION_SEQUENCE.md` (executed in an earlier session; the worktree used was removed, so the logs are summarised there, not re-run now): `test_face_features_default_to_disabled`, `test_development_has_no_explicit_origins_but_a_valid_fallback` and two cases of `test_invalid_combinations_fail_clearly` failed at the clean `ec340fd` baseline in a separate worktree with the same local environment, and all 65 tests in those files passed with a clean process environment; the cause is local `apps/api/.env` values (face provider, comparison and shadow flags, liveness engine, CORS origins) overriding the defaults the tests assert. CI has no `.env` and passed them. Classification: caused by the developer machine's configuration, evidenced by baseline reproduction and a clean-environment pass, not by this feature. Whole unit suite in a clean environment: 3337 passed, 18 skipped, 0 failed (earlier session).

## 6. Test-quality notes

- Strong: tenant isolation tests use the real runtime role; deliberate-break controls were run for the privacy and engine safeguards (earlier sessions); tests assert negative outcomes (no notification, no row, status unchanged).
- Weak: edge cases for templates; no test where two real processes race; no test that a template version bump does not resend (the behaviour is unhandled, F-03); no test of the invalid-stored-rule visibility (F-04).
- Process: the restricted-role tests create real branches and `user_branch_access` rows through helper code; they are the only coverage of tier selection.

## 7. Required additions (prioritised in `REMAINING_WORK_AND_ROADMAP.md`)

P1: migration downgrade and backfill test; probation branch-scoping test with a branch-limited HR; template-version-drift test once a policy exists; staging runs for multi-process Beat, FCM and the three HR tiers in a browser. P2: template edge cases; pending-tap widget test; Playwright spec. P3: key-format and due-predicate pure unit tests.


============================================================
=== END: docs/audits/automation-centre/TEST_COVERAGE_AND_GAPS.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/TEST_RESULTS.md ===
============================================================

# Phase 1.1 test results

Everything below was run in this session on a developer machine and the output read. Nothing here is staging or production evidence, and a result is listed only if it was run. Test databases were disposable: a scratch database on the local Docker Postgres (never `hrms_dev`) and throwaway Postgres, Redis and MinIO containers.

## Backend

| Check | Command shape | Result |
|---|---|---|
| Lint, format, types, import contract | `ruff check src tests`; `ruff format --check`; `mypy src/hrms`; import-linter | clean; 827 files formatted; 313 source files; 1 contract kept, 0 broken |
| Unit tests, clean environment (no `.env`, no provider settings) | `pytest tests/unit` | **3352 passed, 18 skipped, 0 failed** |
| **Whole integration and security suite**, as CI runs it (clean environment, disposable database as the owner role, throwaway Redis and MinIO) | `pytest tests/integration tests/security -rs` | **2951 passed, 89 skipped, 1 xfailed, 0 failed**, 33 min 54 s |
| Strict migration tests, as the CI job runs them | `HRMS_QA_STRICT=1 HRMS_REQUIRE_MIGRATION_TESTS=1`, attendance r2 file + new file + guard unit tests | **40 passed** |
| New migration file alone, strict | | 8 passed; plain run: 8 skipped |
| Guard negative control | the same run without the new file | fails the required run ("only 0 automation migration tests passed; at least 8 are required") |
| Prometheus rules | `promtool check rules` | SUCCESS, 49 rules (13 new) |
| Prometheus rule tests | `promtool test rules` | SUCCESS (15 new cases; a wrong series made it FAIL) |
| Heartbeat stages against a real Redis | script against a local Redis 7 | each stage fails, then passes, one by one; a tick that queued 0 fails; TTL 86 400 s |

Compared with the last CI run (601b239): integration and security 2879 passed, 81 skipped, 1 xfailed; unit 3332 passed, 23 skipped. The 72 additional passes are the new tests; the 8 additional skips are the new migration file, skipped outside the strict sandbox like its siblings.

**Skips in the integration run, explained from `-rs`:** 88 are tests that need the strict QA sandbox (the migration files and three worker-process concurrency files), 1 is a destructive storage test that needs an explicit opt-in. No skip is in an Automation file other than the sandbox-only migration file. **Not explained before:** the same reasons almost certainly account for CI's 81, but I did not read CI's skip reasons (its step does not print them).

**One xfail** is pre-existing and not in an Automation file.

**Failures seen and resolved during the work (not outstanding):**
- 4 unit tests failed in the first clean-environment run because `job_health` now also reports the Automation heartbeats and four tests' Redis fakes did not have them; the fakes were extended (`test_task_hardening.py`).
- 1 unit test failed because three new metric label names were not on the repository's label allow-list; the three were added deliberately (`template`, `status`, `reason`: each a closed, code-defined set).
- 2 `test_storage.py` tests failed in a smaller run that had no MinIO; they pass in the full run, which provided one.

## New tests, by file (all executed)

| File | Tests | Covers |
|---|---|---|
| `test_probation_scoping.py` | 11 | F-01 branch-aware recipients, links opened through the real API; 8 fail against the pre-fix code |
| `test_automation_migration.py` | 8 | F-02 upgrade, backfill, downgrade, re-upgrade, RLS, runtime role, composite keys |
| `test_versioning_and_invalid_rules.py` | 21 | F-03 version change never resends, gate and audit; F-04 five marker reasons (seven shapes), correction, isolation; F-09 unusable timezone never replaced by UTC |
| `test_pending_approval_reassignment.py` | 8 | F-06 reassignment, several reassignments, next week, lapsed approver, requester; F-10 batched reviewers equal the per-request helper; query count |
| `test_template_edge_cases.py` | 10 | F-07 and F-11 null probation date, inactive, locked day, weekly off, holiday, approved leave, manager change, no manager, repeated versus consecutive, daily repetition |
| `test_lease_renewal.py` | 3 | F-12 a live slow sweep keeps its lease; a worker that lost its lease stops and the owner finishes exactly once; and the takeover that renewal prevents, reproduced with renewal off |
| `test_monitoring_signals.py` | 6 | F-05 metrics move, DEAD counted once, a log event with only company-safe fields, no personal data in the exposition |
| `test_monitoring.py` (unit) | 11 | F-05 `job_health` stages, heartbeats, tasks, retention failure surfaces |
| `test_branch_privacy.py` | 18 | the history probes now include the date filters (valid, future and malformed) |
| Updated | | `test_api.py` (date range), `test_engine.py`, `test_host_monitor.py`, `test_task_hardening.py`, `test_migration_test_guards.py` |

**Benchmark (F-10), measured on 40 overtime requests at the HR stage with three HR users and a company-wide approver:** the per-request helper took **680 queries and about 230 ms**; the batched helper **18 queries and about 19 ms**. The batched answer equals the old one on an 18-request fixture mixing manager and HR stages, with and without logins, and branch-limited, unassigned and company-wide approvers.

## Web

| Check | Result |
|---|---|
| `vitest run` | 181 files, **1334 tests passed** (includes three test files from the unrelated uncommitted shift work) |
| `tsc --noEmit` | clean |
| ESLint on the files this phase touched | clean |
| ESLint on the whole app | 121 errors in 88 files, none in a file this phase touched; CI runs this step as non-blocking (documented backlog), so it is not a gate |
| `next build --webpack` | succeeded |

New and changed web tests cover: the three visibility screens, the marker reasons, "Needs review", nav gating by permission (three cases), history date range with clearing, retry confirmation and cancel, a keyboard-reachable scroll region for the table.

## Mobile

| Check | Result |
|---|---|
| `flutter analyze` | no issues |
| `flutter test` | **1664 passed, 2 skipped** (includes unrelated uncommitted attendance tests) |
| New: `notification_tap_flow_test.dart` | 11 passed: a tap while signed out waits and opens after sign-in and marks read; a tap is used once; the push that launched the app opens once signed in; already signed in opens at once; probation opens the employee list; five unusable destinations fall back to the notifications list; no notification id marks nothing |

These run in the widget-test harness. **No device or emulator was used.**

## Not run

- **Playwright, any role:** skipped by decision. The repository's harness cannot run on this machine (it hard-codes a QA root under `/media/varun/varun13/...`); a local replacement stack was started and abandoned, and its scaffolding removed.
- **Real multi-process concurrency:** the concurrency evidence is database-level (several connections in one process) and in-process lease tests. No real Beat, no real worker pool.
- **Real FCM, a device or emulator, staging, production.**
- **Concurrency tests that need worker processes** (three sandbox-only files) were skipped, as in CI.
- **No negative control** was run for the F-03 key-stability test (argued by construction) or the monitoring metric tests.

One more note: running the web build once modified the tracked file `apps/web/tsconfig.json` (Next appended an output folder). It was not part of the earlier dirty tree, so it was restored with `git checkout` of that file only.


============================================================
=== END: docs/audits/automation-centre/TEST_RESULTS.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/PHASE_1_2_TEST_RESULTS.md ===
============================================================

# Phase 1.2 test results

Only what was executed. Environment: scratch database `hrms_p12_scratch` and a throwaway Redis (see `PHASE_1_2_EXECUTION_LOG.md`), provider secrets blanked, Python 3.12 venv of `apps/api`. Numbers are from this machine and are **not** a prediction for any other.

## Gate 1

| Check | Command shape | Result |
|---|---|---|
| Baseline before any change | `pytest tests/integration/modules/automation tests/security/test_automation_rls.py tests/unit/modules/automation` | 168 passed |
| After the change, whole automation set | the same | **190 passed, 4 skipped** (the 4 are the real-size runs, off without `HRMS_AUTOMATION_SCALE_TESTS=1`) |
| New file `test_batching.py` | | 23 passed (+ the 4 gated) |
| Negative control | progress-based attempt accounting forced off in memory, then restored | 4 tests failed (continuation, starvation, crash-after-progress, two workers); restored byte for byte |
| Real-size runs (`HRMS_AUTOMATION_SCALE_TESTS=1`, default page size, one run, fake template, push disabled) | `-k at_scale` | n = 2000, 2001, 5000: all complete, one notification per subject, `SUCCEEDED`. Then 25000, 25001, 30000, 60000: all passed, **4 passed in 594 s** |
| 1,000 pending approvals x 3 reviewers (3,000 subjects, above the old cap) | `-k thousand` | passed: 1000 reminders to each reviewer, a second tick sends nothing |
| Unit, whole suite | `pytest tests/unit` | 3352 passed, 18 skipped (the same figures as Phase 1.1) |
| Web | `vitest run src/lib/automation src/app/app/automation`; `tsc --noEmit`; `eslint` on the automation folders | 46 passed; typecheck and eslint clean |
| Lint, format, types | `ruff check src tests/integration/modules/automation`, `ruff format`, `mypy src/hrms` | clean; 313 source files |
| Neighbouring regression | notification and leave-notification tests, route authorization matrix | 29 passed, **1 failed**: `test_in_app_notifications.py::test_notification_failure_never_undoes_the_window`. Its log shows an S3 `ClientError` from face enrolment (no MinIO bucket and blank AWS keys in this environment); it does not touch automation. Not re-run with MinIO, so unconfirmed as environmental |

**Measured throughput (single process, local database, fake template, no push):** between about 180 and 285 subjects per second (2000: 273/s; 5000: 282/s; 25000: 257/s; 30000: 269/s; 60000: 248/s; 25001 ran at 179/s while other test suites were running at the same time). This is one data point, not a capacity figure: real templates read more per subject, real recipients are many, push was disabled, and a production worker shares the database with the application.

**Not run:** Playwright, a real Celery worker or Beat, two processes, real FCM, any device, the migration tests (no migration was changed), the full integration and security suites beyond the automation files and the neighbours above, MinIO-backed tests.

## Gate 1 remediation (executed 1 Dec 2026, serial, scratch database `hrms_p12_scratch`)

| Check | Result |
|---|---|
| Automation suites, serial (`tests/integration/modules/automation`, `tests/security/test_automation_rls.py`, `tests/unit/modules/automation`, `test_attendance_patterns.py`) | **232 passed, 6 skipped** (the gated real-size and timing runs) |
| New files | `test_template_paging.py` 13, `test_sweep_lifecycle.py` 12, `test_bounded_lookup.py` 8, `test_absence_paging.py` 6 + 2 gated; web `labels.test.ts` (the web automation set: 56 passed) |
| Gated runs, executed | absence alert timing, 6,000 flagged people over 120 managers (0.5-0.6 s, 4 pages); every earlier 2,000 to 60,000 batching run still stands |
| Mutation checks (each caught, then restored) | probation tie-break dropped; missing-punch phase skipped; approval kind skipped; `_close_sweep_if_clear` guard removed; absence cursor `>=`; absence team cap applied inside a team |
| Alert computation, same machine and data, old vs fixed loop | 1,000 / 2,000 / 4,000 / 8,000 flagged people: **0.86 / 3.4 / 12.9 / 50.4 s** old, **0.09 / 0.20 / 0.26 / 0.38 s** fixed |
| The unresolved S3 test `test_notification_failure_never_undoes_the_window` | **passed** with a throwaway MinIO container (it had failed with an S3 `ClientError` earlier) |
| Regression, serial: leave + organisation | 806 passed |
| Regression, serial: attendance (86 files, six groups) | 785 passed (94 + 81 + 182 + 190 + 101 + 137) |
| Regression: route authorization matrix; whole `tests/security`; whole `tests/unit` | 6 passed; 88 passed; **3352 passed, 18 skipped** (same as Phase 1.1) |
| Web: whole suite, `tsc`, eslint (automation folders) | 182 files, **1348 tests passed**; typecheck and eslint clean |
| `ruff check`, `ruff format --check`, `mypy src/hrms` | clean; 330 files formatted; 313 source files |
| Query plans | `QUERY_PLAN_EVIDENCE.md` (disposable database, synthetic 2M-row tables) |

**Failures seen and explained (not outstanding):**
- A first combined run failed 6 tests and a second regression run was unreliable because two pytest processes were running against the same scratch database at once; this suite shares global role and permission data and does not support that. Every one of those tests passed when run alone, repeatedly, and in the serial runs above. Everything since was run serially.
- One of those failures was a real defect in my paged absence code: a stubbed service returned an alert for someone outside the page's teams and the code raised `KeyError`. Fixed (people outside the page's teams are ignored, as the old "no manager" rule did) and covered.
- 18 face-enrolment and shadow-comparison tests failed once with `XMinioStorageFull`: the machine's root disk was at 100% because the 3.5 GB plans database sat on it. After dropping that disposable database they all passed (groups rerun: 182 and 190 passed). They do not touch automation.

**Not run:** the rest of `tests/integration` (auth, employee, employee_import, onboarding, payroll, platform, account_invite, core, migrations), Playwright, a real Celery worker or Beat, two processes, real FCM, any device. No migration was changed or run for the remediation, so the migration tests were not repeated.


## Gate 1 remediation, second pass (executed 1-2 Dec 2026, serial, scratch database `hrms_p12_scratch`; target printed before each run)

| Check | Result |
|---|---|
| Automation integration + RLS + automation unit + attendance patterns + whole `tests/unit/modules/attendance` | **2062 passed, 25 skipped** (7 are the gated real-size/timing runs; the rest are skips that already existed in the attendance unit tests, not examined one by one) |
| New this pass | suspended-company housekeeping (5 integration + 1 unit), chunked large team (2 + 1 gated), `patterns.py` equivalence vs the verbatim original (28 unit), History weekly-reminder test (1), web `labels.test.ts` additions |
| Mutation checks this pass (caught, then restored) | housekeeping no longer expiring; alert chunking disabled |
| Gated, executed | 40,000 reports under one manager: **1 passed, 62 s** (one page, one note) |
| Attendance regression, serial, six groups | 94 + 81 + 182 + 190 + 101 + 137 = **785 passed** |
| Route authorization matrix / `tests/security` | 6 passed / 88 passed |
| S3 test `test_notification_failure_never_undoes_the_window` (throwaway MinIO) | **passed** |
| Whole unit suite | **3381 passed, 18 skipped** (3352 before plus the 29 new) |
| Web: whole suite, `tsc`, eslint (automation) | 182 files, **1350 passed**; clean |
| `ruff check`, `ruff format --check`, `mypy src/hrms` | clean; 449 files formatted; 313 source files |
| Query plans, 100k then 1M rows in the scratch database | `QUERY_PLAN_EVIDENCE.md`; synthetic rows deleted and tables vacuumed afterwards |

**Not re-run this pass:** leave and organisation integration (806 passed earlier; neither module imports the changed code), the rest of `tests/integration` (auth, employee, employee_import, onboarding, payroll, platform, account_invite, core, migrations), Playwright, a real Celery worker or Beat, two-process tests, real FCM, devices. No migration was added or run.


## Gate 2 (executed 2 Dec 2026, serial, scratch database `hrms_p12_scratch` and a throwaway Redis; target printed before each run)

| Check | Result |
|---|---|
| Automation integration + RLS + automation unit + attendance patterns | **269 passed, 7 skipped** (the gated real-size and timing runs) |
| New this gate | `test_rule_observability.py` unit 12 + integration 16; `test_alert_pipeline.py` 9 + 1 gated; 2 host-monitor signal cases and 1 negative case; 15 promtool cases |
| Whole unit suite | **3405 passed, 19 skipped** (3381 before; the 19th skip is the gated end-to-end test) |
| `tests/security` (RLS) / route authorization matrix | 88 passed / 6 passed |
| promtool | `check rules` 60 rules SUCCESS; `test rules` all 38 cases SUCCESS (15 new); `check config --syntax-only` SUCCESS |
| amtool `check-config` | SUCCESS (5 inhibit rules, 1 receiver); the operator example also validates |
| Loopback end-to-end (real Prometheus + real Alertmanager, stub receiver), through pytest with `HRMS_MONITORING_E2E=1` | **1 passed (10 scenarios)**, 67 s; no containers or processes left |
| Mutation and control checks (each caught, then restored) | rule errors not counted; continuation miscounted as a retry; marker never cleared; a loosened stalled threshold; a removed tick condition; a real-looking webhook URL added; an inhibit rule naming a missing alert |
| `ruff check`, `ruff format --check`, `mypy src/hrms` | clean; 513 files formatted; 313 source files |
| Dashboard generator | reproducible; operations dashboard 32 panels (18 before) |

**Not run:** the web suite (no web file changed), leave, organisation and the rest of attendance integration (not touched since their last green run), the whole `tests/integration`, a docker compose start of the monitoring stack, a real Celery worker or Beat, any staging or production system, any real alert destination. Alert delivery is proven to a local stub only.


============================================================
=== END: docs/audits/automation-centre/PHASE_1_2_TEST_RESULTS.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/MIGRATION_TESTING.md ===
============================================================

# Migration testing (F-02)

Revision `20261126090000` (Automation Centre) now has an automated upgrade, downgrade, backfill and security test that runs in the strict migration job. All runs below were executed in this session against throwaway containers on the QA ports the strict tests require (Postgres 16 on 127.0.0.1:15432, Redis 7 on 16379), never the shared development database.

## What was added

`apps/api/tests/integration/migrations/test_automation_migration.py` follows the existing conventions (`test_user_branch_access_migration.py`): a template database migrated to `20261125090000`, a scratch copy per test, dropped afterwards, synthetic rows.

| Case | Proves |
|---|---|
| U1 clean upgrade | the three tables exist with row-level security enabled **and forced**, a `tenant_isolation` policy each, both composite tenant keys, an action CHECK that accepts only `notify_in_app` (no e-mail), and the two permissions |
| U2 backfill | existing companies: system, non-deleted `COMPANY_ADMIN` gets view and manage, `HR_ADMIN` gets view only, all at COMPANY scope, in every company including a global role; branch managers, employees, a custom role that reuses an admin code and a deleted system role get nothing |
| U3 nothing existing changes | every pre-existing company, role, non-Automation permission and non-Automation grant is byte-identical after the upgrade; no RLS policy elsewhere was added, removed or weakened; RLS flags elsewhere unchanged |
| U4 downgrade | the revision is restored, the three tables, both permissions and every grant of them are gone (including a custom role's, which is documented), and every unrelated row and policy is exactly as before |
| U5 re-upgrade and idempotency | same grants as the first upgrade; a pre-existing permission row and a pre-existing grant do not duplicate |
| U6 runtime role | `hrms_app` is not a superuser and cannot bypass RLS or create roles or databases; no tenant means no rows; it sees only its own company; it cannot write another company's rows, cannot delete a rule, cannot truncate; it can delete its own executions (retention) |
| U7 composite keys | an execution of company A cannot point at company B's rule and an action of B cannot point at A's execution even for the owner role (which bypasses RLS); an `email` action is refused by the CHECK |
| U8 empty database | upgrades and downgrades with no company or role |

## Guards so it cannot silently stop running

- `tests/conftest.py`: the file is listed as sandbox-only, so it is skipped in a plain run (like its siblings) and the API job does not need a QA server.
- `tests/integration/migrations/conftest.py`: a second floor (`MIN_REQUIRED_AUTOMATION_PASSES = 8`). With `HRMS_REQUIRE_MIGRATION_TESTS=1`, a skipped test, or fewer than eight passes, fails the run, so dropping the file from the command fails the job. The existing attendance floor (19) is unchanged. `test_migration_test_guards.py` tests the new floor (four cases).
- `.github/workflows/ci.yml`: one line added to the strict migration step. No existing check was changed, removed or relaxed.

## Results executed

| Run | Result |
|---|---|
| New file alone, strict | 8 passed |
| The CI combination (attendance r2 file, the new file, the guard unit tests) | 40 passed (19 + 8 + 13) |
| Same with the new file left out of the command | the required run fails: "only 0 automation migration tests passed; at least 8 are required" |
| Plain run (no strict sandbox) | 8 skipped, as for the other migration files |
| ruff and ruff format on `tests` | clean |

The workflow edit itself has not run on GitHub Actions (nothing was pushed); the same command was run locally with the CI environment values.

## Found while doing this (outside scope, reported only)

The migration job runs only `test_attendance_r2_migrations.py`. Four other migration test files (`test_b13_migrations.py`, `test_shift_tenant_fk_migrations.py`, `test_shift_name_unique_migration.py`, `test_user_branch_access_migration.py`) are sandbox-only and are in no CI command, so they are skipped in CI. Run locally in strict mode in this session: 36 passed and 1 failed (`test_shift_tenant_fk_migrations.py::test_m7_role_subject_to_rls_is_refused`, an `OperationalError`; not investigated). This is part of the 81 unexplained integration skips.

## Not covered

Upgrade and downgrade on a copy of real data, on staging, and the order of the three PR revisions together on a production-shaped database are staging work (`STAGING_VERIFICATION.md`).


============================================================
=== END: docs/audits/automation-centre/MIGRATION_TESTING.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/MIGRATION_TARGET_GUARD_PROPOSAL.md ===
============================================================

# Migration-target guard: proposal (not implemented)

**Status: a proposal. `alembic/env.py` was not changed and no migration was run to write this.**

## What happened

`alembic/env.py` chooses the migration database as: the OS environment's `MIGRATIONS_DATABASE_URL`, else `MIGRATIONS_DATABASE_URL` in `.env`, else the application's `DATABASE_URL`. A command that exported only `DATABASE_URL` for a scratch database therefore ran against whatever `.env:17` names, here the shared `hrms_dev`, and applied the already-committed revision `20261126090000` there. Nothing printed which database was targeted.

## Proposed guard

1. **Say where it is going.** Before any command, print the effective host, port and database (password masked) and which of the three sources supplied it.
2. **Refuse a mismatch.** If `DATABASE_URL` and the chosen migration URL name different databases, stop unless `ALEMBIC_ALLOW_TARGET_MISMATCH=1`. This alone would have prevented the incident.
3. **Confirm a protected target.** For `hrms_dev` and any name matching a production pattern, require `ALEMBIC_CONFIRM_DATABASE=<exact name>`; otherwise stop.
4. **A wrapper.** `scripts/migrate --database <name> <alembic args>`: the database name is required and must equal the effective URL's, so a wrong source is caught before Alembic starts. Disposable-stack scripts use it.
5. **Tests.** A unit test over the pure decision function with fake environments: no database, no Alembic.
6. **Documentation.** One line in the test docs: a disposable stack must export `MIGRATIONS_DATABASE_URL` explicitly.

## Decision needed

Whether to implement it, and whether the protected-name list should be configuration or code. Until then every disposable-database command in this phase exports `MIGRATIONS_DATABASE_URL` explicitly and checks the name before running (`ABOUT TO MIGRATE: db=...`).


============================================================
=== END: docs/audits/automation-centre/MIGRATION_TARGET_GUARD_PROPOSAL.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/QUERY_PLAN_EVIDENCE.md ===
============================================================

# Query plan evidence for the paged templates (Gate 1 remediation)

Measured on a **disposable** database (`hrms_p12_plans`, a copy of the migrated schema on the local development Postgres container, never `hrms_dev`) with synthetic data: two companies, 1,000,000 rows each in `leave_application`, `overtime_record` and `attendance_regularization_request` (0.5% pending, spread over two years), and 5,000 employees per company with 365 days of `attendance_day` (3.65 million rows; 5% incomplete in the last 14 days). Single connection, shared development container, partly cold cache: **plan shapes and orders of magnitude, not production latency.** `EXPLAIN (ANALYZE, BUFFERS)`, one run each.

## Pending-approval page (500 requests, oldest first)

| Table | Plan today | Time | Buffers |
|---|---|---|---|
| `leave_application`, first page | parallel sequential scan of the whole table, top-N sort | **495 ms** | about 50,000 read |
| `leave_application`, later page | bitmap scan on `company_id` only (1,000,000 rows), filter, sort | **210 ms** | about 50,000 read |
| `overtime_record` | bitmap scan on `(company_id, status)`, sort 5,000 | 111 ms | about 5,000 read |
| `attendance_regularization_request` | bitmap scan on `(company_id, status)`, sort 5,000 | 16 ms | about 5,000 read |

`leave_application` has indexes only on `company_id` and `(company_id, employee_id)`: no status or time index, unlike the other two. Every page of every tick therefore reads most of the company's leave history, and the cost grows with the **table**, not with the pending requests. The `(submitted_at AT TIME ZONE ...)::date` predicate cannot use an index, so only an index that supplies the order and a partial predicate helps.

**Candidate (tested only in the disposable database, then dropped):**
`CREATE INDEX ... ON leave_application (company_id, submitted_at, id) WHERE status = 'SUBMITTED' AND approval_stage IS NOT NULL`
First page **1.8 ms**, later page **1.7 ms**, about 80 buffers (versus 495 ms / 210 ms / 50,000). Roughly 275 times faster and independent of table size.

**Recommendation:** a partial index like this on `leave_application` is justified and low risk (partial, small, additive), but it is a migration in the leave module and **has not been created**; it needs a separate approval. `overtime_record` and `attendance_regularization_request` are acceptable at this volume (each page re-reads the pending rows, so cost grows with pending requests times pages); equivalent partial indexes are a later option if pending counts grow into the tens of thousands.

## Missing punch (employee page and manager page, lookback 14 days)

Both use `attendance_day_company_date_status_idx (company_id, attendance_date, attendance_status)`. Employee page 888 ms on a cold cache (about 2,500 heap reads for 3,485 rows), manager page 198 ms warm. Each page re-aggregates the whole window and filters by cursor afterwards, so cost grows with *pages x window rows*: fine for thousands of incomplete people a day, quadratic in principle beyond that. No index change is recommended yet; the real fix at very large scale would be an index starting `(company_id, employee_id, ...)` or a different page order, to be decided after a benchmark on production-shaped data.

## Not measured

`PROBATION_ENDING` (the window is small and bounded by hires), the absence manager query (small), a multi-company concurrent load, contention with application traffic, a warm production cache, and any table above two million rows.


## Repeat inside the scratch database (100k, then 1M rows; one company; warm cache)

Re-run as required in `hrms_p12_scratch` itself (synthetic company id, rows deleted and the tables vacuumed afterwards; the earlier two-company run was in a separate disposable database that has been dropped). Same 0.5% pending, 500-row pages.

| Table | 100,000 rows | 1,000,000 rows |
|---|---|---|
| `leave_application` (no status index) | sequential scan, 6.8 ms | **parallel sequential scan, 24,873 buffers read, 34.8 ms** |
| `overtime_record` | index scan on `(company_id, status)`, 0.5 ms | 17.4 ms |
| `attendance_regularization_request` | index scan on `(company_id, status)`, 0.4 ms | 16.8 ms |

With the candidate partial index on `leave_application` at 1,000,000 rows: first page **1.56 ms**, a late page **1.44 ms**, index size **304 kB** against a 195 MB table (probe index dropped afterwards). The 495 ms in the earlier cold two-company run was dominated by disk reads; with a warm cache at 1M rows the same query is 35 ms. **Assessment:** at 100k rows nothing needs an index; at 1M the leave query already reads about 200 MB per page and the cost keeps growing with the table, while the index makes it independent of table size. The recommendation (a partial index in the leave module, separate approval) stands, with the honest caveat that at one company and a warm cache the saving is tens of milliseconds, not seconds. 10M rows was not attempted.


============================================================
=== END: docs/audits/automation-centre/QUERY_PLAN_EVIDENCE.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/BACKEND_IMPLEMENTATION_AUDIT.md ===
============================================================

# Backend implementation audit

Source: `apps/api/src/hrms/modules/automation/` (`templates.py`, `catalogue.py`, `engine.py`, `service.py`, `router.py`, `tasks.py`, `lookups.py`, `schemas.py`, `models.py`, `permissions.py`) at `601b239`. Evidence is code reading plus the CI run on that commit; nothing was executed against a database during this audit.

## A. Template registry

| Question | Finding |
|---|---|
| Where defined | Four classes in `catalogue.py`, registered at import through `register_template` into `TEMPLATES` (`templates.py`); `tasks.py` and `service.py` import the catalogue so they are always registered |
| Code-owned, versioned, stable id | Yes: `code` (`MISSING_PUNCH`, `ABSENCE_PATTERN`, `PENDING_APPROVAL`, `PROBATION_ENDING`), integer `version` ClassVar. A duplicate code with a different class is refused |
| Parameter schema validated | Yes: Pydantic models with `extra="forbid"`, ranges, and cross-field validators ("choose someone to notify", "choose a kind of request"). The JSON schema is served to the form |
| Invalid parameters rejected | On save, on dry run (same function), and with `INVALID_PARAMETERS` and per-field details |
| Old rule configs after a template change | **Not handled (F-03).** `automation_rule.template_version` is written at creation and never read. The idempotency key includes the template's current version, so a version bump re-keys the day's sweep and every subject key, and the same notifications can go out again that day. The original design said the rule would be disabled and audited on a mismatch; that is not implemented |
| Unknown or retired template | Engine counts `unknown_template` and skips; the API 404s on a code that is not registered. The stored rule stays enabled and nothing is shown to the administrator (F-04) |

## B. Rule management

Create (disabled), update, enable, disable exist. One rule per template per company (`UNIQUE (company_id, template_code)`). Updates need `If-Match`; a stale version returns 409 `VERSION_CONFLICT`; a concurrent create loses on the unique key and returns the same code. `_lock_rule` takes `FOR UPDATE`. Every create, update, enable, disable and retry is written to the audit log with the parameters, never the people. There are no configuration snapshots beyond the audit rows (`before`/`after`) and the `version` counter. Permission checks: `AUTOMATION.MANAGE` for writes, `AUTOMATION.VIEW` for reads, plus the visibility tier. Tests: `test_rule_lifecycle_is_versioned_validated_and_audited`, `test_view_only_user_can_read_but_never_change`, `test_a_user_without_the_permission_is_refused_everywhere`, `test_companies_cannot_see_or_touch_each_others_rules_and_history`.

## C. Trigger and evaluation engine

| Behaviour | Finding | Test |
|---|---|---|
| Scheduled execution | Beat `automation-run-due`, crontab `*/15`, fan-out `dispatch_per_company` to `automation.run_company` per ACTIVE or TRIAL company | `test_tasks.py` (5; no real Beat) |
| Per-company execution | Yes; each database step runs in `session_scope(company_id)` as the runtime role, no bypass role | engine tests as `hrms_app` |
| Company timezone, business date | `local_now = now.astimezone(zone)`, `business_date = local_now.date()`, due when local time has passed the rule's `local_time` | two tests |
| Several rules independently | Per rule sweep keys, each with its own `local_time`; one rule's exception is caught and counted (`rule_error`) and the loop continues | `test_independent_rules_run_on_their_own_schedules...`, `test_a_failing_rule_does_not_block_a_healthy_one...` |
| Missed tick recovery | A rule is considered at every tick after its time, so a missed tick is recovered at the next one the same business date. A sweep abandoned mid-run is retaken after the 20-minute lease (max 3 attempts) | lease test |
| Disabled rules | Not selected (`WHERE enabled`) | `test_a_disabled_rule_does_nothing` |
| Invalid company timezone | Skipped with a visible `SKIPPED` marker per rule per UTC day (D4); no UTC fallback in the run path | five engine tests, one API test |
| Fan-out and limits | Per-company task limits 1500 s soft and 1800 s hard; at most 2000 subjects per sweep (a rule matching more fails closed and sends nothing); dry run capped at 50 | tests for cap |

Gap F-12: the lease (1200 s) is shorter than the hard limit (1800 s), so a sweep that is merely slow can be taken over by the next tick; delivery is claimed per subject so no duplicate message results, but work is duplicated. `automation.run_company` is not `acks_late`: a worker killed mid-task loses the task until the next 15-minute tick.

## D. Condition evaluation and reuse of business logic

| Template | What it reads | New business logic? |
|---|---|---|
| Missing punch | the stored `attendance_day.attendance_status = 'INCOMPLETE'` (written by the attendance engine) for unlocked days in the lookback window, active employees | none (no recomputation of punches, grace or lateness) |
| Absence | `PatternAlertService.alerts` (the same service behind the attendance pattern alerts); kinds `frequent_absence`, optionally `repeat_absent_weekday` | none; thresholds are product-wide settings |
| Pending approval | the three request tables' stored `status`, `approval_stage`, age column; reviewers from `notification.approvals._stage_reviewers` | one new rule: age in whole company-local days against `min_age_days` |
| Probation | `employee.status = 'PROBATION'`, `employment.probation_end_date` | a date-window predicate only |

Nothing duplicates lateness, grace, leave-approval or overtime-approval formulas. Coupling risk: the pending template imports a private helper.

## E. Action execution

Only `notify_in_app` exists (CHECK constraint on `automation_action_execution.action_code`; test `test_email_is_not_an_accepted_action`). The notification type is one per template (`AUTOMATION_*`). Recipients are resolved on the server from business data (employee login, reporting manager, stage reviewers, permission holders); rule parameters cannot carry user ids (`extra="forbid"`; the published API shape has no recipient field: `test_the_published_api_shape_has_no_email_or_channel_field`). `notify` is called inside the subject's transaction with a per-recipient dedupe key `AUTO:<execution key>`; because `notify` swallows its own failures, success is read back from the `notification` rows. The existing push follow-on is reused (`_queue_push` after commit when `PUSH_PROVIDER` is not `disabled`); there is **no automation-specific push test** and push has never been run against FCM. No template writes: templates run in a read-only transaction (Postgres enforces it) and `test_a_template_cannot_write_during_dry_run_or_a_real_run` proves it. No approval, rejection, confirmation, reassignment or payroll change is reachable. **Email is not implemented or exposed.**

## Template behaviour matrices

### 1. Missing punch (`MISSING_PUNCH`)

| Behaviour | Result | Evidence |
|---|---|---|
| Reuses the incomplete-day detector | Reads the stored `INCOMPLETE` status; does not recompute | code |
| Existing 10:00 reminder job unchanged | Yes; no diff to the attendance reminder code | `git diff` of the automation commits |
| No duplicate e-mail | Adds none; the existing e-mail and the new in-app note can both reach an employee (documented in the card text) | `test_missing_punch_tells_the_employee_and_manager_and_queues_no_email` |
| Recipients | Employee (own login) and/or reporting manager at the business date; at least one must be chosen | tests |
| Duplicates | One note per employee per day; one per manager per day; the same missing day is repeated daily while inside `lookback_days` (F-11) | idempotency tests |
| Company timezone and date | Window is business date minus N days to yesterday (today excluded) | code |
| Edge cases not tested | inactive or terminated employee (excluded by SQL, untested), locked day, employee without login | gap |

### 2. Repeated absence (`ABSENCE_PATTERN`)

| Behaviour | Result |
|---|---|
| Reuses `PatternAlertService` read-only | Yes |
| "Consecutive" absence | Not implemented; the service counts absences in a window (recorded decision, "repeated absence") |
| Working days, holidays, weekly off, approved leave | Inherited from `AttendanceSummaryService` rules; never tested through this template |
| Employee status | Inherited from the dashboard population; not tested here |
| Duplicates | One note per manager per ISO week (`period = _week`) |
| Recipients | Reporting manager only; employees with no manager are dropped silently (F-07) |
| Tests | `test_absence_pattern_goes_to_the_manager_once_a_week`, `..._can_include_the_same_weekday_habit` |

### 3. Pending approval (`PENDING_APPROVAL`)

| Behaviour | Leave | Overtime | Regularisation |
|---|---|---|---|
| Pending status used | `SUBMITTED` | `PENDING` | `SUBMITTED` |
| Age column | `submitted_at` | `created_at` | `submitted_at` |
| Reviewer resolution | current stage via `_stage_reviewers` | same | same |
| Decided requests excluded | yes (status filter) | yes | yes |
| Reminder changes the request | no (verified by comparing statuses) | no | no |
| Retry duplicates | none (execution key plus notification dedupe) | none | none |
| Link | `/app/leave-applications/<id>` | `/app/overtime/<id>` | `/app/regularizations/<id>` |

Reassigned approver: the reviewer is resolved at run time, so a reassignment is honoured at the next sweep, but the key is request plus ISO week, so the new approver is not told in the same week (F-06). The requester is excluded as a reviewer. The reminder is marked read when the request is decided (`settle`). Tests: `test_pending_approvals_remind_the_current_reviewer_and_change_nothing`, `test_kinds_can_be_switched_off`, `test_the_reminder_is_marked_read_when_the_request_is_decided`.

### 4. Probation ending (`PROBATION_ENDING`)

| Behaviour | Result | Evidence |
|---|---|---|
| Uses `probation_end_date` | Yes, from `employment` | code |
| Lead time | `lead_days` 1 to 90; plus a 30-day "has passed" window; older dates ignored | `test_probation_reminders_go_to_the_manager_and_confirmers_once` |
| Missing date | `IS NOT NULL` excludes it silently | untested |
| Inactive employees | `is_active`, not deleted, joined, not past `last_working_day` | untested |
| Changed date | New period string, so a fresh reminder | `test_a_changed_probation_date_gets_a_fresh_reminder` |
| Recipients | reporting manager plus all `EMPLOYEE.CONFIRM` holders, minus the employee | tests |
| **Recipient scoping** | **Defect F-01**: confirm holders include branch-limited HR for other branches | code |
| Confirms the employee | never | code and tests |
| Deep link | web: `/app/employees/<id>` exists; mobile: falls back to `/app/employees` | CI mobile test |

## Reuse and compatibility of shared code

The two automation commits touch these non-automation source files only: `entrypoints/worker.py` (one import), `core/celery_app.py` (two Beat entries), `core/task_policy.py` (three classified tasks), `app.py` (router mount), `notification/types.py` (four types), `notification/approvals.py` (the reminder type added to an existing `settle()` call), `organisation/service.py` (`register_company` grants), `seed/bootstrap.py`, `nav-items.ts`, `app_notification.dart`. Attendance, leave, payroll, employee, email outbox, digest and termination-sweep modules are not modified by these commits. Their existing tests pass in the same CI run.


============================================================
=== END: docs/audits/automation-centre/BACKEND_IMPLEMENTATION_AUDIT.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/IMPLEMENTATION_ROADMAP.md ===
============================================================

# Implementation roadmap

Date: 29 Nov 2026. Estimates are for one engineer who knows this repo. They exclude device QA, code review wait, and the owner decisions. No work starts until those decisions and an explicit approval to implement.

The migration lives under `apps/api/alembic/`. `AGENTS.md` says a person merges that pull request. The agent must not merge it.

## Phase 1 — smallest production release (18 to 25 days)

Objective: a company can enable four notify-only templates and see whether they ran.

Scope: the engine in `AUTOMATION_ENGINE_ARCHITECTURE.md`, the four templates in `PREBUILT_AUTOMATION_TEMPLATES.md` marked V1, the web screens in `AUTOMATION_CENTRE_UI_UX_PLAN.md`. No event bus, no AI, no mobile screens, no payroll writes, no approval actions.

Backend:

- Module `hrms.modules.automation` (registry, service, runner task).
- Beat entry `automation.run_due` every 15 minutes, per-company fan-out, `session_scope(company_id=...)`.
- Templates call existing reads: incomplete days, pattern service, pending leave / overtime / regularisation queries, `probation_end_date`.
- Actions call `notify()` and `enqueue_email` with stable keys.
- New permission codes, company scope, branch-restricted callers refused (unless D3 changes).
- Notification type entries in `types.py`. Code change, not a migration.

Database:

- `automation_rule`, `automation_execution`, `automation_action_execution` as in `DATABASE_ARCHITECTURE_PROPOSAL.md`.
- RLS copied from a current tenant table. Test with the RLS harness.

Web:

- Nav item, dashboard, template form from `param_schema`, history, retry, dry-run test.
- Link to the existing digest settings. Do not move that switch.

Mobile: none. Employees receive the existing push when they have a device token.

Dependencies: decisions D1, D3, and D5. D4 (AI) is not required. D2 (retention) can default to 180 days and be changed later if the owner objects before build.

Security: the tests in `TESTING_STRATEGY.md` under integration, including cross-company and the worker role. Read `deliver_due` before copying the email sweep’s session pattern (D6).

Tests: the unit and integration list. A person clicks through on a staging company before any release. CI does not do that (`AGENTS.md`).

Documentation: short operator note on the 15-minute tick and the company timezone, next to the existing scheduler docs. Not a new handbook chapter in phase 1 unless the owner wants one.

Risks: double-send with `attendance.run_incomplete_reminders` (D1). Template version drift. Task duration on a large company, watched in logs, not load-tested here.

Acceptance:

- Each of the four staging scenarios in `TESTING_STRATEGY.md` passes once.
- A second tick does not send again.
- Company B cannot read company A’s rules or executions.
- Turning a rule off stops new sends.
- Probation run does not change employee status.
- Pending-leave run does not change leave status.
- No new dependency in `pyproject` or `package.json`.

## Phase 2 — more notify-only templates (12 to 18 days)

Objective: late arrival, low leave balance, leave return, payroll preparation reminder, missing salary-structure reminder, birthday to HR only. Still no business writes.

Backend: new template classes and any read method that does not already exist. If a read does not exist, add it on the owning module, not inside the runner as a copied formula.

Database: only if the unique `(company_id, template_code)` constraint is dropped so a company can have two instances. That is optional and needs D3’s branch story. Otherwise no migration.

Web: the same form renderer. New cards. A deterministic warning if missing-punch and correction-reminder would both email the employee. No model.

Mobile: still none.

Acceptance: each new template has the same idempotency and RLS tests. Payroll templates’ bodies contain no amounts. Birthday does not default to all employees.

Event outbox is not phase 2 unless a template truly cannot be a sweep. Leave-submitted notices already exist. Do not add a bus to duplicate them.

## Phase 3 — mobile read and optional AI draft (8 to 12 days, plus an AI review)

Objective: a manager or HR admin can see failures on the phone. An optional draft fills the form and cannot enable the rule.

Mobile: `GET` rules, executions, stats. No `PUT`. Settings entry gated by `AUTOMATION.VIEW`.

AI: only after the owner accepts the provider and the data boundary in `AI_ASSISTED_AUTOMATION_ASSESSMENT.md`. Default off. Validation is the same Pydantic model.

Human actions (reassign approver, start onboarding) stay out until a separate design shows the existing service being called from a button a person presses, with that service’s current permission checks. They are not phase 3 by default.

## Explicitly later, not scheduled

- Contract expiry, training, exit checklists: blocked on product data that does not exist.
- Automatic confirm, approve, or pay: not on the roadmap.
- WhatsApp or SMS: no provider.
- One crontab per company or per rule: rejected. The tick plus a local-time predicate stays.

## Suggested order of work inside phase 1

1. Schema, RLS, empty module, permissions, one no-op rule.
2. Execution and idempotency with a fake template that only writes the execution row.
3. Probation template (simplest read) end to end, including the web form.
4. Missing punch, after D1, including the double-send test.
5. Absence pattern.
6. Pending approvals across three modules.
7. History, retry, stats, staging pass.


============================================================
=== END: docs/audits/automation-centre/IMPLEMENTATION_ROADMAP.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/PHASE_1_1_IMPLEMENTATION_PLAN.md ===
============================================================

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


============================================================
=== END: docs/audits/automation-centre/PHASE_1_1_IMPLEMENTATION_PLAN.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/PHASE_1_1_EXECUTION_LOG.md ===
============================================================

# Phase 1.1 execution log

Local work only. No staging, production, VPS, live FCM or real notification activity. Nothing staged or committed (no authorisation was given). Test databases were disposable: a scratch database on the local Docker Postgres (`hrms_automation_fix`, created and dropped by this work, never `hrms_dev`), and throwaway Postgres 16 and Redis 7 containers on the QA ports 127.0.0.1:15432 and 16379 that the strict migration tests require. "Executed" below means a command was run in this session and its output read.

## Gate 0: repository and environment (done)

| Item | Result |
|---|---|
| Repository root | `/media/varun/varun29/work/staff-spectrum/HRMS` (the session folder `varun28` is an empty stale mount) |
| Branch, HEAD | `test`, `601b2398fa43aeb5af3132700b2e387be624e43b`; equals `origin/test`; 0 ahead, 0 behind |
| PR #81 | OPEN, not merged, merge state CLEAN; CI 6 of 6 green at that head |
| Working tree at start | 61 entries: 26 modified, 35 untracked, 0 staged. 49 are the unrelated shift, schedule, roster, mobile attendance and other work (identical to the set recorded after the audit); 12 are the previous audit's documents in `docs/audits/automation-centre/` |
| Stashes, extra worktrees | none |
| Overlap with files this phase edits | none: no dirty file is under the automation module, notification module, `celery_app.py`, alembic, the automation web page and components, nav, web e2e, mobile notifications, `.github` or `infra` |
| Existing monitoring architecture found | Prometheus (`infra/monitoring/prometheus/prometheus.yml`, `alerts.yml`, `alerts.test.yml`), Grafana dashboards generated by `generate_dashboards.py`, the host monitor `infra/monitoring/hrms_monitor.sh` fed by `python -m hrms.ops.job_health` and structured logs, `/metrics` assembled in `core/observability/scrape.py`, catalogues in `docs/operations/`. Phase 1.1 extends these; it adds no parallel system |
| Playwright | `apps/web/playwright.config.ts` and `e2e/` exist; they require the disposable browser stack (`docs/testing/qa_harness/browser_stack.sh`, isolation proof, database port 15433); Chromium builds are installed locally |

Findings re-verified against the source before any change: F-01 (probation recipients from `permission_holder_user_ids`), F-02 (CI migration job runs `test_attendance_r2_migrations.py` only), F-03 (`engine._key` embeds `template.version`), F-04 (`unknown_template` and `invalid_params` only counted and logged), F-05 (no Automation entry in `alerts.yml`, `hrms_monitor.sh` or the dashboards), F-09 (`lookups.company_tz_name` returns `UTC` when blank), F-10 (private `_stage_reviewers` import), F-12 (lease 1200 s, task hard limit 1800 s). All confirmed.

New finding at Gate 1: in CI only `test_attendance_r2_migrations.py` runs as a migration test. `_QA_SANDBOX_ONLY` marks five more migration files as skipped without the strict sandbox, and the migration job's command names only the r2 file, so `test_b13_migrations.py`, `test_shift_tenant_fk_migrations.py`, `test_shift_name_unique_migration.py` and `test_user_branch_access_migration.py` never run in CI. Run locally in strict mode in this session: 36 passed and 1 failed (`test_shift_tenant_fk_migrations.py::test_m7_role_subject_to_rls_is_refused`, an `OperationalError`, cause not investigated). Reported only; not in scope.

## Gate 1: F-01 and F-02 (done)

See `SECURITY_FIXES.md` (F-01) and `MIGRATION_TESTING.md` (F-02) for the detail.

Files changed: `modules/automation/lookups.py` (two helpers), `modules/automation/catalogue.py` (probation recipients), `tests/integration/modules/automation/support.py` (`branch_ids`), new `test_probation_scoping.py` (11 tests), new `tests/integration/migrations/test_automation_migration.py` (8 tests), `tests/integration/migrations/conftest.py` (a guard floor for the new file), `tests/conftest.py` (sandbox-only list), `tests/unit/core/test_migration_test_guards.py`, `.github/workflows/ci.yml` (the new file added to the strict migration command).

Results executed: probation scoping 11 passed; against the pre-fix `catalogue.py` 8 of those 11 fail (restored afterwards), so the tests do detect the defect. Migration: new file 8 passed in strict mode; the CI combination (r2 plus the new file plus the guard unit tests) 40 passed; the guard fails the run if the new file is dropped from the command (32 passed, "only 0 automation migration tests passed; at least 8 are required"). Ruff, ruff format and mypy clean. Automation integration, security, unit, seed and guard tests together: 123 passed.

## Gate 2: F-03 and F-04 (done)

Decision recorded in `IDEMPOTENCY_AND_VERSIONING.md`: the version leaves the idempotency key and becomes metadata, and a rule saved under another version is switched off, audited and flagged until an administrator turns it on again; every other reason a rule cannot run leaves one visible marker per rule, reason and day.

Files changed: `modules/automation/engine.py`, `service.py`, `schemas.py`; tests `test_versioning_and_invalid_rules.py` (new, 17 cases), `test_engine.py` and `test_api.py` (updated for the renamed counter, the new key functions and the audit `before`); web `types.ts`, `labels.ts`, `template-card.tsx`, `page.tsx`, `page.test.tsx`.

Results executed: automation integration, security and unit tests 125 passed; web automation page tests 32 passed; typecheck and eslint clean on the automation files; ruff, ruff format and mypy clean. Existing behaviour that changed on purpose: the run summary counter `timezone_skip_recorded` is now `rule_skip_recorded`; the key functions lost their `template` argument; `GET /stats` now also lists outdated rules.

## Gate 3: F-05 monitoring and the operator runbook (done)

See `MONITORING_AND_ALERTING.md` and `OPERATOR_RUNBOOK.md`. The existing monitoring architecture (Prometheus rules with promtool tests, generated dashboards, `hrms_monitor.sh`, `job_health`, `docs/operations/`) was extended, not duplicated.

Files changed: `core/observability/metrics.py` (four automation metrics registered, three labels allowed), `core/observability/scrape.py` (three gauges), `core/celery_app.py` (two heartbeat keys), `ops/job_health.py` (three checks), `modules/automation/engine.py` (sweep duration, DEAD counted once, `automation.sweep_unhealthy`), new `modules/automation/heartbeat.py`, `modules/automation/tasks.py`; `infra/monitoring/prometheus/alerts.yml` (13 rules) and `alerts.test.yml` (15 cases), `infra/monitoring/hrms_monitor.sh` (2 checks), `infra/monitoring/grafana/generate_dashboards.py` and the regenerated `hrms-d-hrms-operations.json` (7 panels), `docs/operations/OBSERVABILITY_ALERT_CATALOG.md`, `OBSERVABILITY_DASHBOARD_CATALOG.md` and `OBSERVABILITY_RUNBOOK.md` (the repository's own tests require a catalogue row and a runbook anchor for every alert); tests `tests/unit/modules/automation/test_monitoring.py` (new), `tests/integration/modules/automation/test_monitoring_signals.py` (new, 6 tests), `tests/unit/ops/test_host_monitor.py`, `tests/unit/core/test_task_hardening.py` (its Redis fakes now include fresh automation heartbeats, because `job_health` reports them).

Results executed: `promtool check rules` SUCCESS (49 rules); `promtool test rules` SUCCESS (a deliberately wrong series made it FAIL); unit tests in a clean environment 3352 passed, 18 skipped, 0 failed; automation, core integration and security tests 231 passed, 1 skipped, 2 failed (`test_storage.py` round-trip and presigned URL: they need the MinIO S3 service that CI provides and my clean environment did not configure; unrelated to this work); ruff, ruff format, mypy and the import contract clean. The heartbeat stages and `job_health` were also driven against a real local Redis (stages fail, then pass one by one, tick that queued 0 fails, TTL 86 400 s). A real Celery Beat and worker were not run.

## Gate 4: P2 correctness and web (done)

F-06 one subject per reviewer; F-07 ten edge-case tests (four product decisions recorded, none taken); F-08 nav gating, history date range (new `date_from` and `date_to` on the executions API), retry confirmation, a keyboard-reachable scroll region (the execution detail view was judged unjustified: the history row has every field); F-09 no UTC fallback; F-10 public batched helper `pending_reviewers` (680 queries to 18 on the fixture, same answers); F-11 documented and pinned, not changed; F-12 lease renewal every 30 s with a worker that loses its lease stopping at once (`acks_late` evaluated and rejected). Mobile: 11 tap-flow tests (signed-out wait, killed-state launch, once-only use, probation to the employee list, five unusable destinations).

Files: `catalogue.py`, `lookups.py`, `engine.py`, `service.py`, `schemas.py`, `router.py` (automation module); web `history-panel.tsx`, `template-card.tsx`, `page.tsx`, `nav-items.ts`, `sidebar-nav.tsx`, `labels.ts`, `types.ts` and tests; new tests listed in `TEST_RESULTS.md`.

## Gate 5: full local verification (done, Playwright excluded by decision)

See `TEST_RESULTS.md`. API unit 3352 passed; whole integration and security suite 2951 passed, 89 skipped (88 sandbox-only, 1 destructive), 1 xfailed, 0 failed; strict migration set 40 passed; promtool check and tests pass; web 1334 passed with a clean typecheck and build; mobile analyzer clean and 1664 passed. Playwright was **not** run: the repository's harness cannot start on this machine, and a replacement local stack was abandoned at the owner's instruction (its files were deleted). A tracked file, `apps/web/tsconfig.json`, was modified by a web build (not by hand) and was restored.

## Gate 6: final readiness

See the final report in the chat and `REMAINING_ISSUES.md`. Git at the end: branch `test`, HEAD `601b239`, 0 staged, nothing committed; the previously dirty 49 unrelated entries are unchanged (checked against the list recorded after the audit); PR #81 open and unmerged. Scratch resources removed at the end of the session: throwaway Postgres, Redis and MinIO containers, the scratch databases, the temporary worktree and the stale API process.


============================================================
=== END: docs/audits/automation-centre/PHASE_1_1_EXECUTION_LOG.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/PHASE_1_2_EXECUTION_LOG.md ===
============================================================

# Phase 1.2 execution log

Local work only. No VPS, staging, production, real FCM or real notification. Nothing staged or committed. Work proceeds gate by gate; each gate stops for approval.

## Gate 0: baseline (done, 1 Dec 2026)

Repository `/media/varun/varun29/work/staff-spectrum/HRMS` (the session folder `varun28` is a stale empty mount). Branch `test`, HEAD `dfb84c5` (Phase 1.1), equal to `origin/test`; 0 staged, 26 modified and 24 untracked entries that are unrelated shift, attendance, organisation and mobile work. PR status could not be queried (`gh` fails inside the sandbox); the last recorded state is PR #81 open as of `601b239`. `IMPLEMENTATION_STATUS.md` and `REMAINING_WORK_AND_ROADMAP.md` are stale (they describe `601b239`); Phase 1.1 closed most of their findings. All historical P0 and P1 findings were re-confirmed against source before any change.

## Gate 1: scale and batching (implemented locally, awaiting review)

Design: `SCALE_AND_BATCHING_DESIGN.md`. Files changed: `engine.py`, `templates.py`, `catalogue.py` (automation module); `test_batching.py` (new), `test_engine.py` (one superseded test removed); web `labels.ts`, `run-status-badge.tsx`, `template-card.tsx`, `history-panel.tsx`, `labels.test.ts` (new); `OPERATOR_RUNBOOK.md`, `RELEASE_CHECKLIST.md` wording. No migration, no change to `service.py`, `tasks.py`, metrics or alert rules (Gate 2).

**Incident, disclosed.** While preparing the disposable database I ran `alembic upgrade head` once with `DATABASE_URL` pointing at the scratch database, but the repository's `.env` sets `MIGRATIONS_DATABASE_URL`, which `alembic/env.py` prefers, and it points at `hrms_dev`. That one run applied the already-committed revision `20261126090000` (the Automation Centre tables and the two permissions) to the **shared `hrms_dev` database**, which was at `20261125090000`. It was additive and is the same revision CI applies; nothing was dropped or altered and no data was touched. It was not reverted (a downgrade would itself be a change to that database and drops the permission grants); the decision is left to the owner. The scratch database was then migrated correctly with `MIGRATIONS_DATABASE_URL` set explicitly, and every later command exports it. No Python test ran against `hrms_dev`.

**Environment.** Scratch database `hrms_p12_scratch` (owner `hrms`, extensions and the `hrms_app` default privileges applied) on the local Postgres container, and a throwaway Redis `p12-redis` on 127.0.0.1:6391. Provider secrets from `.env` were overridden to empty and face providers disabled for every run. Environment file: scratchpad `env.sh` (not in the repository).

## Gate 1 remediation (done, awaiting review)

Plan approved; decisions taken as proposed (24 h expiry window, "people notified" per subject, provisional dry-run bounds, `attendance/patterns.py` touched, throwaway MinIO, synthetic data in a disposable database). Files: `engine.py`, `catalogue.py`, `service.py`, `schemas.py`, `attendance/patterns.py`; web `labels.ts`, `types.ts`, `history-panel.tsx`, `rule-dialog.tsx`, `labels.test.ts`; new tests `test_template_paging.py`, `test_sweep_lifecycle.py`, `test_bounded_lookup.py`, `test_absence_paging.py`; docs `SCALE_AND_BATCHING_DESIGN.md` (corrected), `OPERATOR_RUNBOOK.md`, new `QUERY_PLAN_EVIDENCE.md`, `MIGRATION_TARGET_GUARD_PROPOSAL.md`. **No migration was created or run; `alembic/env.py` is unchanged; `hrms_dev` was not touched by this work** (its earlier additive revision `20261126090000` is as reported before).

Disposable infrastructure: databases `hrms_p12_scratch` and (dropped afterwards) `hrms_p12_plans`; throwaway containers `p12-redis` (127.0.0.1:6391) and `p12-minio` (127.0.0.1:19000). Every migration command exported `MIGRATIONS_DATABASE_URL` and checked the database name first; `hrms_p12_plans` was migrated that way.

Incidents, all local and disposable: concurrent test runs on one scratch database (invalid, see test results); the root disk reaching 100% (own synthetic data; resolved by dropping `hrms_p12_plans`); the session's temporary files and containers were lost once when the session ended and were recreated. The 2.3 GB-class data of the earlier scratch runs remains in `hrms_p12_scratch`.


## Gate 1 remediation, second pass

Preflight re-verified before any change: repository `/media/varun/varun29/work/staff-spectrum/HRMS`, branch `test`, HEAD `dfb84c5` equal to `origin/test`, 0 staged, 0 stashes, 41 modified and 35 untracked entries (the 26 and 24 that predate Gate 1, plus Gate 1's own); scratch database `hrms_p12_scratch` and throwaway Redis (6391) and MinIO (19000) up; effective database target printed before every run; `hrms_dev` still at revision `20261126090000`, not touched.

Added this pass: housekeeping for every company (suspended included), chunked alert reads for very large teams, `matching_dates` / `alert_sort_key` in `attendance/patterns.py` with an equivalence test against the verbatim original loop, "already done earlier" and "waiting" in the History line, query plans at 100k and 1M inside the scratch database (synthetic rows removed afterwards).

Incidents: the throwaway containers and the session's temporary files were lost again when the session ended and were recreated; one verification call was interrupted and re-run. No data outside the scratch database and the throwaway containers was touched.


## Gate 2: rule-level observability (implemented locally, awaiting review)

Authorised after Gate 1 acceptance (local). Decisions carried in: the leave partial index is deferred (no migration), the migration-target guard is a separate future task, and Alembic was not touched. Preflight re-verified: branch `test`, HEAD `dfb84c5` equal to `origin/test`, 0 staged, 0 stashes, `hrms_dev` still at revision `20261126090000` and not touched.

Audit first (details in `RULE_LEVEL_MONITORING.md` section 1): the existing automation metrics, three Redis heartbeat gauges, 13 rules, one dashboard, the host monitor and an Alertmanager block that was commented out were reused; the gaps were rule-level exceptions, sweep errors, creation failures, retries, closed-unfinished checks, run events, stalled continuation, scheduler-versus-worker, and any route to anyone.

Added: six counters and three gauges (`core/observability/metrics.py`, `ops/job_health.py`, `core/observability/scrape.py`, `modules/automation/engine.py`, `heartbeat.py`); eleven alert rules (nine automation, two about alert delivery) with 15 promtool tests; the Alertmanager configuration, an operator example with placeholders only, a local stub receiver, a synthetic metrics target and a loopback end-to-end harness (`infra/monitoring/alertmanager/`); Prometheus wired to Alertmanager and a scrape job for it; Alertmanager in the optional compose file; 14 new panels on the existing operations dashboard (generated); two log checks in `hrms_monitor.sh`; runbook sections 18.5 to 18.10 and 19, the alert catalogue and dashboard catalogue, `ALERT_DELIVERY.md`, `RULE_LEVEL_MONITORING.md`.

**Download, with your approval:** `quay.io/prometheus/alertmanager:v0.27.0` (106 MB on disk) was pulled so the configuration could be validated with `amtool` and routing, grouping and inhibition tested against a real Alertmanager. No other download. No real destination, address or webhook was used; the only receiver is a stub on loopback.

Findings and fixes during the work: two existing policy tests rejected my first alert drafts (a runbook anchor was missing for the delivery alerts; an expression contained the word `company` inside the task name); both were satisfied by changing the alerts (an anchor in the existing runbook, a task regex), not by weakening the tests. The harness needed three fixes of its own (container read permission on the temp directory, a grouping scenario that cleared the receiver too early, and the right Alertmanager series for refused requests).

Incidents: my own `pkill -f` once matched its shell and killed a command (nothing else affected; no destructive effect); the session's temporary files and throwaway containers were lost between turns and recreated. The disk stayed near full (about 5.7 GB free) throughout.


============================================================
=== END: docs/audits/automation-centre/PHASE_1_2_EXECUTION_LOG.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/EXECUTION_SEQUENCE.md ===
============================================================

# Automation Centre — Phase 1 execution sequence

Date: 29 Nov 2026. Status: plan approved; G0 and G1 complete (results in the "Gate results" section). Templates and UI have not been started.
Approved decisions: **no email action in Phase 1** (not built, not disabled, not exposed in UI or API), D1 (no duplicate missing-punch email), D2 (180 days), D3 (company-wide admins only), D4 (no AI), D5 (one notification type per template).

## Ground rules (from the approval and `AGENTS.md`)

- Work only in `/media/varun/varun29/work/staff-spectrum/HRMS` on branch `test`. The session folder `varun28` is a stale mount.
- 50 files are already modified and uncommitted (attendance schedule, organisation, mobile). They are not mine. I will not touch, stage, revert or format them. I will list my own files by name at every gate so they can be told apart.
- No `git add`, no commit, no push, no VPS, no production migration, no new dependency.
- The Alembic revision is a person-merge path (`apps/api/alembic/`). I write it and run it only against a local/throwaway database.
- Existing hardcoded jobs, the digest settings page, and the `email_outbox` code are not edited. The only existing files I expect to touch are listed under "Existing files touched".

## Facts checked in the code that shape the plan

1. **RLS pattern** to copy: `20261125090000_attendance_digest_setting.py`: `ENABLE` + `FORCE ROW LEVEL SECURITY`, policy `tenant_isolation USING (company_id = current_setting('app.company_id', true)::uuid)`, `GRANT … TO hrms_app`. Latest revision is `20261125090000`, so mine chains from it.
2. **`email_outbox` has no row-level security.** The migration defines no policy, and `_claim_batch` / `deliver_due` open a plain session with no company set. Delivery therefore works without a tenant context, but the tenant boundary is only whatever the enqueuer wrote into `company_id`. This is the mandatory item 5 check. It is Gate 0 below, and the email action stays off until it passes.
3. **`notify()`** runs in the caller's transaction inside a SAVEPOINT and swallows failures. It returns a count, not ids. The `notification` row's unique `dedupe_key` gives a second idempotency layer. The notification id for `automation_action_execution` must be looked up by `dedupe_key`.
4. **Beat has no leader election**, and the task policy test (`tests/unit/core/test_task_retry_policy.py`) fails for any task not classified in `IDEMPOTENT_TASK_OPTIONS` or `NO_RETRY_TASKS`. My tasks send messages, so they go in `NO_RETRY_TASKS` with a reason. Retry is handled by my own state machine, not Celery.
5. Digest settings page is `apps/web/src/app/app/attendance-digests/page.tsx`, with its client in `src/lib/attendance/digest-settings.ts` and nav in `components/layout/nav-items.ts`. These are the templates for the web work.

## Migration plan

One revision `20261126090000_automation_centre.py`, `down_revision = "20261125090000"`. Additive only.

| Table | Key points |
|---|---|
| `automation_rule` | PK `id`; `company_id` FK; `template_code`; `template_version`; `enabled` default **false**; `params` JSONB with a size CHECK (≤ 4 KB); `version` int for `If-Match`; `created_by`/`updated_by` FK `user` ON DELETE SET NULL; `UNIQUE (company_id, template_code)`; index `(company_id, enabled)` |
| `automation_execution` | PK `id`; `company_id`; `rule_id` FK (RESTRICT); `idempotency_key` **UNIQUE**; `subject_type`, `subject_id`; `status` CHECK in `PENDING, RUNNING, SUCCEEDED, PARTIAL, FAILED, SKIPPED, DEAD`; `attempt` int CHECK ≥ 0; `lease_token`, `locked_until` (concurrency lease); `skip_reason`/`failure_code` (short codes, no free text); `trace` JSONB size-capped; `business_date`; timestamps; index `(company_id, started_at DESC)`, `(rule_id, status)`, partial `(locked_until) WHERE status='RUNNING'` |
| `automation_action_execution` | PK `id`; `company_id`; `execution_id` FK ON DELETE CASCADE; `action_code` CHECK = `notify_in_app` only; `status` CHECK `PENDING, SUCCEEDED, FAILED, SKIPPED`; `UNIQUE (execution_id, action_code)`; `notification_id` nullable (no `email_outbox_id` column); `failure_code` |

- RLS identical to the digest migration on all three. `SET LOCAL lock_timeout = '5s'`, `IF NOT EXISTS`.
- Permission seed: `AUTOMATION.VIEW` and `AUTOMATION.MANAGE`, granted by a data step in the same revision to the company-admin default role only, following how `20261029090000_hr_admin_calendar_grants.py` seeds grants. **Not** granted to HR branch roles. I will copy the exact seeding style from that file at implementation time. If permissions are code-registered rather than seeded, the revision only inserts grants.
- Retention: a daily task deletes `automation_execution` rows older than 180 days per company, inside that company's RLS session. Cascade removes action rows.
- **Downgrade:** `DROP TABLE` the three tables in reverse order and delete the two permission rows and their grants. Data in them is lost, which is acceptable because they hold only history and rule config.
- Verification: apply on a throwaway Postgres (compose DB or a fresh container), run `upgrade`, `downgrade`, `upgrade` again, confirm RLS blocks a cross-company select as `hrms_app`. Production is never touched.

## Backend order (module `hrms.modules.automation`)

Each step has its own tests and ends in a green gate.

**B1. Schema and models.** Migration, SQLAlchemy models, repository. No behaviour.
**B2. Template registry.** Code-only `AutomationTemplate` base: `code`, `version`, `param_schema` (Pydantic), `list_subjects(session, company, params, business_date)`, `build_message(subject)`, `default_recipients`. Message copy lives in code. Params schema forbids extras and any user-id list.
**B3. Engine with a fake template (no real messages).** Runner that:
  - `automation.run_due` (fan-out, Beat every 15 min) → `dispatch_per_company`. `automation.run_company(company_id)` opens `session_scope(company_id=…)`. No bypass role.
  - Skips a company with no timezone (logged, counted). A rule runs when company-local time ≥ `params.local_time` and no execution exists for that business date.
  - **Concurrency:** claims an execution row with `INSERT … ON CONFLICT (idempotency_key) DO NOTHING`, then takes a lease with `UPDATE … WHERE status IN (PENDING, FAILED) AND (locked_until IS NULL OR locked_until < now()) RETURNING`. A second Beat or worker gets zero rows and exits. A crashed worker's lease expires and the next tick takes over. Key shape: `rule_id:template_version:subject_type:subject_id:period`.
  - **Retries never repeat finished actions:** each action has its own row with `UNIQUE (execution_id, action_code)`. A retry skips any action already `SUCCEEDED` and only performs `PENDING`/`FAILED` ones. Max 3 attempts, then `DEAD`.
  - **Dry-run:** a separate code path that calls only `list_subjects` and `build_message`. It never receives a session able to write, never calls `notify` or the outbox, writes no execution rows, is capped at 50 subjects. A test patches `notify` and the outbox enqueue to raise, then runs dry-run.
  - Registered in `NO_RETRY_TASKS`; Beat entry added to `celery_app.py`.
**B4. Actions.** One action only: `notify_in_app`, over the existing `notify()` with the execution key folded into `dedupe_key`; the notification id is read back by dedupe key. The existing push follow-on is reused as is. Recipients are resolved by the existing helpers (`employee_user_id`, reporting manager, `reviewer_user_ids_for_employee`). There is no email action: the action table's CHECK constraint accepts only `notify_in_app`, the API has no action list, and the UI has no channel choice. The outbox, its worker, the digests and the incomplete-day job are not modified.
**B5. Templates, one at a time** (notification type added to `types.py` per D5):
  1. Probation lead time — reads `probation_end_date`; never calls `confirm_employee`.
  2. Missing punch — reads the existing incomplete-day detector; **in-app/manager only**, no employee email (D1); test asserts no `email_outbox` row is created.
  3. Consecutive absence — reads `PatternAlertService`; no attendance formula recomputed.
  4. Pending approval age — leave, overtime, regularisation; reminder only; test asserts the status column is unchanged. Status strings read from each module.
**B6. API.** Router with `AUTOMATION.VIEW`/`MANAGE`: list templates, get/upsert rule (`If-Match`), enable/disable, dry-run, list executions, retry, stats. Company-scoped; a branch-restricted caller is refused. Cross-company ids return 404. Every create/edit/enable/disable/retry writes `AuditService` with before/after of params only.
**B7. Retention task** and Prometheus counters (executions by status, skipped, dead, run duration).

## Frontend order (`apps/web`)

Starts only after Gate 3 so it builds against a real API.

**F1.** Typed client in `src/lib/automation/` (mirrors `digest-settings.ts`).
**F2.** Nav item and route `app/app/automation/`, hidden without `AUTOMATION.VIEW`; link to the digest page.
**F3.** Template library cards with status.
**F4.** Rule form generated from `param_schema` (number, time, recipient token). Time field states company timezone and "up to 15 minutes late". Enable is a separate confirm step.
**F5.** Dry-run panel, clearly labelled "nothing is sent".
**F6.** History table with filters, status chips, retry (only on `FAILED`).
**F7.** Tests (vitest, plus the existing Playwright style where the digest page has one).

## Testing gates (I stop and report at each)

| Gate | After | Must pass before continuing |
|---|---|---|
| **G0** | Pre-flight, no code | Read `enqueue_email` and the outbox insert; confirm what `company_id` it records and whether anything can send to an address outside the company. Decide whether the email action stays off. Run the existing API unit tests for notification, task policy, and RLS to record the baseline. Report the baseline failures so they aren't blamed on me. **Done; see Gate results** |
| **G1** | B1 migration | Up/down/up on a throwaway DB; RLS cross-tenant test as `hrms_app`; FORCE RLS confirmed; existing suites unchanged |
| **G2** | B2–B4 engine | Idempotency (second tick sends nothing), concurrent-claim test (two workers, one winner), crash/lease takeover, retry skips succeeded actions, dry-run sends nothing, worker sets `app.company_id`, no-timezone company skipped, task policy test green |
| **G3** | B5–B7 templates, API | Each template: correct subjects, no status change, no email for missing-punch, pending-approval leaves leave/overtime/regularisation statuses untouched, probation leaves employee status untouched; API permission, branch-refusal, cross-company 404, audit rows present, `If-Match` conflict |
| **G4** | F1–F7 web | vitest, lint, typecheck, `next build`; browser walkthrough in the built-in browser against a local API |
| **G5** | Final | Full API and web checks per `.github/workflows/ci.yml`; regression run of attendance, leave, payroll, notification, digest suites; `git status` diff showing only my files added and the 50 pre-existing changes untouched; no new entry in `pyproject.toml` or `package.json` |

## Existing files touched (small, additive)

`core/celery_app.py` (one Beat entry), `core/task_policy.py` (classify the new tasks), `notification/types.py` (four types), `core/rbac` registration for the two permissions, API router mount, `components/layout/nav-items.ts`. I will check each is not already among the 50 modified files before editing, and tell you if one is.

## Rollback

- **Fast, no deploy:** every rule is created `enabled = false`, and an admin can disable any rule from the screen; the runner only reads enabled rules, so a disabled rule stops sending at the next tick. There is no global kill switch (owner decision). An emergency stop for all companies is removing the `automation.run_due` Beat entry and restarting Beat.
- **Code:** Beat entry and router mount are two small removals; the module is self-contained.
- **Schema:** downgrade drops the three tables. Safe because nothing else references them. Notifications and outbox rows already created stay (they are normal rows).
- **No effect on existing behaviour** when no rule is enabled or the tables are empty.

## Stop-and-report triggers

I will stop and ask rather than work around: the email outbox cannot be confirmed tenant-safe (email action stays off, in-app continues); permissions cannot be seeded without changing existing role logic; a needed existing file is among the 50 uncommitted ones; a required read (incomplete-day, pattern, approval age) cannot be called without duplicating a formula; or the baseline test suite is red in areas I depend on.

## Decisions recorded

1. **No global kill switch.** Rollback is per-rule disable, or removing the Beat entry.
2. **Permissions:** Admin gets `AUTOMATION.VIEW` and `AUTOMATION.MANAGE`. HR gets `AUTOMATION.VIEW` only: library, history, stats and dry-run, with company-wide scope (a branch-restricted HR is refused, as before). HR cannot create, edit, enable, disable or retry. If HR should be able to do more, that is a third permission added later, not a change to this phase.
3. **Run time:** `params.local_time` is a time of day in the company timezone, checked every 15 minutes, so a run can start up to 15 minutes late. This is shown on the form. A shorter tick costs more scheduler load for no real benefit on morning reminders.

## Email: deferred to a separate phase

Gate 0 found `email_outbox` has no row-level security, a nullable `company_id`, and no recipient-ownership check, so tenant safety for an automation email would rest on application code alone. Email is therefore excluded from Phase 1 entirely. Before it is reconsidered it needs: (1) recipient resolution inside the correct company's RLS session; (2) a mandatory non-null `company_id` on automation-generated records; (3) a deterministic `message_id` derived from the execution/action key; (4) recipient-company ownership validation; (5) tests run as `hrms_app`, not the BYPASSRLS owner. Adding it also needs a new migration to widen the `action_code` CHECK.

## G1 design record

**Migration** `apps/api/alembic/versions/20261126090000_automation_centre.py`, chained from `20261125090000`, additive.

- `automation_rule`: `UNIQUE (company_id, template_code)`, `UNIQUE (company_id, id)`, `enabled` defaults false, `params` JSONB capped at 4 KB, `version` for `If-Match`.
- `automation_execution`: `UNIQUE (company_id, idempotency_key)` (per company, so a duplicate error cannot probe another company's keys), status CHECK, a CHECK that RUNNING rows carry a lease token and expiry, `trace` capped at 2 KB, composite FK `(company_id, rule_id)`.
- `automation_action_execution`: composite FK `(company_id, execution_id)` ON DELETE CASCADE, action CHECK = `notify_in_app`, `UNIQUE (execution_id, action_code)`.

**Tenant isolation, three layers.** (1) `company_id NOT NULL`, ENABLE and FORCE RLS, `tenant_isolation` policy identical to the digest-settings table. (2) Composite foreign keys, so a child cannot reference another company's parent even for a role that bypasses RLS. (3) Least-privilege grants: the default privileges would give `hrms_app` DELETE everywhere, so the migration revokes and re-grants. `hrms_app` gets SELECT, INSERT, UPDATE on rules (no DELETE, rules are disabled, not deleted) and SELECT, INSERT, UPDATE, DELETE on executions and actions (retention only). Nothing for TRUNCATE.

**Permissions.** `AUTOMATION.VIEW` and `AUTOMATION.MANAGE` inserted into `permission`. Backfill to existing tenants, COMPANY scope, system non-deleted roles only, additive: `COMPANY_ADMIN` gets both, `HR_ADMIN` gets `AUTOMATION.VIEW`. **Open item:** tenants registered after this revision get no automation grants until `OrganisationService.register_company` (`organisation/service.py`) lists them. That file currently has someone else's uncommitted edits, so I have not touched it. I will make that small, separate edit only on your instruction, before G3.

**Rollback.** Downgrade deletes the two permissions and their grants, then drops the three tables in dependency order. Verified with tenants present. Loses rule configuration and history only.

**Runner tenant context.** Workers use `session_scope(company_id=...)`, which sets `app.company_id` for the transaction. The runner itself arrives in G2, which re-tests it under `hrms_app` end to end; G1 proves the mechanism and the database side.

## Gate results

**G0 (done).** Unit suite 3332 passed, 18 skipped. Integration/security subset 96 passed, 15 skipped. Disposable database `hrms_automation_p1` on the local Docker Postgres, Redis index 3. Local `apps/api/.env` needs `FACE_PROVIDER_COMPARISON_ENABLED=false` and `FACE_VERIFICATION_SHADOW_PROVIDER=disabled` set in the process environment for tests to load; CI has no `.env`.

**G1 (done, see report).** 18 new RLS and grant tests under `hrms_app` pass; regression subset 580 passed, 15 skipped; up, down and up again verified; existing policies and grants unchanged.

**G2 (done, see report).** Engine, task wiring, retention and a fake template. 29 new tests as `hrms_app` (24 engine integration, 5 task unit) pass; three deliberate breaks of the safeguards (dry run not read-only, no "already finished" check, no "action already succeeded" check) each made tests fail. Full regression: 3475 passed, 33 skipped. Existing files touched, additively: `entrypoints/worker.py` (one import), `core/celery_app.py` (two Beat entries), `core/task_policy.py` (three classified tasks).

Engine design notes: a subject's notification, action row and status commit in one transaction, so a crash leaves no half state; success is read back from the `notification` rows because `notify()` swallows failures and returns 0 for both "failed" and "already there"; the idempotency key uses the template's code version, not the rule's edit counter, so editing a rule does not re-send; a rule matching more than 2000 subjects sends nothing and is marked FAILED; the sweep lease is 20 minutes and a takeover after that is safe because delivery is claimed per subject.

**G3 (done, see report).** Four templates (`MISSING_PUNCH`, `ABSENCE_PATTERN`, `PENDING_APPROVAL`, `PROBATION_ENDING`), one notification type each, the API (`/v1/automation/...`), audit logging of every rule change and retry, and the `register_company` grants for new tenants. 78 automation tests pass (49 integration + 18 security + 5 unit + 6 earlier); regression 3516 passed, 33 skipped. Deliberate breaks of the redaction, the age filter and the self-exclusion each made a test fail.

Decisions taken during G3 that you should confirm:
- **Branch-limited HR sees counts, not people.** `AUTOMATION.*` is not in RBAC's branch-scoped prefixes, so a real HR_ADMIN would otherwise see every branch's names. HR_ADMIN and branch managers (who are not also company administrators) now get settings, run counts and statistics, but history rows and dry-run results carry no names or ids (`details_withheld: true`). A custom role holding `AUTOMATION.VIEW` is honoured as granted.
- **"Consecutive absence" is "repeated absence".** `PatternAlertService` counts absences in a window (default 30 days) against product-wide thresholds; it does not compute consecutive days and the template does not add a per-company threshold.
- **Pending-approval reminders are marked read when the request is decided**, by adding the reminder type to the existing `settle()` call in `notification/approvals.py` (one line).
- Files with other people's uncommitted edits that I touched: `organisation/service.py` (register_company grants only, as instructed).

**G4 (done, see report).** Web: `/app/automation` (Automation Centre) with a library of the four templates, a settings form generated from each template's parameter schema, preview (dry run), a separate confirmed "Turn on", immediate "Turn off", and a History tab with filters, pagination and retry. Nav item "Automation" under Administration, plus a link to the (unchanged) Attendance emails page. Web: 28 new tests; whole suite 1317 passed; typecheck clean; `next build` passes; the new files are lint-clean (the repo has 106 existing lint errors elsewhere, none in these files). A real-browser walkthrough was done against a local API running as `hrms_app` on the disposable database: set up, preview, save, turn on, a scheduler tick with one forced failure, History, Retry.

Two backend changes made because of G4: `company_timezone` is returned with each template (view-only HR cannot read `/companies/current`), and a manual retry that clears the last failing person now closes that day's "partly done" check (the walkthrough showed the "Needs attention" banner lingering until the next tick).

**G5 (done).** Full API suite on the disposable database: 6202 passed, 99 skipped, 1 xfailed, 1 failed (29m54s). The one failure was `test_registration_success_full_row_graph`, which pins the exact permission set of a new company administrator; it now lists `AUTOMATION.VIEW` and `AUTOMATION.MANAGE` (an intended consequence of the `register_company` change), and the whole `tests/integration/modules/organisation` directory passes (456). Ruff lint and format on the whole API, mypy on `src/hrms` (312 files) and import boundaries are clean. Web: 1317 tests, typecheck and `next build` pass. No dependency, lockfile or `.github` change. Alembic has a single head, `20261126090000`; up, down and up again verified. Not run: the Playwright end-to-end suites, the mobile app, and anything against staging or production.

Left for a person: the four `apps/mobile/test/fixtures/contract/organisation.Shift*.json` files were regenerated by the CI fixture-export check and now differ because of the uncommitted shift work, not automation; decide whether they belong with that work.

## Release-readiness audit (2026-11-30)

Read-only audit of PR #81 at head `ec340fd` (`test` → `main`, 38 commits, 100 files; `MERGEABLE`, merge state `CLEAN`). Method and boundaries: nothing was staged, committed, merged or deployed; no VPS or production access; the 50-odd uncommitted shift, mobile and docs files were not touched. The only thing executed was the migration chain against a **throwaway Postgres 16 container** (removed afterwards), never the shared dev database. "Evidence" below is one of: **CI** (GitHub Actions run 46347302614, head SHA confirmed `ec340fd`), **local** (run by me this session), **code** (read, not executed).

### 1. PR and migrations

| Check | Result | Evidence |
|---|---|---|
| Three migrations in the PR and order | `20261124090000` device_token → `20261125090000` attendance_digest_setting → `20261126090000` automation_centre, each `down_revision` = previous | code |
| One Alembic head | `20261126090000` only | local (`alembic heads`, and a scan of every `revision`/`down_revision`) |
| Fresh upgrade base → head | Passes, full chain, with the `hrms_app` role and extensions created first (as CI does) | local; CI "Alembic upgrade head" |
| Downgrade `-1` | Drops the three tables, removes both permissions and their grants | local |
| Re-upgrade over pre-existing roles | Backfill gave `COMPANY_ADMIN` view+manage, `HR_ADMIN` view only; soft-deleted, non-system and `BRANCH_MANAGER` roles got nothing | local |
| Down → up again | Clean, idempotent | local |
| RLS enabled **and forced** on all three tables | `relrowsecurity = t`, `relforcerowsecurity = t`, one `tenant_isolation` policy each | local; CI security tests |
| Composite tenant FKs | `(company_id, rule_id)` → rule and `(company_id, execution_id)` → execution, both on `(company_id, id)` unique keys | local |
| Runtime-role grants | rule: SELECT/INSERT/UPDATE; execution and action: + DELETE (retention only); no TRUNCATE | local |
| Two permissions | `AUTOMATION.VIEW`, `AUTOMATION.MANAGE` exist once each | local |
| Nothing weakened | The automation commit touches one migration file and no existing policy, grant or permission; the other two migrations are additive | code (`git show --stat`) |
| `organisation/service.py` | The PR commit changes 18 lines, all Automation (`register_company` grants + one import). The uncommitted diff in the working tree is shift-only (`ShiftVersion` import, SL-01 draft locking). **No shift work is in PR #81.** | code (`git show ec340fd` vs `git diff HEAD`) |

Notes: `device_token.user_id` is a single-column FK to `"user"`, which is a global table with no `company_id`, so a composite FK does not apply there; the table's own RLS covers isolation. The `.github/workflows/auto-merge.yml` guard treats `apps/api/alembic/` as sensitive, so PR #81 will **not** auto-merge and needs a person.

### 2. Permissions and seeding

- **Company administrator:** both permissions, COMPANY scope. Registration path (`register_company`) and migration backfill both verified (CI `test_new_companies_get_the_agreed_default_grants`; local backfill).
- **System HR:** `AUTOMATION.VIEW` only. Read endpoints 200, `PUT/enable/disable/retry` 403 (CI `test_view_only_user_can_read_but_never_change`).
- **API enforcement, not UI hiding:** every route depends on `require_permission` (`router.py`); manage routes use `manage_access`. A user with no permission is refused everywhere (CI test). Web hides buttons for view-only users, but that is only cosmetic.
- **Branch-limited HR:** `person_level_access` withholds names and ids from `HR_ADMIN` / `BRANCH_MANAGER` (unless also `COMPANY_ADMIN`); `details_withheld: true`. CI test `test_a_real_hr_administrator_sees_counts_and_settings_but_not_people`. Server-side, not UI.
- **Demo seeding:**
  - Companies created through registration (the way demo tenants are made): correct.
  - Existing tenants: correct via migration backfill.
  - **Defect D2:** the dev seed `apps/api/src/hrms/seed/bootstrap.py` builds its permission list from `B1`, organisation, employee, attendance, leave, onboarding and payroll only, and grants that list to the demo admin role. Automation is missing, so seeded demo company A/B admins get **no** Automation access on a fresh database. Minimal fix: add `*AUTOMATION_PERMISSIONS` to that list (the admin role then receives both; add a view-only grant for a demo HR role if one exists). Dev/demo only; not a production risk.
- **Small-group disclosure (finding D3, real):** redaction hides names and ids but not cardinality. A branch-limited HR administrator still sees (a) the exact company-wide `total` from a dry run, (b) one history row per affected person (template, business date, status, attempt), and (c) per-status counts in `/stats`. There is no minimum group size. A `total` of 1 for "Probation ending" or "Repeated absence" says that exactly one person in the company qualifies today; combined with what that HR already knows about their own branch it can identify the person or prove that someone in another branch is affected. Recommended minimal correction: for redacted callers, return only sweep (`RULE`) rows in history and replace dry-run `total` with "fewer than 5" below a floor of 5. This needs a product decision (below).

### 3. Test evidence and gaps

CI at `ec340fd`, all six jobs green: API lint/type/boundaries/unit/integration (unit 3332 passed, 23 skipped; integration + security 2854 passed, 81 skipped, 1 xfailed), migration job (32 passed), mobile analyze+test, web (177 files, 1309 tests; `/app/automation` builds), dependency scan, secret scan. The API run includes the automation test files (engine, API, templates, RLS, task unit), 72 test functions by my count. CI logs report totals only, so I cannot show per-test results, but the automation tests contain no skip or xfail markers.

**Not run, and no execution evidence exists for:**

| Gap | Status |
|---|---|
| Playwright end-to-end of the Automation workflows | No automation e2e spec exists; CI has no Playwright step at all (the two existing specs, policy-followers and work-calendar, are local-only). The earlier "real-browser walkthrough" was manual and local. |
| View-only HR in a real browser | Only vitest/jsdom (21 tests in `page.test.tsx`) plus API tests. Not run in a browser. |
| Push delivery of an automation notification | Wiring is sound by code (`notify` → `_queue_push` → `defer_until_commit`, fired by `session_scope` after commit) but no automation→push test exists, and real FCM was never exercised. Push is best-effort, at-most-once; `PUSH_PROVIDER` defaults to `disabled`. |
| Mobile notification regression | CI's existing mobile tests pass. Nothing exercises the four new types or their `action_url`. See defect D1. |
| Retry after partial action success | Covered by the engine's tests (`test_an_action_that_already_succeeded_is_not_sent_again`, `..._without_repeating_the_one_that_succeeded`) as part of the aggregate CI pass; not re-run by me. |
| Concurrent Celery Beat execution | Tests use in-process `asyncio.gather` against one database (`test_concurrent_schedulers_deliver_exactly_once`, `..._one_subject_sends_once`). Two real Beat/worker processes against Redis were never run. |
| Dry-run non-destructive behaviour | Covered by tests (`test_dry_run_sends_and_writes_nothing`, read-only transaction); not re-run by me. |
| Migration tests for the new revision | The CI migration job runs only `test_attendance_r2_migrations.py` plus a guard test. Downgrade and role backfill for `20261126090000` have **no automated test**; I verified them once by hand (section 1). |

### 4. Runtime and reliability review (code)

- **One run per rule per business date.** The sweep key is `rule_id:template_version:RULE:-:date` under `UNIQUE (company_id, idempotency_key)`. It is per **rule** per date, not per company per date; a company with four enabled rules has four sweeps a day. A `SUCCEEDED` sweep is never claimed again.
- **Database-backed locking.** Sweep claim by unique key plus `UPDATE ... WHERE status IN (...)`; each subject by `FOR UPDATE SKIP LOCKED`; the action row by `FOR UPDATE`. No Redis lock.
- **Lease expiry and recovery.** 20-minute lease. An expired `RUNNING` sweep is re-claimed at the next 15-minute tick; attempts cap at 3, then `DEAD` for that date. A worker that lost its lease logs `automation.sweep_lease_lost` and does not overwrite. Three consecutive crashes lose that day's run (known limitation).
- **Duplicate prevention.** Three layers: execution key, action-row status, and the notification `dedupe_key` (`AUTO:<key>`). Success is read back from `notification` rows because `notify` swallows failures.
- **Independent action retry.** One action exists (`notify_in_app`); a retry never re-sends a succeeded action. Manual retry grants a fresh 3 attempts, re-checks the person still qualifies, else closes as `SKIPPED`.
- **Retention.** `DELETE ... created_at < now() - 180 days`, daily at 03:45, cascade to actions, tested for tenant isolation. It runs for `TRIAL`/`ACTIVE` companies only, so suspended companies keep history until reactivated (low).
- **Timezone.** `local_time` is evaluated in the company zone; before the time nothing runs; `business_date` is the company-local date. A missing or unresolvable zone skips the company (never falls back to UTC): `company.timezone` is `NOT NULL` default `Asia/Kolkata`, so this only happens for an invalid string. **D4 (low):** the skip is logged only; no history row, so the administrator sees nothing. The dry run does return `COMPANY_TIMEZONE_UNAVAILABLE`.
- **Existing jobs unaffected.** The commit adds two Beat entries (`automation-run-due` every 15 min, `automation-run-retention` daily), one import in `entrypoints/worker.py`, and three `NO_RETRY_TASKS` entries; no existing entry is changed. Task-policy tests pass in CI.
- **Notify-only, no email.** Action CHECK allows `notify_in_app` only; the four templates are untouched by this audit.

### 5. Defects found

> **Status: D1 to D4 and D6 remediated, D5 documented; see "Remediation of the audit findings" below.** The table records what the audit found. The G3 decision above that gave branch-limited HR "counts but not people" is **superseded**: they now get no counts at all.

| ID | Severity | Finding | Minimal correction |
|---|---|---|---|
| D1 | Medium (blocks enabling `PROBATION_ENDING` for mobile users, not merge) | `PROBATION_ENDING` notifications carry `action_url = /app/employees/<id>`. `safeNotificationPath` accepts any `/app/` path, but `app_router.dart` defines only `/app/employees` (no `:id` route) and no `errorBuilder`. Tapping that notification or its push on mobile lands on the router's error page. Found by reading, not executed. | Add an `/app/employees/:id` route, or have the mobile mapping (`mobileRouteFor`) send unknown employee-detail paths to `/app/employees`. Add a test. |
| D2 | Low (dev/demo) | `seed/bootstrap.py` does not grant Automation permissions. | Add `AUTOMATION_PERMISSIONS` to the seeded list. |
| D3 | Medium (decision needed for HR rollout) | Small-group counts and per-person rows reveal individuals to branch-limited HR (section 2). | Suppress totals below a floor; hide per-person rows from redacted callers. |
| D4 | Low | Missing/invalid company timezone skips silently (log only). | Record a `SKIPPED` sweep row with `skip_reason = no_valid_company_timezone`. |
| D5 | Process | No migration test for downgrade or backfill; no automation e2e; CI has no Playwright. | Add `test_automation_migration.py` to the strict migration job. |
| D6 | Process | PR #81's title ("push notifications ... parity audit") does not mention Automation Centre; the PR bundles 38 commits and three migrations. | Retitle or note in the PR body. |

### 6. Final decisions recorded by this audit

1. Verdict: **ready after specific fixes** (see `RELEASE_CHECKLIST.md`). No merge-blocking defect was found; the Automation code path is gated off by default (rules start disabled, no company has any).
2. D1 and the D3 decision must be settled before any company enables the affected templates or HR is given the screen in production, not before merge.
3. Staging must prove, with real processes, the items in section 3 marked not run.
4. Phase 2 and email remain out of scope.

## Remediation of the audit findings (2026-11-30)

Approved by the owner and later committed to the PR branch (see "Final approval and commit" at the end). Starting state recorded before editing: branch `test`, HEAD `ec340fd`, 51 uncommitted entries (the shift, mobile and docs work), none staged. After the work, none of those files was modified (checked by file timestamps; `organisation/service.py` is still the same 30-line shift diff). Evidence labels as before; "local" runs used a disposable database `hrms_automation_fix` on the local Docker Postgres (not `hrms_dev`, not production), created with the CI init scripts and migrated to head.

### D1: mobile deep link (done)
- Cause confirmed: `/app/employees/<id>` has no mobile route and the router has no error fallback.
- Fix: `mobileRouteFor` maps any path under `/app/employees/` to the existing list `/app/employees`. No employee-detail screen was added. The web path is unchanged (the server still sends the same `action_url`).
- Invalid or unusable values (`null`, blank, `https://…`, `//…`, `javascript:`) still resolve to `null`, and the caller falls back to the notifications list.
- Files: `apps/mobile/lib/features/notifications/domain/app_notification.dart`, `apps/mobile/test/notifications_test.dart`.
- Tests (local): `flutter test test/notifications_test.dart test/push_registration_test.dart`, 24 passed; `flutter analyze` clean. The new tests build the tap exactly as an Android FCM tap arrives (`PushTap.fromData`), push the resolved path on a real `GoRouter`, and assert the employee list (or, for bad values, the notifications list) is shown. **Not run: a physical Android device or emulator**; the tray-tap plumbing itself is unchanged and was not re-exercised.

### D2: demo seeding (done)
- `apps/api/src/hrms/seed/bootstrap.py` now includes `AUTOMATION_PERMISSIONS` in the permission list; the demo company administrator receives both through the existing loop. The seed creates **no** HR or branch-manager role, so nothing was granted to any other role and no role was invented. Companies created through registration (HR view only, branch manager nothing) and existing tenants (migration) are unchanged.
- Idempotent: `_ensure_role_permission` checks before inserting.
- Tests (local): `tests/integration/auth/test_seed_automation_permissions.py`, 2 passed: admin holds exactly VIEW and MANAGE, no other role holds either, and seeding three times changes no row count.

### D3: run visibility by role (done; revised after owner approval)
The first remediation gave every HR and branch-manager user no counts and no history but kept run status visible. The owner then approved three tiers, enforced on the server for every request (`router.visibility_of`) and mirrored by the screen:

| Who | `visibility` | Sees |
|---|---|---|
| Company administrator, and a custom role holding the permission (as granted) | `full` | everything: history, previews, counts, people, retry (retry also needs `AUTOMATION.MANAGE`) |
| Company-wide HR administrator: system `HR_ADMIN` with **no** branch assignment | `status` | rule settings and each rule's **last-run status** only (status, date, skip reason). No counts, history, previews, names, ids, message text or retry |
| Branch-limited HR administrator (`HR_ADMIN` with one or more `user_branch_access` branches) and every `BRANCH_MANAGER` | `none` | rule settings only. **No** run status, last check, "needs attention" list, counts, history, previews or execution details |

Interpretation to confirm: "company-wide HR" is decided by the absence of `user_branch_access` rows, because the system `HR_ADMIN` role is otherwise always branch-restricted (RBAC narrows it to assigned branches; with none assigned it sees no employees elsewhere). For Automation, which carries no employee data in `status`, that fails towards the lower-risk tier only; if it should instead fail closed, treat HR with no assignment as `none` (one line in `visibility_of`).

| Surface | `full` | `status` | `none` |
|---|---|---|---|
| Templates and rule settings, enabled state | yes | yes | yes |
| Last run: status, date, skip reason | yes | yes | **omitted** (`last_run: null`) |
| Last run: counts (`summary`) | yes | emptied | omitted |
| `GET /stats`: `by_status` | yes | empty | empty |
| `GET /stats`: `rules_needing_attention` | yes | yes (template codes) | **empty** |
| `GET /executions` (any page, filter, kind, template) | yes | **403** `AUTOMATION_DETAILS_RESTRICTED` | **403**, same body |
| `POST …/dry-run` (any template, params, unknown code) | yes | **403**, same body | **403**, same body |
| `POST …/executions/{id}/retry` (real or unknown id), even with `AUTOMATION.MANAGE` | yes | **403**, same body | **403**, same body |

Mechanics: `person_detail_access` is a dependency that runs after the permission check and before query validation, lookups and body parsing, so a refusal is identical whatever was sent: no empty page that reveals zero, no 422 versus 403 difference for a bad filter, no 404 versus 409 that reveals which execution ids exist. Names, ids, notification text and execution ids are never in any response a restricted caller can reach. `GET /stats` carries `visibility` (`full`, `status`, `none`) so the screen can hide what the API withholds: History and Preview unless `full`; every run status and the attention banner when `none`; counts are never shown to `status`.

**Suppression policy (final).**
1. `status` and `none` receive no counts of any size, so nothing is suppressed because nothing is sent. A "below five" floor applied to a company-wide number would still disclose company-wide information.
2. **Zero is not safe to disclose.** "0" says nobody in the company qualifies; the difference between zero and non-zero is itself the leak. Zero is withheld exactly like every other count, and an empty list is never returned in place of a refusal.
3. Company administrators: exact figures, unchanged.
4. If branch-attributed aggregates are ever built: show 0 to 4 as "fewer than 5" (one bucket), never show a total beside its parts, and apply the same bucket to every filter combination.
5. Residual for `status`: a company-wide HR administrator learns that a rule's last run needed attention (for example `PARTIAL`), never how many people or who. This is the approved behaviour.

- Files: `modules/automation/router.py`, `service.py`, `schemas.py`; web `lib/automation/types.ts`, `labels.ts`, `app/app/automation/page.tsx`, `components/automation/{rule-dialog,history-panel,template-card}.tsx`, `page.test.tsx`; tests `tests/integration/modules/automation/test_branch_privacy.py` (new), `test_api.py`, `support.py`.
- Tests (local, as `hrms_app` through HTTP): 18 in `test_branch_privacy.py`, each run for a branch-limited HR administrator, a branch manager and a company-wide HR administrator: 12 history query shapes (page 9999, invalid filter, negative page included) refused identically; five preview shapes identical; stats and library carry no counts or names and the right status visibility per tier; retry refused identically for a real and an unknown id even with `AUTOMATION.MANAGE`; error bodies leak nothing; the company administrator keeps full access; one company's HR gets nothing of another's. Deliberate breaks (guard disabled, counts always shown, branch tier collapsed into status) each made tests fail.
- Web (local): vitest tests for both restricted screens (status-only: status badge, no counts, no History tab, no Preview, no totals; none: no last check, no badge, no banner even if the server sent a code).

### D4: invalid or missing timezone (done)
- When a company's timezone is blank or unresolvable, `engine.run_company` now records one `SKIPPED` marker per enabled rule (`skip_reason = no_valid_company_timezone`), under its own key kind (`TZSKIP`) so it can never occupy a real sweep's key. It is never a success, never falls back to UTC for deciding whether or when to run, and sends nothing.
- No warning storm: one row per rule per UTC day however many 15-minute ticks find the problem; the log line is written only when the row is first inserted. A company's problem never affects another company.
- Visible: the rule's card shows the reason and "Needs attention"; `/stats` lists the rule in `rules_needing_attention`; History shows the skipped daily check with the reason in plain words. Company administrators and company-wide HR see that the rule cannot run (status only); branch-limited HR and branch managers see nothing about runs.
- **Approved by the owner:** a history row needs a date (`business_date` is `NOT NULL`) and the company's date is by definition unknown. The marker is dated with the **UTC day it was noticed**, used for nothing but display and de-duplication. The API flags it (`date_is_utc_detection: true` on the last run and on the history row) and the screen shows "Noticed <date> (UTC)" instead of "Last check <date>", so it is never presented as the company's business date. Its status stays `SKIPPED`. No real sweep or business date is affected; when the zone is fixed the rule runs normally for the company-local date (tested, same day).
- Side change: "latest run" for the library and attention list is now ordered by creation time instead of business date, so a marker cannot outlive the fix by up to a day. For genuine sweeps the order is the same.
- Files: `modules/automation/engine.py`, `service.py`, `schemas.py`; web `labels.ts`, `types.ts`, `template-card.tsx`, `history-panel.tsx`; tests in `test_engine.py` and `test_branch_privacy.py`.
- Tests (local): invalid and blank zone record a skip and send nothing; three ticks plus a next-day tick give one row per rule per day; fixing the zone lets the rule run that same day with the local business date and leaves the marker visible; a broken company does not stop a healthy one; admin and HR API views; the preview still answers `COMPANY_TIMEZONE_UNAVAILABLE`.

### D5: execution granularity (documented, design unchanged)
One execution (sweep) exists per **rule** per **company-local business date**, keyed `rule_id : template_version : RULE : - : date` under `UNIQUE (company_id, idempotency_key)`. A company therefore has up to four sweeps a day (one per template), each with its own `local_time`, key, lease, attempts and status. A `SUCCEEDED` sweep is not claimed again that date; a `FAILED` or `PARTIAL` one is retried at later ticks up to three attempts. Verified (local) by new engine tests: a 09:00 rule and a 15:00 rule in one company run at their own times without re-running each other, and a rule whose discovery fails does not stop a healthy rule in the same company. Earlier tests already covered an unknown template and bad parameters not stopping other rules.

### D6: PR title (done)
PR #81 title is now `feat(hrms): introduce configurable Automation Centre` (checked with `gh pr view`). The PR body was not changed.

### Final checks
- API (local): ruff check and format clean on `src` and `tests`; mypy clean (312 files); import-linter 1 contract kept; automation, security, auth and registration suites 239 passed; route-authorization matrix and contract tests 14 passed; unit suite 3333 passed, 18 skipped, **4 failed** (`test_face_feature_gates`, `test_settings` origins, two `test_face_comparison` cases). Those four read the local `apps/api/.env` face and CORS settings, are in files and areas this work does not touch, and I did not isolate them against a clean checkout, so treat that as likely-environmental, not proven.
- Web (local): 180 files, 1320 tests passed; typecheck clean.
- Mobile (local): notification and push tests passed (24), analyzer clean. The full mobile suite was not run.
- Complete PR diff: **corrected** (see "Result of the remediation commit"). An earlier version of this line said the PR was 100 files with no shift, schedule or roster file; that came from a list capped at 100 files and was wrong.
- Not run: Playwright, real two-process Beat, real FCM, a physical Android device, staging.

## Final approval and commit (2026-11-30)

The owner approved the remediation, the three-tier D3 visibility above, the UTC-day marker with its UTC label, and keeping once-per-rule-per-business-date (D5). The approved files were staged by name (never `git add .` or `-A`), the staged diff was inspected, and one commit was made on `test` and pushed to the existing PR branch. The 51 unrelated uncommitted entries (shift hours, schedule, roster, mobile attendance, other docs) were not staged, stashed, reset, cleaned or modified. Commit hash, new PR head and CI results are recorded in the last section.

### The four failing API unit tests: classified with evidence
They are `test_face_features_default_to_disabled`, `test_development_has_no_explicit_origins_but_a_valid_fallback`, and two cases of `test_invalid_combinations_fail_clearly` (`overrides3`, `overrides4`).
- **At clean baseline `ec340fd`**, in a separate detached `git worktree` (no remediation code, no uncommitted work), with the same local environment loaded from `apps/api/.env`: **the same four fail**, so they are not caused by this remediation or by the Automation Centre.
- **With a clean process environment** (`env -i`, only database, Redis and JWT variables, same worktree): **all 65 tests in those three files pass.**
- Cause, from the assertion messages: the local `.env` sets `FACE_VERIFICATION_PROVIDER=facepp`, `FACE_OS_ENABLED=true`, `FACE_PROVIDER_COMPARISON_ENABLED=true`, `FACE_VERIFICATION_SHADOW_PROVIDER=opensource`, a liveness engine other than the default (`minifasnet` instead of `disabled`) and `CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:3001`. The tests assert the code defaults, so developer-machine settings flip them. CI has no `.env` and passed these at `ec340fd`.
- On the remediated tree with a clean environment (local `.env` set aside, restored afterwards) the **whole unit suite passes: 3337 passed, 18 skipped, 0 failed.**
- Classification: **pre-existing, caused by the local developer environment, not a code defect.** Running the unit suite with a clean environment is the correct way to check.

## Result of the remediation commit

- **Commit** `d01a9ef` on `test`, pushed to `origin/test` (fast-forward from `ec340fd`); PR #81 head became `d01a9ef`. Title: `feat(hrms): introduce configurable Automation Centre`. Not merged.
- **CI on `d01a9ef`** (run 46386660215): all six checks passed. API lint, typecheck, boundaries, unit and integration 51m58s (harness guard 13 passed; unit 3332 passed, 23 skipped; integration and security 2879 passed, 81 skipped, 1 xfailed); API migration tests 1m14s (pass); mobile analyze and test 4m12s; web lint, typecheck, vitest and build 4m47s; dependency scan 1m39s; secret scan 23s. Merge state `CLEAN`, mergeable.
- **Complete PR diff (corrected):** the full PR against `main` is **453 files**, from the API file listing. The earlier "100 files" came from a listing capped at 100. It includes shift, roster and attendance files already committed in earlier commits on `test` (the PR bundles about 38 commits); `d01a9ef` added none of them. `d01a9ef` added six paths to the PR: `seed/bootstrap.py`, `test_seed_automation_permissions.py`, `test_branch_privacy.py`, `app_notification.dart`, `notifications_test.dart` and `RELEASE_CHECKLIST.md` (it also changed already-listed files). The uncommitted shift-hours files (`schedule_service.py`, `organisation/repository.py`, `organisation/schemas.py`, the shift form and types) are not in the PR, and its change to `organisation/service.py` is still the 18 Automation lines. The 49 unrelated uncommitted entries were not touched.
- **Auto-merge:** the workflow commented that it did not merge because the PR changes the three migration files under `apps/api/alembic/versions/` (`20261124090000`, `20261125090000`, `20261126090000`); a person must review and merge. No code change was needed.
- **Still not run:** Playwright, two real Beat processes, real FCM, a physical Android device, staging, and an automated test for the migration's downgrade and backfill.
- This section was added in a docs-only commit after the CI above, which starts a further CI run on the docs-only head.


============================================================
=== END: docs/audits/automation-centre/EXECUTION_SEQUENCE.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/STAGING_VERIFICATION.md ===
============================================================

# Staging verification

**Staging was not performed.** Nothing in Phase 1.1 touched a staging, shared, or production system: no deployment, no migration against a shared database, no live push, no real notification, no VPS access. Everything in `TEST_RESULTS.md` ran on a developer machine against throwaway containers and a disposable database, or in the test suites. A green local run is not staging evidence, and neither is a green CI run.

## What staging must prove (none of it has been done)

| # | Check | Why local evidence is not enough |
|---|---|---|
| 1 | Apply the three PR #81 migrations in order to a staging copy; run `downgrade -1` and upgrade again; confirm row-level security is forced on the three tables | tested on empty and synthetic databases only |
| 2 | Real Celery: two Beat processes, two or more workers, one Redis, one Postgres; enable one rule for one test company; over several ticks exactly one notification per person and one `SUCCEEDED` check per rule per day | all concurrency evidence is in one process or one database; no real worker or Beat ran |
| 3 | The three heartbeat stages: `hrms:automation:tick` and `:completion` change every 15 minutes in the real Redis; `job_health` is green; `/metrics` shows the new gauges and counters | exercised against a local Redis and in unit tests, never by a real Beat |
| 4 | Alerting delivery: the 13 `Automation*` rules loaded in Prometheus; kill the worker and see `AutomationTickStale` and `AutomationCompletionStale` fire and resolve; the destination (Alertmanager or `HRMS_ALERT_COMMAND`) configured | the rules are valid and unit-tested with promtool; no Prometheus ran and no alert was delivered |
| 5 | Four logins in a real browser: company administrator, company-wide HR, branch-limited HR, branch manager; the screen matches the tier and direct API calls to history, preview and retry return 403 for the last three | no browser test ran (Playwright was skipped by decision); only the API integration tests and component tests prove it |
| 6 | The four end-to-end scenarios (missing punch, repeated absence, pending approval incl. a reassigned approver, probation ending) with one fixture employee each; a second tick sends nothing; turning the rule off stops it | simulated by the engine tests |
| 7 | A multi-branch company: who receives the probation notice | covered by integration tests with synthetic branches |
| 8 | Android: tap each of the four notification types in foreground, background, killed and signed-out states; probation opens the employee list | the tap flow is tested in the widget-test harness, not on a device |
| 9 | FCM with test Firebase credentials: an automation notification reaches a test phone; with push disabled nothing is queued | no live push was sent |
| 10 | A company with a blank or invalid time zone: "Needs attention", one History row per day, nothing sent; fixing it resumes normal runs | tested in the engine and API tests |
| 11 | Existing jobs still fire: attendance reminders, digests, e-mail outbox, termination sweep, heartbeat | unchanged code, covered by their existing tests |
| 12 | Retention with an aged row; the rollback ladder in `OPERATOR_RUNBOOK.md` rehearsed once | tested on synthetic rows; never rehearsed |
| 13 | The real-data upgrade of the migration (existing roles and companies) | synthetic fixtures only |

## Also not performed

Playwright browser tests for these screens: no spec was written or run. The repository's browser harness (`docs/testing/qa_harness/browser_stack.sh`) hard-codes a QA root under `/media/varun/varun13/...` and refuses to start anywhere else, so it cannot run on this machine without changing the harness. Building a separate local stack was started and abandoned by decision; the scaffolding was removed. Mobile device or emulator runs: none.


============================================================
=== END: docs/audits/automation-centre/STAGING_VERIFICATION.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/RISKS_DEPENDENCIES_AND_DECISIONS.md ===
============================================================

# Risks, dependencies, and decisions

Date: 29 Nov 2026. Decisions are unresolved. The design does not assume an answer. Implementation should wait for D1, D3, and D5.

## Owner decisions

### D1 — Second message on a fact the product already notifies

Confirmed: `attendance.run_incomplete_reminders` already emails employees about incomplete days (`attendance/reminders.py`). `notify_approval_change` already tells the reviewer when a request is submitted.

The pending-age template is a later message, so it is a new fact (age), not a duplicate, as long as the copy says “still waiting” and the dedupe key differs.

The missing-punch template is the conflict. Options:

- A. The new rule replaces the email for companies that enable it, and the old job skips those companies. Changes a live job. Higher risk.
- B. The old job stays the only employee email. The new rule only adds an in-app notice, or only the manager. Smaller.
- C. The new rule is the only implementation and the old task is left scheduled but no-ops when the rule exists. Same as A, staged.

Recommendation, not a decision: B for the first release, so phase 1 does not edit `reminders.py`. The UI must say the 10:00 email still runs.

### D2 — How long execution history is kept

Proposal: 180 days, then delete. The rows say who was absent or near probation. This is not a legal opinion. If the owner wants a different period, it is a retention job, not a schema change.

### D3 — Who may author a rule

Proposal: company-wide `AUTOMATION.MANAGE` only. Branch-restricted callers get 403, the same stance as employee bulk import. A rule emails people across the company even with a department filter.

If the owner wants branch HR to author rules, evaluation must filter employees by that HR user’s branches on every run, and the unique key must include the branch. That is more than a permission flag. It should not be slipped into phase 1.

### D4 — May AI draft a rule

Proposal: not in phase 1 or 2. Phase 3 only after the provider and the prompt boundary are accepted. The model cannot enable a rule. See `AI_ASSISTED_AUTOMATION_ASSESSMENT.md`.

### D5 — One notification type or one per template

`notification/types.py` is a code registry. Options:

- One `AUTOMATION_NOTICE` type, title taken from the template catalogue in code. Fewer registry edits. The inbox cannot filter “probation” separately unless metadata carries the template code. Metadata is allowed if the key is not in `FORBIDDEN_METADATA_KEY_PARTS`.
- One type per template. Clearer inbox categories. A code change for every template.

Recommendation: one type per phase 1 template (four), because the existing registry is already specific (`LEAVE_APPROVAL_REQUESTED`, `PAYSLIP_AVAILABLE`) and the inbox is built around that. Revisit if phase 2 adds many near-duplicates.

### D6 — Email sweep and RLS

Unresolved until someone reads `deliver_due` in `onboarding/tasks.py` and the session it opens. The automation worker must set `app.company_id` itself. It must not copy a bypass if one exists. This blocks the email action, not the in-app action.

## Confirmed findings

- No rule engine, no automation tables, no domain-event bus.
- Celery Beat is the scheduler. No RQ. No leader election (`OPS-006`).
- `notify()`, the email outbox, pattern alerts, incomplete-day detection, approval notifications, and `probation_end_date` exist.
- Contract end, training, and a generic HR task list were not found.
- WhatsApp and SMS were not found.
- The working tree has unrelated uncommitted changes. They were not part of this audit and must not be mixed into an automation change.

## Assumptions

- Company timezone on the company profile is the right clock for “morning”, because `business_today` already uses it. If a company has no timezone, the runner should skip and record a failure, not fall through to UTC silently. **Needs verification** that every company row has a timezone.
- “Pending” status constants will be taken from each module at implementation time. They were not copied into this audit.
- Push follows an in-app notification when a device token exists. The enqueue path was not traced for every `notify()` caller. **Needs verification** if a template promises push.

## Risks

| Risk | Effect | Mitigation |
|---|---|---|
| Double send with the incomplete-day job | Employees get two emails | D1 option B until a later change |
| Beat overlap | Two workers, one company | Unique execution key |
| Runner recalculates lateness or absence | Disagrees with the attendance engine | Templates may only read engine output |
| Rule sends pay figures | Compensation data in email and history | Bodies are code-owned. Payroll templates forbidden from including amounts |
| Cross-tenant read | One company sees another’s absences | RLS plus company id in SQL plus a harness test |
| Branch HR receives out-of-scope names | Scope leak | `scoped_permission_holder_user_ids` |
| Admin-authored HTML | Injected email content | Not in v1. Copy is the template’s |
| Stale `celery_app.py` comment that the outbox sweep is unimplemented | A reader disables a sweep that does run | Do not “fix” that comment inside the automation change. Mention it so nobody turns the sweep off. The sweep is in `beat_schedule` |
| Large company, 15-minute task overruns | Overlap with the next tick | Unique key. Watch duration. Split by template only if logs show a problem |
| Uncommitted shift and mobile work lands in the same branch | Review mixes two projects | Automation work stays in its own commits, after this tree is dealt with by whoever owns it |

## Dependencies

- Alembic revision, human-merged.
- Permission seed for the new codes, in the same place other company permissions are seeded. **Needs verification** of the exact seed file before editing it. Do not guess the path in a migration without reading it.
- Existing Celery worker and Beat process. No new broker.
- Staging company and a person to click through before release.

## What this audit did not verify

- Redis URL in compose.
- `deliver_due` RLS.
- Onboarding “task” table beyond cases and documents.
- Whether the leave reassign API is exposed in the web UI.
- A production AI route.
- That production digest intent is the app timezone rather than each company’s morning. The code schedules digests on the app clock.
- Device behaviour of face, GPS, and push.

## Stop

No implementation is included. The next step is an explicit approval, plus D1, D3, and D5.


============================================================
=== END: docs/audits/automation-centre/RISKS_DEPENDENCIES_AND_DECISIONS.md ===
============================================================


============================================================
=== BEGIN: docs/operations/GATE_2_INDEPENDENT_CLOSURE_REVIEW.md ===
============================================================

# Gate 2 independent closure review (read-only)

Reviewed 2 Dec 2026 on branch `test`, HEAD `dfb84c5` (equal to `origin/test`). Gate 1 (scale, batching and its remediation) and Gate 2 (rule-level observability) are both **uncommitted work in the working tree**, so there is no commit boundary between them; this review separates them by file and by test. Scope of the review: verify the reports against the repository, review the Gate 2 implementation critically, confirm Gate 1 still holds, and classify operational readiness honestly.

Method and limits: application code, tests, configuration, migrations and infrastructure were **not modified** by this review. Only documents were corrected (section 3). Temporary containers (a Prometheus and an Alertmanager on loopback ports, removed afterwards) were used for checks; the scratch database, throwaway Redis and MinIO were left running. `hrms_dev` was **not** connected to or queried in this review: my first command included a read-only query against it, the tool layer blocked it before it ran, and I removed it. The last observed `hrms_dev` revision was `20261126090000` in an earlier session; it was not re-verified here.

## 1. Executive verdict

**Gate 1 and Gate 2 can be accepted for local verification, with six recorded findings (none P0, one P1-leaning P2, five P2/P3) that are not fixed.** Every report discrepancy you listed was resolved from the files: the final rule count is **60**, all loaded by a running Prometheus; the end-to-end harness has **10** scenarios; the 15 new promtool cases are inside the 38 that pass; the dashboard has 32 panels. What the reports got wrong was wording, not substance (section 3).

Nothing here is production-ready, and several things the Gate 2 report called "proven" are proven only against synthetic series, a local stub receiver and in-process simulation (section 7). The most important new finding is that a healthy-looking heartbeat can, in one specific way, stop alerting by itself after 24 hours (F-1), and one inhibition rule can hide another company's failure (F-2).

## 2. Exact scope reviewed

**Gate 1 (all uncommitted):** `automation/engine.py`, `catalogue.py`, `templates.py`, `schemas.py`, `service.py`, `tasks.py`; `attendance/patterns.py`; web `labels.ts`, `types.ts`, `history-panel.tsx`, `rule-dialog.tsx`, `run-status-badge.tsx`, `template-card.tsx`, `labels.test.ts`; tests `test_batching.py`, `test_template_paging.py`, `test_sweep_lifecycle.py`, `test_bounded_lookup.py`, `test_absence_paging.py`, `test_pattern_matching_equivalence.py`; docs.

**Gate 2 (all uncommitted):** `core/observability/metrics.py`, `scrape.py`, `ops/job_health.py`, `automation/heartbeat.py`, engine and service instrumentation; `infra/monitoring/prometheus/alerts.yml`, `alerts.test.yml`, `prometheus.yml`; `infra/monitoring/alertmanager/*` (config, operator example, stub receiver, synthetic target, end-to-end harness); `docker-compose.monitoring.yml`; `hrms_monitor.sh`; the generated operations dashboard; tests `test_rule_observability.py` (unit and integration), `test_alert_pipeline.py`, host-monitor additions; runbook, catalogues, `ALERT_DELIVERY.md`, `RULE_LEVEL_MONITORING.md`.

## 3. Report consistency: the six discrepancies, resolved

| # | Question | Evidence | Resolution |
|---|---|---|---|
| 1 | 60 or 62 rules? | Computed from `alerts.yml`: HEAD 49, working tree **60** (13 + 15 + 8 + 22 + 2 across five groups). A running Prometheus reported 60 loaded. | **60.** No "62" remains in any file; it was a typo in an earlier draft of `ALERT_DELIVERY.md` that was corrected to 60 within the same session. |
| 2 | Is every rule loaded and validated? | `promtool check rules`: 60. `promtool check config --syntax-only`: valid. A real Prometheus loaded the **unmodified** `alerts.yml`: `hrms-alerting` 2, `hrms-automation` 22, `hrms-critical` 13, `hrms-high` 15, `hrms-warning` 8 = **60, none with a health or evaluation error.** | Confirmed. (The e2e harness only inspected the automation group; this check closes the gap.) |
| 3 | Ten end-to-end scenarios, nine described? | `local_e2e.py` lists exactly **10**, and the pytest run passed once with the same report. My prose merged "rules load" and "Prometheus is connected to Alertmanager" into one clause. | **10 is correct;** `ALERT_DELIVERY.md` now enumerates all ten. |
| 4 | Are the 15 new promtool cases inside the 38? | HEAD file: 23 cases; working tree: **38**; a diff names exactly 15 new ones (13 `automation gate 2 - ...`, 2 `alerting - ...`). `promtool test rules` passes all 38. | Confirmed. `RULE_LEVEL_MONITORING.md` said "13 new"; corrected to "15 (13 automation + 2 alert delivery)". |
| 5 | How many new alerts, and which? | Exactly **11**: `AutomationRuleErrors`, `AutomationSweepExpiredUnfinished`, `AutomationContinuationStalled`, `AutomationContinuationLong`, `AutomationWorkersNotCompleting`, `AutomationRunTooLong`, `AutomationExcessiveRetries`, `AutomationLeaseLost`, `AutomationRunsDeferred`, `AlertDeliveryFailing`, `AlertmanagerDown`. None removed. | Confirmed (9 automation, 2 delivery; automation group 13 to 22). |
| 6 | 32 panels, and do the new ones use exported metrics? | HEAD 18, working tree **32**, **14 new**. All `hrms_*` series used by the whole dashboard (25) are exported by the code (0 missing). The two non-`hrms` series are `ALERTS` (a Prometheus built-in) and `alertmanager_notification_requests_failed_total` (seen on a real Alertmanager's `/metrics` during the e2e run). The generator output is reproducible. | Confirmed. |

Other counts re-verified: new test files collect 12 (unit rule observability), 16 (integration rule observability), 10 (alert pipeline: 9 plus 1 gated), 28 (patterns equivalence); 3 host-monitor cases were added.

## 4. Findings and severity

No P0. Severities follow your scale; none of these is fixed.

| ID | Severity | Finding | Evidence |
|---|---|---|---|
| **F-1** | **P2 (leaning P1 for a long outage)** | **The completion heartbeat can silently stop alerting.** The Redis key lives 24 h (`heartbeat.py:37`), and `AutomationCompletionStale` and `AutomationWorkersNotCompleting` are plain `> 1800` comparisons with no `absent()` companion (unlike `AutomationTickMissing`). After a day without any completion the series disappears and both alerts clear while the fault continues. `job_health` and `hrms_monitor.sh` keep failing (absent reads as failing), and other alerts (queue backlog, task failures, `AutomationNothingQueued`, `AutomationTickMissing`) cover most causes, but a state where ticks stay fresh and no run ever completes without raising can be missed by Prometheus after 24 h. | `alerts.yml` expressions; `heartbeat.py:37,48`; `job_health.py:176-181` |
| **F-2** | **P2** | **Cross-company masking by inhibition.** Metrics are per template, not per company, and `AutomationSweepDead` inhibits `AutomationSweepsFailing` and `AutomationRuleErrors` with `equal: [template]` (`alertmanager.yml:54-56`). A dead check in company A therefore hides company B's rule exceptions for the same template. A rule exception is not explained by a dead check anyway. Demonstrated on a real Alertmanager: `AutomationRuleErrors` for `MISSING_PUNCH` showed `suppressed` while `AutomationSweepDead` for `MISSING_PUNCH` was active; the `PENDING_APPROVAL` one stayed `active`. | live Alertmanager state, this review |
| **F-3** | **P2** | **Stale "continuing" markers read as a stalled check in three cases.** `_switch_off_outdated_rule` (switch-off for a template-version change) does not close the continuing sweep or clear its marker; a suspended company's marker is cleared only by the 03:45 housekeeping and only once its local day has passed; a company with no usable time zone cannot be expired and its marker stays. In each, `AutomationContinuationStalled` can fire for up to about a day. (An administrator's switch-off is handled correctly: it closes the sweep and clears the marker.) | `engine.py` `_switch_off_outdated_rule`; `expire_stale_sweeps` (needs a zone) |
| **F-4** | **P3** | `_expire_unfinished` labels `hrms_automation_sweeps_total` with the raw stored `template_code` (`engine.py:395`) while the new metrics use `_template_label`. The value is not user-supplied, but a removed or renamed template would surface an old code as a label. | `engine.py:395` vs `364`, `396` |
| **F-5** | **P3** | A rule switched off and on again the same day is counted as a `sweep_reclaim` retry (its sweep is `PARTIAL`, which counts as a retry on claim). A small over-count; healthy continuation is correctly not counted. | `engine.py` `_claim_sweep` (`is_retry`) |
| **F-6** | **P3** | The `AutomationRuleErrors` threshold (two in an hour) means a rule that raises only once is not alerted by Prometheus. It is still counted, charted, and caught by the host monitor (`automation_rule_failures` fails on any single `automation.rule_failed` event). Recorded as a design choice, not a defect. | `alerts.yml`; `hrms_monitor.sh` |

Also noted, not findings: with Redis unreachable each marker write or clear is bounded by the 5 s socket timeout (off the event loop), so a blackholed Redis can add a few seconds per rule per tick; the engine's correctness does not depend on Redis.

## 5. Independent monitoring review: what was checked

| Area | Result | How |
|---|---|---|
| Metric definitions and cardinality | **Sound.** The six new counters use only `template`, `category`, `reason`, `kind`, `event`, all on the allow-list; `category` has exactly 11 values (`error_category`); no identifying label name (`company_id`, `employee_id`, `user_id`, `rule_id`, `notification_id`, `request_id`, `email`, `subject_id`) is allowed anywhere; a test reads the exposition after a run and finds no identifier. | introspection of `ALL_METRICS`, `classification.py`, `test_rule_observability.py` |
| Rule-level exception instrumentation | **Sound.** `rule_errors_total` increments in `run_company`'s per-rule handler, an unknown stored code becomes `unknown`; one failing rule and one succeeding rule in the same company both behave correctly while the heartbeat stays green. | 3 integration tests, 1 mutation |
| Sweep-level failures | **Sound.** `sweep_errors_total` by category, `discovery_limit` as its own category. | integration tests |
| Notification creation failures | **Sound.** `delivery_incomplete` and `delivery_error` counted separately. | integration test |
| Retry accounting and healthy continuation | **Sound.** Three runs of one large check count zero retries; a failed person tried again and a partial check claimed again count; a manual retry is its own kind. Minor over-count in F-5. | integration tests, mutation |
| Unfinished, expiry, lease loss, deferral | **Sound.** Expired and rule-disabled counted once; budget deferral and lease loss are run events, not failures. | integration tests |
| Redis marker lifecycle | **Sound against a real throwaway Redis:** written on a continuing run, `first` preserved and `last` refreshed, removed on finish, expiry and an administrator's switch-off. Gaps in F-3. | integration tests, mutation |
| Behaviour when Redis is unavailable | **Fails open in code** (never raises; gauges absent; `hrms_jobs_probe_up` 0 so `HrmsProbeBlind` fires). Verified only with a simulated failing client. | unit tests |
| Scheduler versus worker | **Sound** while the completion key exists (F-1): `AutomationWorkersNotCompleting` needs a fresh tick and a stale completion; a stale tick is `AutomationTickStale`. | 2 promtool cases, e2e scenario 7 |
| Grouping, resolved notifications | **Verified** on a real Alertmanager (e2e 5 and 8). | e2e harness |
| Inhibition | Scheduler-cause suppression verified end to end (scenario 6); the other four rules only statically (names and labels exist). One has F-2. | e2e, static tests, live check |
| Dashboard accuracy | All 37 PromQL expressions (runbook examples plus new panels) **parse** on a real Prometheus. Whether the numbers mean what the text says was reviewed by reading, not run; Grafana was not started. | parse check |
| `hrms_monitor.sh` | The two new checks match the exact event names and fields the engine logs (`automation.rule_failed`; `automation.sweep_unhealthy` with `failure == expired_unfinished`); verified with fixture logs only. A healthy continuation and an ordinary partial check do not trip them. | unit tests |
| Runbook accuracy | Sections 18.5 to 18.10 and 19 match the implemented behaviour. One inaccuracy found and fixed: 18.7 pointed to 18.1 for inhibition but 18.1 did not explain it (now added). | read against code |

**Can a healthy heartbeat conceal a failed rule or stalled sweep?** After Gate 2: a rule raising in one company is visible (`rule_errors_total`, two in an hour); a sweep that stalls mid-continuation is visible (`continuing_idle`); a rule starved of budget is visible (`deferred_no_budget`). The remaining ways are F-1 (the completion stage after 24 h), F-2 (masking), F-6 (single errors), and any case where the Redis markers or the whole scrape path are down (then `HrmsProbeBlind` is the signal).

## 6. Gate 1 and Gate 2 compatibility

Independently re-run on the scratch database after all Gate 2 edits (target printed first; `hrms_p12_scratch`, Redis 6391): **2090 passed, 25 skipped** across the automation integration suites, the RLS suite, the automation unit tests, the attendance pattern API tests and the whole attendance unit directory. The whole unit suite: **3405 passed, 19 skipped**. `tests/security`: 88 passed. `ruff` and `mypy` clean. The 25 skips are the gated scale and timing runs plus skips that pre-date this work; I did not enumerate them one by one.

| Gate 1 guarantee | Still holds | Evidence |
|---|---|---|
| `SUCCEEDED` only after a complete scan; no false success after expiry | Yes | `engine.py:1341` close guard, `:683` `complete`; `test_sweep_lifecycle.py` (incl. expiry then retry) |
| Manager-keyset paging of `ABSENCE_PATTERN`; one complete note per manager | Yes | `catalogue.py:260` (`paged`), `test_absence_paging.py` (equivalence at every page size) |
| Large-team chunking (parameter limit) | Yes | `catalogue.py:69,332`; spy test; the 40,000-report run was executed in the previous session and **not** repeated here (disk checked: 5.4 GB free, not needed) |
| No duplicates across continuation ticks | Yes | `test_batching.py`, `test_template_paging.py` |
| Dry-run limits and "at least N" labelling; retry refuses and changes nothing | Yes | `engine.py:101-106,1248,1297`; `test_bounded_lookup.py`; web `labels.test.ts` |
| History whole-day totals | Yes | `test_sweep_lifecycle.py`, `test_template_paging.py` |
| Attendance pattern output unchanged | Yes | 28 equivalence tests against the verbatim original loop; attendance API and digest tests pass |

The Gate 2 changes to the engine are additive (counter increments, marker calls after the existing state changes, one added `SELECT status` before the claim); none alters a state transition, and every Gate 1 test file passes unchanged.

## 7. Operational readiness (explicit)

| Area | Status |
|---|---|
| Metric increments, label policy, marker lifecycle (real engine, scratch DB, real throwaway Redis) | **Verified locally** |
| Alert rule logic (promtool, 38 cases) | **Verified by automated tests only** (synthetic series) |
| All 60 rules load in a running Prometheus | **Verified locally** |
| Alertmanager routing, grouping, resolved, receiver-failure counting | **Verified locally** (real Alertmanager, synthetic series, stub receiver) |
| Inhibition rules other than the scheduler-cause one | **Verified by automated tests only** (static); F-2 shown by a manual live check |
| Dashboard rendering in Grafana | **Not verified** (expressions parse only); requires staging |
| `hrms_monitor.sh` checks | **Verified by automated tests only** (fixture logs) |
| Runbook procedures | **Not verified** by execution; PromQL parse-checked |
| Real Celery workers | **Not verified; requires staging** |
| Real Celery Beat scheduling | **Not verified; requires staging** |
| Multiple workers and multiple scheduler processes | **Not verified; requires staging** (concurrency evidence is in-process only) |
| Queue saturation and backlog | **Not verified; requires staging** (the worker-slot capacity concern from the Gate 1 review is unmeasured) |
| Representative production-like traffic | **Not verified; requires production verification** |
| Real operator alert receipt | **Not verified; requires staging and then production** (only a loopback stub received anything) |
| Alert threshold calibration | **Not verified; requires production-like data** (every threshold is provisional) |
| Redis outage and recovery | **Verified by automated tests only** (simulated failing client); a real outage is **not verified; requires staging** |
| Monitoring-stack deployment (compose, secret mounts, networking, the receiver URL) | **Not verified; requires staging** |
| Multi-process metrics directory across API, worker and Beat containers (Gate 2 metrics rely on it) | **Verified by automated tests only** for the existing mechanism; real containers **not verified; requires staging** |

## 8. Remaining limitations

Every Gate 1 and Gate 2 limitation in `RULE_LEVEL_MONITORING.md`, `SCALE_AND_BATCHING_DESIGN.md` and `ALERT_DELIVERY.md` still stands, plus findings F-1 to F-6. The partial index on `leave_application` remains deferred, no migration was added, and `alembic` has no changes. Disk is at 99% (5.4 GB free); no scale test was repeated.

## 9. Recommended next phase (not implemented)

1. **A short hardening pass first (a few P2 items, no new architecture):** an `absent()` alert for the completion stage (or a longer key lifetime); remove `AutomationRuleErrors` from the `AutomationSweepDead` inhibition target (and consider whether `AutomationSweepsFailing` should stay); clear markers and close continuing sweeps on a template-version switch-off; use `_template_label` at `engine.py:395`; decide whether `rule_disabled` re-enable should count as a retry.
2. **Then staging verification** per `STAGING_VERIFICATION.md`: real Celery workers and Beat, two Beat and two worker processes, queue backlog, Redis outage and recovery, the compose monitoring stack, and a deliberate test alert to a destination the operator owns, with the recipient confirming receipt. Threshold calibration needs production-like traffic after that.

## 10. Git state at the end of this review

See the final message for the exact status. This review created `docs/operations/GATE_2_INDEPENDENT_CLOSURE_REVIEW.md` and corrected `docs/operations/ALERT_DELIVERY.md`, `docs/operations/OBSERVABILITY_RUNBOOK.md` and `docs/audits/automation-centre/RULE_LEVEL_MONITORING.md`; it changed no code, test, configuration or database.


============================================================
=== END: docs/operations/GATE_2_INDEPENDENT_CLOSURE_REVIEW.md ===
============================================================


============================================================
=== BEGIN: docs/operations/ALERT_DELIVERY.md ===
============================================================

# Alert delivery (Gate 2)

What is configured, what was proven, and how to point it at a real operator destination.
**Nothing in this repository notifies a person.** The only receiver is a local test stub, and no
real e-mail address, chat workspace, pager or webhook has been chosen or tested.

## What exists

| Piece | File | State |
|---|---|---|
| Alert rules (60, of which 22 automation and 2 about alert delivery) | `infra/monitoring/prometheus/alerts.yml`, behaviour-tested with `promtool` in `alerts.test.yml` | done |
| Prometheus sends alerts to Alertmanager | `infra/monitoring/prometheus/prometheus.yml` (`alerting:`), plus a scrape job for Alertmanager's own metrics | done |
| Alertmanager routing, grouping, inhibition | `infra/monitoring/alertmanager/alertmanager.yml`, validated with `amtool check-config` | done |
| Alertmanager service | `docker-compose.monitoring.yml` (optional, not started by default) | done, not run as a compose stack |
| Receiver | a **local test stub**: `infra/monitoring/alertmanager/test/alert_stub.py` (loopback, records what it receives) | test only |
| Real operator destination | `alertmanager.operator.example.yml` shows the shape (placeholders only) | **not chosen** |

## Routing, grouping, inhibition

* **Grouping:** by `alertname` and `template`. Five rules failing for one template arrive in one
  notification; two templates arrive separately. A company or person is never a label.
* **Timing:** first notification after 30 s (10 s for `critical`), further members every 5 minutes,
  repeats every 4 h (`high` every 2 h, `critical` every 1 h) while still firing; `send_resolved` is on.
* **Inhibition** (one cause pages once): a stale scheduler tick suppresses the worker, completion and
  continuation alerts; workers not completing suppress continuation and slow-run alerts; a DEAD check
  suppresses its template's repeated-failure alerts; the API or database being down suppresses every
  automation alert. Healthy continuation and normal retries fire nothing at all.

## What was proven, and what was not

`infra/monitoring/alertmanager/test/local_e2e.py` runs **real Prometheus and real Alertmanager**
(containers on loopback ports 19090 / 19093), a synthetic metrics target and the stub receiver.
Ten scenarios passed (the harness lists them in this order):

1. Prometheus loads every automation rule (22) and each is healthy.
2. Prometheus is connected to Alertmanager.
3. A healthy system sends nothing.
4. A firing alert reaches the receiver with only bounded labels (no identifier in the payload).
5. Alerts are grouped per template, not merged into one notification.
6. A cause suppresses its symptoms (`suppressed` state, never delivered): a stale tick suppresses the worker, completion and continuation alerts.
7. A worker failure is not blamed on the scheduler.
8. Recovery is told as `resolved`.
9. A receiver that refuses requests is counted (`alertmanager_notification_requests_failed_total`), and the notification is delivered when it recovers.
10. The configuration validates (`amtool`) and routes every severity.

Scenario 1 inspects the automation group only; that Prometheus loads **all 60** rules, each healthy, was
confirmed separately in the independent review (`GATE_2_INDEPENDENT_CLOSURE_REVIEW.md`). Of the five
inhibition rules only the scheduler-cause one is exercised end to end (scenario 6); the others are checked
statically, and one of them has a known cross-company masking effect (review finding F-2).

Honest limits: the harness rewrites every rule's `for:` to `0m` and shortens the scrape and group
timers so it takes seconds (the real `for:` values are checked by promtool); the series are
synthetic; the receiver is a local stub. **This proves the path from a rule to a webhook, not that
any person received anything.** Real operator receipt remains a staging or production step.

```bash
# needs docker and the two images; sends nothing off the machine
apps/api/.venv/bin/python infra/monitoring/alertmanager/test/local_e2e.py
docker run --rm --entrypoint amtool -v "$PWD/infra/monitoring/alertmanager":/c quay.io/prometheus/alertmanager:v0.27.0 check-config /c/alertmanager.yml
docker run --rm --entrypoint promtool -v "$PWD/infra/monitoring/prometheus":/p quay.io/prometheus/prometheus:latest test rules /p/alerts.test.yml
```

## Setting a real destination (when the operator decides)

1. Choose the destination (a chat or paging webhook, or a mail relay the operator controls).
2. Put the secret in a file, never in a tracked file:
   `mkdir -p infra/monitoring/alertmanager/secrets && printf '%s' "$URL" > infra/monitoring/alertmanager/secrets/operator_webhook_url && chmod 0400 infra/monitoring/alertmanager/secrets/*`
   (the directory is git-ignored and mounted read-only into the container).
3. In `alertmanager.yml` replace the stub `url:` with `url_file: /etc/alertmanager/secrets/operator_webhook_url`
   (or add an `email_configs` entry with `auth_password_file`; see `alertmanager.operator.example.yml`).
4. `amtool check-config`, then `docker compose -f docker-compose.prod.yml -f docker-compose.monitoring.yml up -d alertmanager`.
5. Prove it deliberately (a test alert to a test channel the operator owns) and have the recipient
   confirm receipt with a timestamp. Until then this is **not** verified.
6. Name an owner and an escalation per severity (`OBSERVABILITY_ALERT_CATALOG.md`, section 1).

## While no real destination exists

Deliveries to the stub fail inside the compose network (nothing listens at 127.0.0.1:19099 in the
Alertmanager container). That is visible, not silent: `AlertDeliveryFailing`, the
`Alert delivery failures (1h)` dashboard panel, `alertmanager_notification_requests_failed_total`.
Alerts also remain on the Prometheus UI's Alerts page, and `infra/monitoring/hrms_monitor.sh` (cron,
log-based) is an independent second signal.


============================================================
=== END: docs/operations/ALERT_DELIVERY.md ===
============================================================


============================================================
=== BEGIN: docs/audits/automation-centre/AUTOMATION_CENTRE_COMPLETE_AUDIT_REPORT.txt ===
============================================================

HRMS AUTOMATION CENTRE: COMPLETE AUDIT REPORT
Audit date: 30 Nov 2026 | Branch: test | HEAD and PR #81 head: 601b239 | PR open, not merged | CI 6 of 6 green
All eleven audit documents combined into one file. Source files are in docs/audits/automation-centre/.

CONTENTS
  Part 1: FINAL_AUDIT_SUMMARY
  Part 2: IMPLEMENTATION_STATUS
  Part 3: FEATURE_COMPLETION_MATRIX
  Part 4: BACKEND_IMPLEMENTATION_AUDIT
  Part 5: DATABASE_SECURITY_AUDIT
  Part 6: API_AND_WEB_UI_AUDIT
  Part 7: MOBILE_INTEGRATION_AUDIT
  Part 8: TEST_COVERAGE_AND_GAPS
  Part 9: RELIABILITY_AND_OPERATIONS_AUDIT
  Part 10: PRODUCTION_READINESS_CHECKLIST
  Part 11: REMAINING_WORK_AND_ROADMAP

################################################################################
PART 1 OF 11: FINAL_AUDIT_SUMMARY.md
################################################################################

# Final audit summary

Read-only audit of the Automation Centre Phase 1 on 30 Nov 2026. State: branch `test`, HEAD and PR #81 head `601b2398`, PR open and not merged, CI 6 of 6 green (run 46396047514). Repository `/media/varun/varun29/work/staff-spectrum/HRMS`. Evidence classes used throughout: **implemented** (code exists), **tested** (a passing test in CI), **verified in staging** (none), **verified in production** (none). Detail is in the other documents in this folder.

## A. Overall completion

| Area | Estimate |
|---|---|
| Backend | 79% |
| Database and security | 77% (database 60%, security 100%) |
| API | 86% |
| Web UI | 78% |
| Mobile integration | 53% |
| Testing | 36% |
| Operational readiness | 37% |
| **Overall Phase 1** | **68%** |

Method: 60 requirement rows from the original design documents (`FEATURE_COMPLETION_MATRIX.md`); COMPLETE 1.0, IMPLEMENTED UNVERIFIED 0.6, PARTIALLY COMPLETE 0.4, NOT IMPLEMENTED 0; component score is the average of its rows; overall is a weighted average (backend 25, web 15, operations 15, database 10, security 10, API 10, testing 10, mobile 5). It is a count of requirements met with evidence, not of files or tests. Reading: the feature code is about four-fifths complete and well tested at unit and integration level; most of the missing third is evidence and operations (nothing has run outside CI), plus the defects below.

## B. What is complete (tested in CI)

Forced-RLS tenant isolation with composite keys and narrowed grants; permissions on all three paths; idempotent, leased, retry-safe execution that never repeats a finished action; company-timezone scheduling with a visible, non-UTC invalid-zone marker; 180-day retention; notify-only with no email path; four templates reading existing business data without writing; versioned, validated, audited rules; a read-only dry run; role-tiered visibility enforced by the API with identical refusals; the web library, form, preview, history, retry and tier-aware rendering; mobile path fallback; existing jobs untouched.

## C. What is partially complete

Probation template (works, but recipients are not branch-scoped); repeated-absence template (delivered as "repeated", not "consecutive", edge semantics untested); web history (no date filter, drawer or retry confirmation) and navigation (not permission-gated); mobile deep links (probation falls back to the list; no device run; pending-tap untested); migrations (pass CI and scratch databases, not merged or applied anywhere, no automated downgrade test); monitoring (counters exist, no alerting); documentation (checklists, no operator note).

## D. What is not implemented

Template-version drift handling; visible handling of invalid stored rules; alerting; automation heartbeat; execution-detail endpoint; migration downgrade and backfill test; Playwright coverage; staging acceptance; real two-process Beat, FCM and device verification. Future capabilities in `REMAINING_WORK_AND_ROADMAP.md`: more templates, email (blocked), contract and document expiry (blocked), schedules, event triggers, mobile read-only history, AI drafting, conflict detection.

## E. Critical risks

| Risk | Class |
|---|---|
| Probation notices reach branch-limited HR for other branches (name and date in the text) | privacy (F-01) |
| A template version bump re-keys and can resend a day's notices | data integrity (F-03) |
| An invalid stored rule is silently skipped | operational (F-04) |
| Failed or dead sweeps raise no alert | operational (F-05) |
| Never run with two real Beat processes or real workers | concurrency (R-01); only database-level simulation exists |
| Push never run against FCM; no device check | delivery |
| PR #81 bundles about 40 commits and 453 files of other work under an Automation title | release hygiene (F-13) |
| Tier selection for "company-wide HR" depends on the absence of a branch-assignment row | access policy (S-03) |
| Reassigned approver not reminded within the same week | correctness (F-06) |

No cross-tenant read or write path was found.

## F. Outstanding work

P0: none for merge. P1: F-01 recipient scoping; F-02 migration test; F-03 and F-04; F-05 alerting; operator note; the staging plan; product sign-off on tiers and absence semantics; human review of the bundled PR. P2: F-06 to F-12 and mobile and Playwright follow-ups. P3: purge suspended companies, explain CI skips, minor polish. Full list in `REMAINING_WORK_AND_ROADMAP.md`.

## G. Final verdicts

| Decision | Verdict |
|---|---|
| Implementation completeness | About **68%** of Phase 1 by weighted requirement evidence; feature code about four-fifths done |
| PR merge readiness | **Ready, with conditions**: CI green and the PR clean; a person must merge (migrations); acknowledge the bundled 40-commit scope; record F-01 as a must-fix before any multi-branch company enables the probation template. No rule is enabled by merging |
| Staging readiness | **Ready**, after F-01 is fixed or the probation template is left off, in an environment that can run real Beat and workers |
| Production readiness | **Not ready**: no staging evidence, alerting absent, F-01, F-03 and F-04 open, no rehearsed rollback |

## H. Next recommended phase

"Phase 1.1: hardening and staging verification" before any Phase 2 template. Order: merge decision; F-01; migration test; template-version and invalid-rule handling; alerting and operator note; run the staging plan and record only executed evidence; P2 items; then Phase 2 (more notify-only templates and conflict detection). A ready-to-use prompt is in `REMAINING_WORK_AND_ROADMAP.md`. It has not been executed.

## Audit boundaries

No application code, migration, test, environment variable, dependency, background job or permission was changed. Nothing was staged, committed, stashed, reset, cleaned or reverted; the 49 uncommitted entries (shift, schedule, roster and other work) are untouched. No database was touched in this audit, the shared development database included. No VPS or production access, no deployment, no merge. The only files created are the eleven documents in `docs/audits/automation-centre/` listed in `IMPLEMENTATION_STATUS.md` and `FEATURE_COMPLETION_MATRIX.md` (new, untracked and uncommitted).


################################################################################
PART 2 OF 11: IMPLEMENTATION_STATUS.md
################################################################################

# Automation Centre Phase 1: implementation status

Audit date 30 Nov 2026. Read-only audit: no application file, migration, test, database, environment variable or uncommitted work was changed, and nothing was staged, committed, merged or deployed. Earlier status reports were not trusted; every claim below was re-derived from the source, Git, the PR and CI logs. "Verified" means verified in CI or on a disposable database. **Nothing has been verified in staging or production, and no rule is enabled for any company.**

## 1. Repository and GitHub state (recorded)

| Item | Value |
|---|---|
| Repository root | `/media/varun/varun29/work/staff-spectrum/HRMS` (the session folder `varun28` is an empty stale mount) |
| Branch / HEAD | `test` / `601b2398fa43aeb5af3132700b2e387be624e43b`, equal to `origin/test` |
| Working tree | 49 entries: 26 modified, 23 untracked, **0 staged** (shift hours, schedule, roster, mobile attendance and other documents; untouched by this audit) |
| PR #81 | OPEN, `test` into `main`, mergeable, merge state `CLEAN`, not merged, no review decision, title `feat(hrms): introduce configurable Automation Centre` |
| PR head | `601b239` (docs-only); previous heads `d01a9ef` (remediation), `ec340fd` (implementation) |
| Commits in the PR | 40 (the PR bundles push notifications, digests, error handling, mobile UX and parity work with the Automation Centre) |
| PR size | 453 files against `main` (the API listing; `gh pr view` stops at 100) |
| CI at `601b239` (run 46396047514) | **6 of 6 pass**: API lint, typecheck, boundaries, unit, integration 1h01m (unit 3332 passed, 23 skipped; integration and security 2879 passed, 81 skipped, 1 xfailed); API migration tests 32 passed; web 177 files, 1314 tests; mobile 1599 passed, 2 skipped; dependency scan; secret scan. No failed jobs |
| Remediation committed and pushed? | Yes: `d01a9ef` and `601b239` on `origin/test` |
| Bot comments | The auto-merge workflow has commented repeatedly that it did not merge because the PR changes `apps/api/alembic/versions/20261124090000`, `20261125090000`, `20261126090000`. A person must merge. One Codex review (on an older commit, about FCM token pruning) was addressed |

Commit history for this feature: `ec340fd` (implementation: 57 files, +8592), `d01a9ef` (remediation D1 to D4, 21 files), `601b239` (docs). Between `ec340fd` and `601b239` no dependency, lockfile or `.github` file changed.

**Overlap with uncommitted work.** No uncommitted file is an Automation Centre file. Three overlaps, reported only: (1) `apps/api/src/hrms/modules/organisation/service.py` is dirty (shift draft locking, 30 lines) and also carries the PR's 18 committed Automation lines; the hunks are separate. (2) `apps/mobile/lib/features/employees/domain/employee_directory.dart` is dirty (10 changed lines) and belongs to the employee list that the D1 deep-link fallback opens. (3) `apps/api/scripts/sql/seed_company_mock_notifications.sql` is dirty (`ON CONFLICT` clauses); it is a mock-data seed, not Automation.

**Corrections to earlier reports.** The line "PR #81 is 100 files and has no shift file" was wrong (the list was capped); it is 453 files and includes earlier committed shift, roster and attendance work. It is corrected in `EXECUTION_SEQUENCE.md`. The G3 note that HR "sees counts" is superseded by the three-tier visibility. The roadmap's "actions call `notify()` and `enqueue_email`" was superseded by the no-email decision.

## 2. Completion by component

Method. `FEATURE_COMPLETION_MATRIX.md` lists 60 requirement rows taken from the original documents (roadmap, engine architecture, templates, API proposal, UI plan, security, reliability, testing strategy). Each row gets a status, and each status a credit: COMPLETE 1.0, IMPLEMENTED, UNVERIFIED 0.6, PARTIALLY COMPLETE 0.4, NOT IMPLEMENTED or BLOCKED 0; NOT APPLICABLE rows are excluded. A component score is the average credit of its rows. The overall figure weights the components by what a release depends on (backend 25, web 15, operations 15, database 10, security 10, API 10, testing 10, mobile 5). Rows are requirements, not files or tests, so ten extra tests do not move a score unless they close a requirement. "Complete" requires test evidence; code without it scores 0.6 at most.

| Component | Rows | Score | What holds it back |
|---|---|---|---|
| Backend (engine, templates, scheduling) | 17 | **79%** | no real Beat/worker run; template version drift unhandled; invalid rules invisible; absence is "repeated", not "consecutive"; probation recipients not branch-scoped |
| Database | 4 | **60%** | not merged or applied anywhere but disposable databases and CI; no automated downgrade or backfill test |
| Security and permissions | 3 | **100%** | no staging or real-login check yet |
| Database and security together | 7 | 77% | (row average of the two above) |
| API | 7 (+1 not applicable) | **86%** | no execution-detail endpoint; stats shape adapted |
| Web UI | 9 | **78%** | nav not permission-gated; history has no date filter, drawer or retry confirmation; accessibility and responsive layout unexercised |
| Mobile integration | 3 (+1 not applicable) | **53%** | probation links fall back to the list; tap flow not tested end to end; no device run |
| Testing | 9 | **36%** | no Playwright, real-process concurrency, real push, real-browser HR tiers, staging |
| Operational readiness | 6 | **37%** | no alerting, no staging acceptance, no rehearsed rollback, no operator note |
| **Overall Phase 1** | 60 | **68%** | |

Reading the numbers: the **feature code is roughly four-fifths done and well tested at unit and integration level**; the missing third is almost entirely evidence and operations (nothing has run outside CI), plus a short list of real defects below.

## 3. What is complete (verified in CI)

Tenant-isolated schema with forced RLS and composite tenant keys; permissions and grants on every path; the engine's idempotent, leased, retry-safe execution; company-timezone scheduling with a visible, non-UTC invalid-zone marker; 180-day retention; notify-only with no email path; four templates reading existing business data; rule lifecycle with `If-Match`, validation and audit; dry run that cannot write; role-tiered visibility enforced by the API; web library, form, preview, history, retry and role-tiered rendering; mobile path fallback; existing Beat jobs untouched.

## 4. Defects and gaps found (all new in this audit unless stated)

| ID | Severity | Finding | Evidence |
|---|---|---|---|
| F-01 | P1 | `PROBATION_ENDING` recipients are not branch-scoped. `permission_holder_user_ids` returns every user whose role grants `EMPLOYEE.CONFIRM` at COMPANY scope, which includes every `HR_ADMIN`; branch narrowing happens only at request time. A branch-limited HR administrator is notified (name, end date) about employees outside their branches. `reviewer_user_ids_for_employee` already solves this for approvals | `catalogue.py` probation `find_subjects`; `notification/producer.py` |
| F-02 | P1 | No automated test for the migration's downgrade or backfill; the CI migration job does not include the revision. Done by hand twice on scratch databases | `ci.yml` migration step |
| F-03 | P1 | Template version drift is unhandled. The rule stores `template_version` but nothing compares it; the key embeds the current version, so a bump changes every key and can re-send that day | `engine._key`, `service.save_rule` |
| F-04 | P1 | A rule with unknown template or invalid stored parameters is skipped with a log line and a counter only; the rule stays enabled and the administrator sees nothing | `engine._run_rule` |
| F-05 | P1 | No alerting on failed or dead sweeps or on a stalled `automation.run_due`. Counters exist; no alert, dashboard or automation-specific heartbeat | `engine.py`, `ops/` |
| F-06 | P2 | Pending-approval reminders are keyed per request per ISO week, so an approver reassigned within the week is not reminded until the next week | `catalogue.PendingApprovalTemplate` |
| F-07 | P2 | "Consecutive absence" was delivered as repeated absence (a recorded decision); weekly-off, holiday and approved-leave handling is inherited and untested through this template; employees with no reporting manager are dropped silently | `AbsencePatternTemplate` |
| F-08 | P2 | Web: nav item not permission-gated; no history date filter or detail drawer; retry has no confirmation | `nav-items.ts`, `history-panel.tsx` |
| F-09 | P2 | `lookups.company_tz_name` still returns `"UTC"` for a blank zone (unreachable on the run path, but a trap for future callers) | `lookups.py` |
| F-10 | P2 | Pending approval imports a private helper (`_stage_reviewers`) and does per-row lookups (N+1) up to the 2000-subject cap; a rule matching more than 2000 sends nothing and fails | `catalogue.py` |
| F-11 | P2 | Missing-punch re-notifies the same missing day daily for `lookback_days` (design, but undocumented in the card), in addition to the existing 10:00 e-mail | `MissingPunchTemplate` |
| F-12 | P2 | Task hard limit 1800 s versus sweep lease 1200 s: a very long sweep can be taken over while still running (safe, wasted work); `automation.run_company` is not `acks_late`, so a lost task waits for the next 15-minute tick | `celery_app.py`, `engine.py` |
| F-13 | P2 | PR #81 carries about 40 commits of unrelated features under an Automation title; reviewers and release notes will miss them | PR |
| F-14 | P3 | Suspended companies are not purged by retention; CI skip counts (23 unit, 81 integration) are not explained in the logs | `tasks.py`, CI |

## 5. Verdicts (detail in `FINAL_AUDIT_SUMMARY.md`)

| Decision | Verdict |
|---|---|
| Implementation completeness | Phase 1 about **68%** overall; feature code about four-fifths |
| PR merge readiness | **Ready to merge, with conditions** (a person merges; no unresolved merge blocker; F-01 and the unrelated-bundle risk must be acknowledged) |
| Staging readiness | **Ready for staging**, provided F-01 is fixed or the probation template is left off, and the staging plan in `PRODUCTION_READINESS_CHECKLIST.md` is run |
| Production readiness | **Not ready** (nothing verified outside CI; F-01 to F-05 open; no alerting) |


################################################################################
PART 3 OF 11: FEATURE_COMPLETION_MATRIX.md
################################################################################

# Feature completion matrix

Audit date: 30 Nov 2026. Repository `/media/varun/varun29/work/staff-spectrum/HRMS`, branch `test`, HEAD `601b239`, PR #81 (open, not merged). Evidence is from source, Git, the PR and the CI run on `601b239` (run 46396047514, all six jobs green). Nothing was executed against a database in this audit; test results are CI results or results recorded in earlier sessions and labelled as such.

Status vocabulary: COMPLETE (implemented and supported by passing tests), IMPLEMENTED, UNVERIFIED, PARTIALLY COMPLETE, NOT IMPLEMENTED, BLOCKED, NOT APPLICABLE. "Verified" means verified in CI or on a disposable database; **nothing is verified in staging or production.**

| ID | Requirement | Planned behaviour | Actual implementation | Evidence | Test evidence | Status | Remaining work |
|---|---|---|---|---|---|---|---|
| BE-01 | Code-owned, versioned template registry | Templates in code with stable code and version | `templates.py` `register_template`; four classes in `catalogue.py`; `version` ClassVar | `templates.py`, `catalogue.py` | `test_every_template_is_registered_with_its_own_notification_type` | COMPLETE | - |
| BE-02 | Template version drift handled | Rule disabled and audited when the template version moves (RELIABILITY_AND_MONITORING) | `automation_rule.template_version` is stored but never compared. The idempotency key embeds the *current* template version, so a version bump re-keys the day's sweep and subjects and can re-send | `engine._key`, `service.save_rule` | none | NOT IMPLEMENTED | Decide the policy (disable, or keep keys stable across compatible versions) before the first template change |
| BE-03 | Parameter validation | Pydantic models, unknown keys refused, bounds | `extra="forbid"` models, bounds, cross-field validators; same validation on save and dry run | `templates.py`, `service.validate_params` | `test_dry_run_validates_parameters_and_template`, `test_missing_punch_params_need_someone_to_tell`, `params.test.ts` (7) | COMPLETE | - |
| BE-04 | Unknown or invalid stored rules handled safely | Rule disabled, history row, admin sees it | Engine skips the rule and counts `unknown_template` / `invalid_params` in the run summary and a log line; the rule stays enabled; no history row; admin sees nothing | `engine._run_rule` | `test_unknown_template_and_bad_params_do_not_stop_other_rules` (other rules continue) | PARTIALLY COMPLETE | Record a visible marker (as for the timezone case) and surface it in Needs attention |
| BE-05 | Rule create, update, enable, disable | Versioned (`If-Match`), validated, audited, one rule per template per company | `service.save_rule/set_enabled`; `UNIQUE (company_id, template_code)`; `version` column; audit rows `AUTOMATION_RULE_*` | `service.py`, migration | `test_rule_lifecycle_is_versioned_validated_and_audited` | COMPLETE | - |
| BE-06 | Scheduled per-company execution | Beat every 15 min fanning out per company | `automation-run-due` crontab `*/15`, `dispatch_per_company`, `automation.run_company`; retention task 03:45 | `celery_app.py`, `tasks.py` | `tests/unit/modules/automation/test_tasks.py` (5, no real Beat) | IMPLEMENTED, UNVERIFIED | Run a real worker and two Beat processes on staging |
| BE-07 | Company timezone and business date | Rule due after company-local time; date is company-local | `_company_zone`, `_due`, `business_date = local_now.date()` | `engine.run_company` | `test_nothing_runs_before_the_company_local_time`, `test_company_local_time_uses_the_company_zone_not_utc` | COMPLETE | - |
| BE-08 | Missing or invalid timezone | Skip, never UTC, visible | Skip plus one `SKIPPED` marker per rule per UTC day, labelled as UTC detection (D4). Helper `lookups.company_tz_name` still returns `UTC` for a blank zone, but it is unreachable on the run path because the engine skips first | `engine._record_timezone_skips` | 5 engine tests, API test `test_an_unusable_timezone_is_visible_...` | COMPLETE | Remove the latent `UTC` fallback in `lookups.company_tz_name` (P2) |
| BE-09 | One execution per rule per business date, DB-backed claims | Unique key plus lease | `UNIQUE (company_id, idempotency_key)`, `UPDATE ... WHERE status IN (...)` claim, 20-minute lease, `FOR UPDATE SKIP LOCKED` per subject | `engine._claim_sweep`, `_deliver_once` | `test_concurrent_schedulers_deliver_exactly_once`, `..._one_subject_sends_once`, `test_a_live_lease_is_respected_and_an_expired_one_is_taken_over` (in-process `asyncio.gather`, real Postgres) | COMPLETE | - |
| BE-10 | Real multi-process worker and Beat concurrency | Tolerates two Beat schedulers | Designed for it; never executed with real processes | `tasks.py` docstring | none | IMPLEMENTED, UNVERIFIED | Staging: two Beat plus two workers |
| BE-11 | Retry, partial success, terminal failure | 3 attempts, never repeat success, DEAD | `MAX_ATTEMPTS=3`, action row status, notification dedupe key, manual retry grants a fresh 3 attempts | `engine.py` | `test_a_failed_subject_is_retried_without_repeating_...`, `test_three_failures_end_in_dead_...`, `test_an_action_that_already_succeeded_is_not_sent_again`, `test_manual_retry_*` | COMPLETE | - |
| BE-12 | Retention 180 days | Daily purge | `purge_company`, Beat 03:45, ACTIVE/TRIAL companies only | `engine.purge_company` | `test_retention_deletes_only_this_companys_old_history` | COMPLETE | Suspended companies are not purged (P3) |
| BE-13 | Notify-only, no email | One action `notify_in_app` | CHECK constraint, no email path, templates read in a read-only transaction | migration, `engine.py` | `test_email_is_not_an_accepted_action`, `test_the_engine_never_enqueues_email`, `test_a_template_cannot_write_during_dry_run_or_a_real_run` | COMPLETE | - |
| BE-14 | Template: missing punch | Reuse the incomplete-day detector, no duplicate email | Reads `attendance_day.attendance_status = 'INCOMPLETE'` (the stored result, not a recomputation); employee and/or manager; period = business date, so the same missing day is re-notified each day for `lookback_days` | `catalogue.MissingPunchTemplate` | 3 template tests (employee and manager, manager-only, params) | COMPLETE | Edge tests: inactive employee, locked day (P2) |
| BE-15 | Template: consecutive absence | Consecutive absence alert | Delivered as *repeated* absence: calls `PatternAlertService` (`frequent_absence`, optional `repeat_absent_weekday`), thresholds product-wide. Consecutive-day logic does not exist. Holiday, weekly-off and leave handling is inherited from the dashboard rules and not tested through this template. Employees with no reporting manager are dropped silently | `catalogue.AbsencePatternTemplate` | `test_absence_pattern_goes_to_the_manager_once_a_week`, `..._can_include_the_same_weekday_habit` | PARTIALLY COMPLETE | Confirm the product decision; add weekly-off, holiday and approved-leave fixtures; decide a fallback recipient |
| BE-16 | Template: pending approval (leave, overtime, regularisation) | Remind the current reviewer, never act | Three flows, current-stage reviewers via `notification.approvals._stage_reviewers` (a private helper), weekly period, requester excluded, reminder marked read when decided. A reviewer reassigned *within the same ISO week* is not reminded until next week (key is request plus week). Per-row lookups (N+1) up to the 2000 cap | `catalogue.PendingApprovalTemplate` | `test_pending_approvals_remind_the_current_reviewer_and_change_nothing`, `test_kinds_can_be_switched_off`, `test_the_reminder_is_marked_read_when_the_request_is_decided` | COMPLETE | Reassignment test and decision; make `_stage_reviewers` a public helper (P2) |
| BE-17 | Template: probation ending | Remind manager and HR before `probation_end_date`, never confirm | Uses `employment.probation_end_date`, `status='PROBATION'`, active and not terminated; manager plus `EMPLOYEE.CONFIRM` holders; overdue window 30 days. **Defect:** recipients come from `permission_holder_user_ids`, which returns every user whose *role* carries the permission at COMPANY scope, so branch-limited `HR_ADMIN` users are told about employees outside their branches (name and date in the body). The sibling `reviewer_user_ids_for_employee` exists to avoid exactly this | `catalogue.ProbationEndingTemplate`, `notification/producer.py` | 3 template tests; none for branch scoping, null date, inactive employee | PARTIALLY COMPLETE | Use the branch-aware reviewer helper; add tests (P1 before enabling for a multi-branch company) |
| DB-01 | Three tables with composite tenant FKs, FORCE RLS, narrowed grants | As proposed | Verified on a disposable database and in CI | migration `20261126090000` | `test_automation_rls.py` (16), CI | COMPLETE | - |
| DB-02 | Permissions and grants everywhere | VIEW and MANAGE; admin both, HR view | Migration backfill, `register_company`, dev seed | migration, `organisation/service.py`, `seed/bootstrap.py` | `test_new_companies_get_the_agreed_default_grants`, `test_seed_automation_permissions.py` (2) | COMPLETE | - |
| DB-03 | Migration chain merged and applied | Applied in staging, then production | Three migrations pass CI and a disposable database; not merged; not applied in staging or production | PR #81 open | CI migration job (32), local run (earlier session) | PARTIALLY COMPLETE | Merge, then apply to staging first |
| DB-04 | Automated downgrade and backfill test | Migration test for the new revision | None. The CI migration job runs `test_attendance_r2_migrations.py` only; downgrade and backfill were run by hand once | `ci.yml` | none | NOT IMPLEMENTED | Add `test_automation_migration.py` to the strict job (P1) |
| SEC-01 | Tenant isolation including the worker role | Company A cannot read company B | Runner uses `session_scope(company_id)` as `hrms_app`; RLS and FK tests | `engine.py`, `test_automation_rls.py` | 16 security tests, 31 engine tests as `hrms_app` | COMPLETE | - |
| SEC-02 | Role-tiered run visibility (D3) | full / status / none | `router.visibility_of`, `person_detail_access` (one identical 403 before any lookup); stats and templates trimmed | `router.py`, `service.py` | `test_branch_privacy.py` (8 functions, 18 cases) with deliberate-break controls | COMPLETE | Real-browser and real-login check on staging |
| SEC-03 | Small-group and zero disclosure | No counts for restricted callers | No counts of any size, zero included; no branch-scoped aggregates exist | `EXECUTION_SEQUENCE.md` | privacy tests | COMPLETE | Branch attribution of runs if branch-scoped counts are ever wanted |
| API-01 | Template list and one template | GET | `GET /v1/automation/templates`, `/templates/{code}` | `router.py` | `test_library_lists_the_four_templates...` | COMPLETE | - |
| API-02 | Save, enable, disable | PUT with `If-Match`; enable/disable | `PUT /rules/{code}`, `POST /rules/{code}/enable\|disable` | `router.py` | lifecycle and view-only tests | COMPLETE | - |
| API-03 | `GET /rules` | List rules | Not built; the rule is embedded in each template | - | - | NOT APPLICABLE | None: the template list carries the rule |
| API-04 | Dry run | `POST .../test`, read-only | `POST /templates/{code}/dry-run`, read-only transaction, capped at 50, recipient counts only | `engine.dry_run` | `test_dry_run_sends_and_writes_nothing`, `..._is_capped_at_fifty` | COMPLETE | - |
| API-05 | Execution history | Paged, filtered | `GET /executions` with template, status, kind, paging | `router.py` | `test_history_filters_retry_and_statistics` | COMPLETE | - |
| API-06 | Execution detail | `GET /executions/{id}` | Not built; row detail is inline in the list | - | - | NOT IMPLEMENTED | Build only if the UI gets a detail drawer |
| API-07 | Retry | `POST /executions/{id}/retry` | Built, audited, refused for restricted callers | `router.py`, `engine.retry_execution` | `test_manual_retry_*`, privacy tests | COMPLETE | - |
| API-08 | Statistics | Enabled, failed today, dead | `GET /stats`: per-status person counts over N days, rules needing attention, `visibility` | `service.stats` | stats tests | COMPLETE | Adapted shape; the plan's three counts are not returned |
| WEB-01 | Navigation gated by `AUTOMATION.VIEW` | Hide the nav item without the permission | Item is always shown under Administration (the repo's nav convention); a user without the permission gets an error state | `nav-items.ts` | none | PARTIALLY COMPLETE | Gate the item or show a clear no-access state (P2) |
| WEB-02 | Template library, enable and disable | Cards, confirmed turn-on, immediate turn-off | `template-card`, `enable-dialog` (shows today's reach), turn-off | `components/automation` | `page.test.tsx` (26) | COMPLETE | - |
| WEB-03 | Parameter form and time-zone label | Generated from schema | `rule-dialog`, `params.ts`, server error mapping | `rule-dialog.tsx` | vitest | COMPLETE | - |
| WEB-04 | Dry-run preview | Up to 50, truncation note | `PreviewPanel` | `rule-dialog.tsx` | vitest | COMPLETE | - |
| WEB-05 | History | Filters (template, status, date), detail drawer, retry with confirmation | Filters: automation, outcome, kind; pagination; inline retry with no confirmation dialog; no date filter; no drawer | `history-panel.tsx` | vitest | PARTIALLY COMPLETE | Date filter, confirmation, drawer (P2) |
| WEB-06 | Loading, empty, error, 409 states | All designed | Present for library and history | components | vitest | COMPLETE | - |
| WEB-07 | Role tiers in the UI | Hide what the API withholds | Driven by `stats.visibility` | `page.tsx` | vitest for status and none tiers | COMPLETE | - |
| WEB-08 | Accessibility | Labelled controls, named switches | Labels, roles, aria on retry; no automated a11y check | components | none | IMPLEMENTED, UNVERIFIED | Axe or manual keyboard pass |
| WEB-09 | Responsive layout | Phone width usable | `md:grid-cols-2`, table; not exercised at phone width | components | none | IMPLEMENTED, UNVERIFIED | Manual pass |
| MOB-01 | Template notifications appear in inbox and push | Generic inbox | Reuses the notification list; no per-type icon; push via `notify()` only when `PUSH_PROVIDER=fcm` | `notification/service.py` | existing tests; none automation-specific | IMPLEMENTED, UNVERIFIED | Device check |
| MOB-02 | Deep links for the four types | Open the item | Leave, overtime and regularisation item routes exist; missing punch and absence go to `/app/regularizations` and `/app/attendance`; probation falls back to the employee list (D1) | `app_notification.dart` | `notifications_test.dart` (router-level) | PARTIALLY COMPLETE | Employee-detail screen is a product decision; device check |
| MOB-03 | Killed-state, unauthenticated and invalid taps | Safe | Pending tap waits for sign-in; invalid or foreign URLs fall back to the notifications list. Unit-tested for path mapping only | `notification_popup_host.dart` | path tests only; no test of the pending-until-signed-in flow | IMPLEMENTED, UNVERIFIED | Widget test and a device test |
| MOB-04 | Mobile automation screens | None in Phase 1 | None | - | - | NOT APPLICABLE | Phase 3 candidate |
| OPS-01 | Metrics | Prometheus counters | `hrms_automation_executions_total`, `hrms_automation_sweeps_total` | `engine.py` | none | PARTIALLY COMPLETE | Confirm they are scraped and add a dashboard |
| OPS-02 | Alerting on failed or dead rules | Alert | None; failures show only in the admin screen and logs | - | - | NOT IMPLEMENTED | Alert on `FAILED`/`DEAD` sweeps and on a stale `automation.run_due` |
| OPS-03 | Audit logging | Rule changes and retries | Audited with params, never people | `service.py` | audit assertions in lifecycle test | COMPLETE | - |
| OPS-04 | Operator runbook | Short note on the 15-minute tick and timezone | Release checklist only | `RELEASE_CHECKLIST.md` | - | PARTIALLY COMPLETE | Write the operator note |
| OPS-05 | Staging acceptance of the four scenarios | Each passes once | Not run | - | none | NOT IMPLEMENTED | Run `TESTING_STRATEGY.md` end-to-end scenarios |
| OPS-06 | Rollback | Documented | Documented in the checklist (disable rule, remove Beat entry, redeploy, downgrade); never rehearsed | `RELEASE_CHECKLIST.md` | downgrade run once on a scratch DB | PARTIALLY COMPLETE | Rehearse on staging |
| TST-01 | API unit, integration, security | Real DB, as `hrms_app` | Present and green in CI at `601b239` | tests/ | CI run 46396047514 | COMPLETE | - |
| TST-02 | Web unit and integration | Component tests | Present and green | `page.test.tsx` | CI | COMPLETE | - |
| TST-03 | Mobile tests for this feature | Fallback and tap tests | Path and router tests only | `notifications_test.dart` | CI mobile job | PARTIALLY COMPLETE | Pending-tap and push-payload tests |
| TST-04 | Migration tests for the new revision | Up, down, backfill | Upgrade via CI `alembic upgrade head`; no automated downgrade or backfill | - | - | PARTIALLY COMPLETE | See DB-04 |
| TST-05 | Playwright end-to-end | One browser pass | None exist; CI has no Playwright step | `apps/web/e2e` | none | NOT IMPLEMENTED | Add a spec and a CI step, or a signed-off manual pass |
| TST-06 | Real multi-process Beat and worker | Two Beat processes | Never run | - | none | NOT IMPLEMENTED | Staging |
| TST-07 | Real push delivery (FCM) | Delivered to a device | Never run; `PUSH_PROVIDER` defaults to disabled | - | none | NOT IMPLEMENTED | Staging with test Firebase credentials |
| TST-08 | Real-browser HR tiers | Three logins | Never run | - | none | NOT IMPLEMENTED | Staging |
| TST-09 | Template edge cases | Null dates, inactive staff, weekly off, reassignment | Core cases covered; edge cases listed in BE-14 to BE-17 missing | `test_templates.py` (13) | - | PARTIALLY COMPLETE | Add the missing cases (P1 for probation scoping) |

## Totals

| Status | Rows |
|---|---|
| COMPLETE | 30 |
| PARTIALLY COMPLETE | 13 |
| NOT IMPLEMENTED | 9 |
| IMPLEMENTED, UNVERIFIED | 6 |
| NOT APPLICABLE | 2 |

60 rows. Component scores and the scoring method are in `IMPLEMENTATION_STATUS.md`.


################################################################################
PART 4 OF 11: BACKEND_IMPLEMENTATION_AUDIT.md
################################################################################

# Backend implementation audit

Source: `apps/api/src/hrms/modules/automation/` (`templates.py`, `catalogue.py`, `engine.py`, `service.py`, `router.py`, `tasks.py`, `lookups.py`, `schemas.py`, `models.py`, `permissions.py`) at `601b239`. Evidence is code reading plus the CI run on that commit; nothing was executed against a database during this audit.

## A. Template registry

| Question | Finding |
|---|---|
| Where defined | Four classes in `catalogue.py`, registered at import through `register_template` into `TEMPLATES` (`templates.py`); `tasks.py` and `service.py` import the catalogue so they are always registered |
| Code-owned, versioned, stable id | Yes: `code` (`MISSING_PUNCH`, `ABSENCE_PATTERN`, `PENDING_APPROVAL`, `PROBATION_ENDING`), integer `version` ClassVar. A duplicate code with a different class is refused |
| Parameter schema validated | Yes: Pydantic models with `extra="forbid"`, ranges, and cross-field validators ("choose someone to notify", "choose a kind of request"). The JSON schema is served to the form |
| Invalid parameters rejected | On save, on dry run (same function), and with `INVALID_PARAMETERS` and per-field details |
| Old rule configs after a template change | **Not handled (F-03).** `automation_rule.template_version` is written at creation and never read. The idempotency key includes the template's current version, so a version bump re-keys the day's sweep and every subject key, and the same notifications can go out again that day. The original design said the rule would be disabled and audited on a mismatch; that is not implemented |
| Unknown or retired template | Engine counts `unknown_template` and skips; the API 404s on a code that is not registered. The stored rule stays enabled and nothing is shown to the administrator (F-04) |

## B. Rule management

Create (disabled), update, enable, disable exist. One rule per template per company (`UNIQUE (company_id, template_code)`). Updates need `If-Match`; a stale version returns 409 `VERSION_CONFLICT`; a concurrent create loses on the unique key and returns the same code. `_lock_rule` takes `FOR UPDATE`. Every create, update, enable, disable and retry is written to the audit log with the parameters, never the people. There are no configuration snapshots beyond the audit rows (`before`/`after`) and the `version` counter. Permission checks: `AUTOMATION.MANAGE` for writes, `AUTOMATION.VIEW` for reads, plus the visibility tier. Tests: `test_rule_lifecycle_is_versioned_validated_and_audited`, `test_view_only_user_can_read_but_never_change`, `test_a_user_without_the_permission_is_refused_everywhere`, `test_companies_cannot_see_or_touch_each_others_rules_and_history`.

## C. Trigger and evaluation engine

| Behaviour | Finding | Test |
|---|---|---|
| Scheduled execution | Beat `automation-run-due`, crontab `*/15`, fan-out `dispatch_per_company` to `automation.run_company` per ACTIVE or TRIAL company | `test_tasks.py` (5; no real Beat) |
| Per-company execution | Yes; each database step runs in `session_scope(company_id)` as the runtime role, no bypass role | engine tests as `hrms_app` |
| Company timezone, business date | `local_now = now.astimezone(zone)`, `business_date = local_now.date()`, due when local time has passed the rule's `local_time` | two tests |
| Several rules independently | Per rule sweep keys, each with its own `local_time`; one rule's exception is caught and counted (`rule_error`) and the loop continues | `test_independent_rules_run_on_their_own_schedules...`, `test_a_failing_rule_does_not_block_a_healthy_one...` |
| Missed tick recovery | A rule is considered at every tick after its time, so a missed tick is recovered at the next one the same business date. A sweep abandoned mid-run is retaken after the 20-minute lease (max 3 attempts) | lease test |
| Disabled rules | Not selected (`WHERE enabled`) | `test_a_disabled_rule_does_nothing` |
| Invalid company timezone | Skipped with a visible `SKIPPED` marker per rule per UTC day (D4); no UTC fallback in the run path | five engine tests, one API test |
| Fan-out and limits | Per-company task limits 1500 s soft and 1800 s hard; at most 2000 subjects per sweep (a rule matching more fails closed and sends nothing); dry run capped at 50 | tests for cap |

Gap F-12: the lease (1200 s) is shorter than the hard limit (1800 s), so a sweep that is merely slow can be taken over by the next tick; delivery is claimed per subject so no duplicate message results, but work is duplicated. `automation.run_company` is not `acks_late`: a worker killed mid-task loses the task until the next 15-minute tick.

## D. Condition evaluation and reuse of business logic

| Template | What it reads | New business logic? |
|---|---|---|
| Missing punch | the stored `attendance_day.attendance_status = 'INCOMPLETE'` (written by the attendance engine) for unlocked days in the lookback window, active employees | none (no recomputation of punches, grace or lateness) |
| Absence | `PatternAlertService.alerts` (the same service behind the attendance pattern alerts); kinds `frequent_absence`, optionally `repeat_absent_weekday` | none; thresholds are product-wide settings |
| Pending approval | the three request tables' stored `status`, `approval_stage`, age column; reviewers from `notification.approvals._stage_reviewers` | one new rule: age in whole company-local days against `min_age_days` |
| Probation | `employee.status = 'PROBATION'`, `employment.probation_end_date` | a date-window predicate only |

Nothing duplicates lateness, grace, leave-approval or overtime-approval formulas. Coupling risk: the pending template imports a private helper.

## E. Action execution

Only `notify_in_app` exists (CHECK constraint on `automation_action_execution.action_code`; test `test_email_is_not_an_accepted_action`). The notification type is one per template (`AUTOMATION_*`). Recipients are resolved on the server from business data (employee login, reporting manager, stage reviewers, permission holders); rule parameters cannot carry user ids (`extra="forbid"`; the published API shape has no recipient field: `test_the_published_api_shape_has_no_email_or_channel_field`). `notify` is called inside the subject's transaction with a per-recipient dedupe key `AUTO:<execution key>`; because `notify` swallows its own failures, success is read back from the `notification` rows. The existing push follow-on is reused (`_queue_push` after commit when `PUSH_PROVIDER` is not `disabled`); there is **no automation-specific push test** and push has never been run against FCM. No template writes: templates run in a read-only transaction (Postgres enforces it) and `test_a_template_cannot_write_during_dry_run_or_a_real_run` proves it. No approval, rejection, confirmation, reassignment or payroll change is reachable. **Email is not implemented or exposed.**

## Template behaviour matrices

### 1. Missing punch (`MISSING_PUNCH`)

| Behaviour | Result | Evidence |
|---|---|---|
| Reuses the incomplete-day detector | Reads the stored `INCOMPLETE` status; does not recompute | code |
| Existing 10:00 reminder job unchanged | Yes; no diff to the attendance reminder code | `git diff` of the automation commits |
| No duplicate e-mail | Adds none; the existing e-mail and the new in-app note can both reach an employee (documented in the card text) | `test_missing_punch_tells_the_employee_and_manager_and_queues_no_email` |
| Recipients | Employee (own login) and/or reporting manager at the business date; at least one must be chosen | tests |
| Duplicates | One note per employee per day; one per manager per day; the same missing day is repeated daily while inside `lookback_days` (F-11) | idempotency tests |
| Company timezone and date | Window is business date minus N days to yesterday (today excluded) | code |
| Edge cases not tested | inactive or terminated employee (excluded by SQL, untested), locked day, employee without login | gap |

### 2. Repeated absence (`ABSENCE_PATTERN`)

| Behaviour | Result |
|---|---|
| Reuses `PatternAlertService` read-only | Yes |
| "Consecutive" absence | Not implemented; the service counts absences in a window (recorded decision, "repeated absence") |
| Working days, holidays, weekly off, approved leave | Inherited from `AttendanceSummaryService` rules; never tested through this template |
| Employee status | Inherited from the dashboard population; not tested here |
| Duplicates | One note per manager per ISO week (`period = _week`) |
| Recipients | Reporting manager only; employees with no manager are dropped silently (F-07) |
| Tests | `test_absence_pattern_goes_to_the_manager_once_a_week`, `..._can_include_the_same_weekday_habit` |

### 3. Pending approval (`PENDING_APPROVAL`)

| Behaviour | Leave | Overtime | Regularisation |
|---|---|---|---|
| Pending status used | `SUBMITTED` | `PENDING` | `SUBMITTED` |
| Age column | `submitted_at` | `created_at` | `submitted_at` |
| Reviewer resolution | current stage via `_stage_reviewers` | same | same |
| Decided requests excluded | yes (status filter) | yes | yes |
| Reminder changes the request | no (verified by comparing statuses) | no | no |
| Retry duplicates | none (execution key plus notification dedupe) | none | none |
| Link | `/app/leave-applications/<id>` | `/app/overtime/<id>` | `/app/regularizations/<id>` |

Reassigned approver: the reviewer is resolved at run time, so a reassignment is honoured at the next sweep, but the key is request plus ISO week, so the new approver is not told in the same week (F-06). The requester is excluded as a reviewer. The reminder is marked read when the request is decided (`settle`). Tests: `test_pending_approvals_remind_the_current_reviewer_and_change_nothing`, `test_kinds_can_be_switched_off`, `test_the_reminder_is_marked_read_when_the_request_is_decided`.

### 4. Probation ending (`PROBATION_ENDING`)

| Behaviour | Result | Evidence |
|---|---|---|
| Uses `probation_end_date` | Yes, from `employment` | code |
| Lead time | `lead_days` 1 to 90; plus a 30-day "has passed" window; older dates ignored | `test_probation_reminders_go_to_the_manager_and_confirmers_once` |
| Missing date | `IS NOT NULL` excludes it silently | untested |
| Inactive employees | `is_active`, not deleted, joined, not past `last_working_day` | untested |
| Changed date | New period string, so a fresh reminder | `test_a_changed_probation_date_gets_a_fresh_reminder` |
| Recipients | reporting manager plus all `EMPLOYEE.CONFIRM` holders, minus the employee | tests |
| **Recipient scoping** | **Defect F-01**: confirm holders include branch-limited HR for other branches | code |
| Confirms the employee | never | code and tests |
| Deep link | web: `/app/employees/<id>` exists; mobile: falls back to `/app/employees` | CI mobile test |

## Reuse and compatibility of shared code

The two automation commits touch these non-automation source files only: `entrypoints/worker.py` (one import), `core/celery_app.py` (two Beat entries), `core/task_policy.py` (three classified tasks), `app.py` (router mount), `notification/types.py` (four types), `notification/approvals.py` (the reminder type added to an existing `settle()` call), `organisation/service.py` (`register_company` grants), `seed/bootstrap.py`, `nav-items.ts`, `app_notification.dart`. Attendance, leave, payroll, employee, email outbox, digest and termination-sweep modules are not modified by these commits. Their existing tests pass in the same CI run.


################################################################################
PART 5 OF 11: DATABASE_SECURITY_AUDIT.md
################################################################################

# Database and security audit

Source: `apps/api/alembic/versions/20261126090000_automation_centre.py` (and the two earlier revisions in the PR), `automation/router.py`, `permissions.py`, `core/rbac/service.py`, and the security tests. Database facts were established earlier on throwaway databases (this audit did not touch any database) and in CI.

## 1. Migration chain and where it has been exercised

| Revision | Table or change | Down revision |
|---|---|---|
| `20261124090000` | `device_token` (push) | `20261122090000` |
| `20261125090000` | `attendance_digest_setting` | `20261124090000` |
| `20261126090000` | `automation_rule`, `automation_execution`, `automation_action_execution`, two permissions, role grants | `20261125090000` |

Single head `20261126090000` (checked by scanning every `revision` and `down_revision`).

| Exercised | Evidence | Status |
|---|---|---|
| Disposable database, upgrade, downgrade `-1`, upgrade, re-upgrade over pre-existing roles | run by hand twice in earlier sessions (scratch Postgres containers and a scratch database on the local Docker server); not repeated here | yes, not automated |
| CI | the API job runs `alembic upgrade head` on a fresh database every run, and the integration and security suites run on it; the separate migration job runs `test_attendance_r2_migrations.py` and a guard test (32 passed), **not** this revision | upgrade only |
| Staging | no | **no** |
| Production | no | **no** |
| Merged | no, PR #81 open | **no** |

Do not read CI success as applied-in-staging: none of the three has run on any shared or production database.

## 2. Tables

### `automation_rule`
Columns: `id` uuid PK default `gen_random_uuid()`, `company_id` uuid not null, `template_code` varchar(64) not null, `template_version` int default 1, `enabled` bool default false, `params` jsonb default `{}`, `version` int default 1, `created_by_user_id`, `updated_by_user_id` (FK to `user`, SET NULL), `created_at`, `updated_at`. Constraints: `UNIQUE (company_id, id)`, `UNIQUE (company_id, template_code)`, `params` at most 4096 bytes, `version >= 1`, FK `company_id` to `company` (RESTRICT). Index `(company_id, enabled)`.

### `automation_execution`
Columns: `id`, `company_id`, `rule_id`, `idempotency_key` varchar(200), `subject_type` varchar(32), `subject_id` uuid (no FK, by design), `business_date` date, `status` varchar(16) default `PENDING`, `attempt`, `lease_token`, `locked_until`, `skip_reason`, `failure_code`, `trace` jsonb, `started_at`, `finished_at`, timestamps. Constraints: `UNIQUE (company_id, id)`; `UNIQUE (company_id, idempotency_key)` (unique per company so a collision cannot reveal another company's key); status CHECK (`PENDING, RUNNING, SUCCEEDED, PARTIAL, FAILED, SKIPPED, DEAD`); `attempt >= 0`; a RUNNING row must carry a lease token and expiry; `trace` at most 2048 bytes; **composite FK** `(company_id, rule_id)` to `automation_rule (company_id, id)` RESTRICT. Indexes: `(company_id, created_at DESC)`, `(rule_id, status)`, partial `(locked_until) WHERE status = 'RUNNING'`.

### `automation_action_execution`
Columns: `id`, `company_id`, `execution_id`, `action_code` varchar(32), `status` (`PENDING, SUCCEEDED, FAILED, SKIPPED`), `failure_code`, `notification_id` (no FK), timestamps. Constraints: `UNIQUE (execution_id, action_code)`; **CHECK `action_code IN ('notify_in_app')`**; composite FK `(company_id, execution_id)` to the execution, ON DELETE CASCADE. Index on `execution_id`.

## 3. RLS, grants, downgrade, retention

| Property | Finding | Evidence |
|---|---|---|
| RLS enabled and forced on all three | yes (`relrowsecurity` and `relforcerowsecurity` both true) | scratch database; `test_all_three_tables_force_rls_with_a_company_policy` in CI |
| Policy | `tenant_isolation USING (company_id = current_setting('app.company_id', true)::uuid)`, no separate WITH CHECK, so the USING expression also constrains INSERT and UPDATE | `test_cross_company_insert_is_denied`, `..._update_and_delete_touch_nothing`, `test_a_row_cannot_be_moved_to_another_company` |
| No tenant context | no rows | `test_no_tenant_context_means_no_rows` |
| Composite tenant keys | children cannot point at another company's parent even for a role that bypasses RLS | `test_children_cannot_point_at_another_companys_parent_even_without_rls` |
| Grants to `hrms_app` | rule: SELECT, INSERT, UPDATE (never DELETE); execution and action: also DELETE (retention only); no TRUNCATE | scratch database; `test_runtime_role_cannot_delete_rules_or_truncate`, `test_runtime_role_can_delete_executions_for_retention` |
| Existing policies and grants weakened | no: the migration is additive; the earlier revisions are additive too | diff |
| Downgrade | drops the three tables, deletes the two permissions **and every role grant of them (including a custom role's)**; rule configuration and history are lost | scratch database, by hand |
| Retention | `DELETE ... created_at < now() - 180 days` per company, daily 03:45, ACTIVE and TRIAL companies only; cascades to actions | `test_retention_deletes_only_this_companys_old_history` |
| Business data duplicated? | no. Rows hold ids, short status and reason codes, counts in `trace`, a lease token, a notification id. Notification text is built at send time and lives only in `notification` | schema |

Residual notes: `subject_id` and `notification_id` have no foreign keys, so ids can outlive their targets (intentional: history must survive deletion); `device_token.user_id` is a single-column FK to the global `user` table (no tenant column exists there; the table has its own RLS).

## 4. Permissions and seeding

| Path | AUTOMATION.VIEW | AUTOMATION.MANAGE | Evidence |
|---|---|---|---|
| Existing tenants (migration backfill) | `COMPANY_ADMIN`, `HR_ADMIN` (system, non-deleted roles only) | `COMPANY_ADMIN` | scratch database run with deleted, custom and branch-manager roles that correctly received nothing |
| New tenants (`register_company`) | same | same | `test_new_companies_get_the_agreed_default_grants`, registration flow test |
| Dev seed (`seed/bootstrap.py`) | demo admin | demo admin | `test_seed_automation_permissions.py` (idempotent, no other role) |
| `BRANCH_MANAGER` | none | none | grants test |

## 5. Role visibility (D3), verified at the API

| Caller | `visibility` | Can see |
|---|---|---|
| Company administrator, or a custom role holding the permission | `full` | everything |
| System `HR_ADMIN` with no branch assignment ("company-wide HR") | `status` | rule settings and each rule's last-run status only |
| `HR_ADMIN` with an assigned branch, and every `BRANCH_MANAGER` | `none` | rule settings only |

Enforcement is in the API (`router.visibility_of`, `person_detail_access`): history, previews and retry return one identical 403 `AUTOMATION_DETAILS_RESTRICTED` before any lookup or validation, whatever the page, filter, template code or execution id; stats are returned with empty counts; templates omit or trim `last_run`. The web screen hides what the API withholds, but is not what enforces it. Tests: `test_branch_privacy.py`, 8 functions and 18 cases covering a branch-limited HR, a branch manager and a company-wide HR, 12 history query shapes, 5 preview shapes, retry for a real and an unknown id even when `AUTOMATION.MANAGE` is held, error-body leakage, cross-company isolation, and the timezone visibility. Deliberate breaks of the guard failed the tests.

**Interpretation to confirm.** "Company-wide HR" is defined as "no `user_branch_access` row", because the system HR role is always branch-restricted elsewhere. An HR administrator whose branch assignments were removed therefore moves from `none` to `status`.

**Small-group disclosure.** Restricted callers get no count of any size, zero included, and no branch-scoped figure exists because runs are not attributed to a branch. Company administrators get exact figures. No suppression floor is applied anywhere because no count reaches a restricted caller.

## 6. Security findings

| ID | Severity | Finding |
|---|---|---|
| F-01 | P1 | Probation reminders go to every `HR_ADMIN` regardless of branch (employee name and date in the body); contradicts the branch restriction elsewhere |
| S-02 | P2 | Existing `_company_wide` guard (`BRANCH_RESTRICTED_AUTOMATION`) is effectively unreachable today because branch narrowing is not applied to `AUTOMATION.*` codes; it is a safety net, not a control |
| S-03 | P2 | Visibility for "company-wide HR" depends on the absence of a table row; a data change moves a user between tiers |
| S-04 | P3 | Rule `params` are free JSON up to 4 KB validated in application code only; the CHECK limits size, not shape |

Nothing in the audit suggests a cross-tenant read or write path; the evidence is the RLS and engine tests running as the real `hrms_app` role.


################################################################################
PART 6 OF 11: API_AND_WEB_UI_AUDIT.md
################################################################################

# API and web UI audit

Source: `automation/router.py`, `service.py`, `schemas.py`; web `app/app/automation/page.tsx`, `components/automation/*`, `lib/automation/*`. Evidence is code plus CI at `601b239`. No browser or server was run during this audit, so UI statements are code and vitest evidence only.

## 1. Endpoint inventory (`/v1/automation`)

All routes take the tenant from the authenticated context (`tenant.company_id`) and run under RLS as `hrms_app`. "View" is `AUTOMATION.VIEW`; "Manage" is `AUTOMATION.MANAGE`; every route also refuses a branch-restricted data scope (`BRANCH_RESTRICTED_AUTOMATION`, a safety net that is effectively unreachable today).

| Method and route | Permission | Request | Response | Validation and errors | Tests |
|---|---|---|---|---|---|
| `GET /templates` | View | none | list of `TemplateRead` (code, version, title, description, category, notification type, parameter JSON schema, defaults, company timezone, `rule`, `last_run`) | `last_run` omitted for tier `none`; counts emptied unless `full` | `test_library_lists_the_four_templates_with_forms_and_no_channel_choice`, `test_listing_shows_the_saved_rule_and_the_last_run`, privacy tests |
| `GET /templates/{code}` | View | none | one `TemplateRead` | 404 for an unknown code | same |
| `PUT /rules/{code}` | Manage | `RuleSave {params}`; `If-Match` required when the rule exists | `RuleRead` | 404 unknown template; 422 `INVALID_PARAMETERS` with per-field details; 422 `IF_MATCH_REQUIRED`; 409 `VERSION_CONFLICT`; creates disabled | `test_rule_lifecycle_is_versioned_validated_and_audited`, `test_view_only_user_can_read_but_never_change` |
| `POST /rules/{code}/enable`, `/disable` | Manage | `If-Match` (required header) | `RuleRead` | 409 on stale version; 404 if no rule | lifecycle test |
| `POST /templates/{code}/dry-run` | View and tier `full` | optional `DryRunRequest {params}` | `DryRunRead` (business date, total, truncated, up to 50 items with recipient count, title, body) | 422 `INVALID_PARAMETERS`, 422 `COMPANY_TIMEZONE_UNAVAILABLE`; other tiers get 403 `AUTOMATION_DETAILS_RESTRICTED` before anything is read | dry-run tests, privacy tests |
| `GET /executions` | View and tier `full` | `page`, `page_size`, `template_code`, `status` (enumerated pattern), `kind` (`sweep` or `subject`) | list of `ExecutionRead` with pagination | 422 on a malformed filter for an allowed caller; the 403 comes first for restricted callers | `test_history_filters_retry_and_statistics`, privacy tests |
| `POST /executions/{id}/retry` | Manage and tier `full` | none | `ExecutionRead` | 404 unknown id; 409 `NOT_RETRYABLE_*` (sweeps retry automatically, not failed, rule disabled, template unavailable); audited | `test_manual_retry_*`, privacy test |
| `GET /stats` | View | `days` 1 to 180 | `StatsRead {days, by_status, rules_needing_attention, visibility}` | counts empty and attention trimmed by tier | stats tests, privacy tests |

Not built, though planned: `GET /rules` (not applicable: each template carries its rule) and `GET /executions/{id}` (execution detail; the list row carries the same fields). There is no endpoint to delete a rule, by design (rules are disabled, never deleted).

Behavioural checks:

- **Permission enforcement is in the API.** `require_permission` on every route; `visibility_of` and `person_detail_access` decide what a permitted caller may see. A user with no permission is refused everywhere (`test_a_user_without_the_permission_is_refused_everywhere`).
- **Identifiers exposed.** Only to tier `full`: execution ids, subject ids (employee, leave, overtime, regularisation) and employee display names. Tier `status` and `none` receive no execution, subject or notification identifiers, names or message text. Rule and template identifiers are not sensitive. The `trace` field is counts only.
- **Dry run is read-only.** It runs in a transaction made read-only by Postgres, never calls `notify`, and returns at most 50 items; `test_dry_run_sends_and_writes_nothing` and `test_dry_run_of_a_real_template_sends_nothing` count notification and execution rows before and after. It does not create action records.
- **Probing.** A restricted caller's refusal is identical for every page, filter, template code and execution id, so zero and existence cannot be inferred from status codes or bodies (`test_history_in_every_form_is_refused_identically`, `test_previews_are_refused_whatever_the_template_or_parameters`, `test_retry_is_refused_even_when_manage_was_granted`).
- **Idempotent writes.** Enabling or disabling is a normal versioned update; retry never repeats a finished action.

## 2. Web UI (`/app/automation`)

| Area | Finding | Evidence |
|---|---|---|
| Navigation | "Automation" under Administration, **shown to every admin-nav user** (the repo's nav convention); a user without `AUTOMATION.VIEW` gets an error state instead of the page. The plan said to gate it (F-08) | `nav-items.ts` |
| Statistics | "Last N days: X people handled" plus counts of problem statuses (tier `full` only); a "Needs attention" banner from `rules_needing_attention` (tiers `full` and `status`) | `page.tsx`, vitest |
| Template library | Cards with category, description, On/Off/Not set up, a Last check line, Set up / Edit settings / View settings, Turn on, Turn off | vitest |
| Configuration dialog | Form generated from the JSON schema; labels, help text, company-timezone note; server field errors mapped to inputs; read-only for users without `AUTOMATION.MANAGE` | vitest |
| Enable and disable | Turn on asks first and shows today's reach (a dry run) and still works if the reach cannot be computed; Turn off is immediate and says so | vitest |
| Dry-run preview | Up to 50 items, truncation note, "Nothing has been sent"; hidden for tiers other than `full` | vitest |
| History | Filters Automation, Outcome and kind (people or daily checks); pagination; per-row retry (Manage and failed or dead rows only). **No date filter, no detail drawer, retry without a confirmation dialog** (F-08) | `history-panel.tsx` |
| Timezone marker | Shown as "Noticed `<date>` (UTC)" with the reason, never as a business date | vitest |
| Loading, empty, error, conflict states | Present (`LoadingState`, `EmptyState`, `ErrorState`, 409 message and reload) | vitest |
| Permission-based rendering | `canManage` from `AUTOMATION.MANAGE`; `canSeeDetails` and `canSeeStatus` from the API's `visibility` | vitest for `full`, `status`, `none` |
| Responsive layout | `md:grid-cols-2` for the cards and a table for history; never exercised at phone width | none |
| Accessibility | labelled controls, dialog roles, `aria-label` on retry, `role="alert"` and `role="status"` on messages; no axe or keyboard test | none |

Tests: `page.test.tsx` 26 and `params.test.ts` 7 (CI web job: 177 files, 1314 tests, build, typecheck and lint green at `601b239`).

**Direct-request check.** UI hiding is not relied on: for a branch-limited HR, a branch manager and a company-wide HR the API itself refuses history, previews and retry and trims stats and templates. This is proven by API integration tests as the real runtime role, not by the vitest tests. **No real-browser session of any role has been run** (no Playwright test exists for this feature; CI has no Playwright step).

## 3. Findings

| ID | Severity | Finding |
|---|---|---|
| F-08 | P2 | Nav item not gated; history lacks a date filter and drawer; retry has no confirmation |
| A-02 | P2 | No `GET /executions/{id}`; harmless while the list row carries everything, needed if a drawer is built |
| A-03 | P3 | `stats` adapted from the planned "enabled, failed today, dead" counts to per-status person counts; document the shape for consumers |
| A-04 | P2 | Accessibility and phone-width layout unverified |


################################################################################
PART 7 OF 11: MOBILE_INTEGRATION_AUDIT.md
################################################################################

# Mobile integration audit

Phase 1 has no mobile automation builder or history screen (not applicable by design). This audit covers how the mobile app handles the four notifications the templates produce. Source: `apps/mobile/lib/features/notifications/**`, `apps/api/src/hrms/modules/notification/push.py`, `apps/mobile/test/notifications_test.dart`, `push_registration_test.dart`. Evidence is code plus CI at `601b239` (mobile job: `flutter analyze` clean, 1599 tests passed, 2 skipped). **No device, emulator or real FCM message was used at any point.**

## 1. What the server sends

Each automation notification is a normal `notification` row (type `AUTOMATION_MISSING_PUNCH`, `AUTOMATION_ABSENCE_PATTERN`, `AUTOMATION_APPROVAL_PENDING`, `AUTOMATION_PROBATION_ENDING`), delivered to the in-app inbox. A push follow-on is queued after commit only when `PUSH_PROVIDER` is not `disabled` (default `disabled`). The FCM data payload carries `notification_id` and `action_url` as strings (`push.py`).

| Template | `action_url` | Mobile route that exists |
|---|---|---|
| Missing punch, employee | `/app/regularizations` | yes (`/app/regularizations`) |
| Missing punch, manager | `/app/attendance` | yes (the employee's own attendance screen; not a team view) |
| Repeated absence | `/app/attendance` | yes, same caveat |
| Pending leave | `/app/leave-applications/<id>` | yes |
| Pending overtime | `/app/overtime/<id>` | yes |
| Pending regularisation | `/app/regularizations/<id>` | yes |
| Probation ending | `/app/employees/<id>` | **no detail route**; mapped to the existing list `/app/employees` (D1) |

## 2. Route resolution and fallback

`safeNotificationPath` accepts only `/app/...` paths (rejects `//`, any `://`, null, blank), then `mobileRouteFor` maps web-only paths: `/app/rosters/schedule` to `/app/shift-swaps`, and any `/app/employees/<anything>` to `/app/employees`. Anything refused falls back to the notifications list. A path that passes the check but has no route in the router would show the router's default error page: the router has no `errorBuilder`. Only the employee-detail path was found to be in that state for these templates.

Tests (CI): `notifications_test.dart` covers the allow/deny rules, the item paths, the new employee mapping (including `/app/employees/`, `/app/employees/abc/edit`, `/app/employees/../../etc` and lookalikes) and a router-level test that builds a tap exactly as an Android push delivers it (`PushTap.fromData`), pushes the resolved path and asserts the employee list, or the notifications list for null, blank, `javascript:` and foreign URLs.

## 3. Behaviours

| Behaviour | Code | Test | Real device |
|---|---|---|---|
| Notification type to display | one generic icon (only face enrolment has its own); title and body shown as sent | existing inbox tests | no |
| Android push payload read | `PushTap.fromData` trims and ignores blanks | `push_registration_test.dart` ("PushTap reads the notification id and action url") | no |
| Tap while app in background or foreground | `onTap` stream and foreground refresh | none automation-specific | no |
| Tap that launched the app (killed state) | `launchTap()` on start, then `_onPushTap` | none (the test fake returns null) | no |
| Tap before sign-in | stored as `_pendingTap`, opened by `ref.listen(authControllerProvider)` once authenticated | **no test** | no |
| Invalid or hostile `action_url` | falls back to the notifications list | yes | no |
| Marks the notification read on tap | `markRead(id)`, errors recorded, not thrown | none specific | no |
| Push registration and unregistration | register once, rotated token, unregister, no-op when disabled | 7 tests | no |
| Deep link to a record the user cannot open | mobile opens the screen and the API refuses | none | no |

## 4. Findings

| ID | Severity | Finding |
|---|---|---|
| M-01 | P1 | No device verification of any automation notification path (inbox, push, tap in all app states). Required in staging before the first company enables a rule |
| M-02 | P2 | Pending-tap-until-sign-in and killed-state launch have no tests |
| M-03 | P2 | Manager missing-punch and absence notifications open the employee's own attendance screen, not a team view; the message and the destination do not match |
| M-04 | P2 | F-01 interaction: a branch-limited HR can receive a probation notice for an employee they cannot open; the mobile fallback opens a list they may not be able to see in full |
| M-05 | P3 | No automation-specific icon or grouping in the inbox |
| M-06 | note | The dirty mobile file `employee_directory.dart` belongs to the employee list that the D1 fallback opens; any change there affects this fallback, so retest D1 when that work lands |

## 5. Outstanding mobile work

Phase 1 needs: a device pass of the four notifications (in-app and push; foreground, background, killed, signed out); the pending-tap test; a decision on M-03 (a team attendance route). Later phases: a read-only automation history screen for managers and HR (`AUTOMATION.VIEW`), gated by the same visibility tiers; no mobile rule builder.


################################################################################
PART 8 OF 11: TEST_COVERAGE_AND_GAPS.md
################################################################################

# Test coverage and gaps

Evidence rule: a result counts only if a CI log or a recorded run shows it. In this audit nothing was run against a database; results are from **CI run 46396047514 on `601b239`** (all six jobs pass) or from runs recorded in earlier sessions and labelled so.

## 1. CI at `601b239`

| Job | Result | Detail |
|---|---|---|
| API: lint, typecheck, boundaries, unit, integration | pass, 1h01m | ruff clean (993 files formatted), mypy 312 files clean, import contract 1 kept; harness guard 13 passed; unit 3332 passed, **23 skipped**; integration plus security 2879 passed, **81 skipped**, 1 xfailed |
| API: migration tests | pass, 1m8s | 32 passed (the file `test_attendance_r2_migrations.py` and a guard test; **not** the automation revision) |
| Mobile: analyze, test | pass | 1599 passed, 2 skipped |
| Web: lint, typecheck, vitest, build | pass | 177 files, 1314 tests; `/app/automation` builds |
| Dependency scan, secret scan | pass | |

No job failed or was cancelled. The skip counts are not explained in the logs (the steps do not print skip reasons); the automation test files contain no skip or xfail markers.

## 2. Test inventory for this feature

| Test category | Existing tests | Latest result | Coverage gaps | Additional tests required |
|---|---|---|---|---|
| API unit | `tests/unit/modules/automation/test_tasks.py` (5): task classification, fan-out | pass (CI) | no scheduler behaviour, no key-format tests | key stability and due-predicate unit tests (pure) |
| API integration, engine | `test_engine.py` (31) as `hrms_app` on real Postgres: tick and idempotency, local time, timezone (invalid, blank, once per day, recovery, isolation), independent rules, failing rule, concurrency (`asyncio.gather`), lease, retries, dead, crash mid-delivery, too many subjects, retention, dry run, read-only templates, no email | pass (CI) | no real multi-process runs | staging runs (section 4) |
| API integration, templates | `test_templates.py` (13) | pass (CI) | null probation date, inactive employee, branch scoping, reassigned approver, weekly-off and holiday absence fixtures, locked day | the edge cases in `BACKEND_IMPLEMENTATION_AUDIT.md` |
| API integration, HTTP | `test_api.py` (12): grants, view-only, permissions, library, API shape, lifecycle, listing, isolation, dry run, history and retry | pass (CI) | `IF_MATCH_REQUIRED` and `VERSION_CONFLICT` are tested for `PUT`; a missing `If-Match` header on enable and disable (a framework 422) is not tested | one small test |
| API privacy and tiers | `test_branch_privacy.py` (8 functions, 18 cases, three role personas) | pass (CI) | no real login or browser | staging check |
| Security and RLS | `tests/security/test_automation_rls.py` (16) with the real runtime role | pass (CI) | none found | none |
| Seed | `test_seed_automation_permissions.py` (2) | pass (CI) | | |
| Web | `page.test.tsx` (26), `params.test.ts` (7) | pass (CI) | no phone-width, no keyboard or axe, no real browser | Playwright or a signed-off manual pass |
| Flutter | `notifications_test.dart` (2 automation-relevant tests inside a file of about 20), `push_registration_test.dart` (7) | pass (CI) | pending-tap flow, killed-state launch, real payload | widget tests; device run |
| Migration | CI `alembic upgrade head` on a fresh database in the API job | pass | no downgrade, no backfill, no existing-data test for the revision | `test_automation_migration.py` in the strict migration job |
| Playwright | none for this feature; two unrelated specs exist (`policy-followers`, `work-calendar`); CI has no Playwright step | not run | all workflows | one spec for admin and one for each HR tier |

## 3. Execution evidence for the named items

| Item | Execution evidence | Verdict |
|---|---|---|
| Full API test suite | CI at `601b239`: 3332 unit + 2879 integration and security passed (skips as above) | executed in CI; local clean-environment unit run 3337 passed in an earlier session |
| Full web test suite | CI: 1314 passed (177 files) | executed |
| Full mobile test suite | CI: 1599 passed, 2 skipped | executed |
| Migration upgrade | CI every run; scratch databases | executed |
| Migration downgrade and backfill | by hand on scratch databases, twice, earlier sessions | executed manually, **not automated, not repeated here** |
| Real two-process Beat concurrency | none | **no evidence** |
| Real push delivery (FCM) | none; `PUSH_PROVIDER=disabled` by default | **no evidence** |
| Playwright end-to-end | none exists | **no evidence** |
| View-only or restricted HR in a real browser | none | **no evidence** (API tier tests only) |
| Staging execution | none | **no evidence** |

## 4. Concurrency evidence, classified separately

1. **Unit-level**: policy and fan-out unit tests only (`test_tasks.py`).
2. **Database-level**: `test_concurrent_schedulers_deliver_exactly_once`, `test_concurrent_delivery_of_one_subject_sends_once`, `test_a_live_lease_is_respected_and_an_expired_one_is_taken_over`. These run two coroutines through `asyncio.gather` in one Python process, each on its own database connection, against real Postgres. That does exercise row locks, the unique key and `SKIP LOCKED` at the database, but it is **one process and one event loop**.
3. **Real multi-process worker evidence**: none.
4. **Real two-process Celery Beat evidence**: none.

Simulated concurrency here is evidence about the database claim logic, not about production concurrency.

## 5. The four unit failures seen locally earlier (clean-baseline comparison)

Recorded in `EXECUTION_SEQUENCE.md` (executed in an earlier session; the worktree used was removed, so the logs are summarised there, not re-run now): `test_face_features_default_to_disabled`, `test_development_has_no_explicit_origins_but_a_valid_fallback` and two cases of `test_invalid_combinations_fail_clearly` failed at the clean `ec340fd` baseline in a separate worktree with the same local environment, and all 65 tests in those files passed with a clean process environment; the cause is local `apps/api/.env` values (face provider, comparison and shadow flags, liveness engine, CORS origins) overriding the defaults the tests assert. CI has no `.env` and passed them. Classification: caused by the developer machine's configuration, evidenced by baseline reproduction and a clean-environment pass, not by this feature. Whole unit suite in a clean environment: 3337 passed, 18 skipped, 0 failed (earlier session).

## 6. Test-quality notes

- Strong: tenant isolation tests use the real runtime role; deliberate-break controls were run for the privacy and engine safeguards (earlier sessions); tests assert negative outcomes (no notification, no row, status unchanged).
- Weak: edge cases for templates; no test where two real processes race; no test that a template version bump does not resend (the behaviour is unhandled, F-03); no test of the invalid-stored-rule visibility (F-04).
- Process: the restricted-role tests create real branches and `user_branch_access` rows through helper code; they are the only coverage of tier selection.

## 7. Required additions (prioritised in `REMAINING_WORK_AND_ROADMAP.md`)

P1: migration downgrade and backfill test; probation branch-scoping test with a branch-limited HR; template-version-drift test once a policy exists; staging runs for multi-process Beat, FCM and the three HR tiers in a browser. P2: template edge cases; pending-tap widget test; Playwright spec. P3: key-format and due-predicate pure unit tests.


################################################################################
PART 9 OF 11: RELIABILITY_AND_OPERATIONS_AUDIT.md
################################################################################

# Reliability and operations audit

Source: `engine.py`, `tasks.py`, `celery_app.py`, `task_policy.py`, the Automation tests, `RELIABILITY_AND_MONITORING.md` (the original design) and `ci.yml`. Code reading plus CI evidence; nothing was run in this audit and no production or staging system was accessed.

## 1. Execution guarantees, verified against the code

| Property | Mechanism | Evidence class |
|---|---|---|
| One sweep per **rule** per company-local business date | key `rule_id : template_version : RULE : - : date`, `UNIQUE (company_id, idempotency_key)`; a `SUCCEEDED` sweep is never claimable. (Per rule, not per company: four rules give up to four sweeps a day) | database-level concurrency tests |
| Database-backed claim | `UPDATE ... WHERE status IN ('PENDING','FAILED','PARTIAL') OR (RUNNING AND locked_until < now())`, `attempt < 3` | database-level |
| Lease and recovery | 20-minute lease; an expired RUNNING sweep is retaken at a later tick; a sweep past 3 attempts becomes DEAD for that date; a worker whose lease was lost logs `automation.sweep_lease_lost` and does not overwrite | database-level (`test_a_live_lease_is_respected_and_an_expired_one_is_taken_over`) |
| Per-subject claim | `FOR UPDATE SKIP LOCKED` on the subject's execution row; a loser returns `busy` and the sweep ends `PARTIAL` | database-level |
| Atomic delivery | notification, action row and execution status in one transaction; a crash rolls all three back | `test_a_crash_mid_delivery_leaves_no_half_state` |
| Duplicate prevention | execution key, action row `SUCCEEDED`, and notification `dedupe_key AUTO:<key>` per recipient | tests above |
| Independent action retry | one action exists; a retry never repeats a succeeded action; manual retry resets attempts to 0 and re-checks the subject still qualifies, else `SKIPPED` | retry tests |
| Terminal failure | `DEAD` after 3 attempts, visible in History; no separate dead-letter queue | tests |
| One rule failing does not block another | per-rule exception capture | two tests |
| History cleanup | 180 days, daily, per company, cascades | test |
| Existing scheduled jobs | Beat dict gains two entries; nothing removed or altered; task policy gains three entries | diff, CI |

## 2. Concurrency evidence (classified, not blended)

| Class | Evidence |
|---|---|
| Unit | `test_tasks.py` (5) |
| Database-level | in-process `asyncio.gather` tests on real Postgres through separate connections (exactly-once delivery by two simulated schedulers; one subject delivered by two callers; live versus expired lease) |
| Real multi-process workers | none |
| Real two-process Celery Beat | none |

## 3. Reliability gaps

| ID | Severity | Gap |
|---|---|---|
| R-01 | P1 | Never run with two real Beat processes and more than one worker against a shared Redis and database |
| R-02 | P1 | Template version bump re-keys the day and can resend (F-03) |
| R-03 | P1 | Invalid or unknown stored rules are silent (F-04) |
| R-04 | P2 | Lease 1200 s versus hard task limit 1800 s: a slow sweep can be retaken while running (safe, duplicated work); the next tick after a lost task is the only recovery because `run_company` is not `acks_late` (F-12) |
| R-05 | P2 | A sweep that fails three times in a day (including `too_many_subjects`, which is retried every tick until DEAD) is lost for that day; the next day starts fresh. Nothing alerts |
| R-06 | P2 | Pending approval does N+1 lookups for up to 2000 rows per sweep; no load figure exists (the original audit also said none was run) |
| R-07 | P2 | A manual retry can run while the same sweep's next tick is processing the subject; the per-subject lock makes one of them `busy`, so the outcome is correct but a retry may report `busy` |
| R-08 | P3 | Retention skips suspended companies |

## 4. Monitoring, alerting and runbooks

| Control | State |
|---|---|
| Prometheus counters | `hrms_automation_executions_total{template,outcome}` and `hrms_automation_sweeps_total{template,status}` are defined and incremented; whether they are scraped, graphed or alerted on is **not established** (no dashboard or alert rule found in the repository) |
| Logs | structured warnings and errors for skipped timezone, invalid params, sweep and delivery errors, lease lost, too many subjects |
| Beat liveness | the existing `health.scheduler_heartbeat` and `ops.job_health` prove Beat and a worker are alive; **nothing specific to `automation.run_due`** |
| In-product visibility | "Needs attention" banner and History for administrators (`full`) and the banner for company-wide HR (`status`) |
| Alerting | **none** for FAILED or DEAD sweeps, a stale `run_due`, or retention failures (F-05) |
| Operator documentation | `RELEASE_CHECKLIST.md` only; no short operator note on the 15-minute tick, company time zone and how to read History |

## 5. Backup, deployment and rollback

| Topic | State |
|---|---|
| Backup and recovery | the migration is additive but the PR carries three revisions; the checklist says to back up before the production upgrade. No automation-specific restore procedure; history is disposable by design (180 days) but rule configuration is not |
| Deployment dependencies | migrations first; then API, worker **and Beat** restarted so the new schedule is registered; web release for `/app/automation`; mobile release independent; push stays disabled unless approved |
| Rollback ladder | disable a rule (preferred); remove the Beat entry and redeploy (no global kill switch by decision); previous image (safe, tables unused by older code); `alembic downgrade 20261125090000` (drops tables and both permissions with all grants; irreversible loss of rule configuration and history) |
| Rehearsal | none in staging; the downgrade was run on scratch databases only |
| User acceptance | none |

## 6. Operational readiness verdict

Not ready for production. The engine's safety properties are strong at database level, but nothing has run under real processes, nothing alerts on failure, there is no operator note, and no rollback or recovery step has been rehearsed outside a scratch database.


################################################################################
PART 10 OF 11: PRODUCTION_READINESS_CHECKLIST.md
################################################################################

# Production readiness checklist

Audit date 30 Nov 2026, PR #81 at `601b239`. A green CI pipeline is not production readiness: CI proves the code passes its own tests on a fresh database. It does not prove the migrations, schedules, push delivery, browser behaviour or alerting work on a real environment. This document supersedes the checklist in `RELEASE_CHECKLIST.md` where they differ; that file remains the working checklist for the merge itself.

## 1. Independent readiness assessment

| Dimension | Rating | Basis |
|---|---|---|
| Code completeness | Mostly ready (about 80% of the feature code) | `FEATURE_COMPLETION_MATRIX.md`; open defects F-01, F-03, F-04 |
| Test completeness | Not ready for production | strong API, security and web tests; no Playwright, real-process concurrency, FCM, browser HR tiers or staging runs |
| Database readiness | Ready for staging | additive migrations, RLS forced, composite keys, grants verified on scratch databases and CI; no automated downgrade or backfill test; not applied anywhere shared |
| Security readiness | Ready for staging, with F-01 fixed first | RLS and API visibility tiers proven as `hrms_app`; probation recipients not branch-scoped |
| Operational readiness | Not ready | no alerting, no operator note, no rehearsal |
| Monitoring | Partial | counters exist; no dashboard or alert evidence |
| Alerting | Absent | none for failed or dead sweeps or a stale `run_due` |
| Backup and recovery | Partial | checklist step only; history is disposable, rule configuration is not |
| Deployment readiness | Partial | dependencies known (migrations, API, worker and Beat restart, web); never rehearsed |
| Rollback readiness | Partial | ladder documented; downgrade run only on scratch databases |
| User acceptance | None | no company has enabled a rule; no UAT |

## 2. Verdicts

1. **Ready for merge: yes, with conditions.** CI is green at the final head, the PR is mergeable and clean, the remediation is committed, and no merge blocker was found in this audit. A **person** must merge because the PR changes `apps/api/alembic/versions/` (the auto-merge workflow refuses). Conditions: the reviewer acknowledges that the PR is 40 commits and 453 files of mixed work under an Automation title (F-13); F-01 is recorded as a must-fix before any multi-branch company enables the probation template; no rule is enabled by the merge (rules start disabled and none exist).
2. **Ready for staging: yes**, once the staging environment can run Beat, a worker, Redis and Postgres as in production, and either F-01 is fixed or the probation template stays off. Staging is where the missing evidence must be produced.
3. **Ready for production: no.** Blockers are in section 5.
4. **Not ready, with specific blockers:** section 5 lists them.

## 3. Merge prerequisites

- [x] CI green at the final PR head (`601b239`, run 46396047514).
- [x] One Alembic head; chain `20261124090000` to `20261125090000` to `20261126090000`; scratch-database upgrade, downgrade and backfill run by hand.
- [x] Automation commits touch no shift, schedule or roster file; `organisation/service.py` change is 18 Automation lines.
- [x] No dependency, lockfile or workflow change.
- [ ] A person with merge rights reviews the three migrations and merges (the bot's repeated comment says so).
- [ ] The reviewer acknowledges the 40-commit bundle and the F-01 condition.
- [ ] Optional but recommended before merge: add the migration downgrade and backfill test (F-02).

## 4. Staging requirements (none done)

1. Apply the three migrations to a staging copy of real-shaped data; run `downgrade -1` and upgrade again; confirm RLS forced on the three tables.
2. Two Beat processes, at least two workers, one Redis, one Postgres. Enable one rule for one test company; over several ticks confirm exactly one notification per subject and a single `SUCCEEDED` sweep per rule per day. Kill a worker mid-sweep and confirm recovery after the 20-minute lease.
3. The four end-to-end scenarios from `TESTING_STRATEGY.md`, one fixture employee each, including a second tick that sends nothing and turning the rule off.
4. Real browser sessions for each tier: company administrator, company-wide HR (no branch), branch-limited HR, branch manager. Direct API calls to history, preview and retry return 403 for the last three.
5. FCM with test Firebase credentials: an automation notification reaches a test phone; with push disabled nothing is queued.
6. Android: tap each of the four notification types in foreground, background, killed and signed-out states; probation opens the employee list.
7. A company with a blank or invalid time zone shows "Needs attention", one History row per day, no notifications; fixing the zone resumes normal runs.
8. A multi-branch company: confirm which HR users receive the probation notice (F-01).
9. Existing jobs still fire on schedule: attendance reminders, digests, email outbox, termination sweep, heartbeat.
10. Retention with an aged row.

## 5. Production blockers

| Blocker | Why |
|---|---|
| Staging verification above not done | nothing has run outside CI |
| F-01 probation recipient scoping | privacy across branches |
| F-03 and F-04 | silent resend or silent skip after a template change |
| F-05 no alerting | failures would go unnoticed |
| Operator note and rollback rehearsal | on-call cannot act |
| Product sign-off on D3 tiers and the "company-wide HR" definition | access policy |

## 6. Production deployment dependencies

Migrations applied first; then API, worker and Beat restarted together so `automation.run_due` (every 15 minutes) and `automation.run_retention` (03:45) are registered; web release for `/app/automation`; mobile release independent; `PUSH_PROVIDER` stays `disabled` unless separately approved. Confirm each company's `timezone` is correct before enabling any rule. Take a database backup before upgrading (the PR carries three revisions).

## 7. Rollback

Preferred: disable the rule. Next: remove the `automation-run-due` Beat entry and redeploy (there is no global kill switch by decision). Next: redeploy the previous image (the tables are unused by older code). Last resort: `alembic downgrade 20261125090000`, which drops the three tables and both permissions with every role grant (custom roles included) and loses rule configuration and history. Notifications already sent cannot be recalled.

## 8. Known limitations

In-app notification only; four fixed templates; no custom rules; up to 15 minutes late; one sweep per rule per business date; three crashed attempts lose that day's sweep for that rule; more than 2000 matches sends nothing; push is best-effort and at most once; run visibility is tiered with no branch-scoped figures; invalid time-zone markers are dated with the UTC day noticed; no mobile automation screens; automation notifications deep-link to web paths with mobile fallbacks.


################################################################################
PART 11 OF 11: REMAINING_WORK_AND_ROADMAP.md
################################################################################

# Remaining work and roadmap

Audit date 30 Nov 2026. Priorities: P0 blocks release, P1 is required before staging or production, P2 is important follow-up, P3 is future.

## 1. Outstanding work

### P0: release blockers
None found for merge. For production see `PRODUCTION_READINESS_CHECKLIST.md` section 5; those items are P1 below.

### P1: required before staging or production

| # | Task | Closes |
|---|---|---|
| 1 | Make probation recipients branch-aware: use the same branch-scoped reviewer resolution the approvals use, drop recipients who cannot open the employee; tests with a branch-limited HR and a multi-branch company | F-01, M-04 |
| 2 | Add `test_automation_migration.py` (upgrade, downgrade, backfill over existing roles) to the strict migration CI job | F-02 |
| 3 | Decide and implement the template-version policy (disable and audit on mismatch, or keep keys stable across compatible versions), with a test that a bump does not resend | F-03 |
| 4 | Make an invalid or unknown stored rule visible (a marker like the timezone one, in Needs attention) | F-04 |
| 5 | Alerting and a dashboard: FAILED and DEAD sweeps, a stale `automation.run_due`, retention failure; an automation heartbeat | F-05 |
| 6 | Run the staging plan: migrations on staging, two Beat plus workers, four scenarios, browser tiers, FCM, Android | R-01, M-01 |
| 7 | Short operator note (15-minute tick, time zone, reading History, rollback) | OPS-04 |
| 8 | Product sign-off: D3 tiers, "company-wide HR" definition, repeated versus consecutive absence | F-07, S-03 |
| 9 | Human review of the 40-commit PR before merge | F-13 |

### P2: important follow-up

| # | Task | Closes |
|---|---|---|
| 10 | Reassigned-approver behaviour and test (reminder within the week) | F-06 |
| 11 | Template edge-case tests: null probation date, inactive employee, locked day, weekly off, holiday, approved leave, no manager fallback | F-07 |
| 12 | Web: gate the nav item, add a history date filter, detail drawer and retry confirmation; phone-width and accessibility pass | F-08, A-04 |
| 13 | Remove the `UTC` fallback in `lookups.company_tz_name` | F-09 |
| 14 | Replace the private `_stage_reviewers` import with a public helper; batch the per-row lookups | F-10 |
| 15 | Document or change the daily repetition of missing-punch notes | F-11 |
| 16 | Align the sweep lease with the task limits; consider `acks_late` for `run_company` | F-12 |
| 17 | Mobile: pending-tap and killed-state tests; a team attendance route for manager notices | M-02, M-03 |
| 18 | Playwright spec for administrator and HR tiers and a CI step | TST-05 |

### P3
Purge suspended companies; explain CI skip counts; automation-specific inbox icon; pure unit tests for key format and due predicate; document the stats shape.

## 2. Original vision versus Phase 1

| Capability | Classification | Notes |
|---|---|---|
| Four notify-only templates | Already implemented (with F-01 to F-07 caveats) | |
| Dry-run preview, history, retry, statistics | Already implemented | |
| Role-tiered visibility | Already implemented | beyond the original plan |
| Operational monitoring and alerting | **Phase 1 incomplete** | P1 above |
| Template version management | **Phase 1 incomplete** | P1 above |
| Execution detail endpoint and drawer | Phase 1 incomplete (P2) | |
| More prebuilt templates (late arrival, low leave balance, leave return, payroll preparation reminder, missing salary structure, birthday to HR) | Phase 2 candidate | already scoped in the roadmap; each needs the same idempotency and RLS tests |
| Email action | **Blocked** | `email_outbox` has no row-level security, a nullable `company_id` and no recipient-ownership check; needs the five prerequisites in `EXECUTION_SEQUENCE.md` and its own migration; do not start before an outbox hardening change |
| Contract expiry | Blocked by missing data | no contract end date exists in the employee module |
| Document expiry | Blocked by missing data (unconfirmed) | the expiry column on employee documents was never confirmed; do not invent it in the automation schema |
| Onboarding task workflows | Not recommended inside the Centre | creating onboarding cases is a business write that belongs to the onboarding module's own button |
| Payroll reminders | Phase 2 candidate | reminders only, no amounts in the text |
| More advanced schedules (weekly, month-end) | Phase 3 candidate | needs a schedule model; keep the single 15-minute tick |
| Event-driven triggers and a transactional outbox | Phase 3 candidate, only if a template cannot be a sweep | existing events already notify; do not add a bus to duplicate them |
| Mobile execution history (read-only) | Phase 3 candidate | gated by the same visibility tiers; no rule builder on mobile |
| Advanced workflow builder | Not recommended | |
| AI-assisted drafting | Phase 3 candidate, behind an owner decision | default off, same Pydantic validation, cannot enable a rule |
| Automation conflict detection | Phase 2 candidate | warn when two enabled rules would notify the same person about the same thing |
| Two instances of one template per company | Phase 2 candidate | needs dropping the unique key and a branch story |
| Human actions (reassign approver, start onboarding) | Not recommended | |

## 3. Recommended next phase: "Phase 1.1: hardening and staging verification"

Do this before any Phase 2 template. Order of implementation:

1. Merge decision on PR #81 (a person), with the F-01 condition recorded.
2. F-01 recipient scoping with tests.
3. F-02 migration test.
4. F-03 template-version policy and F-04 invalid-rule visibility.
5. F-05 alerting and the operator note.
6. Staging run of the plan in `PRODUCTION_READINESS_CHECKLIST.md`, producing real evidence.
7. P2 items 10 to 18.
8. Only then Phase 2 (more notify-only templates, conflict detection).

### Ready-to-use implementation prompt (not executed)

```
Automation Centre Phase 1.1: hardening and staging verification

Context: PR #81 (test into main) contains the Automation Centre Phase 1. Read
docs/audits/automation-centre/{IMPLEMENTATION_STATUS,BACKEND_IMPLEMENTATION_AUDIT,
DATABASE_SECURITY_AUDIT,RELIABILITY_AND_OPERATIONS_AUDIT,REMAINING_WORK_AND_ROADMAP}.md first.
Do not start Phase 2. Do not add an email action. Do not change the four approved templates'
wording or parameters unless a task below says so. Do not touch the uncommitted shift,
schedule or roster work. Stage files by name only; never git add . or -A. Do not merge, deploy,
or touch production or the VPS.

Tasks, in order, each with tests and a short report:
1. PROBATION_ENDING recipients: replace permission_holder_user_ids with branch-aware
   resolution (as reviewer_user_ids_for_employee does) so a branch-limited HR is only told
   about employees in their assigned branches. Tests: branch-limited HR in another branch gets
   nothing; company-wide HR and the manager still do; deep link target openable by every recipient.
2. Add tests/integration/migrations/test_automation_migration.py to the strict migration job:
   upgrade, downgrade, re-upgrade over existing companies and roles (system, custom, deleted).
3. Template version policy: choose and implement (disable and audit on mismatch, or keep keys
   stable across compatible versions) and test that a version bump never resends.
4. Invalid or unknown stored rules: record a visible SKIPPED marker (once per rule per UTC day,
   like the timezone marker) and list the rule in rules_needing_attention.
5. Alerting: automation-specific heartbeat, alerts for FAILED/DEAD sweeps and a stale
   automation.run_due, dashboard for the two counters; write the operator note.
6. P2 items from REMAINING_WORK_AND_ROADMAP.md (reassigned approver, template edge cases, nav
   gate, history date filter and retry confirmation, lookups UTC fallback, lease versus task limit).
7. Produce docs/audits/automation-centre/STAGING_VERIFICATION.md only from executed evidence.

Report each task separately with changed files, tests and results. Stop and wait for approval
before any staging action.
```




============================================================
=== END: docs/audits/automation-centre/AUTOMATION_CENTRE_COMPLETE_AUDIT_REPORT.txt ===
============================================================
