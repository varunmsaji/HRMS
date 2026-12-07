# 15 — DevOps and Infrastructure

Sources read: `docker-compose.yml` (dev), `docker-compose.prod.yml`, `docker-compose.vps.yml` (headers + service lists), `docker-compose.monitoring.yml` (service list), `apps/api/Dockerfile`, `apps/web/Dockerfile`, `infra/nginx/*`, `infra/docker/postgres/init/*`, `infra/backup/*`, `infra/monitoring/*` (headers), `scripts/dev.sh` (existence), `apps/api/env/README.md`. Operator runbooks in `docs/deployment/*` and `docs/operations/*` were listed, not read line by line (❓).

## 1. Environments

| Environment | How it runs | Compose file |
|---|---|---|
| **Local dev** | Infra in Docker (postgres :5433, redis :6380, minio :9000/:9001, minio-init), API + web run **on the host**: `npm run dev` → `scripts/dev.sh` (also `./dev.sh`); or `npm run dev:up` + `dev:api` (`uv run uvicorn entrypoints.api:app --reload --port 8000`) + `dev:web` (`next dev --port 3000 --webpack`) | `docker-compose.yml` |
| **CI** | Service containers for Postgres/Redis + a disposable MinIO | `.github/workflows/ci.yml` |
| **Production (self-contained)** | nginx + certbot containers in the stack | `docker-compose.prod.yml`, project name `hrms-prod` |
| **Production (shared VPS — what the comments say is real)** | Host nginx on 80/443 terminates TLS and proxies to loopback ports published by the stack; no nginx/certbot containers | `docker-compose.vps.yml` ("the shared Hostinger VPS") |
| **Monitoring (optional)** | Prometheus + node-exporter | `docker-compose.monitoring.yml` |

Why non-default dev ports: "this machine already runs a system Postgres 14 on 5432 / Redis on 6379 for other projects" (compose comments) — 5433 and 6380 are load-bearing for CI and tests.

## 2. Container topology (production)

```mermaid
flowchart LR
  subgraph edge[network: edge]
    NGX[nginx / host nginx]
    WEB[web :3000]
    API1[api :8000]
    MNO1[minio :9000]
  end
  subgraph data[network: data]
    PG[(postgres)]
    RDS[(redis)]
    MNO2[minio]
    API2[api]
    WRK[worker]
    BT[beat]
    MIG[migrate*]
  end
  subgraph face[network: face — profile compreface]
    CFE[compreface-fe/api/admin/core/postgres]
  end
  NGX-->WEB
  NGX-->API1
  NGX-->MNO1
  API2-->PG
  API2-->RDS
  WRK-->PG
  WRK-->RDS
  BT-->RDS
  MIG-->PG
  API2-.->CFE
  WRK-.->CFE
```
(The api container sits on both networks; `edge` and `data` exist so a compromised proxy has no route to Postgres/Redis. No `ports:` published for postgres/redis/minio — "that, not the network split alone, is what keeps them off the public internet." The `face` network has no route from `edge`.) `migrate*` uses profile `tools`.

### Services (prod file)
| Service | Image/command | Notes |
|---|---|---|
| postgres | `postgres:16-alpine` + init scripts mounted | creates `hrms_app`; healthcheck `pg_isready` |
| redis | `redis:7-alpine` | |
| minio / minio-init | MinIO-compatible image; init creates `hrms-documents` bucket and **`mc anonymous set none`** | `${MINIO_ROOT_PASSWORD:?required}` |
| api | built from `apps/api/Dockerfile`; `env_file: apps/api/env/.env.production`; volumes `api_logs`, `metrics_mp`; `PROMETHEUS_MULTIPROC_DIR=/app/metrics` | HEALTHCHECK = `/health/live` only |
| migrate | same image, `alembic upgrade head`, **profile `tools`, run explicitly** | |
| worker | `celery -A entrypoints.worker worker --concurrency=${CELERY_CONCURRENCY:-2}` | healthcheck `celery inspect ping` |
| beat | `celery … beat --schedule=/tmp/celerybeat-schedule` | **exactly one**; healthcheck disabled |
| web | built from `apps/web/Dockerfile` with `NEXT_PUBLIC_API_URL` build arg | |
| nginx / certbot | `nginx:1.27-alpine` / certbot | prod file only |
| compreface-* | `exadel/compreface-*:1.2.0` | profile `compreface` |

