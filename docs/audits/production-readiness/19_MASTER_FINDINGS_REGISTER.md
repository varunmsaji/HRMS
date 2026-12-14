# 19 — Master Findings Register

**Commit:** `325f11a` · **Date:** 2026-12-13

**Severity:** P0 critical · P1 high · P2 medium · P3 low · P4 improvement.
**Confidence:** Confirmed (source) · Confirmed (run) · Probable · Suspected · Unverified.

**No P0 was found.** That rests on source analysis and CI's RLS runtime tests, not on a penetration test.

## Index

| ID | Title | Category | Sev | Confidence |
|---|---|---|---|---|
| F-01 | Mobile app cannot be distributed to real users | Mobile / release | P1 | Confirmed (source) |
| F-02 | No privacy notice, consent or data-rights path for Aadhaar, PAN, bank, face and GPS data | Privacy / legal | P1 | Confirmed (source) |
| F-03 | Token refresh limited to 10/min per IP; a 429 signs web users out | Auth / reliability | P1 | Confirmed (source) |
| F-04 | Seed script has no environment guard; demo credentials published in repo | Security / ops | P1 | Confirmed (source) |
| F-05 | No end-to-end, UI, device or populated-migration verification exists | Verification | P1 | Confirmed |
| F-06 | Backup restore, off-site copy and key escrow are unproven from the repository | DevOps / DR | P1 | Unverified |
| F-07 | Plaintext production dumps and TLS key archive on the developer laptop | Ops security | P2 | Confirmed (listing) |
| F-08 | Dev workflow imports the production PII key and writes to the VPS database from a laptop | Ops security | P2 | Confirmed (source) |
| F-09 | Payroll reads ignore HR branch restriction (inconsistent with employee module) | Authorisation | P2 | Confirmed (source) |
| F-10 | Legacy salary-assignment POST bypasses scope, compensation permission and self-check | Authorisation / payroll | P2 | Confirmed (source) |
| F-11 | Pending approvals stall when the approver leaves; no reassign for regularization or OT; no escalation | Workflow | P2 | Confirmed (source) |
| F-12 | A re-owned punch can stay counted on a closed neighbour day | Attendance / payroll | P2 | Probable |
| F-13 | Pay-run compute and period finalise run synchronously inside one HTTP request | Performance | P2 | Probable (unmeasured) |
| F-14 | No error tracking in API, web or mobile | Observability | P2 | Confirmed |
| F-15 | No MFA (including platform console); no signed-in password change | Auth | P2 | Confirmed |
| F-16 | No retention or purge for sessions, tokens, notifications, email log/outbox, idempotency and audit data | Data / privacy | P2 | Confirmed (source) |
| F-17 | Single VPS, no resource limits, beat single point of failure, `:latest` images, no deploy workflow or rollback, host proxy config not in repo | Infrastructure | P2 | Confirmed (source) |
| F-18 | Web runtime on Node 20 (end of life) | Infrastructure | P2 | Confirmed |
| F-19 | No CI check that every tenant table has forced RLS; runtime RLS proven for a subset only | Tenant isolation | P2 | Confirmed |
| F-20 | TDS v1 limits: no 87A marginal relief, no previous-employer income, no surcharge | Payroll | P2 | Confirmed (source, documented) |
| F-21 | Face liveness disabled by default | Attendance security | P2 | Confirmed (source) |
| F-22 | Push notifications cannot work in builds (no Firebase config files) | Mobile | P2 | Confirmed |
| F-23 | Outstanding owner policy decisions (attendance Group A, C-01…C-20, leave PD-01…PD-15) | Product | P2 | Carried forward, not re-verified |
| F-24 | ESLint non-blocking with 121 errors | Code quality | P3 | Confirmed (run) |
| F-25 | Platform super-admin token kept in `sessionStorage` | Security | P3 | Confirmed (source) |
| F-26 | 7 tenant-column tables protected only by application code | Tenant isolation | P3 | Confirmed (design) |
| F-27 | Default DB pool sizes; no role-wide statement or idle timeouts | Database | P3 | Confirmed (source) |
| F-28 | gitleaks image unpinned (`:latest`) | CI security | P3 | Confirmed |
| F-29 | Stray tracked files (`landing-page-code.md`, `work done/`) and stale `002_row_level_security.sql` | Hygiene | P4 | Confirmed |
| F-30 | Mobile refresh token stored in a file cookie jar, not secure storage | Mobile security | P3 | Confirmed (source) |
| F-31 | No migration target guard | Database ops | P2 | Confirmed (source) |
| F-32 | Report/export generation (XLSX/PDF, up to 1M muster cells) runs in request on 2 gunicorn workers | Performance | P3 | Probable (unmeasured) |
| F-33 | DB-dependent tests live in `tests/unit`; CI step "Unit tests (no database)" is mislabelled | Testing | P4 | Confirmed (run) |
| F-34 | Single-admin company cannot approve a pay run it computed (maker-checker has no override or UI guidance) | Payroll / product | P2 | Confirmed (source) |
| F-35 | No statutory return files (PF ECR, ESI return, PT, Form 16/24Q) | Payroll / product | P2 | Confirmed (search) |

