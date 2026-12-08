# Laptop Backup Restore Report (Phase 1, Tasks 2 and 3)

Date 2026-11-28. Statuses: PASS / FAIL / PARTIAL / NOT TESTED.

## Headline
**The real encrypted Drive backup was NOT restored.** This laptop has no rclone config (`~/.config/rclone/rclone.conf` missing; `rclone listremotes` empty), and no `.tar.age` archive exists anywhere under `/home/varun` or the work drives. Connecting rclone to your Google account needs your interactive OAuth sign-in, so I stopped rather than improvise. Everything below that passed is a **rehearsal of the restore procedure and checks** on older, unencrypted VPS-origin and dev dumps. A rehearsal proves the harness and the schema's behaviour, **not** that today's offsite backups are recoverable.

## Task 2: environment
| Check | Result | Detail |
|---|---|---|
| Disk space | **PASS with caveat** | `/` is **98% used, 13 GB free**, and Docker's root (`/var/lib/docker`) is on it. Mitigation: PGDATA was a **1 GB tmpfs** inside the container (RAM, no disk), the bind-mounted dump read-only, and any archive would be stored on `/media/varun/varun29` (185 GB free). Plaintext extraction would go to `/dev/shm` (7.8 GB) |
| Temp storage location | PASS | Archive: `/media/varun/varun29/...` (new 0700 dir); decrypted data: `/dev/shm`; scratch files: session scratchpad |
| Docker | PASS | Running, `postgres:16-alpine` image already local (16.14; VPS was 16.15, same major) |
| Existing PG containers/volumes inspected | PASS | Running: `hrms-postgres`(:5433, dev), `hrms-redis`, `hrms-minio`. ~40 stopped QA containers; 72 volumes. None touched |
| Isolation | **PASS** | Disposable container `hrms-p1-restore-drill`: `--network none` (verified `network=none ports={}`), no published ports, **no volumes** except one read-only bind of a single dump file, tmpfs PGDATA, 768 MB memory cap, unique name, throw-away password. Removed afterwards (0 left). Dev DB `hrms_dev` was only read once by `pg_dump` earlier in the audit |
| Existing dev DBs affected | PASS | Not connected to, not modified |

## Task 3: restore of the real backup
| Test | Status | Detail |
|---|---|---|
| Download latest successful backup from Drive | **NOT TESTED** | No rclone remote on this laptop; needs your OAuth/Drive access (or you download from drive.google.com) |
| Backup timestamp | NOT TESTED | |
| Checksum (`.sha256`) of the Drive archive | NOT TESTED | |
| age decryption / encryption integrity | NOT TESTED | Needs archive + your private key. My attempt to touch the key and env files was blocked earlier, and I did not retry |
| Archive (tar) integrity | NOT TESTED | |
| `PII_MASTER_KEY` fingerprint vs DB | NOT TESTED | Use `05-key-recovery-check-laptop.sh` |

## Rehearsal results (NOT evidence about current backups)
Source 1: `backups/hostinger-vps-20261104/hrms_prod.dump`, a manual custom-format dump taken on the VPS on **4 Nov 04:42 UTC** (PG 16.15, 1,366 TOC entries, 624 KB, **empty tenant tables**). Source 2: a fresh `pg_dump -Fc` of local `hrms_dev` (6.3 MB, **18 companies, real-looking test rows**).

