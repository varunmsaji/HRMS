# Tier S Implementation Plan (schema-only recovery): PROPOSAL, NOTHING IMPLEMENTED

Date 2026-11-28. Awaiting your explicit approval. Nothing in this plan has been created, staged, committed or deployed. The existing hourly mock-data backup keeps running unchanged until the replacement is verified (§8). Every item lists **reason / risk / test / rollback**.

Evidence base: measured in disposable no-network containers (see `DATABASE_RECOVERY_GAPS.md`). **Production verification is still outstanding**: the read-only VPS command was refused by the permission layer three times; run `06-phase1-vps-readonly.sh` (see §9) before any cutover work.

## 1. Findings that drive the design
| # | Finding | Evidence |
|---|---|---|
| 1 | Migrations cannot build a database on a bare PostgreSQL (role `hrms_app` and the two extensions come only from Docker init scripts). Fails at revision 41 | measured |
| 2 | **Global reference data = `permission`, `plan`, `plan_feature`.** `statutory_rate` and `statutory_leave_minimum` are **per-company** (`company_id NOT NULL`, RLS on); they are tenant configuration, not catalogues | table structure; `payroll/service.py::ensure_defaults(company_id)` lazily seeds statutory rates **per company** from the code constant `DEFAULT_STATUTORY_RATES`; leave minimums are user-entered (`created_by_user_id`) |
| 3 | `plan` catalogue is **functionally required**: `register_company` calls `get_plan_by_code(FREE)` and **silently skips creating a subscription** when the plan is missing | `organisation/service.py:865` |
| 4 | `permission` is created lazily: `register_company` calls `get_or_create_permission` for every code in the module constants. A clean DB has 17 of 72 until the first company registers; the demo seeder is not needed | `service.py:455-520`, `repository.get_or_create_permission` |
| 5 | Plan seeding already exists as code-owned idempotent upsert (`hrms/seed/plan_catalogue.py`), but only runs through a manual script (`scripts/seed_plans.py`) | read |
| 6 | **Privilege drift root cause (mechanism confirmed):** in the dev DB all seven REVOKEd tables carry the identical blanket ACL `arwd`; migrations REVOKE after table creation, so only a *later* blanket grant can produce this. `002_app_role.sh` contains `GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES` and its header calls it "safe to re-run". Default privileges (`hrms … r arwd`) also hand DELETE/UPDATE to every new table, so each new append-only table depends on its migration remembering a REVOKE. *Trigger of the re-run in dev is not identifiable from the database.* | dev ACL query; init script |
| 7 | Triggers protect only `email_log` and `platform_audit_log`; `audit_log`, `leave_ledger`, `leave_application_action`, `leave_year_end_run`, `idempotency_key` depend on REVOKE alone | catalog |

## 2. Bootstrap design (works on a fresh PostgreSQL without Docker init)
### 2.1 Execution order (identical for Docker, VPS, laptop, disaster recovery)
| Step | Action | Run as | Idempotent? |
|---|---|---|---|
| 0 | Provision cluster + empty database owned by the owner role | superuser | n/a |
| 1 | `infra/database/bootstrap/10_extensions.sql`: `pgcrypto`, `btree_gist` | superuser | yes (`IF NOT EXISTS`) |
| 2 | `infra/database/bootstrap/20_roles.sql`: `hrms_app` (NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION, LOGIN), schema USAGE, default privileges **without** the DELETE/UPDATE blanket; password via psql variable, never in the file; creates role only if absent, **never resets a password** unless `-v rotate=1` | superuser | yes |
| 3 | **Preflight** `infra/database/preflight.sh`: refuse to continue if extensions or `hrms_app` are missing | owner | read-only |
| 4 | `alembic upgrade head` | owner (`MIGRATIONS_DATABASE_URL`) | yes |
| 5 | `infra/database/apply_grants.sql`: grant DML to `hrms_app`, then **REVOKE UPDATE, DELETE, TRUNCATE on the append-only list**; the list is a single array at the top of the file, shared with the verifier | owner | yes |
| 6 | Reference bootstrap `python -m hrms.seed.reference_bootstrap` (plans + permissions); runs as `hrms_app`-compatible role, no demo data | app | yes (upsert) |
| 7 | `infra/database/verify_schema.sh`: counts, ACL assertions, RLS, reference catalogue vs code | owner | read-only |
| 8 | (Manual, needs secrets) first platform admin (`scripts/create_platform_admin.py`) and PII key provisioning | operator | n/a |