---

## Findings in detail

### F-01 — Mobile app cannot be distributed to real users (P1, Confirmed source)
- **Evidence:** `apps/mobile/android/app/build.gradle.kts:37` release `signingConfig = signingConfigs.getByName("debug")`; `pubspec.yaml:2` `description: "A new Flutter project."`, `:4` `version: 0.1.0`; `lib/core/api/api_client.dart:19-23` `API_BASE_URL` from `--dart-define`, documented default local; no `android/app/google-services.json` or `ios/Runner/GoogleService-Info.plist`; CI `mobile` job runs analyze and test only, never `flutter build apk/appbundle/ipa`; no minimum-version or force-update check (carried forward B-4).
- **Reproduction:** `flutter build appbundle --release` produces a debug-signed bundle that Play rejects; a build without `--dart-define` points at a local address.
- **Affected roles:** every mobile user (employees punching, managers approving).
- **Business impact:** the face/GPS punch flow, the main mobile value, cannot reach a pilot company's staff except by sideloading.
- **Technical impact:** no reproducible release artefact; no store identity; no way to force old clients off.
- **Root cause:** release engineering never set up.
- **Recommendation:** upload keystore (kept outside the repo), app name and description, versioning scheme, a required `API_BASE_URL` with a fail-fast check, Firebase config per environment, a CI job that builds a signed AAB/IPA, and a minimum-supported-version endpoint check.
- **Dependencies:** F-22.
- **Verification required:** a signed build installed on a physical Android and iOS device, logging in against the staging HTTPS API.
- **Acceptance criteria:** a CI artefact is signed with the release key; the app refuses to start without an HTTPS base URL; the store listing passes internal testing review.

### F-02 — No privacy notice, consent or data-rights path (P1, Confirmed source)
- **Evidence:** no `privacy`/`terms` route under `apps/web/src/app` (104 pages inventoried in `09`); the product stores Aadhaar, PAN, bank, face templates and punch GPS (`07` §5).
- **Affected roles:** all employees (data principals), Company Admin (data fiduciary).
- **Business impact:** India's DPDP Act 2023 requires notice and consent for processing personal data, plus purpose limitation and erasure. Biometric and financial data is high-risk. A customer pilot without them is a legal exposure for both the vendor and the customer.
- **Technical impact:** no consent records, no data export or erasure workflow, no retention schedule (see F-16).
- **Root cause:** product and legal work not started (21 Nov B-5 still open).
- **Recommendation:** privacy notice and terms pages (web plus in-app link); consent capture at first login and at face enrolment; a documented data-principal request process (even if manual); retention schedule.
- **Dependencies:** F-16.
- **Verification required:** legal review; screenshots of notice and consent in web and mobile.
- **Acceptance criteria:** every user sees and accepts the notice before first use; face enrolment records explicit consent; a written retention and erasure procedure exists.

