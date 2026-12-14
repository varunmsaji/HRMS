# 08 — Database and Data Integrity Audit

**Commit:** `325f11a` · **Date:** 2026-12-13 · **Method:** static reading of the 152 Alembic revisions, ORM models, session and lock code. **No database was connected to and no migration was run.** `alembic heads` was run locally; it reads only the migration files.

---

## 1. Schema at a glance

| Fact | Value | Evidence |
|---|---|---|
| Migration revisions | 152, **single head** `20261208090000` | `alembic heads` (local, file-only) |
| ORM tables | 132, of which 120 carry `company_id` | automated model scan |
| Foreign keys | ≈348 `REFERENCES`/`ForeignKey(` occurrences | grep over migrations |
| Check constraints | ≈254 `CHECK (`/`CheckConstraint(` occurrences | grep over migrations |
| Model-declared indexes | ≈173 | grep over `models.py` |
| Money | Integer minor units (paise) | engineering handbook; `payroll/engine.py` docstring |
| Timestamps | timezone-aware (carried forward) | `docs/audit/HRMS_DATABASE_SCHEMA_AUDIT.md` |
| Tenant-safe composite FKs | e.g. `user_branch_access` → `branch (company_id, id)`; shift composite FK (`20261031090000_shift_tenant_fk`) | migration docstrings |
| Base schema | `scripts/sql/001_init_schema.sql`, run by the first revision; its downgrade raises `NotImplementedError` | first revision |

Counts are textual occurrences, not catalog counts. They indicate density, not an exact constraint inventory.

---

## 2. Tenant integrity

See `07` §4 for RLS. Database-specific points:

- **113 of 120 tenant tables have ENABLE + FORCE RLS** with the `tenant_isolation` policy. The 7 exceptions are deliberate pre-tenant tables (`session`, `refresh_token`, `account_invite`, `onboarding_token`, `email_log`, `email_outbox`, `platform_audit_log`).
- `company` itself is `FORCE ROW LEVEL SECURITY` without a tenant policy (`001_init_schema.sql:464`).
- **No CI catalog assertion** that every table with `company_id` has forced RLS (**F-19**). Earlier documentation (`scripts/sql/002_row_level_security.sql` header) calls for one: "a CI check should eventually enforce 'every new table has RLS enabled'". It does not exist yet. The standalone `002_row_level_security.sql` is not run by any migration (`20260813170000_shift_rules.py:16-18`). It is a stale artefact that could mislead a reader into thinking it is the RLS registry (**P4**).
- Composite `(company_id, id)` parent keys back cross-table tenant consistency for branches and shifts. Whether every child table uses composite FKs was **not** inventoried (carried forward: `blind-audit-2026-10-29/HRMS_STAGE10_SHIFT_COMPOSITE_FK_DESIGN.md`).

---

## 3. Transactions, concurrency and locking

| Mechanism | Evidence | Assessment |
|---|---|---|
| One transaction per request | `core/db/session.py` `get_session`: commit on success, rollback (preserving the original error) on failure, post-commit hooks after commit | Sound |
| Optimistic concurrency | `If-Match`/`version` columns (`shared/if_match.py`; `_chained_version` in `employee/service.py` prevents ABA on effective-dated chains) | Sound |
| Idempotency | Required `Idempotency-Key` on leave adjustments/encashments/applications and payroll adjustments (`tests/conftest.py` `_IDEMPOTENT_PATHS`, `core/idempotency.py`) | Good on those paths; the idempotency table is never purged (F-16) |
| Advisory locks with documented ordering | leave-dates (per employee) → attendance-period-close (shared for leave, exclusive for close/reopen) → leave balance; payroll-finalise per legal entity; pay-adjustment leaf (`docs/engineering-handbook/06-BACKEND-DEEP-DIVE.md:101`) | Good. Bounded by `core/db/timeouts.py::bounded_lock_wait` |
| Statement/lock timeouts | `bounded_waits` sets `SET LOCAL lock_timeout/statement_timeout` around chosen operations | **Partial.** No role-wide default `statement_timeout` or `idle_in_transaction_session_timeout`, so an unguarded slow query can hold locks indefinitely |
| Connection pool | `create_async_engine(..., pool_pre_ping=True)`, default pool (5 + 10 overflow) per process | With 2 gunicorn workers + Celery (concurrency 2) + beat: ≈60 possible connections against Postgres's default 100. Not tuned or measured (**F-27, P3**) |
| Auth cost | 4 queries per authenticated request (user, session, membership, company) plus RBAC lookups | Acceptable at pilot scale; uncached (P3) |

---

## 4. Historical integrity: attendance → leave → payroll

