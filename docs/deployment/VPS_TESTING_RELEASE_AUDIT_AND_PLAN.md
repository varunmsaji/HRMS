# VPS Testing Release: Audit, Blockers, Architecture, Plan and Checklists

> **Dated audit of the old server.** Production moved on 2026-12-07. Do not take server facts or deploy steps from here; use [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md).

Audit date: 2026-12-07. Branch audited: `test` at `ece262f` (48 commits ahead of `origin/main`).

This file combines six documents: readiness audit, blockers, architecture, implementation plan,
pre-deployment checklist and testing checklist. It is written for the AI agent (or person) who
will make the changes. Read Part 0 before doing anything.

---

## Part 0. Rules for whoever implements this

### 0.1 Repository rules (from `AGENTS.md`, mandatory)

- Work on `test` only. Run `git status`, `git branch --show-current`, `git pull --ff-only origin test`
  first. Leave changes you did not make alone and tell the owner.
- Stage files by name. Never `git add .` or `git add -A`.
- Never force-push, never rewrite pushed history, never weaken a check (tests, lint, gitleaks).
- Changes reach `main` only through a PR from `test`. CI auto-merges, except PRs touching `.github/`,
  `.gitleaks.toml`, `AGENTS.md`, `CLAUDE.md` or `apps/api/alembic/`; those the owner merges.
- Merging to `main` does not deploy anything. Deploying is a separate, owner-approved step.
- `apps/web/AGENTS.md` adds rules for the frontend (Next.js 16: read `node_modules/next/dist/docs/`
  before writing Next code).

### 0.2 Server rules (from `docs/deployment/HOSTINGER_WEB_DEPLOY_FOR_AI.md` §0, mandatory)

- **Hirico is a different app on the same VPS. Never touch it**: its containers (`hirico-*`), files
  (`/root/hirico`), nginx site (`/etc/nginx/sites-enabled/hirico`) or volumes (`hirico_*`).
- Never delete on the server: no `rm`, `docker system prune`, `docker compose down -v`,
  `docker volume rm`. Back up before overwriting.
- Never use the dev `docker-compose.yml` on the server (it publishes DB/Redis/MinIO ports). Always
  `-f docker-compose.vps.yml`. `docker-compose.prod.yml` is for a host without its own nginx and is
  not used on this server.
- Never print or copy the contents of `.env` files. Never put secret values in Git, docs or chat.
- Never deploy, connect to the VPS, or run commands there without the owner's explicit approval for
  that specific action. If SSH is refused by a permission check, stop and ask; do not work around it.
- Never run migrations, seeders or restores against the live database without approval.

### 0.3 What was verified in this audit

Executed locally (read-only): git state and branch comparison; `git check-ignore` on env files and
`backups/`; a static parse of `apps/api/alembic/versions/*.py` (150 revisions, **one head:
`20261126090000`**; files were parsed, `alembic` was not run); `gh run list` (recent CI on `test`
passed; one run was in progress and one earlier run failed on 2026-12-07); code and doc searches.

Not executed: no frontend build, no backend start, no test run, no `docker compose config` (it would
print real secrets), no migrations, no contact with the VPS or the public site. Where this file says
something "passes", that is CI's result, not a local run.

Server facts below come from repo docs dated 2026-11-04 and 2026-11-10 and are **unverified today**.

---

## Part 1. Readiness audit

### 1.1 Key finding

The app is **already deployed** on the Hostinger VPS (per `HOSTINGER_WEB_DEPLOY_FOR_AI.md`, 2026-11-04):

| Item | Last recorded value (unverified today) |
|---|---|
| Host | Hostinger VPS, shared with Hirico, Ubuntu 24.04.4 |
| Resources | 2 vCPU, 7.8 GB RAM (shared with Hirico), about 77 GB free disk (2026-11-10) |
| Code dir | `/opt/hrms`, **not a git repository** (files copied in) |
| Compose | `/opt/hrms/docker-compose.vps.yml`, project `hrms-prod` |
| Containers | web (127.0.0.1:3001), api (127.0.0.1:8001), worker, beat, postgres, redis, minio (127.0.0.1:9100) |
| Proxy/TLS | Host nginx `/etc/nginx/sites-enabled/krewoxa`, Let's Encrypt |
| Domains | `www.krewoxa.com` (apex redirects), `api.krewoxa.com`, `storage.krewoxa.com` |
| Database | On 2026-11-10 the live DB was `hrms_demo` (mock data, one migration behind); `hrms_prod` existed but was empty |
| Data | Mock/test data only (owner statement 2026-11-28) |

