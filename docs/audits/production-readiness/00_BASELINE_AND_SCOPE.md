# 00 — Baseline and Scope

**Audit:** Comprehensive production-readiness audit (read-only)
**Date:** 2026-12-13
**Audited commit:** `325f11a2934141aecc632052dc8d99163dcfbfed` on branch `test`
**Auditor:** Claude (AI agent), acting under the audit-only brief. No application code, configuration, migration, database, container or server was changed.

---

## 1. Repository state at the start of the audit

| Item | Observed value | How observed |
|---|---|---|
| Repository path | `/media/varun/varun31/work/staff-spectrum/HRMS` | `pwd` |
| Branch | `test` | `git branch --show-current` |
| HEAD | `325f11a` "fix(web): commit the Shift Rosters Coverage page so it stops 404ing" | `git rev-parse HEAD` |
| Relationship with `origin/test` | 0 ahead / 0 behind (local refs, not re-fetched) | `git rev-list --left-right --count HEAD...origin/test` |
| `origin/main` (local ref) | `885c9c4`. GitHub shows a later auto-merge to `main` at `5d27b8f` on 2026-12-10, so the local `origin/main` ref is stale. No `git fetch` was run during the audit. | `gh run list` |
| Staged changes | None | `git diff --cached --stat` |
| Worktrees | Main checkout at `325f11a [test]`; `../HRMS-vps` at `a6e0793` (detached HEAD: the commit the VPS is believed to run) | `git worktree list` |
| Last CI on HEAD | **CI success** for `325f11a` (run 48543853816, 2026-12-10). One earlier failure on `b00770d` (run 48249850377), fixed by the next commit. | `gh run list -R varunmsaji/HRMS` |

### 1.1 Changes already in the working tree (not made by this audit, preserved untouched)

| File | State | Notes |
|---|---|---|
| `apps/mobile/lib/core/resource/versions_section.dart` | Modified | +7/−1 |
| `apps/mobile/lib/features/attendance/data/policy_repository.dart` | Modified | +7/−2 |
| `apps/mobile/test/versioned_resources_test.dart` | Modified | +12/−1 |
| `package.json` | Modified | adds the `dev:vps` script |
| `docs/audits/web-mobile-parity/PARITY_AUDIT_2026-12-09.md` | Untracked | earlier parity note |
| `scripts/dev-vps-db.sh` | Untracked | runs the local API against the **VPS database** through an SSH tunnel and imports the VPS API's secrets, including `PII_MASTER_KEY`, into the local process. See finding F-08 in the register. |

**Consequence for test evidence:** the mobile results in this audit (`flutter analyze`, `flutter test`) describe the **working tree**, which includes three uncommitted mobile edits. They do not describe HEAD `325f11a` exactly.

### 1.2 Local services observed (none started, stopped or modified by the audit, except the throwaway Redis noted below)

| Service | Port | Treated as |
|---|---|---|
| Docker `hrms-postgres` (postgres:16) | 0.0.0.0:5433 | **Shared dev DB (`hrms_dev`)**. Not touched. |
| Docker `hrms-redis` | 0.0.0.0:6380 | Shared dev Redis. Not touched. |
| Docker `hrms-minio` (pgsty/silo) | 0.0.0.0:9000-9001 | Shared dev storage. Not touched. |
| Docker `nilam-postgres` | 127.0.0.1:5445 | Another project. Not touched. |
| System PostgreSQL 14 | 127.0.0.1:5432 | Another project/system. Not touched. |
| System Redis ×2 (one owned by `ollama`) | 6379 | Another project. Not touched. |
| SSH tunnel to VPS (`-L …15432`) | — | **Not open** at audit time (`pgrep -af "ssh .*-L"`) |
| **Throwaway Redis started by the audit** | 127.0.0.1:16399, no persistence, data dir in the session scratchpad | Used only so the API unit-test suite's autouse fixture (which deletes `ratelimit:*` keys around every test) could not touch any shared Redis. Stopped at the end of the audit. |

### 1.3 Things the audit did **not** do

- No connection to the VPS, production or staging; no SSH; `scripts/dev-vps-db.sh` was **read, not run**.
- No connection to any database: not `hrms_dev`, not anything else. RLS was assessed from migrations and code, not by querying a database.
- No migrations, seeds, `docker compose` commands, `npm ci`, `flutter pub get`, `uv sync` or dependency changes.
- `backups/`, `apps/api/.env` and the other `.env` files were **not opened**: only directory listings were taken.
- No git stage, commit, push, merge, rebase, stash, reset, clean or checkout.