### F-03 — Token refresh rate-limited per IP; 429 signs users out (P1, Confirmed source)
- **Evidence:** `apps/api/src/hrms/modules/identity/router.py:36,51,57` (10/min per IP for password reset, refresh and email verification); `shared/rate_limit.py` key `ratelimit:{bucket}:{client_ip}`; access TTL 15 min (`settings.py:129`); web `lib/api/client.ts:221` returns false on non-OK refresh, `:282-284` `clearSession(); notifySessionExpired()`.
- **Reproduction:** from one IP, 11 sessions with expired access tokens make a request within the same minute. The 11th refresh gets 429 and that browser is signed out.
- **Affected roles:** everyone in an office behind one NAT (all roles).
- **Business impact:** day-one complaint: "the app keeps logging me out" at shift start, exactly when punching matters.
- **Technical impact:** forced logouts and extra login load; per-IP buckets also punish shared mobile carrier NAT.
- **Root cause:** limiter keyed by IP only for these buckets (login was fixed to IP+email, refresh was not).
- **Recommendation:** key refresh by token family or user, plus a high per-IP ceiling (e.g. 300/min). Same for password reset (key by email plus IP). Make both clients treat 429 on refresh as transient (retry after `Retry-After`), not as session expiry.
- **Dependencies:** none.
- **Verification required:** a load test with 50 sessions from one IP refreshing within 60 s; an integration test that 429 does not clear the session.
- **Acceptance criteria:** 200 users behind one IP can refresh within one minute with zero forced logouts.

### F-04 — Seed script without environment guard; demo credentials in repo (P1, Confirmed source)
- **Evidence:** `apps/api/scripts/seed.py` has no `ENVIRONMENT`/production check; `docs/development/DEMO_SEED_CREDENTIALS.md` lists demo users with a shared password (line 22).
- **Affected roles:** platform and company admins.
- **Business impact:** if the seed is ever run on a production database, or a production database is restored from a seeded one (earlier notes say the live app once ran on a restored demo database), known credentials grant access.
- **Root cause:** dev tooling lacks a production guard.
- **Recommendation:** refuse to run unless `ENVIRONMENT=development` and the database name matches a dev pattern; remove the credentials doc from the repo; on the VPS, verify that no seeded accounts exist.
- **Verification required:** run the seed with `ENVIRONMENT=production` and expect refusal; query the production `user` table for seed emails (needs server access).
- **Acceptance criteria:** the seed refuses outside development; zero seed accounts in production.

### F-05 — No end-to-end, UI, device or populated-migration verification (P1, Confirmed)
- **Evidence:** Playwright specs (`apps/web/e2e/policy-followers.e2e.ts`, `work-calendar.e2e.ts`, `e2e-csp/csp.e2e.ts`) are **not** in `ci.yml`; no `apps/mobile/integration_test`; no audit in `docs/` records a full click-through (21 Nov B-7 still open); CI migration tests run on empty databases only.
- **Affected roles:** all.
- **Business impact:** core journeys (register → set up → hire → punch → close period → pay run → payslip) have never been proven to work together in a running system. Every claim of "works" in this audit is source-level.
- **Recommendation:** one scripted end-to-end pass per persona on a clean staging stack (see `04` for the journey list); add a smoke Playwright run to CI; run `alembic upgrade head` against an anonymised copy of production before each migration deploy.
- **Verification required:** recorded run (video/screenshots) of each journey.
- **Acceptance criteria:** the journey checklist in `04` §9 passes on staging with no manual database edits.

### F-06 — Backup restore, off-site copy and key escrow unproven (P1, Unverified)
- **Evidence:** `infra/backup/hrms_backup.sh` (age-encrypted dumps, rclone off-site, restore test into a throwaway container, flock, health-check ping) and `hrms-backup.timer` (hourly) exist. Whether they are installed and succeeding on the VPS is **unknown**. The 21 Nov review cites one restore test on 12 Nov (not re-verified). No record of `PII_MASTER_KEY`, the JWT secrets and the age key being escrowed offline. Without `PII_MASTER_KEY` an intact database restore still cannot decrypt PAN, Aadhaar, bank or face data.
- **Business impact:** irreversible loss of encrypted PII if the VPS is lost and the key exists only there.
- **Recommendation:** documented key escrow (two offline locations); a monthly timed restore drill of database plus MinIO onto a fresh host, including decrypting a PII field; alert on backup failure.
- **Verification required:** a drill log with RPO and RTO measured.
- **Acceptance criteria:** restore and decryption succeed from off-site copies alone within the agreed RTO.