So the task is not "first deployment". It is: find out exactly what runs there, reconcile it with Git,
close the gaps below, and turn it into a controlled testing release.

### 1.2 Components

| Component | Tech | Required for testing | Runs continuously |
|---|---|---|---|
| web | Next.js 16 (React 18), `output: "standalone"`, Node 20 alpine | Yes | Yes |
| api | Python 3.12, FastAPI, gunicorn + uvicorn workers (`GUNICORN_WORKERS` default 2) | Yes | Yes |
| worker | Celery, same image (`CELERY_CONCURRENCY` default 2) | Yes (emails, imports, attendance jobs) | Yes |
| beat | Celery beat, exactly one instance, schedule in `apps/api/src/hrms/core/celery_app.py` | Yes (accrual, attendance calc, digests) | Yes |
| migrate | Same image, `alembic upgrade head`, profile `tools` | One-off | No |
| postgres | 16-alpine, extensions `pgcrypto`, `btree_gist`, roles `hrms` (owner) and `hrms_app` (runtime) | Yes | Yes |
| redis | 7-alpine, AOF on | Yes (broker, rate limits) | Yes |
| minio | `pgsty/silo` pinned by digest, private bucket | Yes (documents) | Yes |
| compreface-* | profile `compreface`, 2-3 GB RAM | **No, keep off** | – |
| monitoring | `docker-compose.monitoring.yml` | No, defer | – |
| mobile | Flutter, API URL via `--dart-define=API_BASE_URL=...` (`apps/mobile/lib/core/api/api_client.dart`) | Optional | – |

### 1.3 Frontend

- Build: `next build --webpack` (CI runs it). Multi-stage Dockerfile, non-root, copies `public/`,
  health check on `/login`.
- `NEXT_PUBLIC_API_URL` is baked in at build time; compose requires it (`:?`). Without it the code
  falls back to `http://localhost:8000` (`src/lib/api/client.ts:12`, `src/lib/platform/api.ts:9`,
  `src/lib/observability/report-client-error.ts:12`, `src/lib/security/csp.ts:27`). Only a risk for
  manual builds.
- Served by the standalone Node server behind host nginx; no SPA fallback config needed.
- Auth: refresh token in an httpOnly cookie (`SameSite=Lax`), calls use `credentials: "include"`.
  `www.` and `api.` are same-site, so Lax works. Platform console token is in `sessionStorage`.
- CSP with per-request nonce via `src/middleware.ts`; verification command in
  `PRODUCTION_DEPLOYMENT.md` §12 and `npm run test:e2e:csp`.

### 1.4 Backend

- Start: image `CMD` runs gunicorn; health `/health/live` (container), `/health/ready` (deps).
- Settings fail closed outside development (`apps/api/src/hrms/core/config/settings.py`,
  `_guard_non_development_config` and siblings). The API refuses to boot without: strong JWT secrets
  and `PII_MASTER_KEY`, explicit `CORS_ALLOWED_ORIGINS`, `S3_ENDPOINT_URL`, bucket and MinIO keys, a
  real email provider (`smtp`, `mailtrap` or `hostinger`; **`logging` is refused**), an https
  non-loopback `WEB_APP_BASE_URL`.
- `lifespan()` in `apps/api/src/hrms/app.py` refuses to boot unless exactly one ACTIVE
  `encryption_keys` row exists (`scripts/provision_encryption_key.py`).
- `/docs`, `/redoc`, OpenAPI disabled outside development. `/metrics` returns 404 unless
  `METRICS_TOKEN` is set.
- Logs: structured JSON, token/secret redaction, per-module files in volume `api_logs`.

### 1.5 Database

