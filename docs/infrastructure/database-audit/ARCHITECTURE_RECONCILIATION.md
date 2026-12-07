# Architecture Reconciliation (revision 3, 2026-11-28: schema-only scope, Tier S approved in principle)

**Scope change from the owner:** the database holds **mock/test data only**. It is not to be preserved. The goal now is to be able to **recreate the HRMS database structure on demand**. Real-employee disaster recovery is a *future* requirement, kept below as Tier F and explicitly not in scope today.

Sources: the 10 Nov self-hosted plan (A), `HRMS_BACKUP_AND_DISASTER_RECOVERY.md` (B), my earlier audit/plan (C), Phase 0/1 reports, and this phase's measured tests (see `DATABASE_RECOVERY_GAPS.md`).

## 1. Two tiers, clearly separated
| | **Tier S: Structure recovery (NOW)** | **Tier F: Full disaster recovery (FUTURE, when real employee data exists)** |
|---|---|---|
| Purpose | Rebuild an *empty, correct* HRMS database | Recover real business data with minimal loss |
| Data in backups | **None** (schema, roles, grants, migration state, a whitelisted reference catalogue only) | All data, encrypted |
| Frequency | Daily, plus on every migration/deploy | Hourly dumps → add WAL/PITR |
| RPO | n/a (schema is also in Git) | ≤ 1 h now; ≤ 5 min with pgBackRest |
| Secrets in backup | **Never** (no role passwords, no env files, no `PII_MASTER_KEY`) | Env files/PII key escrowed separately (vault, two custodians), not in the same bucket |
| Offsite | Yes, small (< 1 MB per run) | Yes, immutable (B2/R2 Object Lock) |
| Verification | Rebuild + restore into a no-network container, compare to baseline | Weekly offsite restore + decrypt PII + game day |
| Status | **Designed, tested in rehearsal this phase; not deployed** | A, B plans; deferred until the trigger below |

**Trigger to start Tier F:** the first real company or first real payroll/attendance data. Until then Tier F items (pgBackRest, B2 Object Lock, key escrow drills, data-restore drills, dedicated VPS) are *not* needed for data safety, but see the existing-system note in §5.

## 2. Key finding that shapes the design: Git is the source of truth, the dump is a safety net
| Evidence (all measured) | Meaning |
|---|---|
| 149 migration files tracked in Git = 149 on disk, **one head** (`20261125090000`), one base, **0 merge revisions**, 0 untracked/ignored files | Migration history is complete and linear |
| Bare Postgres + `alembic upgrade head` **fails at revision 41** (`role "hrms_app" does not exist`) | **Migrations alone cannot build the DB.** They depend on `infra/docker/postgres/init/001_extensions.sql` and `002_app_role.sh`, which run only on a fresh Docker data volume |
| Init scripts + `alembic upgrade head` on empty PG16 → success; **130 tables, 448 indexes, 235 functions, 9 triggers, 110 RLS policies, 741 constraints, 366 FKs, 3 extensions** | Clean build works |
| Same counts in the live dev DB; after normalising how PostgreSQL prints CHECK constraints, schema text differs by **one line** (`COMMENT ON SCHEMA public IS ''`) | **No essential schema object is missing from migrations.** Nothing was created by hand in dev |
| ACLs differ: dev gives `hrms_app` UPDATE/DELETE on `audit_log, leave_ledger, leave_application_action, leave_year_end_run, platform_audit_log, email_log, idempotency_key`; the migration-built DB gives INSERT/SELECT only (and no DELETE on `idempotency_key`). Dev also has `REVOKE USAGE ON SCHEMA public FROM PUBLIC`; the clean build does not | **The migrations are right and the live dev DB has drifted.** Backing up a live DB would preserve that drift |
| `alembic check` reports 129 "removed tables" and 266 "removed indexes" | ORM metadata covers almost no tables, so **`alembic check` is unusable as a drift detector** here. Use schema diff instead |
| Clean build leaves `permission` at 17 rows (dev 72) and `plan`, `plan_feature`, `statutory_*` empty | **Re-analysed in revision 3 (§3):** only `permission` and `plan`/`plan_feature` are *global* reference data. `statutory_rate` and `statutory_leave_minimum` carry `company_id` (RLS) and are per-company configuration, so they are **not** part of a global bootstrap. `plan` is functionally required (see §3) |

**Design rule that follows:** *recreate* from Git (init scripts + migrations + a production-safe reference seed); use the schema-only dump to *verify* the rebuild, to *drift-check* the live DB, and as a fast restore path. Do not treat a dump of the live DB as authoritative.

## 3. Tier S target architecture
### 3.1 Two recovery paths (both tested this phase)
- **Path A: rebuild from Git** (primary): fresh volume → init scripts (extensions, `hrms_app` role) → `alembic upgrade head` → reference seed → set role passwords from the vault. Tested: 149 migrations ran cleanly on an empty server. *Reference-seed step and the standalone role/extension bootstrap are not yet implemented (G-S1, G-S2).*
- **Path B: restore snapshot** (fast, and also the check that Path A matches reality): empty server → `globals.sql` (roles, attributes, per-role settings, **no passwords**) → `createdb` → `pg_restore` of `schema.dump` → `alembic_state.sql` (one row) → set passwords. Tested end to end in a `--network none` container.