### F-07 — Plaintext production dumps and TLS key archive on laptop (P2, Confirmed by listing)
- **Evidence:** `backups/hostinger-vps-20261104/{hrms_prod.dump, hrms_prod_pre_deploy.dump, hirico.dump, nginx_certs_systemd.tar.gz, opt_hrms_code.tar.gz}` (contents not opened); git-ignored (`.gitignore:66`).
- **Impact:** a lost or stolen laptop exposes production data and the TLS private key.
- **Recommendation:** encrypt with `age` or delete; rotate the TLS key if the archive contained it; keep production copies only in the encrypted backup store.
- **Acceptance criteria:** no unencrypted production artefacts on developer machines.

### F-08 — Laptop workflow uses the production PII key and writes to the VPS database (P2, Confirmed source; the user's uncommitted work)
- **Evidence:** untracked `scripts/dev-vps-db.sh` (SSH as `root`; imports `PII_MASTER_KEY`, `JWT_*`, mail tokens; "Every save in the local app changes the VPS database, and emails go out through the VPS's real email provider").
- **Impact:** acceptable only while the VPS holds test data. With real customers it means production writes from unreviewed local code, and the production key living in laptop memory.
- **Recommendation:** before any real customer data lands on the VPS, retire this, or point it at a separate staging database with its own PII key; disable root SSH.
- **Acceptance criteria:** no developer process holds the production PII key.

### F-09 — Payroll reads ignore HR branch restriction (P2, Confirmed source)
- **Evidence:** `core/rbac/service.py` `BRANCH_SCOPED_PERMISSION_PREFIXES = ("EMPLOYEE.", "ATTENDANCE.", "LEAVE.", "ONBOARDING.")`; `modules/payroll/router.py:717-720, 826-830` discard `_scope`; `PAYROLL.RUN_VIEW` granted to HR_ADMIN (`alembic/versions/20261004106000_payroll_pay_run.py:30`); `EMPLOYEE.VIEW_COMPENSATION` is narrowed (`router.py:398-406`).
- **Reproduction:** an HR admin assigned only to Branch A opens Payroll → pay run → an employee of Branch B → payslip, and sees full pay. The same admin cannot open that employee's compensation tab.
- **Impact:** salary confidentiality breaks between branches of one company.
- **Root cause:** payroll treated as company-wide while HR became branch-scoped (22 Nov change).
- **Recommendation:** decide, then either filter pay-run employees and payslips by `ASSIGNED_BRANCHES`, or stop granting `PAYROLL.*` to branch-limited HR. Add a test.
- **Acceptance criteria:** a branch-limited HR admin gets 404 for an out-of-branch payslip, or holds no payroll permission.

### F-10 — Legacy salary-assignment POST bypasses checks (P2, Confirmed source)
- **Evidence:** `modules/payroll/router.py:383-395`; `service.py:1409-1429` (`_ensure_visible(..., scope=None, caller_employee_id=None)`); daily rate settable at `service.py:1309-1313`; used by mobile `employee_salary_panel.dart:113`; replacement `/salary/setup` checks `EMPLOYEE.UPDATE_COMPENSATION` in scope (`router.py:449-470`).
- **Mitigation present:** maker-checker on approval (`service.py:3246`); `PAYROLL.RUN_APPROVE` is COMPANY_ADMIN only.
- **Impact:** an HR admin can change any employee's structure or daily rate, including their own, without compensation permission. It surfaces only as a pay variance at approval.
- **Recommendation:** route the legacy POST through the same checks as `/salary/setup` (or remove it), and move the mobile panel to the new endpoint.
- **Acceptance criteria:** the POST returns 403 without `EMPLOYEE.UPDATE_COMPENSATION` in scope, and 403 for the caller's own employee id.

