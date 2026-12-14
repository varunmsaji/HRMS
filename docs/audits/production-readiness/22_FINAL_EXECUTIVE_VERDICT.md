# 22 — Final Executive Verdict

**Commit audited:** `325f11a` (branch `test`, CI green on 2026-12-10) · **Date:** 2026-12-13
**Read-only audit.** No code, configuration, database, migration, container, VPS or git state was changed.

---

## Part 1 — Management summary (one page)

### Verdict: **B. READY FOR INTERNAL TESTING ONLY**

The HRMS is a substantial, carefully built product: about 120k lines of API, 110k lines of web, 51k lines of mobile, 439 API endpoints and 152 database migrations. Its core design protects what matters most:
- each company's data is walled off inside the database itself;
- payroll is computed from frozen inputs and needs a second person to approve;
- attendance periods cannot be closed while anything is still pending.

The automated checks this audit could run safely all pass, apart from failures traced to the local environment:

| Suite | Result |
|---|---|
| API unit tests | 3,385 pass; 4 failures and 9 errors, all traced to missing local dependencies (OpenCV) or the database being deliberately absent |
| Web tests | 1,383 pass |
| Mobile tests | 1,665 pass |
| Static checks | Pass, except ESLint: 121 errors (`09`) |

It is **not ready for real companies and real employees yet**, for three kinds of reason:

1. **Nothing has been proven working end to end.** No one has recorded running the full journey from "register company" to "employee sees payslip" on a running system, in a browser or on a phone. Every "it works" in this report comes from reading code and from automated tests.
2. **Things a real pilot needs are missing:**
   - a mobile app that can be installed from a store (or signed for distribution);
   - a privacy notice and consent for the Aadhaar, PAN, bank, face and location data;
   - proof that backups can be restored, and that the encryption key is stored safely somewhere other than the server.
3. **One defect will hurt on day one.** When many people in one office open the app at the same time, the server's limit on session renewal (10 per minute per office internet address) **signs people out** (F-03).

**No critical (P0) data-breach defect was found.** Two medium permission gaps exist inside a single company, both concerning salary visibility and editing by HR admins (F-09, F-10).

### What changed since the 21 Nov review

- **Fixed:** login rate limiting (now per IP and email); the salary-setup scope check on the new endpoint (B-2); mid-request commit handling (D-4); per-operation database timeouts (partly).
- **Newly found:** refresh 429s force sign-out (F-03 consequence traced); the legacy salary POST bypasses checks and the mobile app still uses it (F-10); payroll ignores the branch limits introduced on 22 Nov (F-09); possible double count on closed neighbour days after the 9 Dec recalculation commit (F-12); no migration target guard (F-31); a laptop workflow carries the production PII key (F-08).
- **Still open:** B-1, B-3, B-4, B-5, B-6, B-7 and H-2 to H-10.

### Path to a closed pilot (verdict C)

Fix and **verify** the 11 items in §3, question 11. Rough effort: 2–3 weeks of engineering plus owner and legal time for privacy and policy decisions.

---

## Part 2 — Answers to the required questions

**1. Is the HRMS ready for production?**
No. It is ready for internal testing with test data (verdict B). A closed pilot becomes possible after the items in Q11 are fixed **and verified**.

**2. The ten most serious problems**

| # | ID | Problem |
|---|---|---|
| 1 | F-05 | No end-to-end, UI or device verification of any core journey |
| 2 | F-03 | Session refresh limited per office IP; 429 signs users out |
| 3 | F-02 | No privacy notice, consent or data-rights path for biometric and financial data |
| 4 | F-01 | Mobile app cannot be distributed (debug-signed, placeholder metadata, no push config) |
| 5 | F-06 | Restore, off-site copy and PII key escrow unproven |
| 6 | F-04 | Seed script unguarded; demo credentials published |
| 7 | F-10 | Legacy salary POST lets HR change any pay structure or daily rate, including their own, without compensation permission |
| 8 | F-09 | Branch-limited HR can read every payslip in the company |
| 9 | F-11 | Requests become unapprovable when the approver leaves; this blocks period close and payroll |
| 10 | F-12 | A corrected punch may stay counted on a closed neighbour day (possible double pay) |