Docker init scripts become thin wrappers that call steps 1-2 (keeps CI and compose working; only used on a fresh volume). Existing volumes are untouched.

### 2.2 Reference-data ownership and versioning
| Catalogue | Scope | Owner (source of truth) | Mechanism | Versioning |
|---|---|---|---|---|
| `permission` | global | code constants `modules/*/permissions.py` (+ the two ORG calendar codes now inline in `register_company`, to be moved into the constants) | upsert by `code`; **never delete** (rows referenced by `role_permission`) | `manifest.json` records git SHA; verifier asserts every code constant exists in DB and flags unknown extra codes |
| `plan`, `plan_feature` | global | `hrms/seed/plan_catalogue.py::PLAN_CATALOGUE` | existing upsert by `code` (+`EMPLOYEE_SEATS` feature) | same |
| `statutory_rate` | **per company** | `DEFAULT_STATUTORY_RATES` in payroll code | existing lazy `ensure_defaults(company_id)`; **excluded from global bootstrap** | `is_seeded` flag + `version` column per row |
| `statutory_leave_minimum` | **per company** | tenant users | none; **excluded** | n/a |
| `role`, `role_permission`, `user_role` | per company | `register_company` | created at registration; excluded | n/a |
| `encryption_keys` | per company | `provision_encryption_key.py` (needs `PII_MASTER_KEY`) | manual, Tier F-relevant | n/a |
Decision needed: no new "reference version" table (would need a migration); git SHA in the manifest plus the verifier is enough.

## 3. File-by-file plan
Legend: **N** new, **M** modify. Each row: reason / risk / test / rollback.
| File | N/M | Reason | Risk | Test | Rollback |
|---|---|---|---|---|---|
| `infra/database/bootstrap/10_extensions.sql` | N | Remove dependency on Docker init for extensions | None | Run on bare PG16 twice; no error, no change | delete file |
| `infra/database/bootstrap/20_roles.sql` | N | Create `hrms_app` on any fresh PG; no password in file | Low: wrong attributes | Bare PG → role exists with expected flags; rerun doesn't alter password | delete file |
| `infra/database/preflight.sh` | N | Replace cryptic "role does not exist" at revision 41 with a clear failure | None (read-only) | Run on bare PG → exits 1 with message; on bootstrapped → 0 | delete |
| `infra/database/apply_grants.sql` | N | Single owner of DML grants and the append-only REVOKE list; idempotent; safe to re-run after any restore | Low-medium: wrong list could break the app | Rebuild DB; `verify_schema.sh` ACL = baseline; app tests as `hrms_app` | revert to previous grants (documented baseline dump) |
| `infra/database/verify_schema.sh` | N | One shared checker for CI, backup restore test and recovery (counts vs `baseline.json`, ACL assertions, RLS, reference catalogue vs code, 0 data rows except reference/alembic) | None | Passes on clean build; fails when I re-run the old blanket grant (negative test) | delete |
| `infra/database/baseline.json` | N | Expected counts (130/448/235/9/110/741/366/3) and append-only list; regenerated by CI on each migration PR | Low (churn) | CI compares | delete |
| `infra/docker/postgres/init/001_extensions.sql`, `002_app_role.sh` | M | Delegate to bootstrap files; **remove the blanket `GRANT … ON ALL TABLES`** and the "safe to re-run" claim; keep behaviour for fresh volumes | **Medium**: CI/dev compose depend on it | Fresh compose volume + CI job pass; existing volume unaffected | `git revert` |
| `apps/api/src/hrms/seed/reference_bootstrap.py` | N | Code-owned idempotent bootstrap of `permission` + `plan`/`plan_feature`; no demo data | Low | Unit test: run twice → identical rows; clean DB → 72 permissions, 4 plans; `register_company` still works | revert commit |
| `apps/api/src/hrms/modules/organisation/permissions.py` + `service.py` | M | Move the two inline ORG calendar permission tuples into constants so the catalogue has a single source | Low-medium (touches registration path) | existing org tests + new catalogue test | revert |
| `apps/api/scripts/bootstrap_reference.py` | N | CLI entry (`python scripts/bootstrap_reference.py`), reads `DATABASE_URL` from env, **no hardcoded DSN/password** | Low | run against scratch DB | delete |
| `apps/api/alembic/env.py` | M (optional) | Call preflight and fail early with a clear message | Low | bare DB run shows message | revert |
| `infra/backup/hrms_schema_backup.sh` | N | Tier S backup (§5) | Low (read-only on DB) | §6 | disable timer, delete |
| `infra/backup/systemd/hrms-schema-backup.{service,timer}`, `schema-backup.env.example` | N | Scheduling, `OnFailure=hrms-alert@%n` | Low | `systemd-analyze verify`; manual start | `systemctl disable --now` |
| `infra/monitoring/hrms_monitor.sh` | M | Add `backup_schema` age/failure check | Low | simulate old log | revert |
| `docs/deployment/SCHEMA_RECOVERY.md` | N | Recovery runbook (Path A, Path B, verification, first admin, passwords) | None | follow it on a scratch container | n/a |
| `.github/workflows/ci.yml` | M (**person must merge**) | Add "build clean DB via bootstrap + migrations + verify_schema" job | Medium (CI) | green on branch | revert PR |
Files under `.github/`, `alembic/` migrations, AGENTS/CLAUDE need your merge per AGENTS.md. **No new Alembic migration is required** by this plan. A trigger migration for the remaining append-only tables is a separate, later option (§7).