- One migration head (`20261126090000`, 150 revisions). CI applies all migrations to an empty DB.
- Init scripts `infra/docker/postgres/init/001_extensions.sql`, `002_app_role.sh` run only on an
  empty volume. `HRMS_APP_PASSWORD` changes later require a manual `ALTER ROLE`
  (`PRODUCTION_DEPLOYMENT.md` §6).
- A fresh DB also needs: `provision_encryption_key.py`, `seed_plans.py` (without the `FREE` plan,
  registration silently skips the subscription), and a platform admin
  (`scripts/create_platform_admin.py`). The permission catalogue is filled lazily on first company
  registration (17 of 72 rows otherwise) (`docs/infrastructure/database-audit/DATABASE_RECOVERY_GAPS.md` G-S2).
- `scripts/create_platform_admin.py` falls back to a local dev `DATABASE_URL` if none is set, and
  does not enforce password strength.
- Testing release can start from an empty database; no production data is required.

### 1.6 Docker / infrastructure

Good as is: ports bound to 127.0.0.1, `edge`/`data`/`face` networks, `restart: unless-stopped`,
health checks, log rotation (10 MB x 5), named volumes, `migrate` as a one-off, single `beat`.

Gaps: runtime containers carry the owner DB credential (R-01, see B3); `postgres:16-alpine` not
pinned to a minor; no `mem_limit`s (matters on a shared 7.8 GB host); host nginx config not in Git.

### 1.7 Security (testing release)

Present: no DB/Redis public ports; `hrms_app` NOSUPERUSER/NOBYPASSRLS (checked in CI); row-level
tenant isolation; magic-byte upload checks, 15 MB app cap; presigned URLs with
`Content-Disposition: attachment`; Argon2 passwords; app-level rate limits on login/invite/face;
log redaction; security headers; gitleaks in CI; env files gitignored (checked).

Missing: MFA (deferred), nginx `limit_req`, IP restriction on `/v1/platform/*`, dependency and
container vulnerability scans in CI.

Mandatory even for testing: HTTPS everywhere; DB/Redis/MinIO not public; strong unique secrets;
docs disabled; platform console restricted; SSH key-only with restricted source IPs; UFW 22/80/443 only.

### 1.8 CI/CD

`.github/workflows/ci.yml`: API lint, format, mypy, import boundaries, migrations from empty, RLS
guard, unit, integration+security tests (with MinIO), migration tests; web lint (non-blocking),
typecheck, vitest, production build; mobile analyze/test; gitleaks. `auto-merge.yml` merges
`test` → `main` on green. **No deploy workflow** (deploys are manual over SSH, which is the
intended safe default). No image registry: images are built on the server.

### 1.9 Logging, monitoring, backups

- Logs: `docker compose -f docker-compose.vps.yml logs`, JSON, request ids end to end.
- Monitoring: `infra/monitoring/hrms_monitor.sh` (cron, read-only), Prometheus/Grafana compose. Not
  known to be active on the server.
- Backups: `infra/backup/hrms_backup.sh` + systemd timer (hourly, encrypted with `age`, to Google
  Drive via rclone) for databases `hrms_demo hrms_prod`. Not known whether installed. Owner decision
  (2026-11-28): data is mock, backup goal is schema-only recreation; full DR deferred until real data.

### 1.10 Verdict

**INSUFFICIENT INFORMATION** overall. The repo itself is **conditionally ready**.

- Repo gates met: 8 of 12 (about 67%). Met: production Dockerfiles; VPS compose bound to loopback;
  fail-closed settings; docs disabled; single migration head; health endpoints; CI builds and tests;
  backup scripts. Not met: R-01; host nginx config in Git; complete fresh-DB setup sequence;
  reproducible deploy from a commit.
- Server gates verified this session: 0 of 8 (free RAM, free disk, live DB, deployed commit,
  server/Git drift, nginx config, firewall, backup state).

---

## Part 2. Blockers

