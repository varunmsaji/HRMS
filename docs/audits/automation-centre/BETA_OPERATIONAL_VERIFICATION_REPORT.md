# Automation Centre — Phase 3 Isolated Operational Verification Report

| Field | Value |
|---|---|
| Date | 2 Dec 2026 |
| Branch | `test` |
| HEAD | `dfb84c56b171b6df91d4ec3607406bb8f30ea95b` |
| Plan | `BETA_OPERATIONAL_VERIFICATION_PLAN.md` |
| Criteria | `BETA_ACCEPTANCE_CRITERIA.md` |
| Evidence pack | `.ops-verify/evidence/` (local, untracked) |
| Outcome | **CONDITIONAL PASS — specific non-blocking limitations remain** |

F-1…F-4 remain **formally closed** (`BETA_HARDENING_F1_F4_REPORT.md`). **F-5 and F-6 remain open** and are not reclassified.

This report is **local isolated operational evidence**. It is **not** staging, production, VPS, or real-operator delivery evidence.

---

## 1. Environment architecture

| Component | Implementation |
|---|---|
| Postgres | Existing disposable `hrms-f14-verify-pg` → `127.0.0.1:15439` / DB `hrms_qa_f14` / Alembic `20261126090000` |
| Redis app | Same container `hrms-f14-verify-redis` → `127.0.0.1:16389` DB `0` |
| Redis Celery | Same Redis DB `15` |
| API | Host process `uvicorn` on `127.0.0.1:18080` |
| Workers | **2** Celery workers (`entrypoints.worker.celery_app`, queue `default`, concurrency 1 each) |
| Beat | **1** primary Beat; second Beat started for dual-Beat scenario |
| Prometheus / Alertmanager | Loopback e2e harness (`infra/monitoring/alertmanager/test/local_e2e.py`) + stub webhook |
| Notifications | `EMAIL_PROVIDER=logging` only — no SMTP/WhatsApp/FCM |
| Companies | Two freshly registered synthetic companies **A** and **B**, all four templates enabled |

Host processes were used instead of additional Docker API/worker images because root disk was ~100% full (~4–5 GB free). Work volume had ~183 GB free; `TMPDIR` pointed at `.ops-verify/tmp`.

---

## 2. Repository and Git safety confirmation

| Check | Result |
|---|---|
| Repo path | `/media/varun/varun29/work/staff-spectrum/HRMS` |
| Branch | `test` |
| Commit / push / stage / merge / rebase / switch | **Not performed** |
| `git reset` / `clean` / `stash` | **Not used** |
| Pre-existing dirty/untracked work | **Preserved** |
| `hrms_dev` writes | **None** |
| Shared Redis `:6380` | **Not used** (left with 3 keys untouched) |
| VPS / staging / production | **Not accessed** |
| Real alert destinations | **Not configured** |
| Migrations | **Not run** (scratch already at head) |
| Scratch containers removed | **No** |

---

## 3. Database and Redis isolation proof

From `.ops-verify/evidence/00_isolation.json`:

- `current_database() = hrms_qa_f14`
- `MIGRATIONS_DATABASE_URL` → same disposable DB (not `hrms_dev`)
- `isolation_guard.shared_dev_targets = []`
- Redis `127.0.0.1:16389` (not 6379/6380)

Runtime identity was verified before seeding and task execution.

---

## 4. Worker and Beat configuration

| Process | Role |
|---|---|
| `ops-w1@…`, `ops-w2@…` | Two workers, `-Q default -c 1`, app `entrypoints.worker.celery_app` (registers automation tasks) |
| `beat1` | Persistent schedule under `.ops-verify/tmp/celerybeat1.db` |
| `beat2` | Started only for dual-Beat scenario, then stopped |
| Broker/backend | `redis://127.0.0.1:16389/15` |

Peak RSS (`.ops-verify/evidence/09_resources.json`): API ~234 MiB; each worker ~108 MiB; Beat ~107 MiB. Disposable Postgres ~44 MiB; Redis ~4 MiB.

---

## 5. Multi-worker test results

| ID | Result | Evidence |
|---|---|---|
| W1 distribution | **PASS** | Two workers registered; `automation.run_due` queued 9 company tasks; both workers consumed `automation.run_company` (worker logs) |
| W2 kill mid-flight | **PASS** | Worker1 SIGKILL while tasks enqueued; worker restarted; notifications did not explode (`.ops-verify/evidence/04_worker_kill.json`) |
| W3 parallel companies | **PASS** | A and B both processed; recipient sets disjoint (`.ops-verify/evidence/07_tenant_isolation.json`) |

