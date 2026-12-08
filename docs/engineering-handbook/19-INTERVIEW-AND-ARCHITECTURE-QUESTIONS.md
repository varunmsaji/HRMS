# 19 — Interview and Architecture Questions

Answers cite the handbook chapter that proves them. Where an honest answer includes "that's a gap", say so — senior reviewers respect it.

## 1. The 5-minute explanation (memorise the shape, not the words)
1. **What:** a multi-tenant HRMS for India — org setup, employees/onboarding, shift-based attendance with face-verified mobile punching, leave, and payroll with statutory deductions; web (Next.js), mobile (Flutter), one FastAPI API, Celery workers, PostgreSQL with row-level security, Redis, MinIO. (docs 01–03)
2. **How it's built:** a *modular monolith*: each business domain is a folder with router → service → repository → models; cross-cutting concerns in `core`; boundaries enforced by import-linter. (doc 03 §2)
3. **Three decisions that define it:** (a) tenant isolation = explicit `company_id` filters **plus** RLS with a non-bypass runtime role; (b) calculations are *pure, versioned engines* whose inputs and rule versions are stored, so results are reproducible; (c) *fail-closed, server-authoritative* security — server clock for punches, per-request revalidation of tokens, 404 for foreign ids. (docs 07, 10, 12)
4. **Operations:** Docker Compose on a VPS; migrations are an explicit step; Celery beat schedules idempotent sweeps; Prometheus metrics, structured logs with request ids; hourly encrypted backups. (docs 13, 15)
5. **Quality:** ~4,300 API tests across unit/integration/security, 178 web test files, a mobile suite; CI enforces ruff, mypy strict, import boundaries, RLS role checks, migration tests, contract fixtures, secret and dependency scans; changes go `test` → PR → auto-merge unless protected paths change. (docs 16, 17)

## 2. The 30-minute walkthrough outline
| Min | Topic | Show |
|---|---|---|
| 0–5 | Product & roles | doc 01 diagram |
| 5–10 | Architecture & request pipeline | doc 03 §2, doc 04 §1 |
| 10–15 | A login and a punch end to end | doc 04 §2, §4 |
| 15–20 | Multi-tenancy + RBAC | doc 07 §3, doc 06 §6 |
| 20–25 | Attendance engine & payroll engine design | doc 10 §1, §3 |
| 25–30 | Ops, security gaps, what I'd improve | docs 12 §14, 14 §8 |

## 3. Core Q&A

**Q1. Why a monolith rather than microservices?**
Leave → attendance → payroll are transactionally coupled (an approved leave recomputes attendance days, which feed payroll; advisory locks coordinate them). Boundaries weren't proven, team small (ADR-0001). We keep option value with enforced module boundaries and a queue. *Follow-up: what would make you split?* Punch ingestion volume (ADR-0007 anticipated a separate service — **not built**; the stub exists), or independent scaling of face inference.

