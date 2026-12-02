# Automation Centre — F-1 to F-4 Verification and Formal Closure Report

**Single consolidated report.** This file is the live status board for F-1…F-4.

| Field | Value |
|---|---|
| Date | 2 Dec 2026 |
| Branch | `test` |
| HEAD (committed) | `dfb84c56b171b6df91d4ec3607406bb8f30ea95b` |
| Working tree | Uncommitted remediations + pre-existing unrelated work preserved |
| Outcome | **PASS — F-1 to F-4 formally closed** |
| F-5 / F-6 | **Still open** (unchanged classifications) |
| Operational verification | **Not started** — requires separate approval |
| Beta readiness | **Not claimed** by this pass |

---

## 1. Repository state and safety confirmation

| Check | Result |
|---|---|
| Repository path | `/media/varun/varun29/work/staff-spectrum/HRMS` |
| Branch | `test` |
| HEAD | `dfb84c5…` |
| Dirty tree size at close | ~110 short-status paths (includes unrelated mobile/shift/docs work) |
| `git reset` / `clean` / `stash` / broad revert | **Not used** |
| `git add .` / `git add -A` | **Not used** |
| Commit / push / merge / rebase / branch switch | **Not performed** |
| VPS / staging / production | **Not accessed** |
| Migrations run | **None** (scratch DB already at head `20261126090000`) |
| `hrms_dev` | **Not written** |
| Real alert destinations | **Not configured** (stub receiver only) |
| Scratch containers removed | **No** — `hrms-f14-verify-pg` / `hrms-f14-verify-redis` left running |
| Disk before heavy tests | Work volume ~183 GB free; root ~4.2 GB free (Docker on root; e2e used `TMPDIR` on work volume) |

Pre-existing unrelated modifications (mobile attendance, shift UX, organisation, handbooks, etc.) were left untouched aside from the in-scope automation/monitoring/doc paths required for this phase.

---

## 2. Verified environment (secrets redacted)

| Resource | Value (redacted) |
|---|---|
| Postgres container | `hrms-f14-verify-pg` (`postgres:16-alpine`) |
| Host bind | `127.0.0.1:15439` |
| Database name | `hrms_qa_f14` (disposable; name prefix `hrms_qa_`) |
| Owner role | `hrms` |
| App role | `hrms_app` (login enabled for suite; password not recorded here) |
| Alembic version | `20261126090000` (= repo head; automation centre migration) |
| Redis container | `hrms-f14-verify-redis` (`redis:7-alpine`) |
| Redis bind | `127.0.0.1:16389` |
| Celery Redis DB index | `15` (`HRMS_TEST_CELERY_DB`) |
| `DATABASE_URL` | `postgresql://hrms:***@127.0.0.1:15439/hrms_qa_f14` |
| `MIGRATIONS_DATABASE_URL` | same host/db as above — **not** `hrms_dev` |
| `REDIS_URL` | `redis://127.0.0.1:16389/0` |
| `HRMS_TEST_ALLOW_SHARED_DEV` | **unset** |
| `isolation_guard.shared_dev_targets` | `[]` |
| Live identity query | `current_database() = hrms_qa_f14`, `current_user = hrms` |
| Shared stack | `hrms-postgres:5433/hrms_dev` and Redis `:6380` **not** used for this suite |

Face provider settings from the developer `.env` were overridden for the process: `FACE_VERIFICATION_PROVIDER=disabled`, `FACE_PROVIDER_COMPARISON_ENABLED=false`, `FACE_VERIFICATION_SHADOW_PROVIDER=disabled`, API tokens emptied in-process (never printed).

Tests were run **serially** (`pytest` without xdist).

---

## 3. F-1 — Completion alert retention

### Implementation inspected

| Item | Verified state |
|---|---|
| `AutomationCompletionMissing` | `absent(hrms_automation_completion_age_seconds) and on() hrms_jobs_probe_up == 1 and on() hrms_automation_tick_age_seconds < 1800`, `for: 30m` |
| `AutomationCompletionStale` | Unchanged comparison `> 1800` while gauge exists |
| `AutomationWorkersNotCompleting` | Unchanged; needs fresh tick + stale completion |
| Heartbeat TTL | `604_800` (7 days); comment states TTL does not replace Missing |
| Inhibitions | TickStale/TickMissing → includes Missing; NothingQueued → Missing |

### Commands and results

```text
promtool check rules /etc/prometheus/alerts.yml
  → SUCCESS: 61 rules found
  → EXIT: 0

promtool test rules /etc/prometheus/alerts.test.yml
  → SUCCESS
  → EXIT: 0
  (includes F-1 T1–T4 and T8a/b/c plus related Missing cases)

amtool check-config /c/alertmanager.yml
  → SUCCESS (5 inhibit rules, 1 stub receiver)
  → EXIT: 0

python infra/monitoring/alertmanager/test/local_e2e.py
  → passed: true
  → EXIT: 0
```