| ID | Severity | Finding | Evidence | Fix | Done when |
|---|---|---|---|---|---|
| B1 | Critical | Deployed code unknown. `/opt/hrms` is not Git; live changes were made outside Git on 2026-11-04. A full copy would overwrite unknown server changes. | `HOSTINGER_WEB_DEPLOY_FOR_AI.md` §1, §5 | Phase 0: checksum-compare server files against the target commit; commit any wanted server-only changes to `test` | Diff list reviewed by owner; zero unexplained differences |
| B2 | Critical | Server state unverified (live DB name, alembic version, free RAM/disk, Hirico usage, cert expiry, UFW). | `database-audit/PHASE_0_PRODUCTION_VERIFICATION.md`, G-S13 | Owner runs `docs/infrastructure/database-audit/04-phase0-vps-checks.sh` and `06-phase1-vps-readonly.sh` | Outputs recorded in Part 5 |
| B3 | High | R-01: `api`, `worker`, `beat` load `apps/api/env/.env.production`, which contains `MIGRATIONS_DATABASE_URL` (owner role, superuser + BYPASSRLS). Compromise of the API process = full DB. High (not Critical) only because data is mock. | `docker-compose.vps.yml` `env_file`; `HOSTINGER_DEPLOYMENT_RUNBOOK.md` A.5 | Move `MIGRATIONS_DATABASE_URL` to `apps/api/env/.env.migrate`; give only `migrate` that extra `env_file`; update `.env.production.example` and runbooks. `alembic/env.py` already reads `MIGRATIONS_DATABASE_URL` from the environment | `docker compose exec api env` shows no `MIGRATIONS_DATABASE_URL`; `migrate` still works |
| B4 | High | Host nginx config not in Git. Unknown: `client_max_body_size` (default 1 MB, so 15 MB uploads would get 413), HSTS, `X-Forwarded-Proto`/`X-Forwarded-For`, `X-Request-Id`, `/metrics` block, storage proxy settings. | `infra/nginx/` only covers the container nginx used by `docker-compose.prod.yml` | Owner copies `/etc/nginx/sites-enabled/krewoxa` (read-only `cat`); store as `infra/nginx/host/krewoxa.conf`; review against `infra/nginx/conf.d/hrms.conf.template` | Reviewed config in Git; differences fixed on server with approval |
| B5 | High | Fresh-DB setup is not one documented sequence for the VPS compose. Needs encryption key, plan catalogue, platform admin after migrations. | `app.py` lifespan; `scripts/seed_plans.py`; G-S2 | Add a "fresh database" section to the runbook (see Phase 1, task 1.3). Optional later: idempotent code-owned bootstrap for `permission`, `plan`, `plan_feature` | Following the doc on a scratch DB gives a bootable API and a working company registration |
| B6 | High | Platform super-admin API (`/v1/platform/*`) is public, no MFA, no IP restriction; admin script does not check password strength. | `apps/api/src/hrms/modules/platform/router.py`; `scripts/create_platform_admin.py` docstring | Host nginx `location /v1/platform/ { allow <owner IPs>; deny all; ... }`; strong admin password | Request to `/v1/platform/...` from another IP returns 403 |
| B7 | High | Email is mandatory outside development; whether server email credentials work is unknown. Registration needs email verification. | `settings.py` guards | Owner confirms provider (SMTP / Mailtrap / Hostinger Mail); test-send to owner address only | Verification email received |
| B8 | Medium | Payroll blocker register (2026-09-23) lists PAY-001..004 as blockers; status not rechecked. Other rows are stale (SEC-001 CORS, TST-001 CI, OPS-001 deploy path are addressed). | `docs/audits/PAYROLL_BLOCKER_REGISTER.md` | Label payroll "not authoritative" for testers; recheck the register later | Limitation listed in Part 4 Phase 5 |
| B9 | Medium | Backup timer and restore not verified on the server. | `infra/backup/systemd/` | Acceptable for mock data; verify a schema-only restore | Restore test recorded |
| B10 | Medium | No container memory limits on a shared 7.8 GB host; Postgres image not minor-pinned; DB pool sizes implicit. | compose; `HOSTINGER_SELF_HOSTING_ARCHITECTURE.md` §3 | Add `mem_limit` only after Phase 0 gives real numbers; pin `postgres:16.x-alpine` matching the running minor | Limits set from measured usage |
| B11 | Low | Frontend localhost fallback if built without `NEXT_PUBLIC_API_URL`. | `apps/web/src/lib/api/client.ts:12` | None required (compose enforces it) | – |
| B12 | Low | Refresh cookie `Secure` depends on the app seeing https, which depends on `TRUSTED_PROXY_HOSTS` matching the source address of host nginx (Docker bridge gateway). Default `172.16.0.0/12`. | `apps/api/src/hrms/core/auth/refresh_cookie.py:46` | Verify after deploy | `Set-Cookie` on login contains `Secure`; HSTS header present |
| B13 | Low | Public company registration open (`POST /v1/companies/register`), gated by platform approval. Nginx has no `limit_req`. | `apps/api/src/hrms/modules/organisation/router.py:175` | Owner decides whether testers self-register; optional nginx `limit_req` on `/v1/auth/` | Decision recorded |

