# Automation Centre — beta operational verification plan

Date: 2 Dec 2026. Companion to `BETA_READINESS_HARDENING_REVIEW.md` and `BETA_ACCEPTANCE_CRITERIA.md`.

**Execution status:** Local isolated execution completed 2 Dec 2026 — results in `BETA_OPERATIONAL_VERIFICATION_REPORT.md` (**CONDITIONAL PASS**). The plan must not target staging, production, VPS, or `hrms_dev` until separately authorised. Do not configure a real external alert destination in this plan’s default path; use the loopback stub from `infra/monitoring/alertmanager/test/`.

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