| Case | Evidence |
|---|---|
| T1 / T3 | e2e `f1_stale_completion_still_alerts_t1_t3` **passed** |
| T2 / T4 / T7 / T8 | e2e `f1_completion_missing_lifecycle_t2_t4_t7_t8` **passed** (`notifications_while_missing: 1`) |
| NothingQueued explains Missing | e2e `f1_nothing_queued_explains_missing` **passed** (Missing `suppressed`) |
| T5 Alertmanager restart | e2e **passed** (`notifications_before: 1`, `after_restart: 1`) |
| T6 Prometheus reload/restart | e2e **passed** (`notifications_before: 1`, `after: 1`) |

**F-1 verdict: CLOSED.**

---

## 4. F-2 — Cross-company inhibition

### Implementation inspected

`infra/monitoring/alertmanager/alertmanager.yml` contains an explicit comment and **no** `AutomationSweepDead` → RuleErrors/SweepsFailing inhibit rule. Scheduler-cause and API/DB-down inhibitions remain. No company/employee/user/rule IDs in alert labels (e2e label audit).

### Commands and results

```text
pytest tests/unit/ops/test_alert_pipeline.py::test_f2_dead_sweep_does_not_inhibit_rule_errors_or_failing_sweeps
  → 1 passed
  → EXIT: 0

local_e2e.py scenarios:
  f2_dead_does_not_hide_another_companys_errors → passed
    states include active:
      AutomationSweepDead/MISSING_PUNCH
      AutomationRuleErrors/MISSING_PUNCH
      AutomationSweepsFailing/MISSING_PUNCH
      AutomationRuleErrors/PENDING_APPROVAL
  f2_scheduler_cause_still_suppresses_its_symptoms → passed
    TickStale active; CompletionStale / ContinuationStalled suppressed;
    SweepDead + RuleErrors remain active
```

**F-2 verdict: CLOSED.**

---

## 5. F-3 — Continuation-marker lifecycle

### Implementation inspected

- `_switch_off_outdated_rule` calls `close_continuing_sweeps` after a successful flip.
- `_expire_unfinished(..., today=None)` expires all continuing sweeps when local day cannot be decided.
- `expire_stale_sweeps` / `housekeep_company` reach suspended / unscheduled companies and blank/invalid zones.
- Admin disable path unchanged (`close_continuing_sweeps`).

### Commands and results

```text
pytest tests/integration/modules/automation/test_rule_observability.py \
       tests/integration/modules/automation/test_sweep_lifecycle.py
  → 38 passed
  → EXIT: 0

Critical F-3/F-4 subset after disposable Redis FLUSHDB (leftover markers from prior runs):
  test_f3_template_version_switch_off_closes_continuing_and_clears_the_marker
  test_f3_suspended_company_clears_the_continuing_marker_immediately
  test_f3_blank_and_invalid_timezone_clear_the_continuing_marker
  test_f4_expiring_an_unknown_stored_template_labels_the_counter_unknown
  → 4 passed
  → EXIT: 0
```

Note: one isolated re-run failed earlier because disposable Redis retained a stale `hrms:automation:continuing:*` key from prior suite activity (`idle_seconds ≈ 7656`). After `FLUSHDB` on **only** `127.0.0.1:16389`, the same tests passed. Shared Redis `:6380` was not flushed.

**F-3 verdict: CLOSED.**

---

## 6. F-4 — Unknown template metric label

### Call-site audit (`engine.py`)

| Site | Uses `_template_label`? |
|---|---|
| `_expire_unfinished` → `AUTOMATION_SWEEPS` / unfinished | **Yes** |
| sweep finish CONTINUING/status | **Yes** |
| DEAD | **Yes** |
| unfinished on rule_disabled | **Yes** |
| retries `sweep_reclaim` | **Yes** |

Unknown/removed codes → `unknown`.

```text
test_f4_expiring_an_unknown_stored_template_labels_the_counter_unknown → passed
```

**F-4 verdict: CLOSED.**

---

## 7. Regression test results

| Suite | Command (summary) | Result | Exit |
|---|---|---|---|
| Alert pipeline + automation unit | `pytest tests/unit/ops/test_alert_pipeline.py tests/unit/modules/automation/` | 39 passed, 1 skipped | 0 |
| Automation integration (full module) | `pytest tests/integration/modules/automation/` | 224 passed, 7 skipped | 0 |
| Branch privacy + RLS harness + unit RLS | `pytest …/test_branch_privacy.py tests/security/test_rls_harness.py tests/unit/test_rls_support.py` | 31 passed | 0 |
| Host monitor unit | `pytest tests/unit/ops/test_host_monitor.py` | 47 passed | 0 |
| Promtool check/test | docker `promtool` | SUCCESS | 0 |
| Amtool check-config | docker `amtool` | SUCCESS | 0 |
| Alertmanager local e2e (all scenarios) | `local_e2e.py` | `passed: true` (incl. F-1/F-2) | 0 |
| Ruff check (automation scope) | after E501 wraps | All checks passed | 0 |
| Ruff format --check (automation scope) | | already formatted | 0 |
| Mypy | `python -m mypy src/hrms/modules/automation src/hrms/ops/job_health.py` | Success: 13 files | 0 |

