# Database Recovery Gaps (revision 3, 2026-11-28: schema-only scope)

Status: PASS / FAIL / PARTIAL / NOT TESTED. Severity: Critical / High / Medium / Low / Info. Confidence: High = measured this phase or read from code. All tests ran in disposable containers with **no external network**, mock/empty data only, nothing in production touched.

## 1. Test results: Tier S (structure recovery)
### 1.1 Alembic audit
| Test | Status | Evidence |
|---|---|---|
| All migrations in Git | **PASS** | 149 `.py` tracked = 149 on disk; no untracked/modified files under `apps/api/alembic` |
| Single head | **PASS** | head `20261125090000`, base `20260803124757`, 0 merge revisions |
| Clean DB from migrations alone (bare Postgres) | **FAIL** | stops at revision 41: `role "hrms_app" does not exist` (`GRANT … TO hrms_app`). 12 migrations reference `hrms_app`; none create it |
| Clean DB from init scripts + migrations | **PASS** | 149 upgrades, exit 0, ~1 s; `alembic current` = head |
| Extensions in migrations | **FAIL (by design)** | 0 migrations create extensions; `001_extensions.sql` (Docker init) does |
| Built schema vs live dev schema | **PASS (structure)** | Object counts identical (130 tables, 448 indexes, 235 functions, 9 triggers, 110 policies, 741 constraints, 366 FKs, 3 extensions, 0 views, 0 sequences). Canonical text diff = 1 line (`COMMENT ON SCHEMA`). **No essential schema object is missing from migrations** |
| Built ACLs vs live dev ACLs | **FAIL (dev drift)** | see G-S3 |
| `alembic check` as drift detector | **FAIL (unusable)** | reports 129 removed tables / 266 removed indexes because ORM metadata does not model most tables |
| Reference data produced by migrations | **PARTIAL** | `permission` 17 of 72 rows; `statutory_rate`, `statutory_leave_minimum`, `plan`, roles: 0 (see G-S2) |

### 1.2 Schema-only backup and restore (path B)
| Test | Status | Evidence |
|---|---|---|
| Backup contains no table data | **PASS** | `pg_restore -l` shows 0 `TABLE DATA`; only `alembic_version` (1 row) in `alembic_state.sql` |
| Backup contains no secrets | **PASS** | `globals.sql` has 0 password/hash matches (`--no-role-passwords`) |
| Restore into `--network none` container (empty server, no init scripts) | **PASS** | globals → `createdb` → `pg_restore --exit-on-error` → state: all exit 0; 1.95 s total; `network=none ports={}` |
| Object counts restored = source | **PASS** | all 10 categories MATCH (incl. RLS enabled 110, forced 111) |
| Canonical schema + ACL diff, source vs restored | **PASS** | 0 differing lines |
| Roles | **PASS** | `hrms` superuser/BYPASSRLS; `hrms_app` NOSUPERUSER, NOBYPASSRLS, NOCREATEDB, can LOGIN, no password until set |
| Ownership | PASS | 0 public tables not owned by `hrms` |
| Runtime permissions | **PASS** | `hrms_app` has SELECT on all 130 tables, no CREATE on `public`, USAGE yes |
| Append-only protections | **PASS** | UPDATE/DELETE/TRUNCATE all false for `hrms_app` on `audit_log, leave_ledger, leave_application_action, platform_audit_log, email_log, leave_year_end_run`; DELETE false on `idempotency_key`; live `DELETE FROM audit_log` as `hrms_app` → `permission denied`; immutability triggers present on `email_log`, `platform_audit_log` |
| RLS policies / tenant isolation configuration | **PASS (configuration)** | 110 policies restored. Control test as `hrms_app`, tenant context A: insert for company B → `new row violates row-level security policy`; insert for company A passes RLS and only then hits a NOT NULL constraint; 0 rows persisted. Isolation of *data* cannot be shown with no data (proved on dev data in the previous phase) |
| Triggers, functions, indexes | **PASS** | 9 / 235 / 448 match |
| Alembic state after restore | **PASS** | `alembic current` = `20261125090000 (head)`; `alembic upgrade head` = 0 migrations run |
| Application initialisation against restored empty schema | **PASS (partial scope)** | the app's own SQLAlchemy engine/session connected as `hrms_app` (not superuser), queried `company` (0 rows) and set the tenant context. **The full FastAPI app was not started** (needs Redis/MinIO config), so health endpoints, workers and seed flows are NOT TESTED |
| Reference data present after restore | **FAIL** | `permission` = 0 rows after a schema-only restore (and 17 even after Path A) |
| Role passwords / DATABASE_URL | NOT TESTED against real secrets | procedure: set from vault; not in backups by design |
| Offsite upload, encryption with age, retention, failure alerts for the *new* job | **NOT TESTED** | job does not exist yet; existing system covers data backups only |