| Test | Status | Evidence |
|---|---|---|
| Source file checksum | PASS (source 1) | `sha256sum -c SHA256SUMS`: `hrms_prod.dump: OK` |
| Archive readable (`pg_restore -l`) | PASS | |
| Restore with `--exit-on-error` | **PASS** | source 1 restored with exit 0; source 2 exit 0 |
| Alembic state | PASS | source 1 = `20261105090000` (matches A's "one behind" note); source 2 = `20261125090000` (repo head) |
| Tables | PASS | 123 (source 1) |
| Row counts | **PARTIAL** | Source 1 has 0 companies/users/employments (empty prod DB on 4 Nov); source 2 rows present (18 companies, 6,964 punches, 19,464 audit rows) but is dev data. Counts were not compared against a manifest because neither source has one |
| Extensions | PASS | `btree_gist, pgcrypto, plpgsql` |
| Roles | **PARTIAL** | Stub roles `hrms` (superuser) and `hrms_app` (nologin) were created by hand, as the daily test does. `globals.sql` restore was **not** tested |
| Permissions / grants | PASS (source 1) | `hrms_app` has DML on tenant tables (`punch` INSERT/SELECT = true), **no CREATE on schema public**, not superuser, not BYPASSRLS |
| RLS policies | **PARTIAL** | Source 1: 103 tables with RLS enabled, 104 forced, 103 policies. The one forced-but-not-enabled table is `company` (global; FORCE has no effect). Seven tenant-ish tables carrying `company_id` have **no RLS** by design (A §2.2): `account_invite, email_log, email_outbox, onboarding_token, refresh_token, platform_audit_log, session` |
| Append-only restrictions, **VPS prod dump** | **PASS** | `audit_log` ACL for `hrms_app` = `ar` (INSERT+SELECT only). UPDATE/DELETE/TRUNCATE = false on all six append-only tables |
| Append-only restrictions, **dev dump** | **FAIL** | `audit_log` and `leave_ledger` ACL for `hrms_app` = `arwd`: UPDATE and DELETE are granted in the dev database, and a `DELETE FROM audit_log` as `hrms_app` was accepted (0 rows only because no tenant context was set). Triggers exist only for `email_log` and `platform_audit_log` (the `email_log` UPDATE was correctly blocked). Same class of drift A found on `hrms_demo`. Cause unconfirmed (5 migrations mention `REVOKE UPDATE/DELETE`; the dev ACL still has them) |
| Runtime app role + RLS | **PASS** | As `hrms_app` (via `SET ROLE`), with `app.company_id` set to each of the top 3 companies in `audit_log`: visible rows exactly equal that company's rows (18,498 / 227 / 227) and `count(distinct company_id)=1`. With **no** company set: 0 rows. Unknown company: 0 rows. (`punch` has only one populated company, so audit_log was used for the cross-tenant proof) |
| PII decryption | **NOT TESTED** | Needs `PII_MASTER_KEY`, which I deliberately did not touch. Source 1 has 1 `encryption_keys` row; source 2 has 0 |
| Container had no network | PASS | verified from `docker inspect` |
| Production not contacted | PASS | |

## Recovery time (actual, rehearsal only)
| Step | Time |
|---|---|
| Container boot + initdb | 1.2 s |
| Restore 624 KB prod-schema dump | 0.7 s (1.9 s end to end) |
| Restore 6.3 MB dev dump | 2.3 s |
| **Real RTO (Drive download + decrypt + restore + validate)** | **NOT MEASURED** |

These times say nothing about a production-sized restore, Drive download speed (the notes say Drive uploads take ~3 min) or human steps.

## Failures and surprises encountered
1. No rclone remote or archive on the laptop, so the real restore could not start (blocking).
2. SSH to the VPS was declined twice earlier in the engagement; key/env probing was blocked. No workaround attempted.
3. My first per-company isolation loop chose companies with zero punches and proved nothing. I caught it and reran on `audit_log` (PASS above).
4. `hrms_app` has UPDATE/DELETE on `audit_log` in the dev DB (FAIL above).
5. Laptop root disk is 98% full, 13 GB free.

## Cleanup
Containers `hrms-p1-restore-drill` and `...-drill2` removed. Nothing written to `/dev/shm`. `dev.dump` (dev data, 6.3 MB) remains in the session scratchpad only. No existing backup file was modified. Nothing committed.

## To finish Task 3
Download the newest `hrms_*_daily.tar.age` and `.sha256` from Drive (browser or `rclone config` with your own sign-in) into `/media/varun/varun29/tmp/hrms-restore-drill/`, tell me, and I will run: sha256 → `age -d` (listing only, then extraction to `/dev/shm`) → restore in the same isolated container → every check above plus manifest count comparison and `globals.sql`. For PII decryption I need you to approve use of the production `PII_MASTER_KEY` from a source you choose; I will use it only inside the no-network container and never print it.
