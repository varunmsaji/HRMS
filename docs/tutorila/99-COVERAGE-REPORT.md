# 99 — Documentation Coverage Report

**Honest statement: this handbook is NOT a 100%-coverage, line-by-line explanation of the codebase.** The repository holds 2,026 hand-written source files / 453,101 lines (plus ~600 markdown documents). What exists is (a) a **complete mechanical index** of every source file, (b) generated **API** and **database** references, and (c) **hand-verified deep dives** of the architecture backbone and the most business-critical engines. The remainder is explicitly listed below as follow-up work. Nothing here was marked "verified" unless I read the cited code.

## 1. Deliverables

| Doc | Status | Basis |
|---|---|---|
| 00 Start Here | ✅ | audit snapshot, legend, tracker |
| 01 Application Overview | ✅ | module/route/table counts from scripts; roles from code |
| 02 Technology Stack | ✅ | manifests + code locations |
| 03 System Architecture | ✅ | 8 Mermaid diagrams drawn from read code |
| 04 Data Flow & Request Lifecycle | ✅ | login, refresh, punch, error paths, line-referenced |
| 05 Frontend (web + mobile) | ✅ infra / ⚠️ pages | API client, auth, CSP, bootstrap read; pages index-level |
| 06 Backend Deep Dive | ✅ core / ⚠️ modules | app.py, session, tenancy, rbac, errors, idempotency, rate limit, crypto, celery |
| 07 Database Deep Dive | ✅ | RLS mechanics, roles, migrations; identity-table result is doc 26 |
| 07b Data Dictionary | 🧮 | 129 tables / 1,743 columns from ORM |
| 08 API Reference | 🧮 | 430 routes extracted by AST (no per-endpoint field docs) |
| 09 Programming Concepts | ✅ | concepts tied to files with exercises |
| 10 Advanced Modules | ✅ attendance engine, payroll engine, beat schedule; leave formulas moved to doc 24 | |
| 24 Leave module | ✅ formulas and write path | router, repository, decision center not read |
| 25 Attendance orchestration | ✅ calculate, input builder, recalc, period close | regularization apply, OT decision body, validation buckets not line-by-line |
| 26 RLS catalog | ✅ live catalog on `hrms_dev` | runtime harness not executed |
| 11 AI/ML | ✅ face verification & liveness; documents absence of LLM/vector/etc. | |
| 12 Security | ✅ + 14 gaps | |
| 13 Errors & Observability | ✅ | |
| 14 Performance & Scalability | ✅ static analysis only | no measurements |
| 15 DevOps & Infrastructure | ✅ / ❓ runbooks unread | |
| 16 CI/CD & Git | ✅ | workflows read |
| 17 Testing & Debugging | ✅ structure / ❓ pass status | no suite was run |
| 18 How-To Guides | ✅ | patterns from repo; Asset example hypothetical |
| 19 Interview Q&A | ✅ | |
| 20 Learning Roadmap | ✅ | |
| 21 File-by-File Index (+ `file-index/*.md`, 22 files) | 🧮 | all 2,026 files; purpose strings are the files' own docstrings |
| 22 Decisions & Drift | ✅ | 15 ADRs checked; 10 drift items |
| 23 Glossary | ✅ | |

## 2. Source coverage

