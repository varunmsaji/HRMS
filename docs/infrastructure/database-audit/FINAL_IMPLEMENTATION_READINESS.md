# Final Implementation Readiness

## Decision: **NOT READY**

Reason: the pre-implementation gate asks for production evidence, and I could not obtain any (SSH declined twice; key and env probes blocked). Facts that decide the shape of the implementation are unknown or 18 days stale, and an earlier plan set exists that conflicts with mine. Nothing was changed anywhere.

## Objective scorecard
| # | Objective | Result |
|---|---|---|
| 1 | VPS inventory | Not obtained |
| 2 | Production DB name | Unverified (`hrms_demo` on 10 Nov) |
| 3 | `BACKUP_DATABASES` | Repo example `hrms_demo hrms_prod`; deployed value unverified; no live-list guard |
| 4 | Scheduled backup systems | Candidates identified; duplicates/legacy cron unverified |
| 5 | Execution history | Two self-reported runs, 10 Nov only |
| 6 | Integrity / restore evidence | Controls verified in code; no run evidence; gaps P0-07 |
| 7 | Disk / storage location | Unknown |
| 8 | Age key / `PII_MASTER_KEY` | Documented, unproven; K-01, K-02 High |
| 9 | CompreFace | Conditional; unknown if running |
| 10 | Retention vs policy | Verified; gaps listed |

## Remaining blockers
| # | Blocker | Clears when |
|---|---|---|
| B1 | No production evidence (objectives 1, 2, 3, 4, 5, 7) | You run `03` + `04` (or approve read-only SSH) and the output is reviewed |
| B2 | Recovery of the age key and `PII_MASTER_KEY` unproven (K-01, K-02) | Procedure §3 passes, and a second private-key copy exists |
| B3 | No restore evidence for current data | One laptop-local scratch restore drill passes (needs your key, the Drive copy and your approval) |
| B4 | Competing plans: 10 Nov self-hosted DB plan, `HRMS_BACKUP_AND_DISASTER_RECOVERY.md` (pgBackRest PITR), and my plan | You name the baseline; I reconcile roles, PITR and cutover |
| B5 | Whether `hrms_demo`→`hrms_prod` cutover happened (affects the DB move, backup list and the meaning of earlier tests) | `04` sections A, A2 |

## Could become CONDITIONALLY READY when
B1, B2 and B3 pass and B4 is decided. Even then the **high-risk** items (moving Postgres to its own project, cluster rebuild with checksums) additionally need a maintenance window and your explicit approval.

## Low-risk items that need no production access (still not started; await your approval)
1. Dev `docker-compose.yml`: bind Postgres to `127.0.0.1` (F-05).
2. Backup script hardening to propose as a reviewed diff: live-DB-vs-list guard, free-space guard, log deletions, log lock skips, size-check every tier, restore check as `hrms_app`.
3. Documentation: restore runbook and drill script.

## Decisions for you
1. Allow read-only SSH, or run scripts 03/04 yourself?
2. Which plan is the baseline (B4)?
3. Approve the laptop-local scratch restore drill?
4. Approve adding a second age recipient (K-02) after the drill?
5. Keep Google Drive offsite as the primary protection (recommended) and set local retention to 14 d / 8 w / 12 m if disk allows?
6. If CompreFace is running: include `frs` in the backup?

I will not make infrastructure changes until you review this and explicitly approve the next phase.
