# PostgreSQL Infrastructure Audit and Implementation Plan (2026-11-28)

> Combined single-file edition. Read-only audit: nothing was changed. The production VPS could NOT be verified (SSH was declined); production statements come from the repo and docs.

## Contents
- Part 1: Audit report
- Part 2: Implementation plan
- Appendix: read-only VPS verification script

---

# PART 1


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

---

# PART 2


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

---

# APPENDIX: 03-vps-readonly-check.sh

```bash
#!/usr/bin/env bash
# READ-ONLY production inventory for the HRMS VPS. Run it yourself on the VPS:
#   ssh -i ~/.ssh/hostinger_hrms root@<vps> 'bash -s' < 03-vps-readonly-check.sh > vps-inventory.txt
# It only reads. It does not start, stop, restart or write to anything, and prints no secrets:
# env files are checked for existence/permissions only, and `docker inspect` is never used.
# Review the output for anything sensitive before sharing it.
set -u
sec() { printf '\n==== %s ====\n' "$1"; }
PG='docker exec -i hrms-prod-postgres-1 sh -c'   # adjust if `docker ps` shows a different name

sec "1 host";        hostnamectl 2>/dev/null | grep -E 'Operating|Kernel|Virtualization'; date; timedatectl 2>/dev/null | grep 'Time zone'; uptime; nproc; free -m
sec "2 disks";       df -hT -x tmpfs -x devtmpfs -x overlay; lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT
sec "3 docker";      docker --version; docker compose version; docker ps -a --format '{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'; docker system df; docker volume ls
sec "3b volume mount points / size"; for v in $(docker volume ls -q | grep -E 'postgres|minio|redis'); do echo "$v $(docker volume inspect -f '{{.Mountpoint}}' "$v")"; done; du -sh /var/lib/docker/volumes/*postgres* 2>/dev/null
sec "4 listening";   ss -tlnp | awk '{print $1,$4,$6}'
sec "5 firewall";    ufw status verbose 2>&1 | head -30; iptables -S 2>/dev/null | grep -iE 'DOCKER-USER|5432|5433' | head
sec "6 postgres";    $PG 'psql -U "$POSTGRES_USER" -d postgres -Atc "select version()"'
                     $PG 'psql -U "$POSTGRES_USER" -d postgres -Atc "select datname, pg_size_pretty(pg_database_size(datname)) from pg_database where not datistemplate"'
                     $PG 'psql -U "$POSTGRES_USER" -d postgres -Atc "select rolname,rolsuper,rolbypassrls,rolcanlogin from pg_roles where rolname !~ '"'"'^pg_'"'"'"'
                     $PG 'psql -U "$POSTGRES_USER" -d postgres -Atc "select name,setting,unit from pg_settings where name in ('"'"'max_connections'"'"','"'"'shared_buffers'"'"','"'"'effective_cache_size'"'"','"'"'work_mem'"'"','"'"'max_wal_size'"'"','"'"'archive_mode'"'"','"'"'ssl'"'"','"'"'data_checksums'"'"','"'"'statement_timeout'"'"','"'"'idle_in_transaction_session_timeout'"'"')"'
                     $PG 'psql -U "$POSTGRES_USER" -d postgres -Atc "select count(*), state from pg_stat_activity group by 2"'
sec "6b per-database size/top tables (edit DB names to match 6)"
for db in hrms_prod hrms_demo; do echo "-- $db"; $PG "psql -U \"\$POSTGRES_USER\" -d $db -Atc \"select relname, pg_size_pretty(pg_total_relation_size(c.oid)) from pg_class c join pg_namespace n on n.oid=relnamespace where relkind='r' and nspname='public' order by pg_total_relation_size(c.oid) desc limit 8\"" 2>&1; $PG "psql -U \"\$POSTGRES_USER\" -d $db -Atc 'select version_num from alembic_version'" 2>&1; done
sec "7 backup config (names only, no values)"; ls -la /etc/hrms-backup/ 2>&1; sed -E 's/(KEY|TOKEN|PASSWORD|SECRET)=.*/\1=<redacted>/I' /etc/hrms-backup/hrms-backup.env 2>&1 | grep -E '^(BACKUP_DATABASES|BACKUP_ROOT|COMPOSE_FILE|RCLONE_REMOTE)='
sec "8 timers/cron"; systemctl list-timers --all --no-pager | head -25; systemctl status hrms-backup.timer hrms-monitor.timer --no-pager 2>&1 | head -30; crontab -l 2>&1 | grep -v '^#'; ls /etc/cron.d
sec "9 backup results"; ls -la /var/backups/hrms /var/backups/hrms/postgres 2>&1 | tail -40; du -sh /var/backups/hrms 2>&1; tail -20 /var/backups/hrms/postgres/backup.log 2>&1
grep -c SUCCESS /var/backups/hrms/postgres/backup.log 2>&1; grep FAILED /var/backups/hrms/postgres/backup.log 2>&1 | tail -5; grep -m3 'Restore test passed' /var/backups/hrms/postgres/backup.log 2>&1
journalctl -u hrms-backup --since '-3 days' --no-pager 2>&1 | tail -15
sec "10 legacy script still scheduled?"; grep -rl pg_backup.sh /etc/cron* /var/spool/cron /etc/systemd/system 2>/dev/null
sec "11 env files (existence + mode only)"; ls -l /opt/hrms/.env /opt/hrms/apps/api/env/.env.production 2>&1
sec "12 nginx";      nginx -T 2>/dev/null | grep -E 'server_name|proxy_pass|listen' | head -30
sec "13 monitoring"; docker ps --format '{{.Names}}' | grep -Ei 'prom|node|grafana|exporter'; journalctl -u hrms-monitor --since '-1 day' --no-pager 2>&1 | tail -5
sec "14 security";   systemctl is-active fail2ban 2>&1; grep -E '^(PermitRootLogin|PasswordAuthentication)' /etc/ssh/sshd_config 2>&1; apt list --upgradable 2>/dev/null | wc -l
```
