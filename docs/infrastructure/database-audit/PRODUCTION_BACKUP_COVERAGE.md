# Production Backup Coverage (objectives 3, 4, 5, 6, 10)

Evidence legend: **[repo]** read from a tracked file · **[note]** self-reported local note (`backups/GOOGLE_DRIVE_BACKUP_DETAILS_2026-11-10.md`, git-ignored) · **[unknown]** needs the VPS.

## 1. Databases covered (objective 3)
| Item | Value | Evidence | Confidence |
|---|---|---|---|
| `BACKUP_DATABASES` in the repo example | `"hrms_demo hrms_prod"` | [repo] `infra/backup/systemd/hrms-backup.env.example` | High (example only) |
| Deployed `/etc/hrms-backup/hrms-backup.env` | **unknown** | [note] says it is "already done" and the hourly job dumps `hrms_demo` and `hrms_prod` | Medium, 10 Nov |
| Live databases today | **unknown** | `04` section A | None |
| Safeguard that the list equals the live DB set | **None**. The script dumps whatever names are listed and never compares with `pg_database` | [repo] | High |

**Gap:** a renamed, added or cut-over database silently drops out of backup. Action: in the script, fail (or alert) if any non-template DB in `pg_database` is missing from `BACKUP_DATABASES`. Severity High until the live list is confirmed. Not changed.

Also not covered by `BACKUP_DATABASES`: CompreFace `frs` (P0-06); Redis (AOF, Celery state, by design not critical); `api_logs`.

## 2. Scheduled backup systems (objective 4)
| System | Evidence | Status |
|---|---|---|
| `hrms-backup.timer` hourly :15 UTC → `hrms_backup.sh` | [repo] units; [note] "enabled" | Probably active, unverified |
| Legacy `pg_backup.sh` / `minio_backup.sh` (cron per `PRODUCTION_DEPLOYMENT.md`, writes to `/opt/hrms/backups`) | [repo]; `BACKUPS_GOOGLE_DRIVE.md` says the new script "replaces" them | **Unknown whether the old cron is removed.** If still present it is a duplicate, and the monitor script defaults to the legacy log path (`BACKUP_ROOT=/opt/hrms/backups` in `hrms_monitor.sh` header), so it may be watching the wrong log |
| `hrms-monitor.timer` (backup-age check, alerts) | [repo] | Unverified; confirm `BACKUP_ROOT` points at `/var/backups/hrms` |
| pgBackRest PITR | Only in `docs/deployment/HRMS_BACKUP_AND_DISASTER_RECOVERY.md` | **Documentation only**; no unit, script or config in the repo. Check it is not installed half-way (`04` section B) |
| Other app on the host ("Hirico") | `hrms-backup.service` comment | Out of scope, but shares disk/CPU |
| Local dev machine | Frappe `bench backup` cron every 6 h (unrelated to HRMS); no scheduled HRMS dev backup | Verified, informational |

Duplicate/legacy detection commands are in `04` section B (cron, timers, unit files, `pgbackrest|restic|borg`, containers).

## 3. Execution history (objective 5)
| Evidence | Source |
|---|---|
| 10 Nov 13:14 UTC daily run SUCCESS, 11 MB, restore test passed (17 companies, 12,783 punches, 40,630 audit rows), decrypted on the laptop | [note], self-reported |
| 10 Nov 13:25 UTC hourly SUCCESS (~3 min) | [note] |
| Anything from 11 Nov to 28 Nov (~430 expected hourly runs, ~18 daily runs) | **[unknown]**. `04` section C counts SUCCESS/FAILED per day and the last restore tests |

I do not assume the system is healthy. A single good day 18 days ago is not a history.

## 4. Integrity and restore evidence (objective 6)
Controls the script performs (verified by reading it, **not** by seeing them run):

| Control | Present? |
|---|---|
| Dump non-empty; `pg_restore --list` readable | Yes |
| Per-DB sha256, bytes, alembic head, row counts in manifest | Yes |
| Archive written as `.partial` then `mv` | Yes (encrypted archive and MinIO) |
| sha256 of final archive + hourly remote size check | Yes (hourly tier only for size) |
| Daily restore into a disposable `--network none` container, counts within 1% (min 5) and alembic head equal | Yes |
| Restore as the real app role; grants/RLS/append-only checks | **No** (P0-07) |
| Extensions present (`pgcrypto`, `btree_gist`) | Not explicitly checked (`--exit-on-error` would catch a missing one at restore) |
| Offsite restore from the **decrypted Drive copy** | Only the 10 Nov manual test [note] |

Proof of recoverability today: **none that I could examine.** Proposed first drill: laptop-local, disposable container, no production contact (see PHASE_0 doc). I have not run it: it needs your private key and the Drive copy.

## 5. Retention: code vs proposed policy (objective 10)
| Tier | Implemented (repo) | Proposed | Gap |
|---|---|---|---|
| Local hourly | 48 h (`-mmin +2880`) | 48 h | none |
| Local daily | 7 days | 14 days | short |
| Local weekly / monthly | **none** | 8 w / 12 m | missing locally |
| Drive hourly / daily | 2 d / 14 d | 2 d / 14 d | none |
| Drive weekly / monthly / yearly | 8 w (56 d) / 12 m (365 d) / 7 y | 8 w / 12 m / n/a | exceeds on yearly |
| Never delete newest backup | Cleanup runs only after the run succeeded (`set -e`), so the newest exists; there is no explicit "keep at least N" guard | explicit guard | Low |
| Scope of deletes | `find` on `$PG_DIR`/`$MINIO_DIR` with `-maxdepth 1` and name patterns; `rclone delete --min-age` per tier folder | same | OK. Confirm `RCLONE_REMOTE` is a dedicated folder, because `rclone delete` removes by age |
| Logs deletions | **No**: local `find -delete` is silent | log each | Low |
| Free-space guard before run | **No** | yes | Medium |

Drive "trash for 30 days" is a safety margin only, and the notes say root on the VPS could delete the Drive copies.

## 6. Severity summary
| Item | Severity |
|---|---|
| DB list not checked against live DBs | High (until confirmed) |
| Legacy cron possibly still active / monitor path | Medium |
| 10 Nov-only evidence of success | High (unknown history) |
| Restore test does not exercise grants/RLS | Medium |
| Local daily 7 d, no weekly/monthly locally | Medium |
| No free-space guard; silent deletes; silent lock skip | Low |