Correct execution (`.ops-verify/evidence/02_correct_execution.json`):

- Company A & B: sweeps **SUCCEEDED** for `MISSING_PUNCH`, `ABSENCE_PATTERN`, `PENDING_APPROVAL`, `PROBATION_ENDING`
- Notifications (A): missing punch 2, absence pattern 1, approval pending 3 (same pattern on B)
- Second `run_due` tick: **notification counts unchanged** (`nd1_*_notifications_stable: true`)

---

## 6. Dual Beat test results

| ID | Result | Evidence |
|---|---|---|
| B1 two Beats / concurrent `run_due` | **PASS** | Second Beat started; two concurrent `automation.run_due` both queued 9; notification counts unchanged (`03_dual_beat.json` `nd2_no_growth: true`) |
| B2 stop one Beat | **PASS** | `beat2` stopped after scenario; primary Beat remained |
| B3 stop both / tick-stale wall clock | **NOT TESTED** | Would require ≥30 min idle wait; Alertmanager TickStale path covered by e2e synthetic series instead |

---

## 7. Interruption and recovery results

| ID | Result | Evidence |
|---|---|---|
| R1 Redis restart (idle / between ticks) | **PASS** | `docker restart hrms-f14-verify-redis`; next `run_due` recovered; notifications stable (`05_redis_restart.json`) |
| R2 Redis mid-continuation marker loss | **NOT TESTED** | No forced multi-page continuing sweep in this run |
| D1/D2 Postgres pause during `run_company` | **PASS (partial)** | Disposable PG paused ~5 s; task completed after unpause with `sweep_not_claimed` (idempotent no-op); notifications not reduced/duplicated (`06_db_blip.json`) |
| Q1/Q2 backlog | **PASS** | Workers SIGSTOP; depth 18; SIGCONT; depth 0 (`08_queue_backlog.json`) |
| L1 lease expiry takeover | **NOT TESTED** | Requires holding lease past `SWEEP_LEASE_SECONDS` without renewal |
| C1–C3 continuation restart | **NOT TESTED** | No forced continuing sweep (all four templates completed in one tick on this fixture size) |

---

## 8. Multi-company isolation results

| ID | Result | Evidence |
|---|---|---|
| TI-3 notifications | **PASS** | A recipients ∩ B recipients = ∅ (`07_tenant_isolation.json`) |
| TI-1 API cross-read | **NOT TESTED** | Harness did not exercise authenticated cross-company API GETs (covered previously by automation integration/RLS suites; not re-proven here with live ops tokens) |
| TI-2 RLS as `hrms_app` | **NOT TESTED** in this ops harness | Prior Gate verification / `test_rls_harness` |
| TI-4 metric/alert labels | **PASS (alerts)** | Alertmanager e2e label audit (no company/employee/user ids). Live `/metrics` scrape **NOT TESTED** here (`METRICS_TOKEN` unset → endpoint 404 by design) |
| Overlapping templates | **PASS** | Both companies enabled all four templates |

---

## 9. Alert delivery results (stub only)

Standalone re-run of `local_e2e.py` (`.ops-verify/evidence/10_alert_e2e_raw.txt`):

- **Exit 0**, `passed: true`, **17/17 scenarios**
- Includes F-1 CompletionMissing lifecycle (T1–T8 paths), F-2 non-inhibition (I1–I5), Alertmanager/Prometheus restart, receiver failure/retry, config validation
- **No real operator destination**

Harness-embedded e2e capture initially failed to parse JSON (`10_alert_e2e.json` first write); the standalone re-run is authoritative.

---

## 10. Resource and performance measurements

| Metric | Value |
|---|---|
| Worker RSS | ~108–111 MiB each |
| API RSS | ~234 MiB |
| Beat RSS | ~107 MiB |
| PG / Redis (docker stats) | ~44 MiB / ~4 MiB |
| Queue backlog peak | 18 messages |
| Subjects / run | Small fixture (not thousands) — S1 large load **NOT TESTED** |
| Host loadavg | ~0.3–0.5 during sample |

Root disk remained critically full; no uncontrolled large synthetic loads were run.

---

## 11. Acceptance criteria matrix