## 3. Images

**API (`apps/api/Dockerfile`, multi-stage):** builder `python:3.12-slim` installs `uv`, `uv sync --frozen --no-dev --extra liveness` (twice, for layer caching: deps first, then project), copies `src`, `entrypoints`, `alembic`, `scripts`, `models`; **verifies liveness model checksums at build** (`scripts/liveness/verify_assets.py`); optionally fetches open-source face assets (`FACE_OS_ASSETS=true` build arg). Runtime stage: slim Python, `TZ=UTC`, non-root user `hrms` (uid 1000), writable `/app/logs` and `/app/metrics`, `HEALTHCHECK` GET `/health/live`, command `gunicorn entrypoints.api:app -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:${PORT:-8000} --workers ${GUNICORN_WORKERS:-2} --timeout ${GUNICORN_TIMEOUT:-60} --graceful-timeout 30 --error-logfile -`.

**Web (`apps/web/Dockerfile`):** three stages (`deps` → `builder` with `NEXT_PUBLIC_API_URL` baked in → `runtime` using Next's **standalone** output, user `node`, `HEALTHCHECK` fetching `/login`). Because the API URL is a build-time constant, **changing the API domain requires rebuilding the web image**.

## 4. Nginx (`infra/nginx`)
* `nginx.conf`: JSON access log with `request_id` (client's `X-Request-Id` or Nginx's), **token-redacted `request_uri`** (map `$hrms_log_uri`), gzip, `client_max_body_size 15m`, `worker_processes auto`.
* `conf.d/hrms.conf.template` rendered by `infra/nginx/start.sh` with `envsubst` (`WEB_DOMAIN`, `API_DOMAIN`, `STORAGE_DOMAIN`) **only once the Let's Encrypt certificate exists** (nginx refuses to start with an unreadable `ssl_certificate`); `hrms-http.conf.template` serves the ACME challenge + redirect. TLS 1.2/1.3, HTTP/2, sets `Host`, `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto`, websocket upgrade headers. **No security headers added by nginx** (the apps add them, conditional on `X-Forwarded-Proto: https`).
* Three server blocks: web → `web:3000`; api → `api:8000`; storage → `minio:9000` (presigned URLs only).
* Reminder (doc 12): API must list nginx's address in `TRUSTED_PROXY_HOSTS` or rate limits/audit IPs see only the proxy's IP.

## 5. PostgreSQL / Redis / MinIO operations
* Postgres init: `001_extensions.sql` (pgcrypto, btree_gist), `002_app_role.sh` (runtime role `hrms_app`; **only runs on a fresh data volume** — rotating `HRMS_APP_PASSWORD` later is a documented manual procedure, see `docs/deployment/PRODUCTION_DEPLOYMENT.md` "Rotating the hrms_app database password").
* Redis runs `redis-server --appendonly yes` with the `redis_data` volume in prod (AOF persistence, so rate-limit counters and in-flight Celery tasks survive a routine redeploy); losing Redis loses queued tasks and the rate-limit counters but not business data (DB is the source of truth; beat re-fires sweeps; the e-mail outbox is in Postgres).
* MinIO image: `minio/minio` is archived upstream; the project uses the drop-in fork `pgsty/silo` (audit `docs/devops/MINIO_IMAGE_REPLACEMENT_AUDIT.md`); **dev uses `latest`, CI/prod pin a digest.**

## 6. Backup and recovery ✅/❓
* `infra/backup/hrms_backup.sh` (VPS): hourly via `hrms-backup.timer` (`OnCalendar=*-*-* *:15:00 UTC`, `Persistent=true`): `pg_dump -Fc` per database + `pg_dumpall --globals-only` *inside* the postgres container, each verified with `pg_restore --list`; row-count manifest + alembic head; **encrypted with `age` using only the public key on the server** (the server can write but not read backups); `rclone` copy to Google Drive with tiered retention; the first run after 00:00 UTC is the **daily** run which also **restores every dump into a throwaway network-less container and compares row counts**, backs up the MinIO volume, and includes the env files (they contain `PII_MASTER_KEY` — without it a restore cannot decrypt PII).
* Older simple scripts: `pg_backup.sh`, `pg_restore.sh`, `minio_backup.sh`, `minio_restore.sh` (compose-based; retention `PG_BACKUP_RETENTION_DAYS=14`).
* **Single most important recovery fact:** PII fields are AES-GCM encrypted under keys wrapped by `PII_MASTER_KEY`; **losing that secret = losing PAN/Aadhaar/bank data forever.** Store it offline, separately from backups.
* Docs: `docs/deployment/DISASTER_RECOVERY.md`, `HRMS_BACKUP_AND_DISASTER_RECOVERY.md`, `BACKUPS_GOOGLE_DRIVE.md` ❓ unread.

## 7. Monitoring on the host
`infra/monitoring/hrms_monitor.sh` (systemd `hrms-monitor.timer`): read-only; checks readiness inside the api container, job health (`python -m hrms.ops.job_health`: heartbeat age, queue depth via `LLEN/LINDEX`), unhealthy containers/restarts/disk, structured-log events in the last 5 minutes (5xx, unhandled exceptions, DB/limiter outages, task failures, security events), and backup log freshness; prints one JSON report; exits 0/1/2; pipes to `HRMS_ALERT_COMMAND` if set (e-mail via `hrms_notify_email.py` + `hrms-alert@.service`).

## 8. Domain, DNS, SSL
Three hostnames (web, api, storage) must resolve to the VPS; Let's Encrypt certificates via the `certbot` container (prod file) or the host's certbot (VPS file); the **web certificate path is also used by the API server block** (`/etc/letsencrypt/live/${WEB_DOMAIN}/…` in both blocks — a SAN/multi-domain cert is needed ❓ verify in the runbook). HSTS is emitted by the apps once they see `https`.

## 9. Environment variables (map)
Two env files by design: repo-root `.env` (from `.env.prod.example`; compose-level: Postgres/MinIO credentials, domains, `IMAGE_TAG`, `NEXT_PUBLIC_API_URL`, CompreFace password) and `apps/api/env/.env.production` (application `Settings`). **Postgres/MinIO credentials must match between the two.** Every field of `Settings` is an env var of the same name upper-cased; notable required-in-production: `ENVIRONMENT`, `DATABASE_URL` (runtime role `hrms_app`), `MIGRATIONS_DATABASE_URL` (owner), `REDIS_URL`, `JWT_ACCESS_SECRET`, `JWT_REFRESH_SECRET`, `PII_MASTER_KEY`, `CORS_ALLOWED_ORIGINS`, `TRUSTED_PROXY_HOSTS`, `S3_*`, `EMAIL_PROVIDER` + SMTP creds, `METRICS_TOKEN`. ⚠️ `apps/api/env/README.md` still describes a Terraform/AWS Secrets Manager/SSM scheme — **stale relative to the Docker/VPS reality** (doc 22).

## 10. Deploy / rollback summary
See doc 16 §6. Key invariant: **migrate first, then start new api/worker/beat**; never run `migrate` automatically on boot; beat is a singleton; rollback = previous image tag + (if schema changed) forward-fix or restore.

## 11. Capacity and scaling notes
Defaults are small: gunicorn 2 workers, Celery concurrency 2, single worker/beat. Scale-out levers: api replicas behind nginx (stateless), `GUNICORN_WORKERS`, `CELERY_CONCURRENCY` (healthcheck must then target `-d celery@$HOSTNAME`, per compose comment), Postgres connection pool sizing (engine uses SQLAlchemy defaults — pool size not set in `create_async_engine` ❓ (defaults: 5 + overflow 10 per process)), read-heavy report endpoints. Plan doc: `docs/deployment/HRMS_CAPACITY_AND_SCALING_PLAN.md` ❓ unread.

## 12. Practice
1. Bring up dev infra: `docker compose up -d postgres redis minio minio-init`, run `uv run alembic upgrade head`, then `curl localhost:8000/health/ready`.
2. Explain why `/health/live` never checks the database.
3. Compute connections: `GUNICORN_WORKERS × (pool_size+max_overflow)` + worker + beat vs Postgres `max_connections`.