| Area | Files indexed | Read in depth (✅) | Notes |
|---|---:|---|---|
| API core/shared (`core`, `shared`, `app.py`, entrypoints) | 95 | ~40 files fully or substantially read | auth, tenancy, db session/post_commit/locks (head), rbac, errors (base/envelope), crypto (field/aad/master_key/keys heads), idempotency (docstring), rate_limit (parts), celery_app (schedule + policy), security_headers, observability (request_context, security_events, redaction heads, metrics names) |
| `identity` | 6 | router login/refresh; `service.login`, `issue_tokens_for`, `refresh` | |
| `attendance` | 70 | engine, calculate, recalc, finalize, OT recompute, validation, plus the rate, reports, geofence, and overtime approve in doc 35 | reject field list and overtime sync past the decision dict. See docs 25, 34, 35. |
| `payroll` | 14 | engine in doc 10; pay-run states in doc 33; who is snapshotted and how arrears reprice a month in doc 35 | segment salary split and payslip layout not line-read |
| `leave` | 15 | formulas in doc 24; cancel in doc 34; decision center and reconciliation apply in doc 35 | router bodies, repository SQL |
| `employee`, `employee_import`, `account_invite` | — | lifecycle, coverage, assignment chain, import upload, invite issue/accept | doc 27. Import row-mapping loop not line-by-line. |
| `onboarding` | 23 | case machine, token boundary, submit, activate (employee-service composition), outbox posture | invitation rich-text renderer and document-copy loop not line-by-line. Doc 28. |
| `organisation` | 21 | registration, calendar classifier and precedence walk, shift publish, policy assignment, setup checklist, impact confirm | department deactivation and dashboard insight queries not line-by-line. Doc 29. |
| `notification` | 12 | producer savepoint, feed ownership, approval routing, FCM task | doc 30 |
| `platform` | 11 | login, compare-and-set lifecycle, dual audit, post-commit email | log reader internals not line-by-line. Doc 31. |
| `health` | 4 | live, health, ready, scheduler heartbeat | doc 32 |
| Migrations | 150 | ~8 read (init, b1_auth_audit grep, employee_foundation, payroll_pay_run (RLS helper), default_roles_backfill, email_outbox, grep across all for RLS/index counts) | |
| API tests | 496 | conftest, isolation_guard, rls_support, scope_guard, one leave scope test (heads) | pass/fail unknown; not executed |
| Web | 681 (+7 e2e/scripts) | client.ts, token-storage, auth-context, use-permissions, providers, layouts, middleware, csp.ts, leave-type trio, pages heads | ~600 files index-level |
| Mobile | 241 + 131 | main.dart, api_client.dart (head), app_router (imports), providers, resource_config (head) | ~230 files index-level |
| Infra | — | compose (prod, dev, vps head), Dockerfiles, nginx.conf + template (head), backup script (header), monitor script (header), alerts.yml (head), CI + auto-merge in full | systemd units, grafana, certbot flow, start.sh not read |

## 3. Verification performed

| Check | Method | Result |
|---|---|---|
| Markdown links between handbook docs | script | all resolve except the 99 link before this file existed (now created) |
| Repo file paths cited in backticks | script (basename and path resolution against repo) | all resolve except deliberate placeholders (`Asset` example, `foo.ts`, `YYYYMMDDHHMMSS_slug.py`, `/v1/openapi.json` URL) |
| Function/class/identifier names cited | script comparing backticked identifiers to all identifiers in `apps/` and `infra/` | 1 real error found and fixed (`pay_run` actor column names, doc 07); remaining flags are name fragments/placeholders (e.g. migration slugs without date prefix, `get_asset_service`) |
| Route paths / handler names / lines | generated by AST (doc 08) | exact at snapshot |
| Table/column/FK names | generated by AST (07b), FKs re-checked for diagrams | exact for ORM declarations; **not** compared with a live database |
| Numbers (counts) | scripts (`wc`, AST, grep) | reproducible; some are approximate where noted (≈) |
| Diagrams vs code | each diagram cross-checked while writing against read files | ✅ for docs 03/04/10/11; ER diagrams from FK scan |
| Contradictions between docs | manual review | none known after fixes; see doc 22 §C for doc-vs-code drift |
| Runtime behaviour | app not started, test suite not run | doc 26 ran two read-only catalog queries on `hrms_dev` as `hrms`. No tenant rows were read. Pass/fail of the suite is still unknown. |

## 4. Corrections made during verification (transparency)
* Router counts per module (attendance 135 not 140; platform 25 not 24) and table counts (attendance 42) fixed after recount.
* A first static pass wrongly implied payroll tables lacked RLS (templated migrations); corrected and the method's weakness documented in doc 07 §3.1.
* `organisation/tasks.py` was first suspected missing from `worker.py`; it is an empty placeholder — claim removed.
* Redis persistence: first said "not configured"; prod file runs `--appendonly yes` — fixed.
* Attendance worked example rewritten to avoid asserting an unread definition (`grace_band_credit_detail`).
* Face data retention wording tightened (review-photo deletion timing unconfirmed).
* Dart/TS index "purpose" extraction fixed after spot-check showed a mismatched doc comment.
* Playwright spec count (2, not 3) and mobile attendance file count (98) corrected.

## 5. Known gaps in the documentation (prioritised follow-up)