Statuses: **PASS** / **FAIL** / **BLOCKED** / **NOT TESTED** / **NOT APPLICABLE**.

### 1. Correct execution (blocker)

| ID | Status | Evidence |
|---|---|---|
| CE-1 | **PASS** | Four templates SUCCEEDED on A and B (`02_correct_execution.json`) |
| CE-2 | **PASS** | Notify-only design; no leave/attendance mutation asserted via stable second-tick + prior template suite behaviour; ops run used logging email only |
| CE-3 | **PASS** | Templates use existing attendance/pattern/approval engines (code path); ABSENCE_PATTERN produced real manager notify |
| CE-4 | **NOT TESTED** | Dry-run/preview API not invoked in this harness |

### 2. No duplicate notifications (blocker)

| ID | Status | Evidence |
|---|---|---|
| ND-1 | **PASS** | Second tick notification counts identical |
| ND-2 | **PASS** | Dual concurrent `run_due` + second Beat; counts unchanged |
| ND-3 | **NOT TESTED** | Forced lease loss not simulated |
| ND-4 | **NOT TESTED** | Manual retry API not exercised |

### 3. Tenant isolation (blocker)

| ID | Status | Evidence |
|---|---|---|
| TI-1 | **NOT TESTED** | Ops harness gap (see §8) |
| TI-2 | **NOT TESTED** | Ops harness gap |
| TI-3 | **PASS** | Disjoint recipients |
| TI-4 | **PASS** (alerts) / **NOT TESTED** (live `/metrics`) | E2e label audit; metrics token disabled |

### 4. No false sweep success (blocker)

| ID | Status | Evidence |
|---|---|---|
| FS-1 | **NOT TESTED** | No mid-continuation expiry in this run (Gate 1 integration covers) |
| FS-2 | **NOT TESTED** | Manual retry guard not exercised here |
| FS-3 | **N/A** | Beta templates are paged |

### 5. Recoverable worker failures (blocker)

| ID | Status | Evidence |
|---|---|---|
| RW-1 | **PASS** | Worker kill + restart; work continued; no notify storm |
| RW-2 | **PASS** | Redis restart: engine tasks still succeed (`05_redis_restart.json`) |
| RW-3 | **PASS** | DB pause did not invent SUCCEEDED deliveries; counts stable |

### 6. Visible stalled automation

| ID | Status | Evidence |
|---|---|---|
| VS-1 | **N/A** | No multi-tick continuation on this fixture |
| VS-2 | **PASS** (synthetic) | Alert e2e ContinuationStalled scenario |
| VS-3 | **PASS** | F-3 closed + prior integration; not re-broken in ops run |
| VS-4 | **NOT TESTED** | Admin UI not opened; History API not queried in harness |

### 7. Reliable alert delivery — isolated path

| ID | Status | Evidence |
|---|---|---|
| AD-1 | **PASS** | Stub receives firing alerts |
| AD-2 | **PASS** | Resolved payloads in e2e |
| AD-3 | **PASS** | CompletionMissing e2e cases |
| AD-4 | **PASS** | Recovery/resolve in e2e |
| AD-5 | **PASS** | AM/Prom restart scenarios |
| AD-6 | **N/A** | Real destination not authorised |

### 8. Cross-company alert inhibition

| ID | Status | Evidence |
|---|---|---|
| XI-1 | **PASS** | F-2 e2e: DEAD + RuleErrors both active |
| XI-2 | **PASS** | Scheduler-cause suppression e2e |
| XI-3 | **PASS** | No company labels introduced |

### 9. Accurate history and dashboard (strong)

| ID | Status | Evidence |
|---|---|---|
| HD-1 | **NOT TESTED** | History totals API vs SQL not compared in harness |
| HD-2 | **N/A** | No continuing sweep in fixture |
| HD-3 | **NOT TESTED** | Grafana not started |
| HD-4 | **PASS** (synthetic) | RuleErrors e2e / prior Gate 2 |

### 10. Bounded resource usage (strong)

| ID | Status | Evidence |
|---|---|---|
| BR-1 | **PASS** (small) | Workers ~110 MiB; page-size architecture unchanged; large fixture **not** run |
| BR-2 | **PASS** (small) | Runs completed within task budgets on fixture |
| BR-3 | **PASS** | Allow-listed labels; e2e audit |

### 11. Safe manual retry (blocker)

| ID | Status | Evidence |
|---|---|---|
| MR-1…MR-4 | **NOT TESTED** | Retry API not called in this phase |