In-scope formatting fix applied during this phase: line wraps in `engine.py`, `heartbeat.py`, and `test_rule_observability.py` (E501 only).

---

## 8. Mutation-test results

| Mutation | Expectation | Result |
|---|---|---|
| Remove `absent(...)` from `AutomationCompletionMissing` expr | `promtool test rules` fails | **Failed as expected** (`MUT_EXIT:1`); restore then `RESTORE_EXIT:0` |
| Re-insert DEAD → RuleErrors/SweepsFailing inhibit | `test_f2_…` fails | **Failed as expected** (`MUT2_EXIT:1`); restore then `RESTORE2_EXIT:0` |

Configs confirmed restored: Missing still uses `absent(...)`; DEAD inhibition comment-only (no target rule).

---

## 9. Documentation updated

| Document | Change |
|---|---|
| `BETA_READINESS_HARDENING_REVIEW.md` | §6/§7: historical open state preserved; remediation table + closed status |
| `BETA_ACCEPTANCE_CRITERIA.md` | HF-1…HF-4 marked PASS (fixed); F-5/F-6 still open; §14 updated |
| `RULE_LEVEL_MONITORING.md` | Gaps section: F-1…F-4 closed, F-5/F-6 open |
| `OBSERVABILITY_RUNBOOK.md` | §18.1: Missing + 7-day TTL; inhibition list includes Missing |
| `OBSERVABILITY_ALERT_CATALOG.md` | Added `AutomationCompletionMissing` row |
| `ALERT_DELIVERY.md` | F-2 masking note replaced with remediation + e2e coverage |
| `GATE_2_INDEPENDENT_CLOSURE_REVIEW.md` | Findings table keeps original text; “Later status” column |
| `MONITORING_AND_ALERTING.md` | Catalog line for CompletionMissing |
| This report | Full evidence rewrite |

Historical finding wording was **not** erased.

---

## 10. Outstanding issues and risks

| Item | Status |
|---|---|
| F-5 `sweep_reclaim` over-count on same-day re-enable | **Open** (P3 post-beta) |
| F-6 single rule error below Prometheus threshold | **Open** (accepted design; host monitor covers) |
| Real Celery/Beat multi-worker operational verification | **Not done** |
| Real operator alert receipt | **Not done** (stub only) |
| Threshold calibration on production-shaped traffic | **Not done** |
| Root disk nearly full | Residual host risk for Docker; work volume had space |
| Disposable Redis pollution across long local runs | Mitigated by FLUSHDB on scratch Redis only when needed |
| Uncommitted tree includes large unrelated work | Must stage by name if/when committing |

---

## 11. Final verdict for F-1 to F-4

| Finding | Verdict |
|---|---|
| F-1 | **CLOSED** — implemented and verified |
| F-2 | **CLOSED** — implemented and verified |
| F-3 | **CLOSED** — implemented and verified |
| F-4 | **CLOSED** — implemented and verified |

### Overall outcome

# **PASS — F-1 to F-4 formally closed**

---

## 12. Ready for operational verification?

**Not automatically.** Local hardening verification for F-1…F-4 is complete. Starting `BETA_OPERATIONAL_VERIFICATION_PLAN.md` (multi-worker Celery/Beat, isolated stack exercises, etc.) requires **explicit separate approval**.

This pass does **not** claim beta readiness or staging/production readiness.

---

## Appendix A — Evidence log locations

Raw command captures under `.verify-logs/` (local, untracked):

- `promtool_check.txt`, `promtool_test.txt`, `amtool_check.txt`
- `unit_automation.txt`, `automation_integration.txt`, `automation_rls.txt`
- `f3_f4_integration.txt`, `f3_f4_clean_rerun.txt`, `host_monitor.txt`
- `alertmanager_e2e.txt`, `mutation.txt`, `ruff.txt`, `mypy.txt`

## Appendix B — e2e scenario list (all passed)

`prometheus_loads_every_automation_rule`, `prometheus_is_connected_to_alertmanager`, `healthy_system_sends_nothing`, `firing_alert_reaches_the_receiver_with_bounded_labels`, `alerts_are_grouped_per_template`, `a_cause_suppresses_its_symptoms`, `worker_failure_is_not_blamed_on_the_scheduler`, `recovery_is_told_as_resolved`, `f1_completion_missing_lifecycle_t2_t4_t7_t8`, `f1_stale_completion_still_alerts_t1_t3`, `f1_nothing_queued_explains_missing`, `f1_alertmanager_restart_while_missing_t5`, `f1_prometheus_reload_and_restart_while_missing_t6`, `f2_dead_does_not_hide_another_companys_errors`, `f2_scheduler_cause_still_suppresses_its_symptoms`, `receiver_failure_is_counted_and_then_retried`, `config_validates_and_routes`.

---

*End of formal closure report. Stopped pending approval for operational verification.*
