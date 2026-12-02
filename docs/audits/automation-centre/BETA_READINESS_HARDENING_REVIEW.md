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

**Historical facts at the time of this review (2 Dec 2026, document-only pass):**

- Gate 1 guarantees (no false `SUCCEEDED`, paging, idempotency) still described as holding in the Gate 2 closure review; this hardening review did not re-run the 2090 integration suite.
- F-1…F-6 were **open** in documentation and in code as cited above.
- No `AutomationCompletionMissing` alert existed yet.
- Inhibition still included `AutomationRuleErrors` from `AutomationSweepDead`.

### Remediation status (verification pass, 2 Dec 2026)

Live status board: [`BETA_HARDENING_F1_F4_REPORT.md`](./BETA_HARDENING_F1_F4_REPORT.md).

| ID | Status after local verification | Notes |
|---|---|---|
| F-1 | **CLOSED** | `AutomationCompletionMissing` + 7-day TTL; promtool + Alertmanager e2e T1–T8 passed |
| F-2 | **CLOSED** | DEAD no longer inhibits RuleErrors/SweepsFailing; e2e I1–I5 passed |
| F-3 | **CLOSED** | Template-version / suspended / blank / invalid TZ close+clear; integration passed |
| F-4 | **CLOSED** | `_template_label` on expire path; unknown-template test passed |
| F-5 | **OPEN** | Post-beta residual (P3) |
| F-6 | **OPEN** | Accepted design (P3) |

---

## 7. Final recommendation

**Hardening F-1…F-4 are formally closed for local verification** (see the consolidated report). That is **not** beta GO and **not** operational verification.

Next, separately authorised: execute `BETA_OPERATIONAL_VERIFICATION_PLAN.md` on an isolated stack. Meet `BETA_ACCEPTANCE_CRITERIA.md` before inviting real HR administrators.

**GO** (unconditional) remains unjustified: real Celery/Beat multi-worker verification, real operator receipt, and threshold calibration remain unverified (`GATE_2_INDEPENDENT_CLOSURE_REVIEW.md` §7).