## 4. Phase 3: development database privilege drift
**Cause:** blanket re-grant after migrations (mechanism confirmed; trigger unknown). **Not modified.** Proposed rebuild (executed only after you approve this exact procedure):
1. Preconditions: bootstrap files and verifier exist (§3). Dev disk has 12 GB free (rebuild needs < 100 MB).
2. Create a **new** database in the existing dev container: `createdb -O hrms hrms_dev_v2` (the old `hrms_dev` and the 23 leftover test DBs stay untouched).
3. `10_extensions.sql`; role `hrms_app` already exists in the cluster; run `20_roles.sql` (no-op).
4. `MIGRATIONS_DATABASE_URL=…/hrms_dev_v2 alembic upgrade head`; `apply_grants.sql`; `bootstrap_reference.py`; `verify_schema.sh` must pass (append-only ACLs `ar`).
5. Dev-only mock data: re-run the existing dev seeds (`scripts/seed.py`, `seed_*.sql`) into `hrms_dev_v2` *if you want* demo logins; these never run in production.
6. Switch `apps/api/.env` `DATABASE_URL`/`MIGRATIONS_DATABASE_URL` to `hrms_dev_v2` (a local, git-ignored file).
7. Run the test suite and the isolation guard; keep old DB for N days, then you decide whether to drop it.
**Rollback:** point `.env` back to `hrms_dev`; drop `hrms_dev_v2`. **Risk:** low (old DB untouched). **Test:** verifier + `tests/security/test_rls_runtime_role.py`. Note: tests that ran against the drifted DB may have passed because of it; re-run the full suite on the clean DB and treat new failures as findings.

## 5. Phase 4: schema-only backup design (specification)
| Requirement | Design |
|---|---|
| Schedule | Daily 05:30 IST (00:00 UTC) via systemd timer, `Persistent=true`, own lock `/run/hrms-schema-backup.lock`, own log `/var/backups/hrms/schema/backup.log`. Extra run on demand as a pre-migration snapshot (`--tag pre-migrate`). **Separate from the existing hourly job, which is not touched** |
| Contents | Per DB in `BACKUP_DATABASES`: `<db>.schema.dump` (`pg_dump -Fc --schema-only`); `globals.sql` (`pg_dumpall --globals-only --no-role-passwords`); `alembic_state.sql`; `manifest.json` (git SHA, PG version, alembic head, object counts, file sizes); `SHA256SUMS` |
| Live-DB guard | Fail if any non-template DB is missing from `BACKUP_DATABASES` (prevents the 10 Nov wrong-DB problem) |
| No data | Fail if `pg_restore -l` lists any `TABLE DATA` other than `alembic_version`; fail if `globals.sql` matches `PASSWORD`/hash patterns |
| No secrets | Archive is built from a fixed whitelist of those filenames; the script **never copies env files**; archive listing is asserted against the whitelist |
| Checksums | SHA-256 of each file inside, plus `*.tar.age.sha256` beside the archive; verified after upload (`rclone check`/size+hash) |
| Encryption | `tar | age -R /etc/hrms-backup/age-recipients.txt` (public key only on server, as today). Two recipients recommended |
| Local storage | `/var/backups/hrms/schema/` (0700, files 0600); `.partial` then atomic `mv` |
| Offsite | `rclone copy` to `hrms-gdrive:HRMS-Backups/schema/daily/` (independent of the VPS). The repo on the Git remote is a second, independent recreation path |
| Retention | **30 days** local and offsite. Local: `find … -mtime +30 -delete` limited to the schema dir and pattern; offsite: `rclone delete --min-age 30d` on `schema/daily/` only. Never deletes the newest file; logs each deletion. (Optional later: 12 monthly, a few MB total, needs your OK) |
| Restore test | Each run, before encryption: start a `--network none`, tmpfs, memory-capped postgres container; restore globals → schema → state; run `verify_schema.sh` (counts vs manifest, canonical schema diff vs source, ACL assertions, RLS, append-only, 0 data rows); remove container. Result recorded in the manifest and log. Weekly: laptop drill from the **offsite, decrypted** copy |
| Alerts | `OnFailure=hrms-alert@%n.service`; `hrms_monitor.sh` check `backup_schema` (>26 h without SUCCESS, or FAILED after last SUCCESS); optional dead-man `HEALTHCHECK_URL` ping; log lines `SUCCESS:`/`FAILED:` as existing monitor expects |
| Recovery docs | `docs/deployment/SCHEMA_RECOVERY.md` |
| Resources | Nice=10, ionice idle; ≈ 1 MB per run, < 40 MB at 30 retained; ~1-3 s runtime |