### 3.2 What each Tier S backup run contains
| File | Contents | Data? |
|---|---|---|
| `schema.dump` (`pg_dump -Fc --schema-only`, per database) | tables, columns, types, PK/FK/unique/check/exclusion constraints, indexes, sequences, views, functions, triggers, RLS enablement **and policies**, GRANT/REVOKE, ownership, extensions, comments | **0 `TABLE DATA` entries (verified)** |
| `globals.sql` (`pg_dumpall --globals-only --no-role-passwords`) | roles and attributes (`hrms` superuser, `hrms_app` NOSUPERUSER/NOBYPASSRLS), memberships, per-role settings | passwords absent (0 matches) |
| `alembic_state.sql` | the single `alembic_version` row | 1 row of metadata |
| `reference/permission.sql` *(proposed, whitelist)* | permission catalogue (codes/descriptions, no business data) | reference only |
| `manifest.json` | object counts, alembic head, git commit, PG version, SHA-256 of each file, timestamp | none |
| `SHA256SUMS` | checksums | none |
Measured size: schema 608 KB, set < 1 MB; backup took 0.3 s; restore + verification 2 s.

### 3.3 Storage, retention, alerts
| Item | Proposal |
|---|---|
| Local | `/var/backups/hrms/schema/` (0700), daily + pre-migration snapshot; keep 30 daily |
| Offsite | Same rclone remote (Google Drive today) under `schema/`; keep 30 daily + 12 monthly. At < 1 MB this is < 50 MB total |
| Encryption | `age` to the existing recipient (+ second recipient). The set holds no secrets or personal data, but exposes policy logic and role names, and encryption is nearly free |
| Integrity | SHA-256 per file and for the archive; `pg_restore --list`; **0 `TABLE DATA`** assertion (fails the run if data sneaks in); manifest counts compared to the previous run |
| Verification | Daily: restore into a throw-away container and diff counts and canonical schema against the source (the exact test run here) |
| Drift check | Compare live ACLs/policies with the baseline built from Git (CI builds a clean DB and stores the canonical snapshot). Alert on any difference |
| Alerts | Reuse existing `OnFailure=hrms-alert@.service`, `hrms_monitor.sh` backup-age check (>26 h), optional dead-man ping. Add: "snapshot contains data" and "drift detected" |
| Scheduling | systemd timer (as today), UTC |
| Recovery doc | `RECOVERY-SCHEMA.md` with Path A and B commands (draft in PHASE_1_RECOMMENDATIONS) |

## 4. What happens to the existing hourly *data* backups
`infra/backup/hrms_backup.sh` (hourly, encrypted, Drive, with daily restore test and MinIO and env-file copies) was built for the Tier F case. Under the new scope it archives **mock data hourly to Drive** and the env files (secrets) daily. Recommendation, **needing your approval, not done**: (1) leave it untouched until the Tier S job exists and is verified; (2) then pause the data tiers (keep the schema job) so no mock/PII-like data is copied offsite; (3) keep the *script and timer in Git* as the Tier F starting point; (4) **do not delete existing backups or volumes** (as you instructed): retire them only by expiry. If you prefer a clean break, only after you confirm.

## 5. Reconciliation with plans A and B (kept from the previous revision, re-scoped)
| Topic | A (10 Nov) | B (DR doc) | Decision now |
|---|---|---|---|
| Logical dumps | hourly, encrypted, 3-2-1 | nightly safety net | **Tier S daily schema-only now; Tier F hourly data later** |
| pgBackRest / WAL / PITR | before first real pilot | production tier | **Deferred to Tier F trigger; do not build** |
| Offsite | B2 Object Lock | other provider | **Drive is adequate for Tier S** (small, no sensitive data, recreatable from Git). B2/R2 at Tier F |
| Local retention | 48 h hourly + 7 daily | 7 local | **Tier S: 30 daily.** Tier F: 48 h + 14 daily |
| Restore test cadence | weekly offsite | weekly separate machine | **Tier S: daily automatic**, cheap (2 s) |
| Clean `hrms_prod` cutover with checksums | planned | — | **Still the right structural step** and is now trivial: Path A builds it. Mock `hrms_demo` is simply abandoned |
| Dedicated VPS | before real data | — | **Tier F trigger**, not Tier S |
| Roles (`hrms_migrator`, `hrms_backup`, `hrms_dba_*`) | proposed | — | Adopt with the clean `hrms_prod` build; Tier S backup only needs `pg_read_all_settings`-level schema access, but uses `hrms` today |
| Key custody (age key, `PII_MASTER_KEY`) | escrow both | two custodians | **Tier S needs neither.** Matters again at Tier F (mock PII is irrelevant). Still add a second age recipient when convenient |
| My earlier "move DB to own Compose project" | — | — | **Defer**; low value for empty-structure recovery |

