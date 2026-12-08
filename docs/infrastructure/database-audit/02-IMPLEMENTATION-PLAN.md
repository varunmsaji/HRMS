# PostgreSQL Implementation Plan (PROPOSAL, nothing here has been executed)

Companion to [01-AUDIT-REPORT.md](01-AUDIT-REPORT.md). Read that first: it records what exists, and what could not be verified (the production VPS). Several numbers below are formulas because VPS RAM, disk and DB size are unknown. **Phase 0 must run first.**

Guiding rules: protect production data above all; no step without a fresh, restore-tested backup first; one change at a time; every task has a rollback.

## Decisions needing your approval

| # | Decision | Recommendation |
|---|---|---|
| D-1 | Run `03-vps-readonly-check.sh` (or grant read-only SSH) so Phase 0 can be completed | Yes, before anything else |
| D-2 | Keep the existing hourly encrypted backup + Google Drive offsite, or reduce to your stated "daily, local only" | **Keep and harden.** It already satisfies your daily-local requirement and the offsite requirement. Dropping offsite removes protection for the VPS-loss case |
| D-3 | Run the DB in its own Compose project (Option A) | Yes |
| D-4 | Data location: `/opt/hrms/database/data` (bind mount) vs. keep a named volume | Bind mount on the VPS's largest filesystem, if Phase 0 shows one |
| D-5 | Postgres image: stay on `postgres:16-alpine` (pinned minor), or Debian `postgres:16` (or a pgvector build if pgvector is planned) | Pin `16.x-alpine` now; revisit only if pgvector is actually needed (it is not used today) |
| D-6 | Add PgBouncer | **Not yet.** See §Connection budget |
| D-7 | Enable WAL archiving / PITR | Phase 6 / later, if RPO of ≤1 h is too coarse for payroll periods |
| D-8 | Maintenance window for the P1-3 cut-over (a few minutes of downtime) | Needed |
| D-9 | Back up CompreFace's DB? | Decide after confirming embeddings are re-creatable |

## A. Target architecture

```mermaid
flowchart LR
  U[Browser / Mobile] -->|HTTPS| N[Host nginx<br/>TLS, Let's Encrypt]
  N -->|127.0.0.1:3001| W[web]
  N -->|127.0.0.1:8001| A[api]
  subgraph APP[Compose project: hrms-prod - app lifecycle]
    W; A; K[worker Celery]; B[beat]; R[(redis AOF)]; M[(minio)]
  end
  subgraph DB[Compose project: hrms-db - database lifecycle]
    P[(postgres 16<br/>no host port)]
  end
  A -- hrms_app --> P
  K -- hrms_app --> P
  B -- hrms_app --> P
  MIG[migrate job, hrms owner<br/>manual only] -- hrms --> P
  A & K & B --> R
  A & K --> M
  subgraph NET[external docker network: hrms-data]
    P; A; K; B; MIG
  end
  BK[backup timer<br/>systemd, root] -- pg_dump via docker exec --> P
  BK --> L[/opt/hrms/backups/postgresql<br/>daily weekly monthly/]
  BK -. later .-> OFF[(offsite: Drive today,<br/>B2/S3 optional)]
  MON[hrms_monitor + Prometheus] -- scrape --> PE[postgres_exporter] --> P
  MON --> L
```

- **Frontend → nginx → API** is unchanged. Only the API, worker, beat and migration job reach Postgres, over an `external: true` Docker network (`hrms-data`) shared by the two Compose projects. Nothing else is attached to it, and nginx/web are not on it.
- **Backups** read via `docker exec` inside the DB container, so Postgres needs no listening port outside Docker.
- **Roles:** `hrms_app` (runtime, RLS-enforced), `hrms` (owner, migrations, used by backup and admin only), and new `hrms_monitor` (member of `pg_monitor`, read-only stats). Superuser is never in the app's `DATABASE_URL`.

### Network and firewall (exact recommendations, not executed)