---

## 2. Codebase size (for scale of the audit)

| Part | Files | Lines (approx.) |
|---|---:|---:|
| API source (`apps/api/src`) | 313 `.py` | 121,500 |
| API tests (`apps/api/tests`) | 524 `.py` | 148,000 |
| Alembic migrations | 152 revisions | — |
| Web source (`apps/web/src`) | 703 `.ts/.tsx` | 109,700 |
| Mobile source (`apps/mobile/lib`) | 245 `.dart` | 51,000 |
| Mobile tests (`apps/mobile/test`) | 133 `.dart` | — |

API modules by size (lines): attendance 43,895 · organisation 17,133 · leave 11,516 · employee 10,331 · payroll 9,788 · onboarding 6,766 · automation 3,960 · platform 2,083 · account_invite 1,594 · notification 1,497 · employee_import 1,225 · identity 1,007 · health 204.

At this size a single audit cannot read every line. Section 5 below states which parts were read in depth and which were sampled. Every finding in `19_MASTER_FINDINGS_REGISTER.md` carries its own verification level.

---

## 3. Technology baseline

| Layer | Technology | Version evidence |
|---|---|---|
| API | Python 3.12, FastAPI, SQLAlchemy 2 (async, asyncpg), Alembic, Pydantic 2, Celery + Redis, structlog, prometheus-client, argon2-cffi, PyJWT, cryptography (AES-GCM PII), aioboto3 (S3/MinIO), aiosmtplib, openpyxl, reportlab | `apps/api/pyproject.toml` (lower-bound pins; exact versions in `uv.lock`) |
| API runtime | gunicorn + UvicornWorker, 2 workers default, 60 s timeout; container TZ=UTC; non-root user `hrms` | `apps/api/Dockerfile` |
| Web | Next.js ^16.3.8, React ^18.3.1, TypeScript ^5.7, Vitest ^4.1, Playwright ^1.55, ESLint 9 | `apps/web/package.json` |
| Web runtime | `node:20-alpine` (Node 20 reached end of life on 2026-04-30) | `apps/web/Dockerfile` |
| Mobile | Flutter (CI pins 3.29.2), Dart SDK ^3.7.2, Riverpod, go_router, dio, flutter_secure_storage, camera, google_mlkit_face_detection, geolocator, firebase_messaging | `apps/mobile/pubspec.yaml`, `ci.yml` |
| Database | PostgreSQL 16 (alpine), RLS keyed on `app.company_id` GUC, runtime role `hrms_app` (NOSUPERUSER/NOBYPASSRLS) | compose files, `infra/docker/postgres/init/002_app_role.sh`, migrations |
| Cache/broker | Redis 7 (AOF on in VPS compose) | `docker-compose.vps.yml` |
| Object storage | MinIO-compatible `pgsty/silo` pinned by digest | compose files |
| Face recognition | Optional CompreFace 1.2.0 stack (compose profile) and an in-process open-source embedding/liveness path | `docker-compose.vps.yml`, `modules/attendance/opensource_face` |
| Reverse proxy | nginx 1.27 + certbot in `docker-compose.prod.yml`; **absent from `docker-compose.vps.yml`**, so the VPS must use a host-level proxy that is not in the repo | compose diff |
| Monitoring | Prometheus/Alertmanager/Grafana definitions, `infra/monitoring/hrms_monitor.sh` + systemd units | `docker-compose.monitoring.yml`, `infra/monitoring` |
| Backups | `infra/backup/hrms_backup.sh` (age-encrypted pg dump + MinIO, rclone off-site, restore test into a throwaway container), hourly systemd timer | `infra/backup` |

### 3.1 Deployment topology (as defined in the repo)

```
Internet ──► host nginx (not in repo, VPS) ──► 127.0.0.1:3001 web (Next.js)
                                          └──► 127.0.0.1:8001 api (gunicorn/uvicorn)
api / worker / beat ──► postgres (data net) ──► volume postgres_data
                   ├──► redis (AOF)          ──► volume redis_data
                   ├──► minio (127.0.0.1:9100) ► volume minio_data
                   └──► compreface-* (optional profile, face net)
migrate: one-shot `alembic upgrade head` (profile "tools"), run by hand
```

