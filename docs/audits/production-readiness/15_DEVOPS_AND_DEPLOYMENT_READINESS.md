# 15 — DevOps and Deployment Readiness

**Commit:** `325f11a` · **Date:** 2026-12-13 · **The VPS was not accessed.** Everything about the live server is UNKNOWN.

## 1. CI/CD
| Item | State | Evidence |
|---|---|---|
| Trigger | PRs to `main` only (no CI on push to `test` without a PR) | `ci.yml` `on.pull_request` |
| Required checks | API (lint, types, boundaries, unit, integration, security), migrations, web (types, tests, build), mobile (analyze, test), gitleaks, dependency audit | `ci.yml` |
| Non-blocking | ESLint (`continue-on-error`) | F-24 |
| Absent | Playwright, mobile release build, image build/push, deploy, migration on a populated copy | F-05, F-01, F-17 |
| Merge | `auto-merge.yml` merges on green unless sensitive paths changed (human merge for `.github/`, `.gitleaks.toml`, `AGENTS.md`, `CLAUDE.md`, `apps/api/alembic/`) | good control |
| Branch protection | Local pre-push hook refuses pushes to `main` (AGENTS.md). GitHub branch protection settings **not checked** (needs admin API) | Unknown |
| Bypass | Auto-merge relies on CI success; the CI workflow itself can only be changed through a human-merged PR | good |
| Pinned actions | `actions/*@v4`, `setup-uv@v5`, `flutter-action@v2` (tags, not SHAs); gitleaks image `:latest` | P3 (F-28) |
| Last result | CI success on `325f11a` (2026-12-10); one failure on `b00770d` fixed by the next commit | `gh run list` |

## 2. Docker and infrastructure
| Item | State |
|---|---|
| API image | Multi-stage, python 3.12-slim, `uv sync --frozen`, non-root uid 1000, TZ=UTC, HEALTHCHECK on `/health/live`, liveness model asset verification at build. **Good.** |
| Web image | node 20-alpine (EOL, F-18) |
| Compose (VPS) | `restart: unless-stopped`, healthchecks on postgres/redis/minio/worker, JSON log rotation 10 MB × 5, loopback-only ports (8001, 3001, 9100), separate networks (data/edge/face), Redis AOF on |
| Missing | Memory/CPU limits; beat healthcheck; immutable image tags (`${IMAGE_TAG:-latest}`); reverse proxy and TLS in compose (VPS uses an unversioned host proxy) |
| Postgres tuning | Stock image settings (carried forward H-4) |
| Single host | All services on one VPS; no replica (RPO ≈ backup interval) |

## 3. Production configuration safety
- Boot guard refuses weak secrets, empty CORS, missing S3 and the logging email sender in production (`settings.py:748-800`).
- `env/.env.production.example` documents variables. Real values are on the VPS (not reviewed).
- `TRUSTED_PROXY_HOSTS=172.16.0.0/12` (example) is required for real client IPs; misconfiguring it would make every request appear to come from the proxy, which turns F-03 into a total lockout.

## 4. Database operations
| Item | State |
|---|---|
| Backups | `infra/backup/hrms_backup.sh`: hourly (systemd timer, `Persistent=true`), globals + per-database dumps, MinIO volume, **age encryption**, rclone off-site with tiered retention (hourly 2 d … yearly 7 y), flock, healthcheck pings, **automated restore test into a throwaway container** with row-count checks over key tables. **Well designed.** |
| Installed / working on VPS? | **UNKNOWN** (F-06). `backups/GOOGLE_DRIVE_BACKUP_DETAILS_2026-11-10.md` exists (not opened) |
| Key escrow | No evidence of offline escrow of `PII_MASTER_KEY`, JWT secrets or the age identity (F-06) |
| Point-in-time recovery | None (dump-based only) |
| Migrations | Manual `migrate` service; no target guard (F-31); no pre-migration backup step enforced |

## 5. Deployment safety
| Concern | Assessment |
|---|---|
| Zero downtime | No: `docker compose up` replaces containers in place |
| Migration ordering | Manual; expand/contract discipline not enforced; several downgrades drop data |
| Rollback | No documented, rehearsed procedure; images tagged `latest` by default (F-17) |
| Frontend/API compatibility | Web and API deploy together on one host; mobile clients in the field have no minimum-version gate (F-01) |
| Maintenance mode | None found |

## 6. DevOps gaps (also listed in `19`)
F-06, F-17, F-18, F-31, F-14, F-28, plus unknown live-server state. Prior detailed plan: `docs/audits/devops-audit-2026-11-25/DEVOPS_DETAILED_IMPLEMENTATION_PLAN.md` (carried forward).