1. **No `ports:` for Postgres.** Admin access is `docker exec -it hrms-db-postgres-1 psql …` over SSH, or `ssh -L 15432:<container-ip>:5432` for tools. Do not publish 5432.
2. Host UFW: default deny incoming; allow `22/tcp` (ideally from your IP only), `80/tcp`, `443/tcp`. Postgres, Redis and MinIO ports must not appear. Docker bypasses UFW for published ports, so the real control is "no `ports:`", and `DOCKER-USER` rules are only a backstop:
   ```
   ufw default deny incoming
   ufw allow 22/tcp      # or: ufw allow from <your-ip> to any port 22 proto tcp
   ufw allow 80/tcp
   ufw allow 443/tcp
   ```
3. `pg_hba.conf` (custom file mounted read-only): drop `trust` for 127.0.0.1/::1 inside the container (the image default) and require scram everywhere:
   ```
   local   all  all                    scram-sha-256   # or peer for the postgres OS user
   host    all  hrms_app   <hrms-data subnet>  scram-sha-256
   host    all  hrms       <hrms-data subnet>  scram-sha-256
   host    all  hrms_monitor <hrms-data subnet> scram-sha-256
   host    all  all        0.0.0.0/0           reject
   ```
   Note that the Compose helper `healthcheck` (`pg_isready`) and the backup script use the local socket. Test each change in a throw-away container first.
4. TLS: not required while traffic stays on a private bridge on one host. Required (`ssl=on`, `hostssl`, `sslmode=verify-full`) the moment Postgres moves to another host (Option C).
5. Secrets: root-owned `0600` env files (`/etc/hrms/db.env`, `/etc/hrms/app.env`); never in compose YAML or `docker inspect`-visible command lines where avoidable. Set `log_connections=on` but never log DSNs; `hide_parameters=True` is already set in the engine.

### Storage layout (adjust to the real filesystem found in Phase 0)

```
/opt/hrms/
  database/
    compose/            root:root 0755   docker-compose.yml, pg_hba.conf, postgresql.conf   (git-tracked copy in repo infra/database/)
    data/               999:999   0700   PGDATA (bind mount)  - UID of the postgres user in the image; verify
    env/                root:root 0700   db.env (0600)
  backups/postgresql/
    daily/ weekly/ monthly/   root:root 0700   *.dump + .sha256 + .json
    metadata/                 root:root 0700   run records
    logs/                     root:root 0750   backup.log, restore-test.log
    .tmp/                     root:root 0700   in-progress files, cleaned each run
  logs/database/        root:root 0750   postgres logs (rotated by logrotate/Docker)
```

Separate partition/volume only if Phase 0 shows data and backups on one small filesystem: then give `/opt/hrms/backups` its own volume (Hostinger snapshot/volume), so a runaway backup cannot fill the DB's disk. Otherwise enforce a quota check in the backup script (refuse to run below N GB free) rather than repartitioning. Existing convention is `/var/backups/hrms`; **keep the existing path** and use these subdirectories under it unless you prefer `/opt/hrms/backups`. Moving paths means changing `hrms-backup.env`.

### Connection budget and tuning

Connection demand = Σ over processes of (`pool_size` 5 + `max_overflow` 10 = 15 max). Count processes: uvicorn workers (check `apps/api/Dockerfile` / command; Phase 0) + Celery `--concurrency` (2) + beat (1) + migrate (1, only during deploys) + backup/admin/exporter (~5). Example: 4 API workers + 2 + 1 = 7 processes ≈ 105 worst-case, but typical use is ≪ that. **Recommended `max_connections = 100`** (keep default) *only if* the worst-case ≤ ~80 after reserving `superuser_reserved_connections=3`. If more API workers are added, reduce `pool_size` rather than raising `max_connections`. PgBouncer is unnecessary below roughly 200 simultaneous clients; adding it also conflicts with the app's per-transaction `set_config(..., true)` RLS pattern unless run in transaction mode, which needs testing. Defer (D-6).

Memory tuning (formulas; fill in after Phase 0, assuming the DB shares the host with the app, MinIO and possibly CompreFace, ~2–3 GB):