**3. What can cause financial or payroll damage?**
- F-10 (pay changed without the right permission; mitigated by maker-checker).
- F-12 (double-counted punch across a closed boundary).
- F-20 (TDS: no 87A marginal relief, no previous-employer income, no surcharge).
- F-23 (undecided policy rules).
- F-11 (blocked period close delays salary).
- F-13 (pay-run compute may time out for large companies).
- F-34 (a single-admin company cannot approve its own pay run, which can delay salary).
- F-35 (no statutory return files; data re-keyed into government portals by hand).

**Safeguards that work (source and worked example):**
- inputs locked only from a closed attendance period;
- snapshot recompute;
- maker ≠ checker;
- compliance-unverified statutory rates block approval;
- PF/ESI/EPS rounding and ceilings correct in four executed examples (`05`).

**4. What can cause data leakage?**
- Within one company: F-09 and F-10.
- Operationally: F-07 (plaintext production dumps and a TLS key archive on the laptop) and F-08 (production PII key on the laptop).
- Lower risk: F-25 (platform token in `sessionStorage`), F-30 (mobile refresh token in a file).
- Cross-company: no defect found. RLS is forced on 113 of 120 tenant tables, and the remaining 7 are guarded in code. Runtime proof covers only part of the schema (F-19).

**5. Incomplete user journeys** (detail in `04`):
- Approver leaves or is deactivated (F-11).
- Pilot onboarding of real staff onto mobile (F-01, F-22).
- Privacy consent (F-02).
- Password change while signed in (F-15).
- TDS for old regime, mid-year joiners or high earners (F-20).
- Recovery from a lost server (F-06).

**6. Functionally strong modules** (by design and tests, source level):
- Attendance engine and period close.
- Payroll engine and statutory calculation.
- Leave approval chain.
- Identity/session handling.
- RLS tenancy model.
- Automation Centre guard rails.

**7. Insufficiently verified modules:**
- Everything at runtime.
- Specifically: face verification and liveness on devices, geofencing on devices, email and push delivery, employee bulk import at scale, reports and exports at scale, platform console, backups and restore.

**8. Missing in web:**
- Privacy/terms pages.
- Change password.
- MFA.
- Regularization/OT reassign.
- ESLint clean-up.
- Playwright in CI.
- Visual and accessibility verification never done (`09`).

**9. Missing in mobile:**
- Release signing, store metadata, versioning and minimum-version check.
- Firebase push config.
- Secure storage for the refresh token.
- Moving off the legacy salary endpoint.
- Release build in CI.
- Device testing (`10`).

**10. Missing in DevOps:**
- Deploy workflow and rollback.
- Immutable image tags.
- Container resource limits.
- Host proxy config in the repo.
- Node 22 upgrade.
- Error tracking.
- Proven restore with key escrow.
- Migration target guard.
- Scheduler redundancy and alerting.
- Retention jobs (`15`).

**11. Must be fixed and verified before a closed pilot**

| # | Item | Finding |
|---|---|---|
| 1 | Refresh/reset limits keyed per user or token, and clients treat 429 as transient | F-03 |
| 2 | Privacy notice, terms, consent at first login and at face enrolment; written retention and erasure procedure | F-02 |
| 3 | Signed mobile release build against the HTTPS API, push configured, installed on test devices | F-01, F-22 |
| 4 | Clean production database with no seed users; seed guard | F-04 |
| 5 | Key escrow plus one timed restore drill (database plus MinIO plus PII decrypt) | F-06 |
| 6 | One recorded end-to-end pass per persona on staging | F-05 |
| 7 | Close the legacy salary POST | F-10 |
| 8 | Decide payroll branch visibility and implement it | F-09 |
| 9 | Reassign for regularization and OT | F-11 |
| 10 | Encrypt or delete laptop production dumps; retire the production key from laptop workflows | F-07, F-08 |
| 11 | Face liveness on wherever face punch is used | F-21 |

