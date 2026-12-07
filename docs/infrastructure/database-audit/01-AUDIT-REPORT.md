# PostgreSQL Infrastructure Audit Report

Date: 2026-11-28 · Scope: read-only · Companion: [02-IMPLEMENTATION-PLAN.md](02-IMPLEMENTATION-PLAN.md)

## 0. Scope and what could NOT be verified

| Area | Method | Status |
|---|---|---|
| Repository (compose files, Dockerfiles, backup/monitor scripts, systemd units, Alembic, app DB code, CI) | Static read | **Verified** |
| Local development machine (Docker, `hrms-postgres` container, host disk) | Read-only commands and `SELECT`s | **Verified** |
| **Production VPS** (`147.93.103.147`) | SSH read-only inventory | **NOT VERIFIED.** The SSH command was declined, so no connection was made. |
| Production env files and secrets | Not read, by design | Not verified |
| Whether the production timers, backups and restore tests actually run | Needs VPS access | **Not verified** |

Every statement about production below comes from repo files and `docs/`, i.e. what was *intended or documented*, not what is running. [`03-vps-readonly-check.sh`](03-vps-readonly-check.sh) is a read-only script you can run on the VPS yourself. Its output replaces every "unverified" below. Nothing was changed anywhere. The only side effect was a throw-away `pg_dump` of the local dev DB into the session scratchpad. The `git pull` step from AGENTS.md was skipped to honour "no Git changes".

## 1. Headline: this is not a greenfield

Several goals in the brief already have an implementation in the repo:

| Goal | Already in repo | Caveat |
|---|---|---|
| Postgres as its own service, with its own volume | `postgres` service and `postgres_data` volume in `docker-compose.vps.yml` and `docker-compose.prod.yml` | Same Compose project as the app (see F-01) |
| Not publicly exposed | No `ports:` on postgres; `data` network separate from `edge` | Prod/VPS files only |
| Non-superuser app role | `hrms_app` (NOSUPERUSER, NOBYPASSRLS) via `infra/docker/postgres/init/002_app_role.sh`; migrations run as `hrms` | Verified locally |
| Custom-format dumps, globals, `pg_restore --list` check, manifest with checksums and row counts, alembic head | `infra/backup/hrms_backup.sh` | Not verified running on VPS |
| Automated restore test in a throwaway, network-less container | Daily path of the same script | Not verified running on VPS |
| Flock against overlap, `OnFailure` alert unit, Nice/ionice, dead-man ping | `hrms_backup.sh`, `hrms-backup.service` | Not verified |
| Retention tiers | Local 48 h hourly / 7 d daily; remote 2 d / 14 d / 8 w / 12 m / 7 y | See F-04 |
| Monitoring | `infra/monitoring/hrms_monitor.sh`, Prometheus rules, node-exporter | No postgres exporter (F-09) |

**Difference from your requirement:** you asked for local-only daily backups. The existing design is *hourly, age-encrypted, local plus Google Drive*. That is stronger than the brief (it already covers the "local VPS only is not enough" risk in §17 of the brief), but it is more complex, and it depends on rclone/Drive/age being healthy. The plan therefore recommends **keeping and hardening it** rather than rebuilding. Whether to keep Drive is your decision (§ Decisions).

The brief also mentions **pgvector**. The repo has no pgvector usage (extensions in use: `plpgsql`, `btree_gist`, `pgcrypto`; no `vector(` in `src/` or `alembic/`). The `postgres:16-alpine` image does not ship pgvector. If pgvector is planned, the image choice changes (Plan D-5).

## 2. Infrastructure inventory

### 2.1 Production (from repo; unverified live)