| Setting | Rule | Example, 8 GB host | Reason |
|---|---|---|---|
| `shared_buffers` | 15–25 % of RAM the DB may use | 1 GB | Default 128 MB is far below this, but DB is small; set modestly |
| `effective_cache_size` | ~50 % of RAM | 3 GB | Planner hint only, allocates nothing |
| `work_mem` | (RAM budget ≈ 25 %) ÷ (max_connections × ~2 nodes) | 8–16 MB | Per sort/hash node *per connection*; do not go high with 100 connections |
| `maintenance_work_mem` | 128–256 MB | 256 MB | Faster vacuum/index builds/restore |
| `wal_buffers` | -1 (auto) | auto | Default scales with shared_buffers |
| `checkpoint_timeout` | 15 min | 15 min | Fewer, smoother checkpoints; crash recovery a bit longer |
| `max_wal_size` / `min_wal_size` | 4 GB / 512 MB | — | Avoid forced checkpoints on bulk import/migration |
| `idle_in_transaction_session_timeout` | 60 s, **on role `hrms_app` only** | `ALTER ROLE hrms_app SET …` | A leaked transaction otherwise holds locks and blocks vacuum |
| `statement_timeout` | 60 s on `hrms_app` only; none for `hrms` | — | Migrations, dumps and reports by the owner must not be cut off. The attendance code already applies its own 30 s |
| `lock_timeout` | 5–10 s for migrations (`SET lock_timeout` in migration session) | — | Fail fast instead of queueing behind an app lock |
| Autovacuum | Defaults, plus lower `autovacuum_vacuum_scale_factor` (0.05) on `audit_log`/`punch`/`attendance_day` if bloat appears | — | Tune from `pg_stat_user_tables`, not blind |
| `log_min_duration_statement` | 500 ms | — | Slow-query visibility |

Don't apply these generically: revisit with the real RAM and a week of `pg_stat_statements` data (enable that extension in a controlled restart).

## B. Backup design

**Method.** Daily (and hourly, as today) logical backups with `pg_dump -Fc` per database, plus `pg_dumpall --globals-only`. Reasons: it is consistent (single MVCC snapshot) with no downtime; the custom format is compressed, lists its contents (`pg_restore --list`), and allows selective and parallel (`-j`) restore into a *new* database, which is exactly what failed-migration and accidental-delete scenarios need; it is version-tolerant for upgrades. Physical backups (`pg_basebackup`) + WAL archiving give PITR (RPO of seconds) but require `archive_mode`, a WAL archive that must also be backed up, same-major-version restore, and more moving parts. At the current size, logical backups restore in seconds to minutes.

| Approach | Max data loss (RPO) | Restore effort | Verdict |
|---|---|---|---|
| Daily dump only | up to 24 h | Low | Too coarse for payroll/attendance |
| **Hourly dump (existing)** + daily restore test | **≤1 h** | Low | **Recommended starting point** |
| Dump + WAL archive / PITR | seconds–minutes | High | Adopt later if ≤1 h RPO is unacceptable (D-7) |

**RPO/RTO proposal:** RPO 1 h, RTO 1–2 h for DB-only failure; ≤4 h for full VPS loss (requires a new VPS, restoring the private age key, `PII_MASTER_KEY` and env files). Measure RTO in the drill; do not assume it.

**What the existing script already does:** globals + per-DB custom dump, `pg_restore --list`, manifest (sha256, bytes, alembic head, row counts), `.partial`-style work dir, flock, daily throw-away restore with row-count comparison, encrypt with age, rclone, `OnFailure` alert, dead-man ping.

