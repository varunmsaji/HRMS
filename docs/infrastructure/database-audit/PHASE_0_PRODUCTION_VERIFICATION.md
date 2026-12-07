# Phase 0: Production Verification (2026-11-28)

Follows [01-AUDIT-REPORT.md](01-AUDIT-REPORT.md). Read-only. Nothing was changed.

## Result in one paragraph
**Live production evidence could not be obtained.** SSH to the VPS was declined twice (the first inventory command, then the read-only script). No connection was made, so no objective that needs the VPS is verified. Probing the private age key and env files locally was also blocked, and I did not work around it. What follows is what the repo and local notes prove (documentary evidence), clearly separated from facts that are still unknown. Confidence is rated per finding: **High** = read directly from a file in this repo; **Medium** = from a self-reported note; **Low/None** = inference or unknown.

## Objective status

| # | Objective | Status | Basis |
|---|---|---|---|
| 1 | VPS read-only inventory | **BLOCKED** | SSH declined. Run `03-vps-readonly-check.sh` + `04-phase0-vps-checks.sh` |
| 2 | Production DB name | **UNVERIFIED** (last known: `hrms_demo`) | Nov-10 notes |
| 3 | `BACKUP_DATABASES` contents | **Partly** (repo example only) | see PRODUCTION_BACKUP_COVERAGE.md |
| 4 | All scheduled backup systems | **Partly** (candidates from repo) | same |
| 5 | Execution history | **Only the 2 runs from 10 Nov**, self-reported | same |
| 6 | Integrity and restore evidence | **Script design verified; run evidence missing** | same |
| 7 | Disk space and DB storage location | **UNKNOWN** (named Docker volume per compose; size and free space not known) | `04` section E |
| 8 | Age key and `PII_MASTER_KEY` recovery | **Documented, not proven** | ENCRYPTION_KEY_RECOVERY_VERIFICATION.md |
| 9 | CompreFace backup need | **Conditional**: depends on whether it is running | below |
| 10 | Retention vs proposed policy | **Verified from code**; gaps found | PRODUCTION_BACKUP_COVERAGE.md |

## Findings

| ID | Finding | Evidence | Confidence | Severity | Required action |
|---|---|---|---|---|---|
| P0-01 | Production was **not independently inspected**; every production claim is from documents up to 18 days old | SSH denied ×2 | High | **Blocker** | Run scripts 03 and 04 on the VPS (or approve SSH) and send output for review |
| P0-02 | On 10 Nov the live app DB was **`hrms_demo`** (117 MB; 17 test companies, 12.8k punches, 40.6k audit rows, alembic `20261108090000`). `hrms_prod` existed but was empty and one migration behind. The plan then was a clean `hrms_prod` cutover | `backups/HRMS_SELF_HOSTED_DATABASE_PLAN_2026-11-10.md` lines 20-22, 88-92 (git-ignored local note) | Medium for 10 Nov; **Low for today** | High (stale) | `04` section A2 prints the DB name the app actually uses today |
| P0-03 | **Two prior plans overlap my plan**: the 10 Nov self-hosted DB plan (dedicated `hrms_dba` / `hrms_migrator` roles, clean `hrms_prod`, checksums, tuning, pgBackRest) and `docs/deployment/HRMS_BACKUP_AND_DISASTER_RECOVERY.md` (pgBackRest PITR, game days, "do not claim recoverability until the pre-launch game day"). I only skimmed them via grep, and my first audit did not reconcile with them | files above | High | **High** | You choose which plan is authoritative; I then reconcile (role model, PITR vs dump-only, cutover) before any implementation |
| P0-04 | Whether a cutover from `hrms_demo` to `hrms_prod` has happened is unknown. If it has, any "restore test" evidence from 10 Nov concerns the old DB | P0-02 | Low | High | `04` sections A, A2, C |
| P0-05 | Retention in code is shorter than the proposed policy (details in PRODUCTION_BACKUP_COVERAGE.md) | `infra/backup/hrms_backup.sh` lines 31-38, 226-231 | **High** | Medium | Decide policy (D-list in FINAL_IMPLEMENTATION_READINESS.md) |
| P0-06 | CompreFace is **opt-in** (`--profile compreface`) and keeps embeddings only (`SAVE_IMAGES_TO_DB=false`). Its DB (`compreface_data`) is not in `BACKUP_DATABASES` and not mentioned by any backup doc. If the profile runs in production, losing it means every enrolled employee must re-enrol (no photos retained to rebuild from, unless HRMS stores them elsewhere, which I did not verify). Face data is biometric, so backups must stay encrypted | `docker-compose.vps.yml` compreface-* services; `docs/operations/COMPREFACE_FACE_PROVIDER_SETUP.md` line 22 | High (design) / **None** (is it running?) | Medium (conditional) | `04` section F: running? row counts? If yes, add a `pg_dump` of `frs` to the encrypted archive. Small and cheap. Needs your OK because it changes the backup script |
| P0-07 | The daily restore test restores with `--no-owner` into a container where `hrms`/`hrms_app` are `nologin` stub roles. It proves the data and schema load and counts match, but **not** that grants, the append-only REVOKEs, RLS behaviour, or the extensions work for the real app role | `hrms_backup.sh` restore block | High | Medium | Add a post-restore check as `hrms_app` (RLS enforced, append-only tables reject UPDATE/DELETE). Proposed in plan |
| P0-08 | Daily/weekly/monthly remote uploads are not size-verified; only the hourly copy is (`rclone lsf` size check) | `hrms_backup.sh` offsite block | High | Low | Verify each tier's upload |
| P0-09 | If a previous run holds the lock, the next run prints to stderr and exits **0** with no log line | `flock -n 9 \|\| { echo …; exit 0; }` | High | Low | Log it; rely on the monitor's backup-age alert (verify it fires) |
| P0-10 | Single age recipient: one private key opens every backup, and `PII_MASTER_KEY` is inside the daily archive | env example (`AGE_RECIPIENTS_FILE`), `hrms_backup.sh` ENV_FILES copy | High | **High** | See ENCRYPTION_KEY_RECOVERY_VERIFICATION.md |

## What I need from you to close Phase 0
1. Run on the VPS: `03-vps-readonly-check.sh` then `04-phase0-vps-checks.sh`. Review the output (no secrets are printed; the PII fingerprint is a 16-hex hash) and give me the files, or approve a read-only SSH session.
2. On your laptop: `05-key-recovery-check-laptop.sh <downloaded daily archive>`.
3. Say which plan (10 Nov plan, `HRMS_BACKUP_AND_DISASTER_RECOVERY.md`, or mine) is the baseline.
4. Approve (or not) one scratch restore drill. Proposed: **on your laptop, not the VPS**: download the newest daily archive from Drive, decrypt locally, restore into a disposable `postgres:16-alpine` container with `--network none`, run the checks in P0-07. This needs no approval on the production VPS because nothing touches it.