| # | Gap | Why it matters | Suggested next pass |
|---|---|---|---|
| 1 | **Leave module** — formulas and the write path are in doc 24 | router, repository, decision center, cancel reversal | read those files the same way as doc 24 |
| 2 | **Attendance orchestration** — calculate, inputs, recalc and period close are in doc 25 | regularization apply, overtime approval body, validation buckets, reports | read `_resolve_ot_decision`, `_apply_correction`, `_run_validation` |
| 3 | **Per-endpoint API chapter** (request/response fields, validation rules, examples) | brief asks for full API reference | generate OpenAPI JSON in dev (`/openapi` at `/v1/openapi.json` when `ENVIRONMENT=development`) and render field tables; add curl examples |
| 4 | **RLS catalog** — done in doc 26 for this dev database | a test that every new `company_id` table has forced RLS; the security harness was not executed | add that test; run `tests/security` as `hrms_app` |
| 5 | **Employee, onboarding, organisation (calendar resolution, shift setup), notification, platform console** deep dives | breadth | one chapter each, same format as doc 10 |
| 6 | **Web pages & mobile screens** beyond infrastructure | UI behaviour | pick top 10 flows (punch, leave apply, approvals, pay run, roster, onboarding) and trace |
| 7 | **Per-file deep explanations** (imports, callers, error handling) | brief's "line-by-line" goal | prioritise: `attendance/service.py`, `calculation._evaluate_fixed_or_flex/_evaluate_split`, `leave/service.py`, `payroll/service.py`, `organisation/service.register_company`, `onboarding/email_outbox.py`, `core/observability/*` |
| 8 | **Test pass/fail & coverage** | confidence | run `run_full_tests.py` on an isolated stack; add coverage tooling |
| 9 | **Production runbooks** (`docs/deployment/*`) vs reality; which compose file is live | ops accuracy | read runbooks, confirm with operator |
| 10 | **Mobile deep dive** (router redirects, surfaces, resource framework, active liveness UX) | | |
| 11 | Remaining ❓ items inline (marked in each doc): worker timezone for beat, `trace_context`, `audit/redact.py`, Excel/PDF offloading, connection-pool tuning, `.env` handling, brand naming | | |

## 6. Feature status matrix (implemented / partial / planned / absent)

| Feature | Status |
|---|---|
| Multi-tenancy with RLS | ✅ 110/130 public tables forced, one policy shape (doc 26). Login tables and `user_role` are intentionally outside it. |
| RBAC + data scope | ✅ |
| JWT auth + refresh rotation + lockout | ✅ |
| MFA/SSO | ❌ absent |
| Attendance calculation engine v16 | ✅ |
| Face verification (3–4 providers) + shadow comparison | ✅ |
| Face liveness | ⚠️ implemented, **off by default**, uncalibrated |
| Leave ledger/approvals/accrual | ✅ formulas in doc 24; router not read |
| Payroll compute/statutory/TDS(new regime)/payslips/bank advice | ✅ |
| Old-regime TDS | ❌ ("new regime only" in engine comment) |
| E-mail outbox | ✅ ; generic event outbox 📋 |
| Separate ingestion service | 📋 stub only |
| Generic workflow engine | 📋 not found |
| LLM / vector / semantic search / resume parsing / payments | ❌ absent |
| CD pipeline | ❌ manual by design |
| Alert delivery | ⚠️ rules exist, delivery "not configured" |
| Coverage metric | ❌ none configured |

## 7. Recommended study order (for you)
1. 00 → 01 → 03 → 04 (the shape and two traced flows).
2. 06 → 07 (backbone + tenancy) → 12 (security, with the gap table).
3. 05 (clients) → 08 (skim by module; use as a lookup) → 21 (index as map).
4. 10 attendance engine (open `calculation.py` beside it; read the `ENGINE_VERSION` log first), then payroll engine, then 11.
5. 13 → 15 → 16 → 17 (operations and tests).
6. 09 + 18 + 20 (learn by doing); 19 for interview prep; 22/23 as references.
7. Docs 24–35. Still not line-read, and not needed to answer the interview questions in doc 19: leave router SQL, the payslip layout, and the salary-segment split inside a snapshot.

## 8. How to keep this handbook accurate
Regenerate 🧮 documents when code changes (scripts were run from a scratch directory, not committed — they are small AST/regex extractors and can be re-created: routes via `ast` on `@router.<verb>` decorators with alias resolution for `Annotated[..., Depends(...)]`; tables via `mapped_column`; index via module docstrings). Line numbers drift; prefer function names. Update doc 22 §C when docs and code diverge. Anything under `docs/audits` is dated evidence.