### F-11 — Approvals stall when the approver leaves (P2, Confirmed source)
- **Evidence:** the approver is snapshotted at submission (`resolved_approver_manager_id`; `attendance/service.py:6548,7202`; `leave/service.py:3453-3458`). A reassign endpoint exists only for leave (`leave/router.py:896`, `service.py:3641`). For regularization and OT, the only route is a manager change on each report, which re-routes pending requests after confirmation (`employee/service.py:2455-2490`). No timeout escalation; automation only reminds (`automation/catalogue.py:409`).
- **Impact:** a deactivated manager's team requests block period close (`PENDING_REGULARIZATION`, `PENDING_OVERTIME_APPROVAL`), and therefore payroll.
- **Recommendation:** a reassign action for regularization and OT; on manager deactivation, prompt to re-route their queue; an optional HR-stage escalation after N days.
- **Acceptance criteria:** deactivating a manager with pending items yields a re-route prompt; no request is unapprovable.

### F-12 — Re-owned punch stays counted on a closed neighbour day (P2, Probable)
- Details in `08` §4.1. **Recommendation:** when a neighbour date is skipped because it is closed, raise a visible reconciliation item or an automatic pay adjustment candidate. **Acceptance:** a test where a correction in an open month re-owns a punch from a closed day produces either no double count or a flagged adjustment.

### F-13 — Long operations run synchronously in the request (P2, Probable)
- **Evidence:** `payroll/service.py` `compute` loops over `list_employees` in-request (`:3004-3017`); `attendance/service.py:8820` `_recalculate_open_days` in finalise; gunicorn `--timeout 60`, 2 workers (`apps/api/Dockerfile` CMD); nginx `proxy_read_timeout 120s`.
- **Impact (unmeasured):** at hundreds to thousands of employees these calls can exceed 60 s. The worker is killed, the transaction rolls back (safe), the action cannot complete, and one of only two workers is blocked meanwhile.
- **Recommendation:** measure on a 1,000- and 5,000-employee synthetic company; move compute and finalise to Celery with progress polling if they exceed ~20 s.
- **Acceptance:** documented timings; operations complete for 5,000 employees.

### F-14 — No error tracking (P2, Confirmed)
- No Sentry, Crashlytics or equivalent in `apps/api/pyproject.toml`, `apps/web/package.json` or `apps/mobile/pubspec.yaml`. Structured logs and Prometheus exist (`14`), but mobile crashes are invisible. **Recommendation:** add crash and error reporting with PII scrubbing. **Acceptance:** a forced exception in each app appears in the tracker within 1 minute.

### F-15 — No MFA, no signed-in password change (P2, Confirmed)
- `07` §2.3. **Recommendation:** TOTP for the platform console and company admins first; a change-password endpoint that revokes other sessions. **Acceptance:** platform login requires a second factor.

### F-16 — No retention or purge (P2, Confirmed source)
- `07` §5, `08` §6. **Recommendation:** scheduled purge of expired sessions and refresh tokens, read notifications older than N days, the delivered email outbox, and idempotency keys older than 30 days; a retention schedule for audit logs aligned to the legal requirement. **Acceptance:** tables stop growing past steady state in a 90-day soak.

### F-17 — Infrastructure single points of failure (P2, Confirmed source)
- **Evidence:** `docker-compose.vps.yml`: no `deploy.resources.limits`/`mem_limit`; one Postgres, Redis, MinIO and beat on one host; beat `--schedule=/tmp/celerybeat-schedule`, healthcheck disabled; `image: hrms-api:${IMAGE_TAG:-latest}`; no deploy workflow in `.github/workflows`; nginx/certbot are in `docker-compose.prod.yml` but absent from the VPS file, so the VPS host proxy config is not version-controlled.
- **Impact:** one runaway container can OOM the host; a beat outage silently skips crontab runs (accrual has a 5-day catch-up window, others do not); no reproducible rollback.
- **Recommendation:** memory limits; immutable image tags (git SHA); a written deploy-and-rollback runbook; the host proxy config in the repo; alerting on the scheduler heartbeat (`health.scheduler_heartbeat` exists; confirm it alerts).
- **Acceptance:** rollback to the previous SHA in under 10 minutes, rehearsed.