| Item | Value | Source |
|---|---|---|
| Host | Hostinger VPS, shared with another app ("Hirico"); host nginx terminates TLS | `docker-compose.vps.yml` header, `hrms-backup.service` |
| CPU / RAM / disk / partitions / filesystem | **Unknown**: needs VPS | — |
| Compose project | `hrms-prod` (`docker-compose.vps.yml`) | file |
| Services | postgres 16-alpine, redis 7-alpine (AOF), minio (pgsty/silo, digest-pinned), api, worker (Celery, concurrency 2), beat (single), web, optional CompreFace stack (own Postgres) | file |
| Published ports | api `127.0.0.1:8001`, web `127.0.0.1:3001`, minio `127.0.0.1:9100`, compreface-fe `127.0.0.1:8091`. **None for postgres/redis.** | file |
| Networks | `data` (db, redis, minio, api, worker, beat), `edge`, `face` | file |
| Volumes | `postgres_data`, `redis_data`, `minio_data`, `api_logs`, `metrics_mp`, `compreface_data` (named Docker volumes under `/var/lib/docker/volumes`) | file |
| Container log bounds | json-file 10 MB × 5 | file |
| Backup | systemd `hrms-backup.timer` hourly at :15 UTC → `hrms_backup.sh` (`/opt/hrms/infra/backup/`), env in `/etc/hrms-backup/hrms-backup.env`, root dir `/var/backups/hrms` | `infra/backup/systemd/` |
| Monitoring | `hrms_monitor.sh` + `hrms-monitor.timer`, `hrms-alert@.service` (email), `docker-compose.monitoring.yml` (Prometheus 3.1, node-exporter 1.8.2) | `infra/monitoring/` |
| Env/secrets | Root `.env` (container creds) and `apps/api/env/.env.production` (app settings); not read | docs |

### 2.2 Local development (verified)

| Item | Value |
|---|---|
| Host | 24 cores, 15.8 GiB RAM (7.1 GiB used) |
| Disk | `/` (nvme0n1p6) 560 G, **98% used, 12 GiB free**; Docker volumes live here. Second disk `/media/varun/varun29` 185 G free |
| Docker | Running; `hrms-postgres` (postgres:16.14-alpine, healthy, restart `unless-stopped`) published **`0.0.0.0:5433`** (all interfaces) |
| Volume | `hrms_postgres_data` (named volume), init scripts bind-mounted from `/media/varun/varun28/...` (note: **varun28**, not varun29: different mount than the working tree) |
| Other | ~40 stopped `qa-*` / `*-migtest` containers from past QA runs; host also runs an unrelated PG 14 cluster (`postgresql@14-main`), Redis, and a Frappe cron backup (not HRMS) |
| Backups | `./backups/` in the repo root: manual `.dump` files and a Google-Drive note. No scheduled local backup for the dev DB |

## 3. PostgreSQL architecture

Local facts are verified. The production column is "as configured in the repo". The prod compose sets no custom Postgres settings, so **every setting is the image default**.

| Property | Local dev (verified) | Production (repo-derived) |
|---|---|---|
| Version / install | 16.14, Docker `postgres:16-alpine` (mutable tag) | `postgres:16-alpine`, same mutable tag |
| Databases | `hrms_dev` (104 MB) plus **23 leftover test databases** (14–134 MB each) | `hrms_prod` per compose, but docs say the app actually runs on **`hrms_demo`** |
| Roles | `hrms`: superuser, BYPASSRLS, CREATEDB/ROLE. `hrms_app`: login, none of those | same two roles |
| Schema | 130 public tables, 110 with RLS enabled; Alembic head `20261125090000`; 149 revision files, one head | same code |
| Extensions | `plpgsql`, `btree_gist`, `pgcrypto`. **No pgvector** | same |
| Largest tables | `audit_log` 52 MB, `attendance_day` 16 MB, `punch` 3.8 MB, `email_log` 2.5 MB | unknown |
| `max_connections` | 100 | 100 (default) |
| `shared_buffers` | 128 MB (default) | default |
| `effective_cache_size` | 4 GB (default) | default |
| `work_mem` / `maintenance_work_mem` | 4 MB / 64 MB (default) | default |
| WAL | `wal_level=replica`, `max_wal_size=1 GB`, `min_wal_size=80 MB`, `archive_mode=off` | same |
| Checkpoint | `checkpoint_timeout=300 s` | default |
| Autovacuum | on (defaults) | default |
| Timeouts | `statement_timeout=0`, `idle_in_transaction_session_timeout=0` | default. Only the attendance code sets a per-transaction timeout (30 s) |
| Data checksums | **off** | off (set at `initdb`; cannot be enabled online) |
| TLS | `ssl=off` | off. Acceptable only while all traffic stays on the private Docker network |
| Auth | scram-sha-256 for network. **`trust`** for local socket and 127.0.0.1 inside the container | image default: same |
| Exposure | **`0.0.0.0:5433` on the dev machine** | no host port |
| Pooling | SQLAlchemy async engine, `pool_pre_ping=True`, otherwise default pool (5 + 10 overflow **per process**); no PgBouncer | same |
| Logging | `log_connections=off`, `log_min_duration_statement=-1` | default |