Compose project name is `hrms-prod`; the untracked `dev-vps-db.sh` calls the same VPS "testing". **Whether the VPS currently holds real customer data could not be determined** (VPS out of scope).

---

## 4. CI/CD baseline (`.github/workflows`)

| Job | What it runs | Blocking? |
|---|---|---|
| `api` | contract-fixture drift check, ruff, ruff format, mypy, import-linter, DB init scripts, `alembic upgrade head`, runtime-role attribute check, RLS harness guard, `tests/unit`, MinIO, `tests/integration` + `tests/security` | Yes |
| `migrations` | 3 migration test files on a disposable Postgres in strict QA mode | Yes |
| `web` | **ESLint (`continue-on-error: true`)**, `next typegen`, `tsc`, Vitest, `next build` | Yes, except ESLint |
| `mobile` | `flutter analyze`, `flutter test` | Yes. **No Android/iOS release build.** |
| `security-scan` | gitleaks (`zricethezav/gitleaks:latest`, unpinned) | Yes |
| `dependency-scan` | `pip-audit`, `npm audit --omit=dev --audit-level=high` | Yes |
| **Not in CI** | Playwright e2e (`apps/web/e2e`, `e2e-csp`), mobile integration tests, any deploy, image build/push, migration on a production-sized copy, performance tests | — |

Triggers: `pull_request` to `main` only. `auto-merge.yml` merges the `test`→`main` PR when CI passes, unless it touches `.github/`, `.gitleaks.toml`, `AGENTS.md`, `CLAUDE.md` or `apps/api/alembic/`. **There is no deployment workflow.** Deployment to the VPS is manual and outside the repo's control.

---

## 5. Audit coverage log (what was examined, and how deeply)

| Area | Depth | Notes |
|---|---|---|
| Git and working-tree state, CI history | Full | commands recorded above |
| CI workflows, Dockerfiles, compose files, nginx, backup scripts | Full read | |
| `core/db/session.py`, `core/db/timeouts.py`, `shared/rate_limit.py`, `tests/isolation_guard.py`, `tests/conftest.py` | Full read | |
| RLS coverage (all 152 migrations vs. all 132 ORM tables) | Automated static scan plus manual follow-up of every exception | script kept in the session scratchpad; results in `07` and `08` |
| Mid-request `commit()` calls (tenant GUC loss risk) | All 21 occurrences inspected | `07` |
| Identity/auth, RBAC, tenancy middleware | Targeted read | `07` |
| Attendance engine, recalculation, period lock | Targeted read of the recalculation (commits `6da358c`, `b00770d`), approval and period-finalise paths | `04`, `05` |
| Payroll calculation | Read the engine docstring, `statutory.py` in full, the `income_tax.py` scope, the lock-inputs and approve paths; **executed** four statutory worked examples against the pure function | `05` |
| Leave | Sampled the approval-chain and reviewer checks (`_get_reviewable`, `approve`), period-open check and reassign. The accrual/carry-forward/encashment code was **not** read line by line | `05` |
| Approvals, notifications, automation, Celery beat | Targeted read | `12` |
| Web app | Route inventory, static checks, sampled components; **no browser rendering** | `09` |
| Mobile app | Inventory, static checks, build config; **no device/emulator run** | `10` |
| Prior audits | Read the 21 Nov readiness review in full; others used as an index and labelled "carried forward" | §6 |

**Not examined at all:** live VPS state, real data, email deliverability, push-notification delivery, real-device behaviour, browser rendering, load or performance measurements, restore of an actual backup.

---

## 6. Relationship to existing audit documentation

About 150 prior audit documents exist (`docs/audits/*`, `docs/audit/`, `docs/blind-audit-2026-10-29/`, `docs/production-readiness/PROGRESS.md`, plus sub-folders for attendance, automation, devops, error handling, mobile readiness, settings UX and parity). This audit does **not** overwrite any of them. It writes only to the new folder `docs/audits/production-readiness/` (confirmed absent before the audit; distinct from the existing `docs/production-readiness/`).

Labels used below:
- **Re-verified at 325f11a**: the claim was checked against today's code in this audit.
- **Carried forward**: relied on, but not re-checked. Treat it as the prior audit's claim, not this audit's.