## 6. Test plan (before anything reaches production)
1. Unit: reference bootstrap idempotent twice; counts 72 permissions / 4 plans / 4 features.
2. Integration: bare PG → preflight fails with message; bootstrap → preflight passes → migrate → `apply_grants` → verify passes.
3. Negative: re-run the legacy blanket GRANT → verifier **fails** on ACL assertions.
4. Backup script on a scratch DB: set is data-free, archive whitelist OK, checksum OK, restore test OK; inject a table with a row → script **fails** the "no data" guard.
5. Dry run on a scratch copy of the VPS layout; then one manual run on the VPS (read-only on DB) with your approval.
6. Existing test suite on the rebuilt dev DB.

## 7. Security requirements
No passwords, DSNs or env files in backups, logs, reports or committed files; role passwords only from the vault at recovery time; `umask 077`, root-owned 0700 dirs; age public key only on the server; backups verified to exclude `PII_MASTER_KEY`/JWT secrets; bootstrap uses psql variables, not literals; no `trust` auth added; scripts run with least privilege (a dedicated read-only backup role is recommended in Tier F; Tier S uses the existing owner role through `docker exec`, as the current job does); restore tests are network-less; alert text carries no data. **Optional hardening (separate approval):** immutability triggers for `audit_log`, `leave_ledger`, `leave_application_action`, `leave_year_end_run`, `idempotency_key` so a future blanket grant can't re-open them (needs an Alembic migration).

## 8. Rollback and sequencing
| Phase | Rollback |
|---|---|
| Files only (no behaviour change) | `git revert` / delete new files |
| Docker init change | revert commit; existing volumes unaffected |
| Schema backup timer | `systemctl disable --now hrms-schema-backup.timer`; delete `/var/backups/hrms/schema` (new dir only) |
| Dev rebuild | `.env` back to old DB; drop `hrms_dev_v2` |
| Any production step | each step reversible; none removes an existing database, backup or volume |
**The hourly mock-data job stays untouched** until: Tier S has run ≥ 7 consecutive days with restore tests green, one offsite decrypt-and-restore drill passed, and you explicitly approve pausing the data tiers. Existing backups are never deleted by this plan.

## 9. Production cutover requirements (not started)
1. Complete read-only VPS verification: `ssh -i ~/.ssh/hostinger_hrms root@147.93.103.147 'bash -s' < docs/infrastructure/database-audit/06-phase1-vps-readonly.sh > vps-phase1-out.txt` (prints no URLs or secrets; DB *names* only). Needed answers: live DB(s), roles/ACLs, alembic revision, backup list and history, disk.
2. Schema backup job live and verified (§8).
3. Clean production database via steps 0-7 of §2.1 into `hrms_prod` (exists, empty, one migration behind per the 10 Nov note, to be re-verified).
4. Maintenance window; announce; stop api/worker/beat; switch `DATABASE_URL`/`MIGRATIONS_DATABASE_URL` env files (back up originals); start; smoke tests (`/health/ready`, login, tenant isolation).
5. `BACKUP_DATABASES` updated; ACL verifier green.
6. **Rollback:** restore the original env files and restart (`hrms_demo` untouched; ≈ 2 min).
7. Approvals: you, plus a person must merge changes under `.github/`.

## 10. Order of work after approval
A) bootstrap + verifier + tests (local only) → B) dev rebuild (after your approval of §4) → C) schema backup script + timer on a scratch copy → D) VPS read-only verification → E) deploy backup job → F) 7-day soak and drills → G) cutover → H) decide on pausing the hourly data job.