### 3.1 Is the database coupled to the application deployment?

**Partly.** Postgres has its own named volume, so recreating *containers* does not lose data. But postgres, redis, api, worker, beat and web are in **one Compose project** (`hrms-prod`) and one file:

- `docker compose -f docker-compose.vps.yml up -d` evaluates the Postgres service too. A change to its image tag, env or mounted init directory triggers a recreate of the DB container (data survives, but it means an app deploy restarts the DB, causing a brief outage).
- `docker compose down -v` or `docker volume prune` on that project deletes `postgres_data`. This is the single most destructive foot-gun.
- The Postgres image is an unpinned `16-alpine`. A `pull` during a deploy can move it to a new minor, or a changed Alpine/musl base that alters collation behaviour. Minor bumps are safe. Collation changes are not.
- Postgres, MinIO and CompreFace share the host's Docker disk with image layers and build cache.

## 4. Dependency map: who talks to PostgreSQL

| Component | Connection | Role | Pool | Notes |
|---|---|---|---|---|
| FastAPI (`entrypoints/api.py`) | `DATABASE_URL`, asyncpg via `core/db/session.py` | `hrms_app` | defaults (5+10), `pool_pre_ping` | RLS via `set_config('app.company_id', …, true)` per transaction. Readiness endpoint `/health/ready` checks the DB; the container healthcheck is liveness-only by design |
| Celery worker | same settings | `hrms_app` | same, per process (×concurrency) | Uses the same engine factory |
| Celery beat | same image | `hrms_app` | n/a | Single instance; DB reads for schedule/tasks |
| Alembic | `MIGRATIONS_DATABASE_URL`, psycopg sync (`alembic/env.py`) | `hrms` (owner/superuser) | none | Run explicitly via `migrate` service (profile `tools`), **not** on startup. Good |
| Scripts (`apps/api/scripts/*`, seed, provision key, create platform admin) | **Hardcoded dev default URLs** with the dev `hrms` password, in `seed*.py`, `provision_encryption_key.py`, `create_platform_admin.py`, `settings.py` default | `hrms` | n/a | Dev-only values, but a production run without `DATABASE_URL` set would fall back to localhost:5433 as superuser |
| Backup script | `docker compose exec postgres …` inside container | `hrms` superuser | n/a | No network path needed |
| Monitor script | docker / backup-log checks | none | n/a | Does not query Postgres |
| MinIO, Redis | none | — | — | Redis holds Celery state, not DB data |
| AI/face services | CompreFace uses its **own** Postgres (`compreface-postgres-db`, `compreface_data`) | `compreface` | n/a | **Not covered by `BACKUP_DATABASES`** (F-08) |
| CI | `postgres:16-alpine` service, hardcoded dev creds | `hrms`/`hrms_app` | n/a | Dev-only passwords in `.github/workflows/ci.yml` |

**Failure behaviour when Postgres is down:** API requests fail with 5xx and `/health/ready` goes unhealthy, while the liveness check stays green, so Docker does not restart the API (intentional). Workers and beat tasks fail and retry per Celery config. `pool_pre_ping` re-establishes connections after DB restart. API, worker and beat have `depends_on: service_healthy`, so a cold start waits for the DB.

**Duplicated config:** passwords must be kept in sync by hand across root `.env` (`POSTGRES_PASSWORD`, `HRMS_APP_PASSWORD`) and `apps/api/env/.env.production` (`DATABASE_URL`, `MIGRATIONS_DATABASE_URL`). The docs call this out. Drift causes crash-loops. (Documented as Finding DB-01.)

## 5. Findings

Severity is assigned assuming the repo reflects production. Rows marked **(verify)** change if the VPS differs.