---

## Part 3. Architecture for the testing release

Keep the existing shape. Do not redesign.

```
Internet ──► UFW (22 from admin IPs only, 80, 443)
              │
        Host nginx + Let's Encrypt   (shared with Hirico; never edit Hirico's site)
        ├─ www.krewoxa.com      → 127.0.0.1:3001  web
        ├─ api.krewoxa.com      → 127.0.0.1:8001  api
        │      /v1/platform/*   → owner IP allow-list (to add, B6)
        │      /metrics         → deny
        └─ storage.krewoxa.com  → 127.0.0.1:9100  minio S3 API (presigned URLs only)

  Compose project "hrms-prod" (docker-compose.vps.yml)
    edge network:  web, api, minio
    data network:  api, worker, beat, postgres, redis, minio, migrate
    face network:  unused (compreface profile off)

    api ──► postgres (as hrms_app)   migrate (one-off) ──► postgres (as hrms)
        ──► redis, minio
    worker ──► postgres, redis, minio, email provider
    beat (exactly one) ──► redis

  External: email provider; optional Google Drive (encrypted backups via rclone)
  Mobile: Flutter build with --dart-define=API_BASE_URL=https://api.krewoxa.com
```

Domains: keep the existing three names unless the owner wants separate testing subdomains (Part 5
Q5). Changing the API domain requires rebuilding `web` (`NEXT_PUBLIC_API_URL` is build-time) and
updating `CORS_ALLOWED_ORIGINS`, `WEB_APP_BASE_URL`, `S3_PUBLIC_ENDPOINT_URL`.

### 3.1 External integrations

| Integration | Required for testing | Blocker | Recommendation |
|---|---|---|---|
| Email (SMTP / Mailtrap / Hostinger Mail) | Yes | Yes if unconfigured | Mailtrap or a dedicated test mailbox |
| Face++ / Azure / CompreFace / open-source face | No | No | `FACE_VERIFICATION_PROVIDER=disabled`, `FACE_LIVENESS_ENGINE=disabled`, no `compreface` profile |
| Push notifications | No | No | Defer (`PUSH_NOTIFICATIONS_SETUP.md`) |
| Google Drive backups | No | No | Schema-only backup is enough for mock data |
| Let's Encrypt | Yes | Unknown | Check expiry in Phase 0 |
| Payments | Not present in code | – | – |

### 3.2 Minimum viable testing release

- **Must work:** login and token refresh; company registration, email verification, platform
  approval; org setup; employee CRUD and CSV import; shifts and roster; attendance punch (GPS/manual);
  leave apply/approve; document upload/download; worker and beat; HTTPS; schema-only backup.
- **Defer (and consequence):** payroll as authoritative output (payslips not trustworthy); monitoring
  stack (manual health checks only, no alerts); PITR/off-site full backups (test data can be lost);
  load tests; MFA; ClamAV; automation extras.
- **Disable or restrict:** face attendance and CompreFace; public access to `/v1/platform/*`; demo
  seed scripts (`scripts/seed*.py`) against any database you care about; dev `docker-compose.yml`.

---

## Part 4. Implementation plan

Columns: task, reason, priority, depends on, files, outcome, verification, risk.

### Phase 0. Infrastructure verification (read-only, owner runs on the server)