### 12. Hardening findings

| ID | Status |
|---|---|
| HF-1…HF-4 | **PASS (fixed)** — unchanged from F-1…F-4 closure |
| HF-5 | **OPEN** (accepted residual) |
| HF-6 | **OPEN** (accepted design) |

---

## 12. Failed, blocked and untested scenarios

### Failed
None that invalidate core multi-worker notify idempotency on the exercised path.

### Blocked
None (environment isolation succeeded).

### Not tested (material gaps)

1. Manual retry API criteria **MR-1…MR-4** (blocker section in acceptance criteria).
2. Authenticated cross-company API **TI-1** and live RLS-as-app **TI-2** in this ops harness.
3. Forced lease-loss **ND-3 / L1** and multi-tick continuation **C1–C3 / R2**.
4. Wall-clock Beat-stop stale alerts **B3** and multi-hour completion outage **M1/M2** (synthetic e2e used instead).
5. Live Prometheus scrape of API `/metrics` (requires `METRICS_TOKEN`).
6. Large-subject continuation load **S1**.
7. Dry-run **CE-4**, History/UI **HD-1/HD-4** live panels, Grafana **HD-3**.

---

## 13. Remaining risks

| Risk | Notes |
|---|---|
| F-5 / F-6 | Still open by design |
| Manual retry unproven in ops harness | Blocker criteria MR-* still open for this phase |
| Root disk pressure | Limits further Dockerised stacks / large loads |
| Beat natural 15‑minute cadence | Exercised via explicit `run_due` + running Beat process, not a long soak |
| Continuation / lease chaos | Not stressed; Gate 1 unit/integration remain the primary evidence |
| Live metrics endpoint | Disabled without token (secure default) |

---

## 14. Final beta recommendation

### Outcome

# **CONDITIONAL PASS — specific non-blocking limitations remain**

**What this establishes**

- Isolated multi-worker Celery + Beat can run Automation Centre tasks for two companies with overlapping templates.
- Notifications are created for the four templates (except probation may succeed with zero subjects depending on employment state) and **do not duplicate** under dual tick, dual Beat enqueue, worker kill, Redis restart, or queue backlog drain.
- Cross-company notification recipients do not mix.
- Alertmanager stub path including F-1/F-2 behaviours still passes end-to-end.

**What this does not establish**

- Staging/production readiness.
- Real operator alert receipt.
- Manual retry acceptance criteria (MR-*).
- Large-scale continuation / lease-chaos under load.
- Live `/metrics` scrape and Grafana panels in this stack.

**Recommendation**

- Treat Automation Centre as **eligible for a tightly scoped controlled beta** only after product/ops explicitly accept the **NOT TESTED** blocker items above (especially **MR-1…MR-4**) or close them in a follow-up verification pass.
- Do **not** invite beta users, deploy, or configure real alert destinations without separate approval.
- Keep F-5 and F-6 open.

---

## Appendix — Evidence index

| File | Contents |
|---|---|
| `.ops-verify/evidence/00_isolation.json` | DB/Redis isolation proof |
| `.ops-verify/evidence/01_seed.json` | Companies A/B ids (synthetic) |
| `.ops-verify/evidence/02_correct_execution.json` | Dual-tick execution + notify counts |
| `.ops-verify/evidence/03_dual_beat.json` | Dual Beat / concurrent due |
| `.ops-verify/evidence/04_worker_kill.json` | Worker SIGKILL recovery |
| `.ops-verify/evidence/05_redis_restart.json` | Disposable Redis restart |
| `.ops-verify/evidence/06_db_blip.json` | Disposable Postgres pause |
| `.ops-verify/evidence/07_tenant_isolation.json` | Recipient disjointness |
| `.ops-verify/evidence/08_queue_backlog.json` | Backlog form/drain |
| `.ops-verify/evidence/09_resources.json` | RSS / docker stats |
| `.ops-verify/evidence/10_alert_e2e*.json/txt` | Stub Alertmanager e2e |
| `.ops-verify/evidence/11_metrics_labels.json` | `/metrics` without token → 404 |
| `.ops-verify/evidence/99_summary.json` | Harness summary |
| `.ops-verify/logs/*.log` | API / worker / Beat / harness logs |
| `.ops-verify/run_ops_verify.py` | Reproducible harness (local) |

---

*End of Phase 3 report. Stopped — no deploy, commit, or beta invite.*