**Gaps to close (Phase 2):**
1. Write final files via `*.partial` → fsync → `mv` (the encrypted archive currently depends on `tar | age` completing; confirm no partial file can be mistaken for success).
2. Refuse to run if free space < N GB (and log it).
3. Retention cleanup: restrict `find` to the backup root with `-maxdepth`/name patterns, never delete the newest *verified* backup, only delete after the latest daily's restore test passed, log every deletion.
4. Raise local retention to 14 daily / 8 weekly / 12 monthly (sized in the report: ~0.4 GB today, ≤ ~8.5 GB at 10× growth). Hourly stays 48 h.
5. Keep the sha256 and manifest beside every archive and verify the checksum before any delete or restore.
6. Extend `BACKUP_DATABASES` to every live DB (C-1), decide on CompreFace (D-9).
7. Backup-age alert: `hrms_monitor.sh` checks log age; add Prometheus alert on `time() - last_success > 2h`.
8. Permissions: backup root `0700`, files `0600`, as today (`umask 077`).
9. Scheduler: **systemd timer** (already used). Better than cron here: `Persistent=true` catches missed runs after reboot, `OnFailure=` for alerts, journald logs, `TimeoutStartSec`, resource control. Time zone: the unit uses `UTC`, so there is no DST ambiguity; IST has no DST either, and the 05:30 IST "daily" run is just 00:00 UTC.
10. Offsite is already built in (Drive via rclone). Future destinations are added in `RCLONE_REMOTE`, so no redesign is needed. Local backups on the same disk are **not** protection against disk or VPS loss; Drive is. Consider a second, immutable destination (Backblaze B2 with object lock) as noted in `BACKUPS_GOOGLE_DRIVE.md`.

**Verification levels** (a checked file is not a proven restore):
1. File exists, size within ±50 % of the previous run, sha256 recorded.
2. `pg_restore --list` succeeds (archive structurally readable).
3. Manifest alembic head and counts match.
4. **Restore into a scratch DB and compare counts**: the daily job does this. It proves restorability of that backup *at that moment*.
5. Weekly full-fidelity drill from the *offsite, decrypted* copy on a different machine (proves the key and the offsite path).

## C. Disaster recovery runbooks (outline; commands to be rehearsed in Phase 3)

Always: **restore into a new database name first** (`hrms_restore_YYYYMMDD`), validate, then switch. Never restore over production first. Take a fresh dump of the current state before any recovery step if the DB is still readable.

Common restore sequence (inside the DB container; names to be confirmed in Phase 0):
```bash
# 0. fetch + verify
sha256sum -c <archive>.sha256 ; age -d -i <offline-key> <archive> | tar -C /restore -xf -
# 1. roles/globals (only on an empty server): psql -U hrms -d postgres -f globals.sql
# 2. new DB
createdb -U hrms hrms_restore_<date>
pg_restore -U hrms -d hrms_restore_<date> --no-owner --exit-on-error -j2 <db>.dump
# 3. grants (a restore re-opens append-only tables unless re-applied)
002_app_role.sh  ;  re-run the append-only REVOKEs documented in BACKUPS_GOOGLE_DRIVE.md
# 4. validate: row counts vs manifest.txt; alembic_version = manifest head; app smoke test
# 5. switch: point DATABASE_URL/MIGRATIONS_DATABASE_URL at it (or ALTER DATABASE … RENAME in a window)
# 6. alembic upgrade head only if the dump predates shipped migrations
```

| Scenario | Sequence |
|---|---|
| 1 Accidental deletion | Restore latest pre-incident dump to a scratch DB; export only the affected rows with `pg_dump -t`/`COPY`; reinsert in a transaction. Don't replace the live DB |
| 2 Failed migration | Stop api/worker/beat; if the migration is transactional and failed, nothing to restore (Postgres DDL is transactional). If partially applied/data-mutating: restore the **pre-migration backup** to a new DB, switch, deploy previous code |
| 3 Corruption | `pg_dump` what you can, restore last good backup to new DB, compare; check hardware/ECC/filesystem; consider enabling data checksums on the rebuilt cluster |
| 4 Container failure | `restart: unless-stopped` recovers it; if the image is broken, recreate the container against the **same data dir**. Data is untouched |
| 5 VPS reboot | Docker autostart + `depends_on` health; verify `/health/ready` and the next backup run |
| 6 Disk failure / 7 Replace VPS | Provision VPS; install Docker; restore env files and the age key from your offline store; start the DB project with an empty data dir; restore globals then DBs from the newest **offsite** backup; start the app; run smoke tests. Confirm `PII_MASTER_KEY` first (without it PII cannot be decrypted; see `docs/deployment/DISASTER_RECOVERY.md`) |
| 8 DB upgrade failure | Upgrades are done as dump→new-version container→restore→verify→cut over; the old container and its data directory stay untouched until sign-off, so rollback is "point back to the old project" |
| 9 App deploy failure | Roll the app back (image tag). The schema stays at the new head unless the migration was destructive. See migration policy |