### F-18 — Node 20 runtime is end of life (P2, Confirmed)
- `apps/web/Dockerfile` `FROM node:20-alpine` (×3); CI `node-version: "20"`. Node 20 reached end of life on 30 Apr 2026; local development uses v22.19. **Recommendation:** move to Node 22 LTS in the Dockerfile and CI.

### F-19 — RLS coverage not enforced by CI (P2, Confirmed)
- `07` §4.2, `08` §2. **Recommendation:** a security test that queries `pg_class` for every table with a `company_id` column and asserts `relrowsecurity AND relforcerowsecurity`, with an explicit allow-list for the 7 pre-tenant tables. Extend runtime cross-tenant tests to the attendance, leave and payroll tables.

### F-20 — TDS v1 limitations (P2, Confirmed source, documented by design)
- `payroll/income_tax.py:1-35`: new regime only (old regime blocks the run); no Section 87A marginal relief (employees just above the rebate threshold are over-withheld); no Form 12B (mid-year joiners under-withheld); no surcharge (warning only); arrears not re-taxed for their own month.
- **Impact:** wrong TDS for specific employees; the employer is liable for short deduction. **Recommendation:** add marginal relief and 12B input before a pilot whose staff are near the threshold or joined mid-year; otherwise state the limits in the pilot agreement.

### F-21 — Face liveness disabled by default (P2, Confirmed source)
- `core/config/settings.py:323` `face_liveness_engine: Literal["disabled","minifasnet"] = "disabled"`. Companies using face punch are open to photo-of-photo spoofing unless the operator enables it. **Recommendation:** enable `minifasnet` in production when face punch is on, or warn in the face settings UI.

### F-22 — Push notifications not configured for builds (P2, Confirmed)
- Firebase plugin applied only when `android/app/google-services.json` exists (`android/settings.gradle.kts:23-24`, `app/build.gradle.kts:46`); neither platform's config file is present. Mobile users receive no push for approvals or reminders. **Recommendation:** per-environment Firebase projects; a test send in the release checklist.

### F-23 — Outstanding owner policy decisions (P2, carried forward)
- 21 Nov B-6: 17 attendance Group A decisions, C-01…C-20 and leave PD-01…PD-15 awaiting the owner (`docs/audits/ATTENDANCE_DECISION_SHEET_GROUP_A_2026-11-18.md`, `LEAVE_DECISION_SHEET_2026-11-18.md`). **Not re-verified at 325f11a.** Until they are decided, the engines encode provisional rules that a customer may dispute.

### F-24 — ESLint non-blocking, 121 errors (P3, Confirmed run)
- Local `npx eslint .`: 122 problems (121 errors, 1 warning): `react-hooks/set-state-in-effect` 97, `@next/next/no-assign-module-variable` 14, `react-hooks/preserve-manual-memoization` 4, `react/no-unescaped-entities` 4, others 3. CI step `continue-on-error: true`. The set-state-in-effect pattern causes extra renders and occasional stale-state bugs. **Recommendation:** fix, then make it blocking.

### F-25 — Platform token in `sessionStorage` (P3) · F-26 — 7 non-RLS tenant tables (P3) · F-27 — pool and timeouts (P3) · F-28 — gitleaks unpinned (P3) · F-30 — mobile refresh token in a file cookie jar (P3)
- Evidence in `07` §2.4, §4.1, §6 and `08` §3. **Recommendations:** in-memory platform token with refresh; keep the allow-list in the F-19 test; set `statement_timeout`/`idle_in_transaction_session_timeout` on role `hrms_app`; pin gitleaks by digest; a secure-storage-backed cookie store on mobile.