| Rule | Evidence | Status |
|---|---|---|
| A pay run locks its inputs only against a **closed** attendance period, and records that period's id and version | `payroll/service.py:2924-2953` (`closed_period_for_month`, `PayRunInputsUnavailableError`) | Confirmed (source) |
| Period finalise recalculates open days, then refuses on blockers: pending leave, pending regularization, pending OT approval, incomplete attendance, orphan punches, OT integrity, leave balance shortfall, leave/calendar mismatch, work-on-leave unresolved | `attendance/service.py:8796-8852`, blocker codes at `:7860-8252` | Confirmed (source) |
| A period cannot be reopened once a finalised pay run uses it (Decision 15) | `payroll/service.py` `has_finalised_run_for_period` | Confirmed (source) |
| Leave approval checks the attendance period is open | `leave/service.py:3484` `_ensure_period_open` | Confirmed (source) |
| A pay run computes from a snapshot (reproducible; trace per line) | `payroll/engine.py` docstring (ADR-0005) | Confirmed (source) |
| Corrections after finalisation are paid as **arrears** in a later run | `engine.py` "Arrears (Phase 5.5)"; `pay_adjustment`, `pay_run_arrear` tables | Confirmed (source) |

### 4.1 F-12 (P2, Probable): a punch can stay counted on a closed neighbour day after a correction moves it
Commits `6da358c` and `b00770d` recalculate neighbouring days whose punch ownership changed after a regularization. But `_recalculate_neighbours` **skips closed or locked days** (`attendance/service.py`, added in `b00770d`):

```
for target in sorted(dates):
    if await _is_date_closed(...): continue
    ...
    except AttendanceDayLockedError: continue
```

When the neighbour sits in a **closed** period (the night shift of the last day of a closed month, corrected in the new month), the closed day keeps counting a punch that is now also counted on the corrected day. The commit message states this ("a closed or locked day is left as it is"). No reconciliation, warning or arrears adjustment is raised for the skipped day, so worked minutes or OT for that punch can be paid twice. This needs a cross-month night-shift case plus a late correction to occur. **Verification needed:** an integration test with a closed period boundary.

---

## 5. Migration safety

| Item | Evidence | Assessment |
|---|---|---|
| Target resolution | `alembic/env.py:24-28`: `MIGRATIONS_DATABASE_URL` from the OS environment → from `.env` → else the app's `DATABASE_URL` | **No guard** prints or confirms the effective host or database before DDL. A shell with `MIGRATIONS_DATABASE_URL` exported (as `scripts/dev-vps-db.sh` does for the VPS) would migrate that target. `docs/audits/automation-centre/MIGRATION_TARGET_GUARD_PROPOSAL.md` is a proposal only. **F-31, P2.** |
| Online index builds | 1 file uses `CONCURRENTLY` | Most indexes are built inside the transaction and lock writes. Fine at today's data volume; a risk on large tables later (P3) |
| Data backfills in migrations | 13 files contain `UPDATE` backfills; 6 set `lock_timeout`; 4 use `row_security = off` (superuser needed) | Backfills run as one transaction. Unmeasured on large tables (P3) |
| Downgrades | 5 revisions raise on downgrade (including the initial schema). Several downgrades drop data (e.g. `user_branch_access` "the assigned lists are lost") | Rollback means restore-from-backup, not `alembic downgrade` (see `15`) |
| Migration tests in CI | Only `test_attendance_r2_migrations.py`, `test_automation_migration.py` and the guard tests run on a disposable database; the full chain runs `upgrade head` on an empty database in the `api` job | No test upgrades a **populated** copy of production (P2, part of F-05) |
| Migrations require a person to merge | `auto-merge.yml` excludes `apps/api/alembic/` | Good control |
| Deploy ordering | Manual `docker compose --profile tools run migrate` (`docker-compose.vps.yml` `migrate` service) | No automated ordering or verification (see `15`) |

---

## 6. Data lifecycle and retention

- **Soft delete** (`deleted_at`) and versioned/effective-dated rows on organisation and employee data: history is preserved.
- **No purge** for sessions, refresh tokens, notifications, the email log and outbox, idempotency keys or audit logs (**F-16**). Only automation execution history (`automation.run_retention`) and face artefacts (`attendance.run_face_cleanup`, `run_face_deletions`) are cleaned.
- `terminated_company_retention_days = 90` exists in settings (`settings.py:141`). Whether a job enforces it was not traced (**unknown**).

---

## 7. Database risk register

| ID | Risk | Sev | Confidence |
|---|---|---|---|
| F-12 | Closed neighbour day keeps a re-owned punch → possible double count | P2 | Probable |
| F-19 | No CI check that new tenant tables get forced RLS; runtime RLS proven for a subset only | P2 | Confirmed |
| F-31 | No migration target guard; `.env` and exported variables decide the target silently | P2 | Confirmed |
| F-16 | Unbounded growth of auth, notification, email and idempotency tables; no retention | P2 | Confirmed |
| F-27 | Default pool sizes, no role-wide statement timeout | P3 | Confirmed (source) |
| F-26 | 7 tenant-column tables protected only by application code | P3 | Confirmed (design) |
| — | Non-concurrent index builds and in-transaction backfills on large tables | P3 | Source-based, unverified |
| — | Stale `scripts/sql/002_row_level_security.sql` could be mistaken for the RLS registry | P4 | Confirmed |

---

## 8. Limitations
- No live catalog query, so constraint and index counts are textual.
- No query plans or `EXPLAIN` (`docs/audits/automation-centre/QUERY_PLAN_EVIDENCE.md` covers automation only).
- Orphan and duplicate record checks need a populated database and were **NOT RUN**.
