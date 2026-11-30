# Remaining work and roadmap

Audit date 30 Nov 2026. Priorities: P0 blocks release, P1 is required before staging or production, P2 is important follow-up, P3 is future.

## 1. Outstanding work

### P0: release blockers
None found for merge. For production see `PRODUCTION_READINESS_CHECKLIST.md` section 5; those items are P1 below.

### P1: required before staging or production

| # | Task | Closes |
|---|---|---|
| 1 | Make probation recipients branch-aware: use the same branch-scoped reviewer resolution the approvals use, drop recipients who cannot open the employee; tests with a branch-limited HR and a multi-branch company | F-01, M-04 |
| 2 | Add `test_automation_migration.py` (upgrade, downgrade, backfill over existing roles) to the strict migration CI job | F-02 |
| 3 | Decide and implement the template-version policy (disable and audit on mismatch, or keep keys stable across compatible versions), with a test that a bump does not resend | F-03 |
| 4 | Make an invalid or unknown stored rule visible (a marker like the timezone one, in Needs attention) | F-04 |
| 5 | Alerting and a dashboard: FAILED and DEAD sweeps, a stale `automation.run_due`, retention failure; an automation heartbeat | F-05 |
| 6 | Run the staging plan: migrations on staging, two Beat plus workers, four scenarios, browser tiers, FCM, Android | R-01, M-01 |
| 7 | Short operator note (15-minute tick, time zone, reading History, rollback) | OPS-04 |
| 8 | Product sign-off: D3 tiers, "company-wide HR" definition, repeated versus consecutive absence | F-07, S-03 |
| 9 | Human review of the 40-commit PR before merge | F-13 |

### P2: important follow-up

| # | Task | Closes |
|---|---|---|
| 10 | Reassigned-approver behaviour and test (reminder within the week) | F-06 |
| 11 | Template edge-case tests: null probation date, inactive employee, locked day, weekly off, holiday, approved leave, no manager fallback | F-07 |
| 12 | Web: gate the nav item, add a history date filter, detail drawer and retry confirmation; phone-width and accessibility pass | F-08, A-04 |
| 13 | Remove the `UTC` fallback in `lookups.company_tz_name` | F-09 |
| 14 | Replace the private `_stage_reviewers` import with a public helper; batch the per-row lookups | F-10 |
| 15 | Document or change the daily repetition of missing-punch notes | F-11 |
| 16 | Align the sweep lease with the task limits; consider `acks_late` for `run_company` | F-12 |
| 17 | Mobile: pending-tap and killed-state tests; a team attendance route for manager notices | M-02, M-03 |
| 18 | Playwright spec for administrator and HR tiers and a CI step | TST-05 |

### P3
Purge suspended companies; explain CI skip counts; automation-specific inbox icon; pure unit tests for key format and due predicate; document the stats shape.

## 2. Original vision versus Phase 1