### F-29 — Repository hygiene (P4)
- `landing-page-code.md` and `work done/` tracked; `scripts/sql/002_row_level_security.sql` is stale. (`mavericks-kit.zip`, `shirt.png`, `shorts.png` and `pending task.md`, listed on 21 Nov, are **gone**.)

### F-31 — No migration target guard (P2, Confirmed source)
- `alembic/env.py:24-28`. **Recommendation:** print host and database and require `HRMS_MIGRATION_TARGET=<dbname>` to match before running DDL; refuse when the host is non-local unless `--confirm-remote`. **Acceptance:** `alembic upgrade head` with a mismatched target exits non-zero before connecting for DDL.

### F-32 — Exports in request (P3, Probable)
- `attendance/muster_export.py:24` `MAX_EXPORT_CELLS = 1_000_000`; `summary.py:61` `MAX_EXPORT_DAYS = 366`; XLSX/PDF built in-process (`openpyxl`, `reportlab`). Only employee import uses the `reports_exports` queue. **Recommendation:** measure; move large exports to Celery.

### F-33 — Test labelling (P4, Confirmed run)
- 9 tests in `tests/unit/core/test_crypto_keys.py` need a database (setup fails with connection refused when none is present), yet CI runs them in a step named "Unit tests (no database)". Harmless in CI, misleading locally.

### F-34 — Single-admin payroll approval dead end (P2, Confirmed source)
- `payroll/service.py:3246`: `if actor_user_id is not None and actor_user_id == run.computed_by_user_id: raise PayRunMakerCheckerError()` (`PAY_RUN_MAKER_CHECKER`), with no override. `PAYROLL.RUN_APPROVE` is granted to COMPANY_ADMIN only, while `RUN_PROCESS` goes to COMPANY_ADMIN and HR_ADMIN.
- **Impact:** in a company with one admin and no HR admin, the admin who computes a run can never approve it. The control is right; the gap is that nothing tells the customer this before payday.
- **Recommendation:** show who can approve on the pay-run page; warn during setup when fewer than two eligible users exist; or document a second approver as a pilot prerequisite. Do not weaken maker-checker.
- **Acceptance:** single-admin company sees the requirement before computing; test covers the message.

### F-35 — No statutory return files (P2, Confirmed by search)
- Repository search found no generator for PF ECR, ESI monthly return, PT returns, Form 16 or Form 24Q. Pay-run outputs are employee lists and bank advice.
- **Impact:** customers must re-key statutory data into government portals, so errors can creep in. Whether this blocks a pilot depends on the customer.
- **Recommendation:** confirm the pilot customer's needs; build PF ECR first if needed.
- **Acceptance:** generated file passes the portal's validator for a sample month.

---

## Items from the 21 Nov review, status at 325f11a

| 21 Nov ID | Now | Register |
|---|---|---|
| B-1 clean DB / seed guard | Open | F-04 |
| B-2 salary setup scope | Fixed for `/salary/setup`; **legacy POST still open** | F-10 |
| B-3 backups/alerts/key escrow | Unverified | F-06 |
| B-4 mobile release | Open | F-01, F-22 |
| B-5 privacy | Open | F-02 |
| B-6 policy decisions | Carried forward | F-23 |
| B-7 end-to-end pass | Open | F-05 |
| H-1 per-IP auth limits | Login fixed; refresh/reset/verify open, and refresh failure now traced to forced sign-out | F-03 |
| H-2 MFA, H-3 change password | Open | F-15 |
| H-4 one VPS, no limits | Open | F-17 |
| H-5 liveness off by default | Open | F-21 |
| H-6 error tracking | Open | F-14 |
| H-7 nothing purged | Open (only automation and face purge) | F-16 |
| H-8 ESLint | Open | F-24 |
| H-9 Node 20 | Open | F-18 |
| H-10 deploys / rollback | Open | F-17 |
| D-4 mid-request commit GUC loss | **Addressed** (all 21 commits reviewed) | — |
| Statement timeouts | Partly addressed (per-operation) | F-27 |
