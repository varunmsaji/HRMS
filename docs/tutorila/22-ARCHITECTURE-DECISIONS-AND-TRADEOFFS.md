# 22 — Architecture Decisions, Trade-offs, and Documentation Drift

Two parts: (A) the 15 ADRs in `docs/adr/` checked against the code, with trade-offs and how to defend them; (B) other decisions visible only in code; (C) places where documentation and code disagree.

## A. ADRs vs reality

| ADR | Decision | Implementation status | Evidence |
|---|---|---|---|
| 0001 | Modular monolith, enforced boundaries | ✅ **Implemented** | one deployable; `hrms/modules/*`; `import-linter` in CI (`apps/api/.importlinter`) |
| 0002 | Shared DB + `company_id` + PostgreSQL RLS | ✅ implemented for tenant tables; ⚠️ identity-table coverage unverified; ⚠️ tests mostly run as owner | doc 07 §3, doc 17 §2 |
| 0003 | Effective-dated modelling | ✅ | `employee_assignment`, `*_version` tables, exclusion constraints |
| 0004 | Leave balance = append-only ledger | ✅ | `leave_ledger`; docs say balance is derived |
| 0005 | Payroll inputs snapshotted; finalised runs immutable | ✅ with different shape than the ADR text: snapshot is a JSONB column `pay_run_employee.snapshot` (not a `payrun_input_snapshot` table); immutability migration `20261013090000` | `payroll/models.py:250-272` |
| 0006 | Money as integer minor units + Decimal | ✅ | engine: paise ints; `ROUND_HALF_UP` |
| 0007 | **Separate ingestion service** for biometric punches | 📋 **Not implemented**: `ingestion/routes.py` is a health stub; punches arrive via the main API (`/attendance/punches*`, `/face-punches`). `entrypoints/ingestion.py` simply wraps `create_app()` | doc 01 §7 |
| 0008 | **Generic workflow engine** | 📋 **Not found** — approvals are module-specific (`leave/approval_chain.py`, attendance regularization decision center, overtime actions) | no `workflow*` table in 129 ORM tables |
| 0009 | AI non-blocking with manual fallback | n/a — no generative AI; face verification has no manual fallback *inside* the punch (employee can punch via other sources if policy allows ❓) | doc 11 |
| 0010 | UTC storage; company-timezone business days | ✅ | `shared/timezone.py`, engine; ADR amended 2026-09-15 re rendering |
| 0011 | Statutory rates as data | ✅ | table `statutory_rate`; `statutory.py` takes rates as input; seeded defaults marked unverified |
| 0012 | Outbox for money/compliance events | ⚠️ **Partial**: durable **e-mail outbox** exists (`email_outbox`); post-commit actions are at-most-once (`core/db/post_commit.py`); no generic domain-event outbox/relay table found | doc 06 §3.1 |
| 0013 | FastAPI/Python backend (replaced NestJS plan) | ✅ | `app.py` |
| 0014 | Celery + Redis queue | ✅ | `celery_app.py` |
| 0015 | SQLAlchemy + Alembic | ✅ | doc 07 |

## B. Decisions evident only in code (and how to defend them)