| Capability | Classification | Notes |
|---|---|---|
| Four notify-only templates | Already implemented (with F-01 to F-07 caveats) | |
| Dry-run preview, history, retry, statistics | Already implemented | |
| Role-tiered visibility | Already implemented | beyond the original plan |
| Operational monitoring and alerting | **Phase 1 incomplete** | P1 above |
| Template version management | **Phase 1 incomplete** | P1 above |
| Execution detail endpoint and drawer | Phase 1 incomplete (P2) | |
| More prebuilt templates (late arrival, low leave balance, leave return, payroll preparation reminder, missing salary structure, birthday to HR) | Phase 2 candidate | already scoped in the roadmap; each needs the same idempotency and RLS tests |
| Email action | **Blocked** | `email_outbox` has no row-level security, a nullable `company_id` and no recipient-ownership check; needs the five prerequisites in `EXECUTION_SEQUENCE.md` and its own migration; do not start before an outbox hardening change |
| Contract expiry | Blocked by missing data | no contract end date exists in the employee module |
| Document expiry | Blocked by missing data (unconfirmed) | the expiry column on employee documents was never confirmed; do not invent it in the automation schema |
| Onboarding task workflows | Not recommended inside the Centre | creating onboarding cases is a business write that belongs to the onboarding module's own button |
| Payroll reminders | Phase 2 candidate | reminders only, no amounts in the text |
| More advanced schedules (weekly, month-end) | Phase 3 candidate | needs a schedule model; keep the single 15-minute tick |
| Event-driven triggers and a transactional outbox | Phase 3 candidate, only if a template cannot be a sweep | existing events already notify; do not add a bus to duplicate them |
| Mobile execution history (read-only) | Phase 3 candidate | gated by the same visibility tiers; no rule builder on mobile |
| Advanced workflow builder | Not recommended | |
| AI-assisted drafting | Phase 3 candidate, behind an owner decision | default off, same Pydantic validation, cannot enable a rule |
| Automation conflict detection | Phase 2 candidate | warn when two enabled rules would notify the same person about the same thing |
| Two instances of one template per company | Phase 2 candidate | needs dropping the unique key and a branch story |
| Human actions (reassign approver, start onboarding) | Not recommended | |

## 3. Recommended next phase: "Phase 1.1: hardening and staging verification"

Do this before any Phase 2 template. Order of implementation:

1. Merge decision on PR #81 (a person), with the F-01 condition recorded.
2. F-01 recipient scoping with tests.
3. F-02 migration test.
4. F-03 template-version policy and F-04 invalid-rule visibility.
5. F-05 alerting and the operator note.
6. Staging run of the plan in `PRODUCTION_READINESS_CHECKLIST.md`, producing real evidence.
7. P2 items 10 to 18.
8. Only then Phase 2 (more notify-only templates, conflict detection).

### Ready-to-use implementation prompt (not executed)

```
Automation Centre Phase 1.1: hardening and staging verification

Context: PR #81 (test into main) contains the Automation Centre Phase 1. Read
docs/audits/automation-centre/{IMPLEMENTATION_STATUS,BACKEND_IMPLEMENTATION_AUDIT,
DATABASE_SECURITY_AUDIT,RELIABILITY_AND_OPERATIONS_AUDIT,REMAINING_WORK_AND_ROADMAP}.md first.
Do not start Phase 2. Do not add an email action. Do not change the four approved templates'
wording or parameters unless a task below says so. Do not touch the uncommitted shift,
schedule or roster work. Stage files by name only; never git add . or -A. Do not merge, deploy,
or touch production or the VPS.

Tasks, in order, each with tests and a short report:
1. PROBATION_ENDING recipients: replace permission_holder_user_ids with branch-aware
   resolution (as reviewer_user_ids_for_employee does) so a branch-limited HR is only told
   about employees in their assigned branches. Tests: branch-limited HR in another branch gets
   nothing; company-wide HR and the manager still do; deep link target openable by every recipient.
2. Add tests/integration/migrations/test_automation_migration.py to the strict migration job:
   upgrade, downgrade, re-upgrade over existing companies and roles (system, custom, deleted).
3. Template version policy: choose and implement (disable and audit on mismatch, or keep keys
   stable across compatible versions) and test that a version bump never resends.
4. Invalid or unknown stored rules: record a visible SKIPPED marker (once per rule per UTC day,
   like the timezone marker) and list the rule in rules_needing_attention.
5. Alerting: automation-specific heartbeat, alerts for FAILED/DEAD sweeps and a stale
   automation.run_due, dashboard for the two counters; write the operator note.
6. P2 items from REMAINING_WORK_AND_ROADMAP.md (reassigned approver, template edge cases, nav
   gate, history date filter and retry confirmation, lookups UTC fallback, lease versus task limit).
7. Produce docs/audits/automation-centre/STAGING_VERIFICATION.md only from executed evidence.

Report each task separately with changed files, tests and results. Stop and wait for approval
before any staging action.
```