Also required: an owner decision on the open policy items that affect the pilot customer (F-23).
If the pilot customer has only one company admin, they also need a second approver or the guidance in F-34, otherwise they cannot approve a pay run. Confirm whether the customer needs statutory return files (F-35).

**12. Must be fixed before public production** (in addition to Q11):
- MFA (at least for platform and company admins) and change password (F-15).
- Error tracking (F-14).
- Retention purge (F-16).
- Deploy pipeline, rollback, resource limits, Node 22, proxy config in the repo (F-17, F-18).
- RLS catalog test and wider runtime RLS tests (F-19).
- Migration target guard (F-31).
- TDS completeness, or an explicit customer limitation (F-20).
- Performance measurement at 1k/5k employees, with long operations moved off the request path (F-13, F-32).
- Fix F-12.
- ESLint made blocking (F-24).
- Maker-checker guidance for single-admin companies (F-34); statutory return files where customers need them (F-35).

**13. What can safely wait:**
- F-25, F-26 (document only), F-27 (until load data exists), F-28, F-29, F-30 (after F-01), F-33.
- Non-concurrent index builds, until tables grow.
- UX polish items in `17`.

**14. Recommended implementation order:** see `21`. In short:
1. Phase A: F-03, F-10, F-09, F-04, F-12. Small code changes.
2. In parallel: F-02 (legal and product), F-06 (ops), F-01/F-22 (mobile release).
3. Then F-05: the end-to-end pass, which only means something after the above.
4. F-11 (reassignment) is part of the pilot gate, so do it alongside step 1. Then the remaining Phase B work (F-20, F-34, F-35).
5. Phase D infrastructure (F-17, F-14, F-16, F-31, F-18).
6. Finally polish.

---

## Part 3 — Evidence behind the verdict

**Supports B (usable internally):**
- CI green on `325f11a`: lint, typecheck, import boundaries, unit, integration, security/RLS, migration, web build, mobile analyze/test, gitleaks, pip-audit, npm audit.
- Local re-runs in this audit:

| Suite | Result |
|---|---|
| API unit | 3,385 passed, 32 skipped; 4 failed and 9 errors, all traced to the local environment (no OpenCV; database deliberately unreachable) |
| Web | `tsc` clean; Vitest 184 files, 1,383 tests passed |
| Mobile | analyze clean; 1,665 passed, 2 skipped (working tree including 3 uncommitted mobile edits) |
| API static | ruff and format clean; import contracts kept; mypy errors only for the missing optional `numpy` |

**Prevents C or higher:**
- Zero runtime, UI or device evidence for the 40%-weight areas.
- Unverified restore.
- Undistributable mobile app.
- No privacy notice.
- F-03.

**Rules out A:** no P0 found; the blockers are about verification and release, not corrupt core logic.

**Not verified at all:** VPS state, live data, email/push delivery, performance, accessibility, real-device behaviour.

---

## Part 4 — Audit conduct statement

- Documents created: `docs/audits/production-readiness/00`–`22` (new folder; nothing existing was overwritten).
- No application code, configuration, migration, dependency, CI file or git state was changed. Nothing was staged, committed, pushed or deployed.
- No database was connected to. No migration was applied. No production or VPS system was accessed. `scripts/dev-vps-db.sh` was read, not run.
- The only process started besides the test runners was a throwaway Redis on 127.0.0.1:16399 (no persistence, data in the session scratchpad), used to isolate the unit tests. It has been stopped.
- The pre-existing working-tree changes (4 modified, 2 untracked files) are untouched.