Timings (tiny schema, indicative only): backup 0.3 s; Path B restore 2 s; Path A build 1–2 s.

## 2. Gaps
| ID | Gap | Evidence | Conf. | Severity | Required action |
|---|---|---|---|---|---|
| G-S1 | **Migrations are not self-contained**: need the Docker init scripts first (role `hrms_app`, extensions). On a non-Docker or already-initialised volume a rebuild fails or omits them | bare-PG run failed at rev 41 | High | **High** | Provide one idempotent bootstrap step (`infra/database/bootstrap.sh` or SQL) that creates extensions + roles, called by the deploy/recovery runbook before `alembic upgrade head`. Document it. Needs approval (new file) |
| G-S2 | **Required global reference data is not created by migrations**: `plan`/`plan_feature` (required: registration silently skips the subscription without `FREE`) and `permission` (lazy, incomplete until the first registration: 17 of 72). Seeders exist (`plan_catalogue.py`, demo `seed_b1_foundation`) but only run through manual scripts. `statutory_rate` / `statutory_leave_minimum` are **per-company**, self-seeded (`ensure_defaults`) or tenant-entered, so they are not a gap | `service.py:865`, table structure, `payroll/service.py` | High | **High** | Code-owned idempotent `reference_bootstrap` for `permission`, `plan`, `plan_feature` only (`07` §2.2). Exclude statutory tables |
| G-S3 | **ACL drift in dev, cause identified:** `002_app_role.sh` has a blanket `GRANT … UPDATE, DELETE ON ALL TABLES` and is documented as re-runnable; default privileges also grant `arwd` to every future table. In dev all 7 tables (`audit_log`, `leave_ledger`, `leave_application_action`, `leave_year_end_run`, `platform_audit_log`, `email_log`, `idempotency_key`) show identical `arwd`. Only `email_log` and `platform_audit_log` are also protected by triggers, so five tables rely on REVOKE alone | dev ACL and default-ACL queries; init script | High (mechanism); Low (which event triggered it) | **High** | Remove blanket grant from the re-runnable script; `apply_grants.sql` (grant then REVOKE from one list) + verifier; rebuild dev into `hrms_dev_v2` after approval; optional immutability triggers |
| G-S4 | `REVOKE USAGE ON SCHEMA public FROM PUBLIC` exists in dev but in neither init scripts nor migrations | schema/ACL diff | High | Low | Decide whether it is wanted; if yes, add to bootstrap |
| G-S5 | `alembic check` cannot detect drift here | 129 false "removed tables" | High | Medium | Use the canonical schema-diff job (built vs live) in CI/monitor |
| G-S6 | The existing backup system still copies **mock data hourly** to Drive plus env files (secrets) daily, now contrary to the stated scope | `hrms_backup.sh` | High | Medium (data minimisation) | After Tier S is live and verified, pause data tiers (approval). Keep existing backups (not deleted) |
| G-S7 | No Tier S job, timer, retention, offsite step or alert exists | repo | High | High until built | Build per `ARCHITECTURE_RECONCILIATION.md` §3 after your approval |
| G-S8 | The first operator account (`create_platform_admin.py`) and tenant creation are manual steps not in any recovery runbook | scripts | Medium | Medium | Add to `RECOVERY-SCHEMA.md` |
| G-S9 | Role passwords are intentionally not backed up; recovery needs `hrms` and `hrms_app` passwords (and matching `DATABASE_URL`) from a vault | globals design | High | Medium | Record where they live (vault), test once |
| G-S10 | pg_dump `--schema-only` of a **live** DB takes `ACCESS SHARE` locks briefly; harmless, but run off-peak | Postgres behaviour | Medium | Low | Daily 05:30 IST slot is fine |
| G-S11 | Schema snapshots are version-sensitive: restore with the same major (16) or newer | pg_restore rules | High | Low | Record PG version in manifest (planned) |
| G-S12 | FORCE RLS set on `company` (RLS not enabled) is a no-op; 7 tables with `company_id` have no RLS by design | restored catalog | High | Info | none |