### Critical
None confirmed. C-1 below is conditional.

**C-1 (verify). Backups may not cover the database the app uses.** `docs/deployment/BACKUPS_GOOGLE_DRIVE.md` says the legacy `pg_backup.sh` dumps only `$POSTGRES_DB` (`hrms_prod`), while the app runs on `hrms_demo`. The new `hrms_backup.sh` takes an explicit `BACKUP_DATABASES` list. Confirm that list names every live database.
Evidence: `docs/deployment/BACKUPS_GOOGLE_DRIVE.md` line 3; `infra/backup/systemd/hrms-backup.env.example`.
Action: run section 6 of the VPS script, compare `\l` with `BACKUP_DATABASES`, and confirm the legacy `pg_backup.sh` is not also scheduled. Becomes Critical if any live DB is outside the list.

### High
**F-01 DB lifecycle shares the app's Compose project.** See §3.1. Evidence: `docker-compose.vps.yml` (one `name: hrms-prod`). Impact: an app deploy can restart Postgres, and a mistaken `down -v` destroys the data volume. Action: Plan task P1-3, move Postgres to its own Compose project, with the data in a *bind-mounted host directory* or an `external: true` volume. This is a high-risk change; do it only in a maintenance window with a fresh verified backup.

**F-02 No proof that any backup is recoverable (in this audit).** The script contains a restore test, and `docs/` describe drills, but I have no log or output from the VPS. Per your rule, nothing is claimed recoverable. Action: Plan P2-6/P3-2, perform and record a restore drill.

**F-03 Offsite copy depends on one Drive account and one root-held token.** `docs/deployment/BACKUPS_GOOGLE_DRIVE.md` itself notes root on the VPS can delete the Drive copies, and that losing the offline age private key makes all backups unreadable. Impact: single point of failure on a key you must prove you have. Action: verify the private key exists offline in two places and that you have decrypted a real backup with it (Plan P3-3).

**F-04 Local retention is short (48 h hourly, 7 d daily) and local and data share one filesystem (verify).** Impact: if the VPS disk fails and Drive is unreachable, you are left with nothing; a slow-burning corruption older than 7 days is unrecoverable locally. Action: sized in §6; recommend 14 d daily + 8 w weekly + 12 m monthly kept locally (tiny at current size) if free space allows.

**F-05 Local dev DB port is published on all interfaces (`0.0.0.0:5433`) and `docker-compose.yml` uses fixed, repo-visible passwords.** `pg_hba` allows `0.0.0.0/0` with scram, but the dev superuser password is in the repo. Impact: anyone on the same LAN can log in as superuser on the dev machine. Action: bind to `127.0.0.1:5433:5432` in `docker-compose.yml` (a one-line change; not done, per rules).

### Medium
**F-06 Postgres uses 100% default tuning and no timeouts.** `statement_timeout=0` and `idle_in_transaction_session_timeout=0` mean a stuck transaction holds locks and blocks vacuum indefinitely. Action: Plan P4-1 (role-level timeouts for `hrms_app` only, not the owner, so migrations and dumps are not cut off).

**F-07 Mutable image tag `postgres:16-alpine`** (local and prod). Action: pin the minor (e.g. `16.14-alpine`), upgrade deliberately after a restore test (Plan P1-4). Also consider the Debian image: Alpine/musl has historically differed in collation/locale handling, which matters for restores to a different base.

**F-08 CompreFace's own Postgres (`compreface_data`) is not in the backup set.** It holds face-embedding data. Action: decide whether it is regenerable from employee photos (the compose says embeddings only, no photos kept). If not regenerable, add a dump.

**F-09 No Postgres-level monitoring.** `hrms_monitor.sh` checks containers, disk, and backup log age, not connections, locks, replication or DB size. node-exporter is the only exporter. Action: Plan P4-3 (`postgres_exporter` with a `pg_monitor` role).

**F-10 Hardcoded dev DSNs in scripts and `settings.py` default** with the superuser. Action: remove password literals from scripts, fail closed when `DATABASE_URL` is unset in a non-dev environment.