**Q2. How do you guarantee one tenant can't see another's data?**
Layers: signed `company_id` claim → `get_tenant_context` (header must match, membership verified) → repositories filter `company_id` → RLS policy `company_id = current_setting('app.company_id', true)::uuid` with `FORCE` → runtime role `hrms_app` without BYPASSRLS. *Honest caveats:* RLS only works if the app runs as `hrms_app` (CI asserts it; no boot assertion), and most integration tests run as the owner (so they don't prove RLS). On the dev database, `user_company` and `role` are forced; `user`, `session`, `refresh_token`, and `user_role` are not (doc 26). (docs 07 §3, 12 §14, 26)

**Q3. Why `set_config(..., true)`?** Third argument true = transaction-local, so a pooled connection can't carry one request's tenant into another; it's also pgbouncer-transaction-mode safe. (doc 06 §3)

**Q4. Walk me through the JWT design.** 15-minute HS256 access token; refresh token is random, only its hash stored, rotated each use, grouped in a family; reuse of a revoked token revokes the family; refresh travels as HttpOnly SameSite=Lax cookie scoped to `/v1/auth`. Every request re-checks user/session/membership/company state, so revocation is immediate. *Weakness:* HS256 shared secret; access token in `localStorage` (CSP compensates). (docs 04, 12)

**Q5. Why does the web client use a Web Lock around refresh?** Strict reuse detection would treat two tabs refreshing with the same cookie as theft and revoke the session. The lock serialises tabs; the second sees the already-renewed shared session. (doc 04 §3.2)

**Q6. How do you make a punch idempotent and race-safe?** Optional client key; unique partial index; insert inside a SAVEPOINT; on `IntegrityError` re-read the winner and replay; per-employee advisory lock around punch/day-entry; server clock; calculation-time duplicate collapsing as the real dedup. (doc 04 §4)

**Q7. Explain the attendance engine in two minutes.** `evaluate_day` is a pure function: employment gate → resolve calendar/policy/shift (fail to `CONFIG_ERROR`) → collapse duplicate punches → pair IN/OUT → fixed/flex or split evaluation incl. breaks, grace, bands, overtime → harsher-verdict-wins status → overlays (leave, on-duty, half weekly-off) → paid/LOP fractions that sum to 1.00; stores `engine_version` and a snapshot. (doc 10 §1)

**Q8. Why store `engine_version`?** Rules evolve (16 versions so far). Without it you can't explain why a recomputed old day differs or which rules a payslip's days came from (PAY-008).

**Q9. How is payroll made trustworthy?** Inputs locked into a per-employee JSON snapshot; compute is a pure function of the snapshot (recompute = same answer); every line has a trace; maker≠checker; finalised runs immutable (DB-level) with corrections as later arrears; money in paise, Decimal intermediates, explicit rounding; statutory rates are effective-dated data. (doc 10 §3)

**Q10. Why not round net pay to the rupee?** Business decision D8 (2026-09-24): pay to the paisa; the schema keeps a `rounding_minor`/`ROUNDING` line type so it can be turned on without a migration.

**Q11. How do background jobs avoid double effects?** Late ack + redelivery means tasks must be idempotent; fan-out tasks are re-fired by beat; e-mail uses a durable outbox with leases/backoff; tasks that send things are in `NO_RETRY_TASKS`; a unit test forces classification of every task. (doc 06 §12)

**Q12. Why release the DB connection in the face punch?** Liveness inference and provider HTTP calls take seconds; holding a pooled connection and an advisory lock across that would starve the pool. The code ends the transaction, does slow work, then resumes a fresh one and re-checks idempotency. (doc 11 §2)

**Q13. How does face verification resist spoofing?** One-time liveness session with TTL, N distinct frames, digest-replay detection across sessions, server-side passive liveness (MiniFASNet), per-frame identity match against that employee's own enrollment only, attempt lockout, shadow provider for evaluation. *Limits:* passive single-frame liveness is not active/depth; off by default; thresholds uncalibrated. (docs 11, 12 §13)

**Q14. How do you store PII?** AES-256-GCM field encryption with AAD `table:column:record_id`, DEKs wrapped by a master-key-derived key, key versions in `encryption_keys`, explicit decryption service behind permission checks. Losing the master key means losing the data — backups include the env that holds it. (docs 06 §11, 15 §6)

**Q15. What happens if Redis is down?** Rate-limited endpoints (login, punch, refresh) fail closed with 503; Celery can't enqueue; heartbeat alert fires; business data is safe in Postgres; e-mail outbox rows persist and are delivered later by the sweep. (docs 06 §10, 13)

**Q16. How would you scale this?** Stateless API replicas; more Celery concurrency/workers (fix per-host healthcheck); per-employee-batch calculation tasks; read replica for reports; pgbouncer; partition big tables; offload exports. First measure — there's no load test data. (doc 14 §7)

**Q17. How do you deploy safely?** Backup → build tagged images → run `migrate` explicitly → start api/worker/beat → check `/health/ready`. Beat is a singleton. Rollback = previous tag; schema rollback = forward-fix or restore. CD is manual by design. (docs 15–16)

**Q18. What does CI guarantee, and what doesn't it?** Guarantees: style, types, boundaries, unit/integration/security tests, migrations apply, RLS role is unprivileged, mobile contract fixtures current, no secrets, no high CVEs. Doesn't: UI clicks, device runs, load, RLS in tests that run as owner, ESLint (non-blocking).

**Q19. Why no frontend state library?** Simplicity and tiny dependency surface; trade-off is repeated fetch/loading logic and no caching. Would adopt TanStack Query if page count/perf demanded.

**Q20. Why per-request rendering for every page?** Strict CSP nonce on scripts; prerendered HTML can't carry a per-response nonce. Cost: no static caching.

## 4. Hard questions a senior engineer might ask
1. *"Your default dev DB URL uses the owner role. How do you know RLS works in production?"* — CI role assertions + two-role harness tests + security suite; but no runtime assertion and mostly owner-role integration tests; I'd add a boot-time `rolbypassrls` check and an "all `company_id` tables have forced RLS" test. (doc 12 G4/G5)
2. *"Per-request you do 7–9 queries before the handler. Defend or fix."* — Defend: instant revocation, small indexed reads on one connection. Fix: single joined query / request-scoped cache that still re-reads status every request. (doc 14 §1)
3. *"A Celery worker dies mid-calculation. What state is the DB in?"* — Each day is computed in its own transaction; rows commit atomically; redelivery (`acks_late`) reruns; calculation is deterministic and upserts the day; locked days are refused. Overtime depends on sibling days so rerun order can matter (documented non-idempotency across that dimension).
4. *"Two HR users close the attendance period while a manager approves leave."* — Period-close takes the company-level advisory lock exclusively; leave changes take it shared; the loser waits and re-reads state; finalise also holds payroll's shared lock. (doc 07 §7)
5. *"Why advisory locks instead of SERIALIZABLE?"* — Targeted, predictable, no retry storms; cost is discipline (every writer must lock) and documented ordering.
6. *"How would you add a new country/timezone?"* — Settings allow-list `allowed_company_timezones` (India-only default), engines already take IANA zones, statutory logic is India-specific (PF/ESI/PT/LWF/TDS) → payroll needs a pluggable statutory module; calendars/holidays are data.
7. *"What breaks if an attacker sets `X-Forwarded-For`?"* — Ignored unless the peer is in `trusted_proxy_hosts`; if that list is wrongly set to a wide range, rate limiting and audit IPs become spoofable.
8. *"Why are there both `audit_log` and per-module action tables?"* — `audit_log` = generic who/what/before/after; `*_action` tables hold domain workflow history (approvals), queryable by business screens.
9. *"How do you evolve the calculation engine safely?"* — bump `ENGINE_VERSION`, changelog, fixtures; recalc requests re-run affected days; closed periods remain frozen (summary snapshots) so history for payroll doesn't silently change.
10. *"What's the weakest part of this system?"* — Pick honestly: single-node ops and manual deploys; HS256/localStorage token; passive liveness uncalibrated; ADRs 0007/0008/0012 not realised; 9k-line service files; no coverage metric.

## 5. Employee, import, and login (doc 27)

**Q21. What is the difference between an employee, an employment, and an assignment?**
The employee is the person (`PRE_JOINING` → `PROBATION` → `ACTIVE`, plus `is_active`). An employment is one spell at a legal entity, and a rehire is a new row. An assignment is where they sit (branch, department, manager, shift) on a date. Attendance asks `get_employment_as_of` for the population gate and `get_assignment_as_of` for the shift. Coverage of a date range must be a single spell: back-to-back rehires are `CROSS_EMPLOYMENT_SPELL` even with no gap.

**Q22. Why doesn't termination set the employee to EXITED?**
`terminate_employment` sets the spell to `TERMINATED` and closes assignment, compensation, and statutory rows. The person-status `EXITED` is called out as a future exit module. Soft-deactivate (`is_active=False`) is a third thing: an immediate lock, and a later rehire will not restore that login.

**Q23. When does a leaver lose login?**
Through the last working day, in the company timezone. If that day is already past, access is revoked in the same transaction. Otherwise the hourly sweep `enforce_elapsed_terminations` does it. It revokes this company's membership and sessions. It does not delete the user or the roles, so a rehire can restore membership.

**Q24. How do you stop two transfers creating a reporting cycle?**
A write that names a manager takes `lock_reporting_hierarchy` before walking the tree. The other writer waits, then sees the committed link. Naming yourself as manager is rejected outright, because that id is what `REPORTEES` scope is computed from.

**Q25. Why does the new assignment's version skip a number?**
The closed row becomes `expected + 1` and the new row `expected + 2`. Restarting at 1 would let a stale `If-Match: 1` match the next revision.

**Q26. Why is CSV import safe to retry, and why does it commit before enqueue?**
The worker opens its own session. Without a commit it can start before the upload transaction is visible. Each row calls the same employee, employment, assignment, and compensation services as the screen, so validation cannot drift. Caps are 5 MiB and 1,000 rows. The stored key ignores the uploaded filename.

**Q27. An employee already exists. How do they get a password?**
They don't, until an invite. The raw token is never stored. Accepting creates or reuses a global `user` (email is unique), grants one of five roles, and links `employee.user_id`. If that email already has an account, the caller must prove the existing password. The link alone is not authentication. HR and branch manager invites must still have a live branch at accept time or the transaction rolls back.

## 6. Onboarding (doc 28)

**Q28. Why isn't the onboarding case the employee?**
Payroll, attendance, and leave read `employee` and `employment`. A case is a draft. `activate_case` is the only promotion, and it calls `create_employee`, `create_employment`, and `create_assignment` so seat limits and overlap rules are not reimplemented. Pay is not collected from the candidate.

**Q29. How does a public onboarding link pick a tenant without a JWT?**
The token table has no RLS. Lookup is by SHA-256. Every failure is 404. The handler then sets `app.company_id` from the server-written column on that row and loads the case, which is RLS-protected. The candidate cannot supply a company id.

**Q30. What stops two HR users activating the same case?**
`get_case_for_update`. The first commit writes the employee graph and `ACTIVATED` together. The second re-reads `ACTIVATED` and is refused, having written nothing.

**Q31. The welcome email failed. Is there an employee?**
If activation committed, yes. Issuing the account invite is allowed to fail without rolling the employee back; the failure is logged. The welcome email itself is an outbox row in the activation transaction, so a rollback sends nothing. The new hire still needs to accept the invite before they have a password.

## 7. Organisation (doc 29)

**Q32. Who decides that Tuesday is a holiday?**
Not attendance. `classify_work_calendar_date` is pure: a calendar exception wins, then the first holiday calendar in link order that contains the date, then weekly-off rules, then working. Optional and restricted holidays stay working unless that work calendar's one flag says otherwise. A holiday on a weekly off stays a weekly off and is flagged. There is no automatic substitute day.

**Q33. Two policies exist, one for the branch and one for the employee. Which applies?**
The first hit in `EMPLOYEE > SHIFT > DESIGNATION > GRADE > DEPARTMENT > BRANCH > LEGAL_ENTITY > COMPANY`. The shift in that walk is the published roster shift for the date, else the assignment's shift. No row at any level is `config_incomplete`, and the attendance engine returns `CONFIG_ERROR` rather than guessing a working day.

**Q34. Why can't I change the company timezone after people have punched?**
Computed attendance is payroll evidence. Recomputation would reinterpret those instants in a new zone. The profile update checks that attendance exists and raises `TimezoneChangeBlockedError`. Currency is editable only while the company is `TRIAL`.

**Q35. What is the difference between a shift and a shift version?**
The shift is the name employees are assigned to. The version is the immutable schedule, drafted then published. Publish closes the previous open version the day before, refuses a start inside a closed attendance period, and queues a recalc of days already calculated against that shift. A second open draft cannot exist.

**Q36. How do you avoid applying a calendar edit the admin no longer agrees with?**
Preview returns an impact digest. Confirm takes a company advisory lock, recomputes, and rejects a digest that changed (`CalendarPreviewStaleError`). Locked periods are not recalculated; the admin has to acknowledge them.

## 8. Notifications (doc 30)

**Q37. If creating the notification throws, does the leave approval roll back?**
No. `notify` runs in a savepoint and swallows the error. The row is still in the caller's transaction, so if the approval itself rolls back, the notification goes with it. A duplicate `dedupe_key` inserts nothing.

**Q38. Who is told that a leave request needs approval?**
Not a user id from the client. The current stage's snapshotted manager or department head, if they have a login. The HR stage goes to people who hold `LEAVE.APPLICATION_APPROVE` and can actually see that employee (company-wide, or their assigned branches). The person who clicked is excluded. When the request is approved, rejected, or cancelled, the employee is told and the old "please approve" rows are marked read.

**Q39. What happens if Firebase is down or not configured?**
The in-app row is the record. Push is off unless `push_provider` is `fcm` and the service account loads. A send is queued only after commit, is not retried, and is skipped if the user already read or dismissed the row. A dead device token is deleted. A wrong project id is not treated as a dead token.

## 9. Platform console and health (docs 31, 32)

**Q40. Why can't a company admin call the approve-company API with their normal token?**
Platform login issues a JWT with `type: "platform"` and `aud: "platform"`. Tenant decoding rejects that type, and the platform dependency rejects an access token. The session row is checked on every request. The operator is not a row in `user` or `user_role`.

**Q41. Two operators approve the same company. What happens?**
`transition_company` updates only if status is still one of the allowed sources. The loser gets 409. Approve sets a 14-day trial from now. Terminate requires the typed company name and sets a retention date. Users are not force-logged-out: the next request sees the new company status.

**Q42. The status email failed. Did the suspend stick?**
Yes. The status and both audit rows commit first. The email is sent after that and a failure is only logged. A crash in that gap can lose the email. That is a different tradeoff from the transactional outbox, which cannot send for a rolled-back change and also cannot lose a committed one.

**Q43. Postgres is down. Why does the container stay up?**
`/health/live` does not touch Postgres, and that is what Docker healthchecks. `/health/ready` returns 503 so the proxy stops sending traffic. Restarting every replica because the database is down would make the outage worse.

## 10. Payroll orchestration (doc 33)

**Q44. Why can't payroll start while attendance for the month is still open?**
`lock_inputs` requires a closed attendance period for that legal entity and month. It stores the period id and version. Approve and finalise re-check that the period is still closed at that version, and that a freshly built snapshot still matches the stored one. A change does not get merged in. The run goes back to draft and is locked again.

**Q45. The same person computed the run and wants to approve it.**
`approve` rejects the actor when they are `computed_by_user_id`. Errors and unacknowledged net-pay variances also block approval. Variance is the percent change against the previous finalised run for that legal entity, against the company's threshold. A zero previous net is flagged whenever the new net is not zero. Recomputing keeps an acknowledgement only if the net did not change.

**Q46. What becomes immutable, and what does "paid" mean?**
`finalise` takes the legal-entity payroll lock, then a shared attendance-period-close lock, re-reads the run, checks arrears have not already been paid, freezes payslip details, and sets `FINALISED`. Rollback does not list that status. `mark_paid` only records that the company paid. There is no payment gateway.

**Q47. Who is allowed to verify a statutory rate?**
Not the person who created or edited it since the last verification. The check reads the audit log and fails closed if the trail does not reconcile with the row version or if an editor is unknown. A seeded default that nobody edited can be verified. An edit clears the sign-off.

## 11. Leave cancel and attendance close (doc 34)

**Q48. An employee cancels approved leave. Where does the balance come back from?**
Not from editing the original debit. The ledger sums what that application debited, subtracts refunds already posted, and writes one positive `ADJUSTMENT` for the rest. Days that were projected onto attendance are cancelled. If the leave year already closed, the refund is put back through the year-end rule. The employee can do this only before the leave starts. After that, only HR with the cancel-approved permission, and a reason. A closed attendance period refuses it.

**Q49. HR rejected overtime, then the employee punches more hours. Does the rejection stand?**
A human rejection stands while the new detection is smaller or equal and the day class is the same. More detected minutes, or a different day class, reopens it as pending. It does not become approved on its own. An approval with fewer new minutes is capped. A rejection that came from locking an absent day is not a human decision and is derived again if the period is reopened.

**Q50. Why can't we close the month?**
Validation is fail-closed. Any of these blocks: a missing calculated day, a configuration error, punches on approved leave that nobody resolved, a day whose paid and loss-of-pay fractions do not add to 1, incomplete days the policy refuses to auto-resolve, pending leave or regularization or overtime, overtime that does not match the day, a leave balance shortfall after a calendar change, an unpublished roster, or orphan punches. Incomplete days that the policy will treat as absent or present are not blockers. Finalize resolves those itself.

## 12. Screens, repair, the rate, the fence (doc 35)

**Q51. Does the leave decision center approve the request?**
No. It is a read model. Approve and reject stay on the application routes. It shows the ledger balance, the balance after paid days are deducted, and colleagues in the same department whose leave overlaps. Declined includes both rejected and cancelled. The available-staff percent is null when there is nobody active. It is not shown as zero.

**Q52. A holiday was added inside approved leave. What happens to the balance?**
The application keeps the breakdown it had at submit until reconciliation runs. An over-charge cancels that day's projection and posts a new adjustment, capped at what the ledger still owes. An under-charge posts a new application debit only when the balance, plus any negative floor, covers it. Otherwise a shortfall is opened and the day is not turned into loss of pay. Dates in a closed attendance period are left alone. If the automatic repair fails, the calendar change still commits and period close stays blocked.

**Q53. How is the attendance percentage calculated?**
Present, remote, and on duty count as 1. A half day counts as 0.5. Holiday, weekly off, and not-employed are not in the denominator. Absent and leave are expected and count as 0. Nobody expected means the rate is null. A missing calculated row is kept in the headcount as no record. Reports and the muster use the same buckets, so the file matches the dashboard. A blank muster cell is a day with no row, not an absence.

**Q54. The phone says the employee is 30 metres outside the office, but the accuracy circle reaches the fence. Is the punch allowed?**
Under `REQUIRED`, no. Only a distance inside the radius is `INSIDE`. Subtracting accuracy and still reaching the radius is uncertain, and uncertain is not inside. `OPTIONAL` records the miss and allows the punch. `DISABLED`, and a missing policy, allow it and record nothing. The workplace list is the assigned branch plus authorised extras. The client does not pick it. A rejection commits the attempt and the audit in a separate transaction, and the punch itself is rolled back.

**Q55. Can HR approve more overtime minutes than the engine detected?**
No. The final approver can leave the minutes as detected or reduce them, and a reduction needs a comment. An earlier stage in a manager-then-HR chain cannot change the minutes at all. The employee cannot approve their own record. The day row is locked before the overtime row. The period must still be open, and that check is the only lock, because this path writes the day's approved minutes without going through calculate.

**Q56. What is an arrear?**
A later run reprices an earlier finalised month of the same legal entity when salary inputs changed after that month, or a day correction is still pending. It uses today's salary over that month's frozen attendance and pays the difference. Applied corrections stay in the paid side so they are not reversed. The old month is not reopened.

## 13. Questions to ask the interviewer/client (shows maturity)
Expected tenant sizes (affects pools/partitioning)? Biometric retention policy (legal)? RPO/RTO targets (hourly backups ≈ 1 h RPO)? Who owns statutory rate verification? Is MFA required for admins?