| # | Task | Reason | Pri | Dep | Files | Verification | Risk |
|---|---|---|---|---|---|---|---|
| 0.1 | Run `04-phase0-vps-checks.sh` and `06-phase1-vps-readonly.sh`; record RAM, swap, disk, Docker/Compose versions, `docker ps` (HRMS and Hirico), live DB name, `alembic current`, cert expiry, `ufw status` | B2 | P0 | – | none | Values filled in Part 5 | None |
| 0.2 | Checksum-compare `/opt/hrms/{apps,infra,docker-compose.vps.yml}` with the target commit (`git ls-files` + `sha256sum` both sides; exclude `.env*`, `node_modules`, `.venv`) | B1 | P0 | – | none | List of differing files | None |
| 0.3 | `cat /etc/nginx/sites-enabled/krewoxa` (owner shares it, minus anything secret) | B4 | P0 | – | none | Config available | None |
| 0.4 | **Owner decision:** reuse existing `hrms-prod` (recommended) or a second isolated stack (only if Phase 0 shows enough free RAM) | scope | P0 | 0.1 | – | Decision recorded | – |
| 0.5 | **Owner decision:** testing DB = clean `hrms_prod` or existing `hrms_demo` | B2 | P0 | 0.1 | – | Decision recorded | – |

### Phase 1. Deployment preparation (code changes on `test`, then PR)

| # | Task | Reason | Pri | Dep | Files | Outcome / verification | Risk |
|---|---|---|---|---|---|---|---|
| 1.1 | Commit any wanted server-only changes found in 0.2 | B1 | P1 | 0.2 | as found (likely `apps/web/...`) | Server and `test` match for those files | Low |
| 1.2 | R-01: add `apps/api/env/.env.migrate.example` with only `MIGRATIONS_DATABASE_URL`; remove that key from `apps/api/env/.env.production.example`; `migrate` service gets `env_file: [apps/api/env/.env.production, apps/api/env/.env.migrate]` in `docker-compose.vps.yml` (and `docker-compose.prod.yml`); update `PRODUCTION_DEPLOYMENT.md` §3 and runbook A.5 | B3 | P1 | – | the files named | CI green; on server `docker compose exec api env \| grep -c MIGRATIONS_DATABASE_URL` = 0 | Low; the gitignore pattern `apps/api/env/.env.*` already covers `.env.migrate` (checked) |
| 1.3 | Add a "Fresh database (VPS)" section to `HOSTINGER_DEPLOYMENT_RUNBOOK.md`: data tier up → `run --rm migrate` → `run --rm migrate python scripts/provision_encryption_key.py` → `run --rm migrate python scripts/seed_plans.py` → `run --rm migrate python scripts/create_platform_admin.py --username ... --password ...` (password from a generator, never echoed in logs or docs) → app tier up. Confirm each script reads `DATABASE_URL`/`MIGRATIONS_DATABASE_URL` from env in the container | B5 | P1 | 1.2 | `docs/deployment/HOSTINGER_DEPLOYMENT_RUNBOOK.md` | Rehearse locally on a scratch stack; API boots; registration gets `FREE` plan | Low |
| 1.4 | Add `infra/nginx/host/krewoxa.conf` (from 0.3, secrets removed) with: `client_max_body_size 15m` on api and storage; `/v1/platform/` IP allow-list; `location = /metrics { return 404; }`; HSTS; `proxy_set_header X-Forwarded-Proto $scheme`, `X-Forwarded-For`, `Host`, `X-Request-Id`; storage server mirroring `infra/nginx/conf.d/hrms.conf.template` | B4, B6 | P1 | 0.3 | `infra/nginx/host/krewoxa.conf`, `infra/nginx/host/README.md` | Reviewed by owner; `nginx -t` on server before reload | Medium (shared nginx: a broken config also takes down Hirico; always `nginx -t` first) |
| 1.5 | Add `docs/deployment/README.md` naming the current source of truth for each topic (this file, runbook, web deploy doc, DB audit) | doc overlap | P2 | – | new file | – | None |
| 1.6 | Optional: add `pip-audit` / `npm audit` (report-only) to CI | security | P3 | – | `.github/workflows/ci.yml` (owner must merge) | CI job runs | Low |
| 1.7 | Open/update PR `test` → `main`; wait for CI | AGENTS.md | P1 | 1.1-1.5 | – | CI green, merged | – |