## 6. Open decisions for you
1. Approve Tier S as designed (§3), including: the whitelisted `permission` reference file, the `0 TABLE DATA` guard, and 30-day retention.
2. Approve (later, after Tier S is live) pausing the hourly data tiers (§4).
3. Which reference tables are "required for HRMS to function"? My evidence: `permission` (72 rows needed; only 17 from migrations); probably `plan`/`plan_feature` (seeded by `seed_plans.py`); `statutory_rate` and `statutory_leave_minimum` (empty in a clean build; origin not confirmed). I need you to confirm which are real reference data vs mock.
4. Do you want a code-owned, idempotent production bootstrap (permissions, plans, statutory defaults, first platform admin) so Path A is complete? That is a code change, so it needs your approval.

## 7. Revision 3: what changed after your approval in principle
### 7.1 Production verification (Phase 1 of your instructions): **NOT OBTAINED**
The read-only VPS command (the approved scripts, output captured locally) was refused by the permission layer on three attempts, including after your written authorisation, so **no live production fact was collected**. I did not try alternative routes. All nine questions are therefore open:
| # | Question | Status | Last known (10 Nov note, 18 days old, not current) |
|---|---|---|---|
| 1 | PostgreSQL containers/databases | NOT VERIFIED | one `postgres:16-alpine` container; DBs `hrms_demo` (117 MB), `hrms_prod` (15 MB), `postgres`. Separate Hirico DB (pgvector) |
| 2 | DB the API/workers use | NOT VERIFIED | `hrms_demo` |
| 3 | Active DB name | NOT VERIFIED | `hrms_demo` |
| 4 | Alembic revision | NOT VERIFIED | `hrms_demo` `20261108090000`; `hrms_prod` `20261105090000` (repo head is `20261125090000`) |
| 5 | Roles/privileges | NOT VERIFIED | `hrms` super+BYPASSRLS; `hrms_app` plain; `hrms_app` had UPDATE/DELETE on 6 append-only tables (drift) |
| 6 | RLS/append-only vs Git | NOT VERIFIED | 104/124 tables RLS; drift as above |
| 7 | Databases in backup config | NOT VERIFIED | repo example `"hrms_demo hrms_prod"` |
| 8 | Schedule, history, storage | NOT VERIFIED | hourly timer, local `/var/backups/hrms`, Drive; one good run documented on 10 Nov |
| 9 | Disk space | NOT VERIFIED | 100 GB disk, 82 GB free |
Run `06-phase1-vps-readonly.sh` (read-only; prints database *names* only, never URLs, passwords or env values) and give me the output; or add an allow rule for that exact ssh command. **No cutover, backup-list change or production design decision should rest on the 10 Nov data.**

## 3. Reference-data design (Phase 2)
| Catalogue | Verified purpose | Global or tenant? | Owner of truth | Decision |
|---|---|---|---|---|
| `permission` | RBAC permission codes (`domain`, `code`, description) | **Global** | code constants per module; created lazily by `register_company` via `get_or_create_permission` | Include in bootstrap (explicit, idempotent upsert, never delete) so the catalogue exists before the first company |
| `plan` | subscription plan catalogue | **Global** | `hrms/seed/plan_catalogue.py` | **Include; required**: `register_company` silently skips the subscription if the `FREE` plan is absent |
| `plan_feature` | per-plan feature flags and seat limit (`EMPLOYEE_SEATS`) | **Global** | same module | Include |
| `statutory_rate` | PF/ESI effective-dated rates | **Per company** (`company_id`, RLS) | `DEFAULT_STATUTORY_RATES` in payroll code; lazy `ensure_defaults(company_id)` | **Exclude** from global bootstrap (already self-seeding per company) |
| `statutory_leave_minimum` | per-state leave minimums | **Per company** (RLS) | tenant users | **Exclude** |
No demo companies, users, employees or mock rows are seeded. Role/permission grants per company stay in `register_company`. Fresh-install prerequisites (extensions, `hrms_app`) move from Docker-only init to version-controlled bootstrap SQL callable on any PostgreSQL. Full file list, execution order and versioning: `07-TIER-S-IMPLEMENTATION-PLAN.md`.

## 8. Privilege drift (Phase 3) and Schema-only backup (Phase 4)
- **Drift cause:** the re-runnable `002_app_role.sh` contains a blanket `GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES` and default privileges that give DELETE/UPDATE to every new table. In dev all seven REVOKEd tables show the identical `arwd` ACL, which only a later blanket grant can produce. The trigger event in dev is unknown. Fix = one idempotent `apply_grants.sql` that grants then REVOKEs from a single append-only list, a verifier, and (optional) immutability triggers. Rebuild into a **new** dev database `hrms_dev_v2`; the existing one is not touched until you approve the procedure (`07` §4).
- **Backup design finalised** (daily, encrypted, checksummed, no-data guard, no secrets, local + Drive, 30 days, restore-tested, alerts): `07` §5. The hourly job is unchanged and stays so until the replacement has soaked 7 days and you approve.