## 3. Carried over, now **deferred to Tier F** (real employee data)
| ID | Item | Why deferred |
|---|---|---|
| F-1 | Real Drive backup never downloaded/decrypted; laptop has no rclone config | Concerns data backups of mock data. Revisit before real data. Tier S set needs no key and is trivial to recreate |
| F-2 | age key custody and `PII_MASTER_KEY` escrow unproven; single recipient | PII is mock. Mandatory at Tier F |
| F-3 | PII decryption after restore NOT TESTED | same |
| F-4 | No WAL/PITR; RPO ≤ 1 h | needed for real payroll |
| F-5 | Drive offsite lacks Object Lock / write-only key | acceptable for schema-only; not for real data |
| F-6 | RTO never measured at production size | meaningful only with real data volume |
| F-7 | VPS-side evidence (timers, history, disk, DB names) still unobtained; the 10 Nov plan states disk 100 GB (82 GB free), `hrms_demo` live | needed to confirm Tier S deployment target (which DB names to snapshot) |
| F-8 | Dedicated VPS, DB in own Compose project, hrms_migrator/backup roles | structural, not required to recreate an empty schema |
| F-9 | CompreFace embeddings backup | biometric data, mock today |
| F-10 | Restore test does not run grants/RLS/append-only checks as `hrms_app` in the existing script | Tier S job will include these (this phase's checks) |

## 4. Coverage matrix: "what can we recreate today?"
| Asset | Recreatable now? | How |
|---|---|---|
| Tables, columns, types, constraints, indexes | **Yes** | Path A or B (tested) |
| RLS enablement and policies | **Yes** | tested |
| Functions, triggers, extensions | **Yes** | tested (extensions need bootstrap) |
| Roles and their attributes | **Yes** | `globals.sql` or init script (tested); passwords from vault |
| GRANTs / append-only restrictions | **Yes via Path A or B; NO from a dump of the drifted dev DB** | G-S3 | **ACL drift in dev, cause identified:** `002_app_role.sh` has a blanket `GRANT … UPDATE, DELETE ON ALL TABLES` and is documented as re-runnable; default privileges also grant `arwd` to every future table. In dev all 7 tables (`audit_log`, `leave_ledger`, `leave_application_action`, `leave_year_end_run`, `platform_audit_log`, `email_log`, `idempotency_key`) show identical `arwd`. Only `email_log` and `platform_audit_log` are also protected by triggers, so five tables rely on REVOKE alone | dev ACL and default-ACL queries; init script | High (mechanism); Low (which event triggered it) | **High** | Remove blanket grant from the re-runnable script; `apply_grants.sql` (grant then REVOKE from one list) + verifier; rebuild dev into `hrms_dev_v2` after approval; optional immutability triggers |
| Alembic state | **Yes** | tested |
| Permission catalogue / plans / statutory defaults | **No (partial: 17/72)** | G-S2 | **Required global reference data is not created by migrations**: `plan`/`plan_feature` (required: registration silently skips the subscription without `FREE`) and `permission` (lazy, incomplete until the first registration: 17 of 72). Seeders exist (`plan_catalogue.py`, demo `seed_b1_foundation`) but only run through manual scripts. `statutory_rate` / `statutory_leave_minimum` are **per-company**, self-seeded (`ensure_defaults`) or tenant-entered, so they are not a gap | `service.py:865`, table structure, `payroll/service.py` | High | **High** | Code-owned idempotent `reference_bootstrap` for `permission`, `plan`, `plan_feature` only (`07` §2.2). Exclude statutory tables |
| First platform admin | Manual | G-S8 |
| MinIO documents, Redis, CompreFace | Not covered (not DB structure) | Tier F |

## 5. Revision 3 additions
| ID | Gap | Evidence | Conf. | Severity | Required action |
|---|---|---|---|---|---|
| G-S13 | **Production verification not obtained.** The approved read-only VPS inspection was refused by the permission layer three times; all 9 verification questions are open (live DB, API target, alembic, roles/ACL, RLS, backup list/history/storage, disk) | refusals this session | High | **High (blocker for cutover and backup list)** | Run `06-phase1-vps-readonly.sh` and share output, or allow that ssh command |
| G-S14 | `BACKUP_DATABASES` correctness against the live DB is unverified; `hrms_demo` was the live DB on 10 Nov | Phase 0 | Medium | High | Resolve with G-S13; implement the live-DB guard |
| G-S15 | The preflight failure mode is cryptic (`role "hrms_app" does not exist` at revision 41) | measured | High | Medium | `preflight.sh` and optional `env.py` hook |
| G-S16 | Two permission tuples are inline in `register_company` rather than in a constants module, so a catalogue sync from constants alone would miss them | `service.py` calendar permission block | High | Medium | Move into `organisation/permissions.py` as part of S2 (code change, needs approval) |
| G-S17 | `statutory_leave_minimum` has no defaults and `statutory_rate` defaults are created lazily only when payroll code runs, so a brand-new company has none until then | code | Medium | Info | Documented ownership; no bootstrap needed |
| G-S18 | New append-only tables rely on a developer remembering a REVOKE (default privileges grant DELETE/UPDATE to every new table) | `pg_default_acl` | High | Medium | Verifier + CI check against the append-only list; consider default privileges without UPDATE/DELETE |
| G-S19 | Tests that ran against the drifted dev DB may have been satisfied by excess privileges | inference | Low | Medium | Re-run the suite on the rebuilt DB; treat new failures as findings |