### Phase 2. Testing environment setup (on server, owner approval per step)

| # | Task | Reason | Pri | Dep | Verification | Risk |
|---|---|---|---|---|---|---|
| 2.1 | Back up current `/opt/hrms` files and current images (`docker tag hrms-api:latest hrms-api:pre-<TS>`, same for web) and a `pg_dump` of the live DB into `/opt/hrms-backups/<TS>/` | rollback | P1 | Phase 1 | Files and tags exist | Low |
| 2.2 | Create `apps/api/env/.env.migrate` (mode 0600) and remove `MIGRATIONS_DATABASE_URL` from `.env.production` | B3 | P1 | 1.2 | Owner confirms, values never printed | Medium |
| 2.3 | Check `.env.production`: `ENVIRONMENT=production`, face disabled, email provider set, `WEB_APP_BASE_URL`/`CORS_ALLOWED_ORIGINS`/`S3_PUBLIC_ENDPOINT_URL` match the domains, DB URL points at the chosen DB (0.5) | B7 | P1 | 0.5 | `grep -c` style checks that print key names only, not values | Low |
| 2.4 | If clean DB chosen: create it and run the fresh-database sequence from 1.3 | B5 | P1 | 1.3, 0.5 | `alembic current` = head; one active encryption key; plans seeded | Medium |
| 2.5 | Install host nginx changes from 1.4: back up current file, write new one, `nginx -t`, `systemctl reload nginx` | B4, B6 | P1 | 1.4 | `nginx -t` ok; Hirico site still 200 | Medium |

### Phase 3. Deployment

| # | Task | Verification | Risk |
|---|---|---|---|
| 3.1 | Copy the merged commit's files to `/opt/hrms` (only after 0.2 diff is resolved; never `.env*`) | Checksums match the commit | Medium |
| 3.2 | `docker compose -f docker-compose.vps.yml build api web` | Build succeeds; needs about 2 GB free RAM/disk | Low |
| 3.3 | `stop worker beat` → `--profile tools run --rm migrate` → `up -d api worker beat web` | Exit 0; containers healthy within 2 min | Medium |
| 3.4 | Health: `curl -fsS https://api.krewoxa.com/health/ready`, `curl -I https://www.krewoxa.com/login` | `ready:true`; 200 with HSTS and CSP | Low |
| 3.5 | Confirm Hirico unchanged (container ids and uptime same as before) | Identical | – |

Rollback: `docker tag hrms-api:pre-<TS> hrms-api:latest` (and web), then
`docker compose -f docker-compose.vps.yml up -d --no-deps api worker beat web`. If a migration
already ran, prefer a forward fix; restore the 2.1 dump only for real corruption.

### Phase 4. Post-deployment verification

Run the post-deployment part of Part 6. Record results with dates.

### Phase 5. Testing release acceptance

- Document limitations for testers: payroll not authoritative; face attendance off; no MFA; no
  alerting (manual checks); data may be reset; mock data only, no real employee PII.
- Confirm Part 1.7 mandatory controls are in place.
- Confirm rollback tags and backup folder exist.
- Owner signs off and invites testers.

Estimated effort: 1-3 working days of changes plus the owner's testing time.

---

## Part 5. Pre-deployment checklist (information needed from the owner)

| # | Question / item | Answer |
|---|---|---|
| Q1 | Output of `04-phase0-vps-checks.sh` and `06-phase1-vps-readonly.sh` | |
| Q2 | Hostinger plan (KVM 2 / KVM 4), current free RAM and disk, Hirico's usage | |
| Q3 | Reuse existing deployment or separate stack? Clean `hrms_prod` or keep `hrms_demo`? | |
| Q4 | Email provider and whether working credentials are already on the server | |
| Q5 | Keep `www/api/storage.krewoxa.com` or use testing subdomains? | |
| Q6 | Admin IP(s) for SSH and the `/v1/platform/` allow-list | |
| Q7 | May testers self-register companies, or only the owner creates them? | |
| Q8 | Is a mobile build part of this testing round (Android/iOS, distribution method)? | |
| Q9 | Where is `PII_MASTER_KEY` kept off the server? (lower priority while data is mock) | |
| Q10 | Let's Encrypt expiry dates for all three names | |
| Q11 | Is the Google Drive backup timer installed and succeeding? | |
| Q12 | Deployed commit or date of last full sync to `/opt/hrms` | |

