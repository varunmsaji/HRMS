# Phase 1 Recommendations (revision 3, 2026-11-28)

Nothing has been implemented, modified, committed, staged or deployed. No production system was contacted; local analysis used disposable containers and read-only queries on the dev DB. Details: `07-TIER-S-IMPLEMENTATION-PLAN.md`.

## 1. Where each of your five phases stands
| Phase | Result |
|---|---|
| 1. Read-only production verification | **Not obtained.** The ssh command was refused three times by the permission layer (also after your authorisation). All nine questions remain open. I prepared `06-phase1-vps-readonly.sh` (read-only, prints no URLs/passwords/env values, database *names* only). Run: `ssh -i ~/.ssh/hostinger_hrms root@147.93.103.147 'bash -s' < docs/infrastructure/database-audit/06-phase1-vps-readonly.sh > vps-phase1-out.txt`, or add a permission rule for that command and I will run it |
| 2. Bootstrap design | **Done (design).** Global reference data is only `permission`, `plan`, `plan_feature`. `statutory_rate` and `statutory_leave_minimum` are per-company configuration and are excluded. Roles and extensions move from Docker-only init to version-controlled bootstrap SQL with a preflight check |
| 3. Dev drift | **Cause found, nothing changed.** Blanket `GRANT … ON ALL TABLES` in the re-runnable `002_app_role.sh` (plus default privileges granting `arwd`) re-opened all seven REVOKEd tables. Rebuild plan into a new `hrms_dev_v2` is written; awaits your approval of the exact steps |
| 4. Schema-only backup | **Specified** (daily, age-encrypted, checksums, no-data guard, no secrets/env files, local + Drive, 30 days, network-less restore test, alerts, recovery docs). Hourly job untouched |
| 5. Implementation package | `07-TIER-S-IMPLEMENTATION-PLAN.md` plus updated `ARCHITECTURE_RECONCILIATION.md` and `DATABASE_RECOVERY_GAPS.md` |

## 2. Recommended sequence after approval
A) bootstrap SQL + preflight + `apply_grants.sql` + verifier + reference bootstrap + tests (local only) → B) dev rebuild into `hrms_dev_v2` (needs your approval of `07` §4) → C) schema-backup script/timer, tested on a scratch copy → D) VPS read-only verification (step 1 above) → E) deploy the backup job (needs your go-ahead) → F) 7-day soak, offsite decrypt-and-restore drill → G) production cutover to a clean `hrms_prod` (needs your window and approval; a person must merge any `.github/` changes) → H) decide whether to pause the hourly mock-data job.

## 3. Key risks to watch
1. **Production is unverified.** Cutover and `BACKUP_DATABASES` must not be based on the 10 Nov notes.
2. Changing `002_app_role.sh` and `register_company` touches CI/dev and the registration path; both have explicit tests in the plan.
3. A rebuilt dev DB may expose tests that passed only because of excess privileges.
4. Drive is the only offsite target; the Git remote is the second, independent recreation path.

## 4. Decisions needed
1. Approve `07` §3 file list and §2 execution order? (The `.github` CI change needs a person to merge.)
2. Confirm reference scope: `permission`, `plan`, `plan_feature` only; statutory tables excluded?
3. Approve moving the two inline ORG permission tuples into constants (small change to the registration path)?
4. Approve the dev rebuild procedure (`07` §4), or want a different approach?
5. 30-day retention only, or add 12 monthly snapshots (a few MB)?
6. Add immutability triggers for the five REVOKE-only tables (needs a migration)? My recommendation: yes, later, as a separate change.
7. Run `06-phase1-vps-readonly.sh` yourself, or allow me to run it?
