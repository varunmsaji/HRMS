# 18 — Failure Scenario and Recovery Audit

**Commit:** `325f11a` · **Date:** 2026-12-13 · **Analysis only. No failure was simulated.**

| # | Scenario | Expected | Actual implementation (source) | Data-loss risk | Recovery | Monitoring | Operator action |
|---|---|---|---|---|---|---|---|
| 1 | Database unavailable | Fast, clear failure; no partial writes | `pool_pre_ping`; DB errors → 500 envelope with reference; `/health/ready` fails; task autoretry ×3 on `OperationalError` | None (transactions roll back) | Automatic when DB returns | `HrmsDatabaseDown`, readiness | Restart or restore Postgres |
| 2 | Redis unavailable | Degrade gracefully | **Rate limiter fails closed → login, refresh and password endpoints return 503**; Celery publish fails (counted); outbox rows stay pending | None (outbox persists) | Automatic | `HrmsRedisDown`, publish failures | Restore Redis; **users cannot log in or refresh meanwhile** |
| 3 | Worker unavailable | Jobs delayed, not lost | Broker holds messages; beat keeps queueing; `acks_late` | None | Worker restart drains queue | `HrmsQueueBacklog`, `HrmsQueueOldestMessageOld` | Restart worker |
| 4 | Beat unavailable | Missed runs detected and caught up | Heartbeat alert; catch-up windows only for leave jobs; schedule in `/tmp` | Missed reminders and digests; delayed termination sweep | Partial | `HrmsSchedulerHeartbeat*` (delivery unconfigured in repo) | Restart beat; run missed jobs by hand |
| 5 | Email provider down | Retry, no loss | Transactional outbox with 60 s sweep | None | Automatic retry | `HrmsExternalProviderErrors` | Check provider |
| 6 | Object storage down | Uploads fail cleanly | S3 errors surfaced; readiness checks config only | None | Automatic | `HrmsObjectStorageRejectingCalls` | Restore MinIO |
| 7 | Face provider down | Punch alternative | Provider errors counted; behaviour per policy not traced | None | — | `HrmsExternalProviderErrors` | Switch punch method |
| 8 | Network drop during a write | No duplicate on retry | Idempotency keys on leave, payroll adjustment and face punch (mobile keeps the key on an unknown outcome) | Low | Client retry | — | — |
| 9 | Duplicate submission | One effect | Idempotency keys (listed endpoints); `If-Match` versions; notification dedupe | Low on covered endpoints; **unknown for others** (e.g. regularization submit) | — | — | — |
| 10 | Expired access token | Silent refresh | Single-flight refresh; **429 → logout** (F-03) | None | User logs in again | — | Fix F-03 |
| 11 | Concurrent updates | Second writer told | `If-Match` 409/412; advisory locks with ordering and bounded waits | None | User retries | — | — |
| 12 | Employee transferred during approval | Approval stays valid or is re-routed | Approver snapshotted; manager change offers re-route | None | — | — | — |
| 13 | Manager deactivated | Pending work re-routed | **Not automatic** (F-11) | None, but blocks close | HR changes each report's manager | — | Manual |
| 14 | Policy changed during open period | Recalculate open days; locked untouched | Past-dated publish recalculates unlocked days (UI wording wrong, carried forward) | None | — | — | — |
| 15 | Pay-run compute interrupted | All-or-nothing | One request transaction; worker timeout → rollback (F-13) | None | Retry (may time out again) | `HrmsPayrollRunFailing` | Run off-peak / fix F-13 |
| 16 | Scheduled job runs twice | Idempotent | `acks_late` + idempotent bodies for flagged tasks; per-company isolation | Duplicate reminder emails possible | — | — | — |
| 17 | Scheduled job missed | Caught up | Leave jobs yes; others no | Missed digests and reminders | — | Missed-run alerts for 4 jobs | Manual run |
| 18 | DB connection exhaustion | Fast 503, no hang | Dedicated pool-timeout handler | None | Automatic | `HrmsDbPoolExhausted/Saturated` | Tune pool (F-27) |
| 19 | Disk full | Alert before failure | Log rotation 10 MB × 5 per container; backup retention tiers | Postgres stops accepting writes | — | `HrmsDiskLow/Critical` | Free disk |
| 20 | Failed migration | Abort without partial DDL | Alembic per-migration transaction; some downgrades lossy; no target guard (F-31) | Possible if run against the wrong target | Restore from backup | — | Pre-migration backup (not enforced) |
| 21 | Invalid environment config | Refuse to start | Production boot guard (`settings.py:748-800`); face-comparison consistency validator (seen refusing a bad local `.env` in this audit) | None | Fix config | Container restart loop visible | — |
| 22 | Whole VPS lost | Restore elsewhere | Off-site encrypted dumps + MinIO tarball (if installed); **PII key escrow unproven** | Up to ~1 h of data, plus **all encrypted PII if the key is lost** | Manual restore (no rehearsed runbook evidence) | Backup healthcheck ping | F-06 |

**Highest-impact gaps:**
1. Scenario 22: key escrow and restore are unproven.
2. Scenario 2: Redis is a single point of failure for authentication.
3. Scenario 10: forced logouts.
4. Scenario 13: stuck approvals.
5. Scenario 4/17: missed jobs without catch-up.