---

## Part 6. Testing checklist

### 6.1 Before deployment

| Check | Exists today | How |
|---|---|---|
| Web typecheck, vitest, production build | Yes (CI) | CI "Web" job |
| API lint, mypy, boundaries, unit, integration, security | Yes (CI) | CI "API" job |
| Migrations from empty DB, single head, `hrms_app` unprivileged | Yes (CI) | CI migration job |
| Secret scan | Yes (CI) | gitleaks |
| CSP end-to-end | Manual | `cd apps/web && npm run test:e2e:csp` |
| Fresh-DB setup sequence rehearsed locally | **No** | Phase 1.3 |
| Compose change (R-01) rehearsed locally | **No** | Local stack, `docker compose exec api env` |
| Dependency / container vulnerability scan | **No** | `pip-audit`, `npm audit`, Trivy |

### 6.2 After deployment

| Check | Exists today | Expected result |
|---|---|---|
| `GET https://api.krewoxa.com/health/ready` | Documented | `{"data":{"ready":true,...}}` |
| `http://` redirects to `https://` | Documented | 301 |
| HSTS and CSP headers; nonce matches scripts | Documented (`PRODUCTION_DEPLOYMENT.md` §12) | Present; two requests differ |
| `/docs`, `/redoc`, `/v1/openapi.json` | Code | 404 |
| `/metrics` from outside | Code | 404 |
| `/v1/platform/...` from a non-allowed IP | **No** | 403 |
| Ports 5432, 6379, 9000, 9001 from outside (`nmap`) | Checklist §3 | Closed |
| Register company → verification email → platform approve → login | Runbook | Works end to end |
| Login `Set-Cookie` has `Secure`, `HttpOnly`, `SameSite=Lax` | **No** | All three present |
| Token refresh after 15 min access-token expiry | **No** | Session continues |
| Tenant isolation: company B cannot read company A's ids | CI tests | 404 |
| Employee create, CSV import | Runbook | Works; import processed by worker |
| Punch in/out, leave apply/approve | Runbook | Works |
| Document upload 10-15 MB and download | **No** | No 413; download via storage domain |
| Worker processes a task; beat ticks (check logs) | **No** | Task succeeded lines; scheduled task fires |
| Error handling: bad request returns JSON error with `request_id`, no stack trace | Code | As described |
| `docker compose restart` of all HRMS services; data still there | **No** | Healthy; data persists |
| Schema-only backup and restore to a scratch DB | Partial (`database-audit/07`) | Restore succeeds |
| Hirico unchanged | Web deploy doc Step D | Same ids, same uptime |

Never run load or destructive tests against the server.

---

## Part 7. References

- `AGENTS.md`, `apps/web/AGENTS.md`
- `docs/deployment/HOSTINGER_WEB_DEPLOY_FOR_AI.md` (server facts, hard rules, web-only deploy)
- `docs/deployment/HOSTINGER_DEPLOYMENT_RUNBOOK.md`, `PRODUCTION_DEPLOYMENT.md`
- `docs/deployment/HOSTINGER_SELF_HOSTING_ARCHITECTURE.md`, `HRMS_PRODUCTION_READINESS_CHECKLIST.md`
- `docs/infrastructure/database-audit/` (scripts 04 and 06, G-S2, Tier S plan)
- `docs/audits/PAYROLL_BLOCKER_REGISTER.md`, `RELEASE_HARDENING_PHASE_3A_SECURITY_REMEDIATION.md` §17
- `docker-compose.vps.yml`, `.env.prod.example`, `apps/api/env/.env.production.example`
- `apps/api/src/hrms/core/config/settings.py`, `apps/api/src/hrms/app.py`