## D. Migrations and lifecycle separation

State: 149 revisions, single head `20261125090000` locally, `migrate` is manual (profile `tools`), 115 revisions contain drop operations, downgrade functions exist everywhere. **Policy:**

1. Deploy order: **backup → `alembic check`/`heads` (must be one head) → `migrate` with `lock_timeout` → verify → start new app**.
2. Pre-migration backup is mandatory and fresh (≤ minutes), verified with `pg_restore --list`, tagged with the target revision.
3. **Expand/contract:** one release adds nullable/new objects and keeps old code working; a later release removes the old ones. This makes app rollback safe without a DB rollback.
4. Prefer **forward-fix** over `alembic downgrade`: downgrades of drop-column migrations destroy data. App rollback ≠ DB rollback: the new schema must stay compatible with the previous code for at least one release.
5. Post-migration: `alembic current` = head, smoke tests, row-count spot checks, `ANALYZE`.
6. CI keeps testing upgrade on a scratch DB (`.github/workflows/ci.yml` already runs `alembic upgrade head`). Add a "restore latest prod dump to scratch → upgrade head" job in the staging path before releasing destructive migrations.

**Compose structure:** a new `infra/database/docker-compose.yml` (project `hrms-db`) with only `postgres` (+ later `postgres_exporter`, optional `pgbouncer`), the `hrms-data` network created once (`docker network create hrms-data`), and the data in the bind mount. The app file then declares `networks: data: {external: true, name: hrms-data}` and drops its own `postgres` service and `postgres_data` volume. `DATABASE_URL` host becomes the DB project's service name or a network alias (`postgres`), so the application URLs need no change. Result: `docker compose -f docker-compose.vps.yml up -d` / `down` (even with `-v`) cannot touch Postgres; a DB upgrade never rebuilds the app.

## E. Monitoring and maintenance

Add `postgres_exporter` (role `hrms_monitor`, `pg_monitor`) to the DB project and a Prometheus job. Metrics/alerts: `pg_up`, connections vs `max_connections` (>80 %), longest transaction age (>5 min), idle-in-transaction count, locks/deadlocks, DB and per-table size growth, cache hit ratio, checkpoints, autovacuum lag/dead tuples, WAL size, disk free (node-exporter, existing; alert at 80/90 %), backup last-success age (>2 h hourly / >26 h daily), restore-test status (>26 h), offsite upload age. Replication: n/a today.

| Task | Cadence | Automate? |
|---|---|---|
| Backups, retention cleanup, restore test | hourly/daily | Yes (existing) |
| Vacuum/analyze | continuous | autovacuum, plus `ANALYZE` after migrations |
| Log rotation | continuous | Docker json-file (exists) + logrotate for PG logs |
| Disk and backup-age alerts | continuous | Yes |
| Role/permission review | quarterly | Manual (script prints grants) |
| Minor PG upgrade / security patches | monthly | **Manual approval**: pin tag, restore-test, then roll |
| Major PG upgrade | yearly | **Manual, in a maintenance window**, dump-restore path |
| Offsite restore drill | monthly | Semi-auto script, human reviews |
| Credential rotation | on staff change/annually | Manual |

## F. Phased plan

Each task lists: change · files · expected outcome · risk · dependencies · verification · rollback. **Low risk** items first; **HIGH** items need your explicit go-ahead and a fresh verified backup.

### Phase 0: Current-state verification (read-only)
| Task | Detail |
|---|---|
| P0-1 | Run `03-vps-readonly-check.sh` on the VPS (D-1). Output → `docs/infrastructure/database-audit/vps-inventory-<date>.txt` after reviewing for secrets. Risk: none. Rollback: n/a |
| P0-2 | Confirm findings C-1, F-04, uvicorn worker count, filesystem/free space, actual DB names and sizes. Updates §6 and "Connection budget" |
| P0-3 | Confirm the offline age private key exists in two places and can decrypt a real backup on a non-VPS machine (read-only; no restore into prod) |