**F-11 Every revision file (149 `.py`) defines a downgrade, but 115 revisions drop tables/columns** (`grep drop_table|drop_column`) and 1 declares irreversibility. A downgrade can destroy data that a later upgrade cannot restore. Action: forward-fix policy plus pre-migration backup (Plan P5-4).

### Low
**F-12** 23 leftover test databases in the dev container and ~40 stopped QA containers waste disk on a 98%-full dev disk. Clean up on your authority only.
**F-13** Data checksums are off; corruption would be detected late. Enabling requires a dump/reload into a new cluster (`initdb --data-checksums`), so only do it when migrating (P1-3).
**F-14** `ssl=off` on Postgres. Acceptable on a private Docker network; becomes a requirement if the DB ever leaves the host.
**F-15** Backup timer is UTC-based (`OnCalendar=… UTC`). That is correct and DST-proof; IST has no DST. No action.

### Informational
- I-1 Migrations are not run automatically on startup. Matches the target design.
- I-2 `hrms_app` has no DDL rights and RLS is enforced. Append-only tables are protected by explicit REVOKEs that must be re-applied after any restore (documented).
- I-3 Dev dump measurement: `hrms_dev` 104 MB → custom-format dump 6.3 MB (≈6 %), 1,470 TOC entries, dumped in ~1 s.
- I-4 `PII_MASTER_KEY` is the true crown jewel: without it, a restored database cannot decrypt PII. `hrms_backup.sh` includes env files in the daily encrypted archive. Verify that this works (plan P3-3).

## 6. Capacity and storage estimates

Production size is **unknown** (unverified). Using the only measurement available (`hrms_dev`: 104 MB DB → 6.3 MB dump) and scaling by a deliberately wide range:

| Scenario | Live DB | Dump (÷10 to ÷4) | Local set under the **recommended** policy (14 daily + 8 weekly + 12 monthly = 34 dumps) | Hourly set (48) |
|---|---|---|---|---|
| Today, best | 0.1 GB | ~0.01 GB | ~0.4 GB | ~0.5 GB |
| 1 year, expected (10×) | 1 GB | 0.1–0.25 GB | ~3.4–8.5 GB | ~5–12 GB |
| Growth, worst (100×) | 10 GB | 1–2.5 GB | ~34–85 GB | ~48–120 GB |

Notes: the dump is compressible because `audit_log` dominates (≈ half the dev DB); real data is typically less compressible, hence the ÷4 case. Add ~2× headroom for the temporary `.work-*` directory and the throw-away restore container. **Verify free space on the VPS before choosing retention.** On the dev disk (12 GiB free) the 100× case would not fit.

## 7. Option comparison: how to run Postgres independently

| Criterion | A. Dedicated Docker container + independent volume/Compose project | B. apt-installed on host | C. Separate VPS |
|---|---|---|---|
| Reliability | Good, `restart: unless-stopped`, healthcheck | Good, systemd-managed | Best isolation, new network failure mode |
| Security | Private Docker network, no host port | `listen_addresses=localhost`, UFW | Needs TLS and firewall, public attack surface |
| Performance | Near-native (bind mount); loop-back/bridge only | Native | Network latency on every query |
| Resources | Shares host (RAM fixed by you) | Shares host | Own resources |
| Ops complexity | **Lowest: matches existing tooling, scripts and CI** | Different from dev/CI, new tooling | Highest |
| Backup/DR | Existing scripts already target it | Rewrite scripts | New offsite/replication design |
| Upgrades | Image tag + dump/restore or `pg_upgrade` | `apt` major upgrade tooling | Independent |
| Cost | 0 | 0 | New monthly VPS |
| Scalability | Moves to C later by changing `DATABASE_URL` | Same | Natural |

**Recommendation: Option A**, with Postgres moved to its **own Compose project and its own persistent storage location**. It is the cheapest change that achieves lifecycle separation, reuses the existing backup/restore/monitoring code, and keeps a clean path to C (a connection-string change plus TLS) when load or compliance demands it. B buys little over A, and C only pays off once the VPS is resource-constrained.

## 8. Decisions requiring your approval

See [02-IMPLEMENTATION-PLAN.md §Decisions](02-IMPLEMENTATION-PLAN.md#decisions-needing-your-approval).