| Deliverable | Most relevant prior documents | Status of reliance |
|---|---|---|
| 01–03 Inventory/architecture | `docs/audit/HRMS_ARCHITECTURE_INVENTORY.md`, `docs/architecture/*` | Inventory re-built from code |
| 04–06 Workflows | `ATTENDANCE_CROSS_MODULE_SCENARIO_MATRIX.md`, `settings-configuration-ux/INITIAL_SETUP_USER_JOURNEY.md`, `LEAVE_MANAGEMENT_AUDIT_2026-11-16.md`, `PAYROLL_AUDIT_2026-11-16.md` | Re-verified for the paths named in each document; otherwise carried forward |
| 07 Security | `blind-audit-2026-10-29/HRMS_BACKEND_SECURITY_AUDIT.md`, `HRMS_TENANT_ISOLATION_AUDIT.md`, `SECURITY_READINESS_AUDIT.md`, `RELEASE_HARDENING_PHASE_2/3A` | RLS coverage, rate limits, proxy trust, mid-request commits re-verified |
| 08 Database | `docs/audit/HRMS_DATABASE_SCHEMA_AUDIT.md`, `HRMS_MIGRATION_SAFETY_AUDIT.md`, `DATA_INTEGRITY_AUDIT.md` | RLS/migration items re-verified; constraint counts carried forward |
| 09 Web | `COMPANY_ADMIN_UX_AUDIT_2026-11-26.md`, `settings-configuration-ux/*` | Static checks re-run; UX carried forward |
| 10 Mobile | `mobile-production-readiness/*` (8 Dec), `MOBILE_UX_AUDIT_2026-11-15.md` | Build/release items re-verified; UX carried forward |
| 11 Parity | `web-mobile-parity/*` (7–9 Dec), `WEB_VS_MOBILE_PARITY_2026-11-26.md` | Carried forward, spot-checked |
| 12 Jobs | `automation-centre/*`, `blind-audit…/HRMS_BACKGROUND_JOBS_AND_CONCURRENCY_AUDIT.md` | Beat schedule re-read |
| 14 Observability | `error-handling-audit-2026-11-25/*`, `PRODUCTION_OBSERVABILITY_AUDIT.md`, `LOGGING_*` | Error tracking re-verified absent |
| 15 DevOps | `devops-audit-2026-11-25/*`, `RELEASE_HARDENING_PHASE_6_*` | Compose/CI/backups re-read |
| 16 Testing | `FULL_TEST_SUITE_IMPLEMENTATION.md`, `blind-audit…/HRMS_TESTING_AND_CI_AUDIT.md` | Tests re-run where safe |
| 19–22 Verdict | `PRODUCTION_READINESS_REVIEW_2026-11-21.md`, `BETA_PRODUCTION_READINESS_AUDIT_2026-11-11.md`, `PHASE_0_PILOT_READINESS_PLAN_2026-11-18.md` | Every blocker and high item from 21 Nov re-checked (see `19`) |

### 6.1 Differences since the last readiness review (21 Nov 2026)

Re-checked at `325f11a`:

| Prior item | 21 Nov status | Today |
|---|---|---|
| B-1 seed has no environment guard; demo credentials doc in repo | Open | **Still open**: `apps/api/scripts/seed.py` contains no `environment`/`production` check; `docs/development/DEMO_SEED_CREDENTIALS.md` still present |
| B-4 mobile release build | Open | **Still open**: release `signingConfig = signingConfigs.getByName("debug")` (`android/app/build.gradle.kts:37`); `pubspec.yaml` "A new Flutter project.", `version: 0.1.0` |
| B-5 privacy notice / terms | Open | **Still open**: no `privacy`/`terms` route under `apps/web/src/app` |
| B-7 end-to-end pass | Open | **Still open**: Playwright not in CI; no recorded run |
| H-1 per-IP login limits | Open | **Partly fixed**: login is now keyed by IP **and** email (`identity/router.py:46`). Refresh (`:51`), password reset (`:36`) and email verification (`:57`) are still **10/min per IP** |
| H-3 change password | Open | **Still open**: no change-password route found |
| H-2 MFA | Open | **Still open**: no TOTP/MFA route |
| H-6 error tracking | Open | **Still open**: no Sentry/Crashlytics in any manifest |
| H-8 ESLint non-blocking | Open (~120 errors) | **Still open**: 121 errors, 1 warning today (97 are `react-hooks/set-state-in-effect`) |
| H-9 Node 20 EOL | Open | **Still open** |
| "No role-level statement timeouts" | Open | **Partly addressed**: `core/db/timeouts.py` adds per-operation `SET LOCAL lock_timeout/statement_timeout` around specific operations; still no role-wide default |