| Decision | Why it's reasonable | Cost / alternative |
|---|---|---|
| **Server clock authoritative for self punches**; schema has no time field | defeats clock tampering and "punch for yesterday" attacks | offline punching impossible (mobile must be online); on-behalf path for corrections |
| **Re-validate user/session/membership/company on every request** | instant revocation and company suspend; no JWT blacklist | ~7–9 queries/request (doc 14); cache with care |
| **JWT access (15 m) + rotating refresh in HttpOnly cookie** | XSS can't steal the long-lived token | CSRF surface minimised via SameSite=Lax + path scope; mobile must emulate a cookie jar (does, via dio) |
| **404 not 403 for cross-tenant ids** | no existence oracle | slightly harder debugging (use logs/events) |
| **Fail-closed everywhere** (empty scope, missing config, rate-limiter down) | safety > availability for HR/payroll data | outages of Redis block logins (503) |
| **Pure calculation engines + stored `engine_version` and snapshot** | explainable, reproducible results; safe recompute | version bumps change historic recomputations; need discipline |
| **Raw-SQL migrations** | full control (RLS, partial indexes, exclusion constraints, triggers) | no autogenerate; reviewers must read SQL |
| **CHECK constraints instead of PG enums** | easy to evolve | migration needed per new value |
| **Web: no state/query library, hand-rolled hooks** | tiny dependency surface | duplication, no cache (doc 05 §1.7) |
| **Web: per-request SSR for CSP nonce** | strict CSP without `unsafe-inline` | no static caching; Node CPU per view |
| **Docker Compose on one VPS** | cost-constrained, simple ops | single point of failure; manual deploys; no autoscaling |
| **Self-hosted MinIO + presigned URLs** | no AWS dependency; private bucket | operate and back up storage yourself |
| **Face: provider port + shadow comparison** | avoid lock-in; measure before switching | more code paths; thresholds uncalibrated |
| **Passive server-side liveness, off by default** | server never trusts client | known attack surface; calibration pending |
| **Advisory locks for cross-row invariants** | simple, no schema changes | cooperative — a new writer that forgets the lock breaks the invariant |
| **Giant service files** (attendance 9k lines) | cohesion within a domain, fewer cross-module calls | review/ownership friction; candidate to split by sub-domain |
| **Auto-merge with protected-path exceptions** | speed with guardrails | CI doesn't cover UI clicks / device runs (documented) |

## C. Documentation drift found (code wins)

| Where | Says | Reality |
|---|---|---|
| `apps/api/env/README.md` | Terraform, SSM/Secrets Manager, GitHub Actions secrets per tier | deployment is Docker Compose on a VPS with env files; no Terraform in repo |
| `docker-compose.prod.yml` header vs `docker-compose.vps.yml` | prod file includes nginx/certbot | VPS file (host nginx) is what comments call "the shared Hostinger VPS" — confirm which is live ❓ |
| `infra/docker/postgres/init/001_extensions.sql` | "enabled per-table in the Prisma migration" | no Prisma; migrations are Alembic |
| `shared/rate_limit.py` docstring | "sliding-window" | implementation is `INCR`+`EXPIRE` fixed window |
| `Settings.database_url` description | asyncpg URL | plain `postgresql://` accepted and rewritten (`ensure_asyncpg_driver`) |
| ADR-0001 | NestJS wording (amended note present) | Python |
| ADR-0005 | `payrun_input_snapshot` table | JSONB `snapshot` column |
| ADR-0007/0008/0012 | services/engines described as decided | not (fully) built |
| README mentions in `docs/README.md` "Sprint 0" | earlier sprint structure | repository has progressed to payroll/face; many `docs/audits/*` are point-in-time |
| Product naming | "Staff Spectrum HRMS" (SMTP name, scripts) vs "Krewoxa" (web title, alerts) | two brand names in code ❓ intentional? |

Treat anything under `docs/audits/`, `docs/sprints/`, `docs/archive/` as **dated evidence**, not current truth.

## D. Defending the architecture in one paragraph
"We chose a modular monolith on FastAPI/PostgreSQL because HR, attendance, leave and payroll are transactionally coupled and the team is small; we enforce module boundaries with import-linter, tenant isolation with Postgres RLS behind an explicit `company_id` predicate and a restricted runtime role, and correctness with pure, versioned calculation engines whose inputs and rule versions are stored with every result. We favour fail-closed security (server-authoritative time, per-request revalidation, 404 for foreign ids) and make background work idempotent so a single VPS with Celery can be operated safely. The known costs are per-request auth round-trips, a single-node deployment, and some documentation lag — all tracked in docs 12, 14 and 22."