### Phase 1: Independent database architecture
| Task | Risk | Detail |
|---|---|---|
| P1-1 Pin image to `postgres:16.x-alpine` in both compose files | Low | `docker-compose*.yml`. Deploy only with a normal restart window. Rollback: previous tag |
| P1-2 Create `hrms_monitor` role; `ALTER ROLE hrms_app SET statement_timeout / idle_in_transaction_session_timeout` | Low | SQL file in `infra/database/sql/`. Verify with `SHOW` as `hrms_app`. Rollback: `ALTER ROLE … RESET` |
| P1-3 **HIGH** Move Postgres to project `hrms-db` + bind-mounted data + custom `pg_hba.conf`/`postgresql.conf` | **High** | Method: take verified dump; stop app; `pg_dump`→**new** cluster initialised with `--data-checksums`; validate counts; switch network; start app. **Old volume is kept untouched** for ≥ 14 days. ~5–15 min downtime. Rollback: stop new DB project, restart old compose project (still has its volume) |
| P1-4 Remove password literals/defaults from scripts; fail closed without `DATABASE_URL` outside dev | Low | `apps/api/scripts/*.py`, `settings.py`, `ci.yml` (dev-only creds can stay) |
| P1-5 Dev compose: bind `127.0.0.1:5433` (F-05); optional cleanup of 23 stale test DBs / QA containers (needs your OK) | Low | `docker-compose.yml` |

### Phase 2: Automated backups (harden existing)
Tasks: extend `BACKUP_DATABASES` (C-1); implement gaps B1–B8 in `infra/backup/hrms_backup.sh`; add free-space guard; new local retention; Prometheus alert; remove/disable legacy `pg_backup.sh` schedules if present. Verification: run on a **non-prod** clone first with `FORCE_DAILY=1`; compare manifest; then one manual run on prod (read-only to the app). Rollback: `git revert` the script; the timer keeps working with the previous version. Risk: low-medium (script bugs can cause missing backups, so run old and new side by side for 48 h).

### Phase 3: Disaster recovery
P3-1 write `RESTORE.md` and `restore_to_scratch.sh` (restore any archive into a scratch DB and validate); P3-2 first full drill on a scratch VPS/container, record actual RTO; P3-3 offsite-decrypt drill including `PII_MASTER_KEY` and env files; P3-4 schedule the monthly drill reminder. Risk: low (scratch only).

### Phase 4: Performance and monitoring
P4-1 apply tuning from §A in a `postgresql.conf` file (needs restart: do it inside P1-3's window if possible); P4-2 enable `pg_stat_statements`; P4-3 `postgres_exporter` + Prometheus rules + Grafana panel; P4-4 reassess PgBouncer after one month of connection metrics. Rollback: revert conf file and restart.

### Phase 5: Production verification
Failure-injection on a scratch copy only: kill DB container (auto-recovery), fill backup disk (guard triggers), corrupt an archive (verification fails and alerts), run a destructive migration against a restored copy (forward-fix path). Then: app connectivity as `hrms_app` with no superuser, `/health/ready`, RLS tests (`tests/security/test_rls_runtime_role.py`), full backup/restore evidence recorded in `docs/`.

## G. Resource estimate
CPU/RAM: backups run with `Nice=10` and take seconds at present sizes. Restore-test container is capped at 768 MB. Extra RAM for the DB tuning above is *allocation of existing RAM*, not new cost. Exporter ~30 MB. Disk: see report §6. Money: £0 for Option A; Option C only if Phase 0/4 shows resource exhaustion. Engineering: P0 ≈ 1 h; P1 ≈ 1–2 days (mostly P1-3 rehearsal); P2 ≈ 1 day; P3 ≈ 1 day; P4 ≈ 1 day; P5 ≈ 0.5 day.

## H. Critical blockers
1. No production access in this audit, so Phase 0 is required before approving anything beyond P1-5 and P3-1.
2. Without proof that the offline age key works, offsite backups are unproven (F-03).
